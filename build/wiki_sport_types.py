"""Sport-type answer lists: "Name a team sport / a sport with a ball / a racquet sport..." (Sarah, Dec 18).

Every answer comes from Wikipedia (no hand-written lists):
  1. "List of sports" (index.php?action=raw): every linked sport, with the section it sits in
     (Ball games, Racket sports, Combat sports, Motorsports, Water sports, Snow/Ice sports, Animal sports...).
  2. Wikipedia categories (read from the /wiki/Category: HTML pages, since api.php rate-limits):
     Team sports, Individual sports, Ball games, Racket sports, Water sports, Winter sports, ... (CATS below).
     A subcategory counts for the article with the same name (Category:Volleyball -> Volleyball).
  3. List pages: List of ball games, List of racket sports, List of water sports, Individual sport, Team sport
     ("Pure team sports" paragraph).
  4. Each sport's own article: Infobox sport (team = players per side, singles/doubles; equipment = ball/puck/
     shuttlecock), or the article's first paragraph ("two teams of eleven players").
  5. Rarity: Wikipedia page views Dec 2025-Nov 2026 (wikimedia.org REST, slow: it rate-limits). Until 85% of sports
     have views, prompts rank by how many Wikipedia languages cover the sport (lang), then article length (len).
Universe = sports in "List of sports" (not Mind sports / Fictional / Esports) + category pages with an Infobox sport.
Writes data/sport_types.json = {title: {n: display, a: [aliases], pv, pos: [players per side], flags...}}.
Usage: python3 build/wiki_sport_types.py   (CACHE=/dir keeps the page cache; ~40 min cold, mostly page views)
"""
import concurrent.futures as cf, html, json, os, re, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CACHE = os.environ.get('CACHE', '/tmp/sport_types_cache'); W = os.path.join(CACHE, 'wiki'); os.makedirs(W, exist_ok=True)
UA = {'User-Agent': 'scorillion-build/1.0 (https://scorillion.io)'}
LISTS = ['List of sports', 'List of ball games', 'List of racket sports', 'List of water sports', 'Individual sport', 'Team sport']
CATS = ['Team sports', 'Individual sports', 'Ball games', 'Racket sports', 'Water sports', 'Winter sports', 'Combat sports', 'Motorsport by type',
        'Animals in sport', 'Bat-and-ball games', 'Stick sports', 'Boardsports', 'Ice sports', 'Throwing sports', 'Precision sports', 'Snow sports',
        'Summer Olympic sports', 'Winter Olympic sports', 'Former Summer Olympic sports', 'Summer Olympic disciplines', 'Equestrian sports',
        'Cue sports', 'Mixed-sex team sports', 'Martial arts']
SKIP_TOP = {'See also', 'Mind sports', 'Fictional sports', 'References'}
SKIP_DIFF = {'Electronic sports', 'Fictional sports', 'Tabletop games', 'By retribution'}

def fetch(u, js=False, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as f:
                b = f.read(); return json.loads(b) if js else b.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404: return ''
            time.sleep(10 * (i + 1))
        except Exception: time.sleep(5 * (i + 1))
    return None

def fn(t): return os.path.join(W, re.sub(r'[^\w.-]', '_', t)[:150] + '.txt')
def raw(t):
    return fetch('https://en.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(t.replace(' ', '_')))
def get(t):
    p = fn(t)
    if os.path.exists(p): return open(p).read()
    s = raw(t); hops = 0
    while s and hops < 3:
        m = re.match(r'\s*#REDIRECT\s*\[\[([^\]#|]+)', s, re.I)
        if not m: break
        s2 = raw(m.group(1).strip()); s = (f'<<REDIR {m.group(1).strip()}>>\n' + s2) if s2 is not None else None; hops += 1
    if s is None: return ''
    open(p, 'w').write(s); return s
def can(t):
    m = re.match(r'<<REDIR ([^>]+)>>', get(t)[:300])
    c = m.group(1).split('#')[0].strip() if m else t
    return c[:1].upper() + c[1:]
def links(s): return {m[:1].upper() + m[1:] for m in re.findall(r'\[\[([^\]|#:]+)', s)}

def list_items(s):
    stack, items = [], []
    for ln in s.split('\n'):
        m = re.match(r'^(=+)\s*(.*?)\s*=+\s*$', ln)
        if m: stack = stack[:len(m.group(1)) - 2] + [m.group(2)]; continue
        m = re.match(r'^(\*+)\s*(.*)', ln)
        if not m or not stack: continue
        body = re.sub(r'<ref.*?(</ref>|/>)', '', m.group(2)).strip()
        lk = re.match(r'\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]', body)
        if not lk or lk.group(1).startswith('File:'): continue
        tail = body[lk.end():]
        if re.match(r'\s*[A-Za-z]', tail) and not re.match(r'\s*(is|are|was|were|involves|consists|uses|has)\b', tail): continue   # "[[Yak]] racing": the link is the animal, not the sport
        items.append({'t': lk.group(1).strip(), 'd': (lk.group(2) or lk.group(1)).strip(), 'h': stack[:], 'dep': len(m.group(1))})
    return items

def cat_members(cat):
    pages, subs = set(), set(); u = 'https://en.wikipedia.org/wiki/Category:' + urllib.parse.quote(cat.replace(' ', '_'))
    while u:
        s = fetch(u) or ''
        i = s.find('id="mw-subcategories"'); j = s.find('id="mw-pages"')
        if i >= 0: subs |= {html.unescape(t).replace('Category:', '') for t in re.findall(r'<li[^>]*>.*?<a href="/wiki/[^"]+" title="([^"]+)"', s[i:j if j > i else len(s)])}
        if j >= 0:
            k = s.find('class="printfooter"', j)
            pages |= {html.unescape(t) for t in re.findall(r'<li[^>]*>.*?<a href="/wiki/[^"]+" title="([^"]+)"', s[j:k if k > 0 else len(s)])}
        m = re.search(r'<a href="(/w/index\.php\?title=Category:[^"]+pagefrom=[^"]+)"[^>]*>next page', s)
        u = 'https://en.wikipedia.org' + html.unescape(m.group(1)) if m else None; time.sleep(1)
    return sorted(pages), sorted(subs)

NUM = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, thirteen=13,
           fourteen=14, fifteen=15, sixteen=16, eighteen=18, twenty=20)
def clean(s): return re.sub(r'<ref.*?(</ref>|/>)|\{\{efn.*?\}\}|\{\{[Cc]ref.*?\}\}', '', s, flags=re.S)
def words2num(t):
    for w, n in NUM.items(): t = re.sub(r'\b' + w + r'\b', str(n), t)
    return t
def infobox(s):
    m = re.search(r'\{\{\s*Infobox[ _]sport(.*?)\n\}\}', s, re.S | re.I)
    if not m: return None
    b = m.group(1); out = {}
    for k in ('team', 'equipment', 'contact'):
        x = re.search(r'\n\s*\|\s*' + k + r'\s*=(.*?)(?=\n\s*\|\s*\w+\s*=|$)', b, re.S)
        out[k] = re.sub(r'\s+', ' ', clean(x.group(1))).strip() if x else ''
    return out
def side_from_infobox(team):
    tl = words2num(re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', team).lower())
    m = (re.findall(r'(\d+)\s*(?:players?\s*)?(?:per|a|on each|each|/)\s*(?:side|team)', tl) or re.findall(r'(\d+)\s*(?:v|vs\.?|versus|-a-side|a side)\b', tl)
         or re.findall(r'(\d+)\s*players', tl))
    if m: return sorted({int(x) for x in m})
    pos = re.findall(r'(\d+)\s+[a-z]+', tl)
    if re.search(r'plainlist|ubl|unbulleted', tl) and len(pos) >= 2: return [sum(int(x) for x in pos)]
    m = re.fullmatch(r'\s*(\d+)\s*', tl)
    return [int(m.group(1))] if m else []
def lead_text(s):
    body = re.sub(r'\{\{[^{}]*\}\}', '', re.sub(r'\{\{[^{}]*\}\}', '', s)); body = re.sub(r'<ref.*?(</ref>|/>)', '', body, flags=re.S)
    return body.split('\n==')[0]
# the names the article's first paragraph puts in bold: '''Roundnet''' (also known as '''spikeball''')
def bold_names(s):
    return [re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', b).strip() for b in re.findall(r"'''(.{2,40}?)'''", lead_text(s)) if not re.search(r"[{}<>=]|''", b)]
SIDE_ANY = r'teams? (?:consists? of|comprises) (\d+) players|(\d+) players from (?:1|each) team (?:are )?on the field at (?:a|1|one) time'   # strict: anything looser picks up variants and history
# fallback for team sports whose infobox and first paragraph give no number: the first strict "N players per side" anywhere
def side_from_body(s):
    t = words2num(re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', re.sub(r'<ref.*?(</ref>|/>)', '', s, flags=re.S)).lower())
    full = t; secs = re.split(r'\n(==+[^=\n]+==+)\n', t)   # only the rules/players sections, never a variant's own section (box lacrosse)
    t = '\n'.join(secs[i + 1] for i in range(1, len(secs) - 1, 2) if re.search(r'rule|gameplay|game play|players|statistics|positions|teams|basics|overview', secs[i]) and not re.search(r'variant|version|box|indoor|beach|sixes|sevens|youth|women|history', secs[i]))
    m = re.search(SIDE_ANY, t) or re.search(r'(\d+) players from (?:1|each) team (?:are )?on the field at (?:a|1|one) time', full)   # this exact phrasing is always the standard game
    n = int(next(x for x in m.groups() if x)) if m else 0
    return [n] if 0 < n < 40 else []
def side_from_lead(s):
    body = re.sub(r'\{\{[^{}]*\}\}', '', re.sub(r'\{\{[^{}]*\}\}', '', s)); body = re.sub(r'<ref.*?(</ref>|/>)', '', body, flags=re.S)
    lead = words2num(re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', body.split('\n==')[0]).lower())
    m = re.findall(r'(?:teams? of|each team (?:has|consists of|of))\s+(\d+)(?:\s+to\s+\d+)?\s+(?:players|people|members|athletes|riders|skaters)|(\d+)\s+(?:players|people|members) (?:per|on each|a) (?:side|team)|(\d+)[- ]a[- ]side|(\d+)[- ]player teams', lead)
    return sorted({int(x) for t in m for x in t if x and int(x) < 40})

def langs(titles):
    """How many Wikipedia languages have the article (from the /wiki/ page's language menu). Steadier than page views."""
    P = os.path.join(CACHE, 'langs.json'); R = json.load(open(P)) if os.path.exists(P) else {}
    def one(t):
        h = fetch('https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe='/'), tries=3)
        return t, (h.count('interlanguage-link interwiki-') if h else -1)
    todo = [t for t in titles if R.get(t, -1) < 0]
    with cf.ThreadPoolExecutor(3) as ex:
        for n, (t, v) in enumerate(ex.map(one, todo)):
            R[t] = v
            if n % 200 == 0: json.dump(R, open(P, 'w')); print('  languages', n, flush=True)
    json.dump(R, open(P, 'w')); return R

def pageviews(titles):
    P = os.path.join(CACHE, 'pv.json'); R = json.load(open(P)) if os.path.exists(P) else {}
    if os.environ.get('NOPV'): return R   # reuse cached page views only
    for n, t in enumerate([t for t in titles if R.get(t, -1) < 0]):
        time.sleep(0.6)
        d = fetch('https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/' + urllib.parse.quote(t.replace(' ', '_'), safe='')
                  + '/monthly/2025120100/2026113000', js=True, tries=4)
        R[t] = sum(x['views'] for x in d['items']) if isinstance(d, dict) else (0 if d == '' else -1)
        if n % 100 == 0: json.dump(R, open(P, 'w')); print('  page views', n, flush=True)
    json.dump(R, open(P, 'w')); return R

# Racing series people say for the sport itself ("NASCAR" for stock car racing). Each counts only if the sport's own
# Wikipedia first paragraph names it, so the list can't drift from the source.
SERIES = {'Stock car racing': ['NASCAR'], 'Formula One': ['F1', 'Formula 1'], 'Track and field': ['Track', 'Track & field'], 'Pair skating': ['Pair skating', 'Pairs skating', 'Pairs'], 'Diving (sport)': ['Synchronized diving', 'Synchronised diving', 'Synchro diving'], 'American open-wheel car racing': ['IndyCar', 'Indy car racing'], 'IndyCar Series': ['IndyCar'],
          'Personal watercraft': ['Jet ski', 'Jet skiing'], 'Sled dog racing': ['Dog sled racing', 'Dog sledding'], 'Kart racing': ['Karting', 'Go-kart racing']}
def series_alias(c, lead):   # one of the names must be in the article's first paragraph; the rest are spellings of it
    al = SERIES.get(c, []); sq = re.sub(r'[^a-z0-9]', '', lead)
    return set(al) if any(re.sub(r'[^a-z0-9]', '', a.lower()) in sq for a in al) else set()

def main():
    L = {t: get(t) for t in LISTS}
    items = [i for i in list_items(L['List of sports']) if i['h'][0] not in SKIP_TOP and not (i['h'][0] == 'Different classification' and len(i['h']) > 1 and i['h'][1] in SKIP_DIFF)]
    # a section heading that is itself a sport (Running, Skiing, Fishing, Archery) counts, with its own section path
    stack = []
    for ln in L['List of sports'].split('\n'):
        m = re.match(r'^(=+)\s*(.*?)\s*=+\s*$', ln)
        if not m: continue
        stack = stack[:len(m.group(1)) - 2] + [m.group(2)]; h = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', m.group(2)).strip()
        if stack[0] in SKIP_TOP or stack[0] == 'Different classification' or len(stack) < 2 or not re.fullmatch(r"[A-Z][a-z' -]+", h) or re.search(r'sports?$|games$|Others?$|Combined|Individual|Skirmish|Jumping|Throwing|Grappling|Striking|Surface', h) or stack[0] in ('Pedal vehicle', 'Motorsports'): continue   # vehicle headings (Bicycle, Aircraft) aren't sports
        if get(h) and not get(h).startswith('<<REDIR'): items.append({'t': h, 'd': h, 'h': stack[:-1], 'dep': 0})
    for page, top in (('List of ball games', 'Ball games'), ('List of racket sports', 'Ball games > Racket (or racquet) sports'), ('List of water sports', 'Water sports')):
        items += [dict(i, h=top.split(' > ')) for i in list_items(L[page])]
    CP = os.path.join(CACHE, 'cats.json')
    C = json.load(open(CP)) if os.path.exists(CP) else {}
    for c in CATS:
        if c not in C: p, s = cat_members(c); C[c] = {'pages': p, 'subs': s}; print(' ', c, len(p), len(s), flush=True)
    json.dump(C, open(CP, 'w'))
    titles = {i['t'] for i in items} | {t for v in C.values() for t in v['pages'] + v['subs'] if not re.match(r'(List|Outline|Glossary|Index|Portal|Template)\b', t)}
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(get, sorted(titles)))
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(get, sorted({i['t'] for i in items})))
    S = {}; LISTED = {i['t'][:1].upper() + i['t'][1:] for i in items}
    def rec(t):
        c = can(t)
        if c != t and c not in LISTED and not infobox(get(c)) and re.sub(r'\W', '', t.lower()) not in {re.sub(r'\W', '', b.lower()) for b in bold_names(get(c))}:   # "Yak skiing" redirects to Yak, "Canoeing" to Canoe: keep the sport's own name
            c = t[:1].upper() + t[1:]; r = S.setdefault(c, {'t': c, 'sec': set(), 'cat': set(), 'alias': set(), 'inlist': False}); r['redir'] = True; return r
        return S.setdefault(c, {'t': c, 'sec': set(), 'cat': set(), 'alias': set(), 'inlist': False})
    for i in items:
        r = rec(i['t']); r['sec'].add(' > '.join(i['h'])); r['alias'] |= {i['d'], i['t']}; r['inlist'] = True
    for c, v in C.items():
        for t in v['pages'] + v['subs']:
            if get(t): rec(t)['cat'].add(c)
    def bullets(page): return {can(i['t']) for i in list_items(L[page])}   # each bullet's own sport, not links in its description
    RACK, BALL, WATER, IND = bullets('List of racket sports'), bullets('List of ball games'), bullets('List of water sports'), bullets('Individual sport')
    SECS = {}
    for c_, r_ in S.items():
        for sc in r_['sec']:
            for part in sc.split(' > '): SECS.setdefault(re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', part).strip().lower(), set()).add(c_)
    GROUP = {'combat sports': 'combat sports', 'shooting sports': 'shooting sports', 'gymnastics': 'gymnastics', 'track and field': 'athletics', 'running': 'running',
             'cycle sport': 'cycling', 'skiing': 'skiing', 'rock climbing': 'climbing', 'rodeo': 'rodeo-originated', 'motorsport': 'motorsports'}
    for g_ in list(IND):   # "Individual sport" lists groups (Combat sports, Shooting sports...): every sport in that List of sports section
        if g_.lower() in GROUP: IND |= SECS.get(GROUP[g_.lower()], set())
    ts = L['Team sport']; ts = ts[ts.find('====Pure team sports'): ts.find('====Formations')]; TEAM = {can(t) for t in links(ts)}
    out = {}
    for c, r in S.items():
        s = '' if r.get('redir') else get(c); ib = infobox(s)
        if not r['inlist'] and not ib: continue                        # category-only pages must be a sport (Infobox sport)
        if re.search(r'games$|^(Women|Ladies|Men)\'?s? ', c) or c.startswith(('List of', 'Outline of')): continue   # a group or a gendered copy, not its own sport
        if re.search(r'\[\[Category:(\d{3,4} births|Living people|Blood sports|Esports)', s) or c == 'Esports': continue   # people linked from the list, blood sports, video games
        ib = ib or {}; eq = ib.get('equipment', '').lower(); tm = ib.get('team', ''); tl = tm.lower()
        sec = ' | '.join(sorted(r['sec'])); cats = r['cat']
        tn = re.search(r'\b(\d+|' + '|'.join(NUM) + r')(?:-man| man|-a-side| a side|x\d)\b', c.lower())   # "Eight-man football", "Five-a-side football", "3x3 basketball"
        pos = [int(words2num(tn.group(1)))] if tn else (side_from_infobox(tm) or side_from_lead(s))
        lead = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', lead_text(s)).lower()
        ball = 'Ball games' in sec or 'Aquatic ball sports' in sec or bool(cats & {'Ball games', 'Bat-and-ball games'}) or c in BALL
        if re.search(r'puck|shuttlecock|\bdisc\b|frisbee|\bstones?\b', eq) and 'ball' not in eq: ball = False   # ice hockey, badminton, curling
        if re.search(r'shuttlecock', lead): ball = False   # badminton and friends: a shuttlecock is not a ball
        if 'Flying disc' in sec or (re.search(r'\bpuck\b|shuttlecock', lead) and not re.search(r'\bballs?\b', lead)): ball = False   # "a vulcanized rubber hockey puck"
        if re.search(r'\bballs?\b', eq): ball = True
        team = 'Invasion games' in sec or 'Team sports' in cats or 'Mixed-sex team sports' in cats or 'Different classification > Team sports' in sec or c in TEAM or any(n >= 2 for n in pos)
        rack = 'Racket' in sec or 'Racket sports' in cats or c in RACK
        relay = 'Athletics' in sec or 'relay' in c.lower()
        if team and not pos and not rack: pos = side_from_body(s)
        out[c] = dict(
            len=len(s), n=re.sub(r'\s*\([^()]*\)$', '', c), a=sorted((r['alias'] | set(bold_names(s)) | series_alias(c, lead)) - {c}), sec=sorted(r['sec']), cat=sorted(cats), pos=pos,
            team=team, ball=ball, rack=rack,
            side=max(pos) if pos and team and not rack and not relay and 'Individual sports' not in cats else 0,
            indiv='Individual sports' in cats or c in IND or bool(re.search(r'individual|singles?\b|single competitor|solo', tl)),
            partner=bool(re.search(r'doubles|pairs?\b|duo|two-person|teams? of 2|\b2 (?:per|player|vs)|tandem', words2num(tl))) or (2 in pos and not relay)
                    or bool(re.search(r'\b(doubles|pair skating|pairs|synchronized diving|synchronised diving|two-person|two-man|2-man)\b', lead)),
            water='Water sports' in sec or 'Water sports' in cats or c in WATER,
            winter=bool(re.search(r'Snow sports|Ice sports|Sled sports', sec)) or bool(cats & {'Winter sports', 'Ice sports', 'Snow sports', 'Winter Olympic sports'}),
            combat='Combat sports' in sec or bool(cats & {'Combat sports', 'Martial arts'}),
            motor='Motorsports' in sec or 'Motorsport by type' in cats,
            animal='Animal sports' in sec or bool(cats & {'Animals in sport', 'Equestrian sports'}),
            bat='Bat-and-ball' in sec or 'Bat-and-ball games' in cats,
            stick='Stick and Ball' in sec or 'Stick sports' in cats or 'Cue sports' in sec,   # a cue is a stick
            board='Board sports' in sec or 'Boardsports' in cats,
            net='Net and wall' in sec or bool(re.search(r'\bnet\b', eq)),
            oly=bool(cats & {'Summer Olympic sports', 'Winter Olympic sports', 'Former Summer Olympic sports', 'Summer Olympic disciplines'}))
    # Team sport article: "Teams of two people are common in certain sports, such as dancesport or beach volleyball."
    for t in ('DanceSport', 'Beach volleyball'):
        if can(t) in out: out[can(t)]['partner'] = True
    pv = pageviews(sorted(out)); lg = langs(sorted(out))
    for c in out:
        out[c]['pv'] = pv.get(c, -1); out[c]['lang'] = lg.get(c, -1)
        if S[c].get('redir') and not can(c).lower().startswith(c.lower()[:max(4, len(c) - 3)]): out[c]['lang'] = 0   # Yak skiing -> Yak: the animal's languages, not the sport's (Canoeing -> Canoe keeps them)
    json.dump(out, open(os.path.join(ROOT, 'data', 'sport_types.json'), 'w'), indent=0, ensure_ascii=False, sort_keys=True)
    print('sports', len(out), {k: sum(1 for v in out.values() if v[k]) for k in ('team', 'indiv', 'partner', 'ball', 'rack', 'water', 'winter', 'combat', 'motor', 'animal', 'bat', 'stick', 'board', 'net', 'oly')},
          'side>5', sum(1 for v in out.values() if v['side'] > 5), 'side 2-5', sum(1 for v in out.values() if 2 <= v['side'] <= 5))

if __name__ == '__main__': main()
