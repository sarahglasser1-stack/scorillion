"""Fun-batch sources (Sarah, Dec 18 "build now": family, 2-sport athletes, retired numbers, Dancing with the Stars,
Wheaties boxes, nicknames, mascots, pro leagues, women's pro leagues). Every list comes from a published Wikipedia list
or category; Wikidata says which links are people (P31 = human) and how many Wikipedias cover them (sitelinks = fame).

Pages (wikitext via api.php, cached in /tmp/fun_wiki_raw):
  List of second-generation NFL players / NBA players / Major League Baseball players, List of family relations in
  American football / in the NHL, List of professional sports families, List of multi-sport athletes, List of athletes
  who played in Major League Baseball and the National Football League, List of NFL / NBA / Major League Baseball /
  National Hockey League retired numbers, List of Dancing with the Stars (American TV series) competitors, List of
  Strictly Come Dancing contestants, List of athletes on Wheaties boxes, List of sportspeople with nicknames,
  List of NFL / NBA / Major League Baseball / NHL mascots, List of professional sports leagues, List of basketball leagues,
  Category:Women's sports leagues (tree).
Output: data/fun_wiki.json. Then build/fun_splice.py turns it into questions.
Usage: python3 build/fun_wiki.py"""
import collections, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = '/tmp/fun_wiki_raw/'; os.makedirs(RAW, exist_ok=True)
H = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}

def get(url, data=None, tries=12):
    for i in range(tries):
        try:
            rq = urllib.request.Request(url, data=data, headers=dict(H, **({'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/sparql-results+json'} if data else {})))
            return urllib.request.urlopen(rq, timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503, 504): time.sleep(int(e.headers.get('retry-after') or 5) + 3 * i); continue
            raise
        except Exception: time.sleep(3 + 3 * i)
    raise RuntimeError('gave up ' + url[:120])
def api(**p):
    p.update(format='json', formatversion=2)
    return json.loads(get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(p)))
def wikitext(title):
    f = RAW + title.replace('/', '_') + '.wiki'
    if os.path.exists(f): return open(f).read()
    p = api(action='query', titles=title, prop='revisions', rvprop='content', rvslots='main', redirects=1)['query']['pages'][0]
    w = '' if p.get('missing') else p['revisions'][0]['slots']['main']['content']
    open(f, 'w').write(w); time.sleep(1); return w
def catmembers(cat, ns=0):
    out, c = [], {}
    while True:
        r = api(action='query', list='categorymembers', cmtitle='Category:' + cat, cmlimit=500, cmnamespace=ns, **c)
        out += [m['title'] for m in r['query']['categorymembers']]
        if 'continue' not in r: return out
        c = {'cmcontinue': r['continue']['cmcontinue']}; time.sleep(.3)
def sparql(q): return json.loads(get('https://query.wikidata.org/sparql', urllib.parse.urlencode({'query': q, 'format': 'json'}).encode()))['results']['bindings']
WDC = RAW + 'wd_cache.json'
def wd(titles, human=True):
    """enwiki title -> sitelinks (humans only when human=True); redirects resolved first; cached in RAW"""
    C = json.load(open(WDC)) if os.path.exists(WDC) else {}
    ck = 'h' if human else 't'
    hit = {t: C[ck][t] for t in titles if t in C.get(ck, {})}
    res = _wd([t for t in set(titles) if t not in hit], human) if len(hit) < len(set(titles)) else {}
    C.setdefault(ck, {}).update({t: (res.get(t) or 0) for t in set(titles) if t not in hit})
    json.dump(C, open(WDC, 'w'))
    hit.update(res)
    return {t: tuple(v) for t, v in hit.items() if v}
def _wd(titles, human=True):
    out, ts = {}, sorted(set(titles))
    red = {}
    for i in range(0, len(ts), 50):
        r = api(action='query', titles='|'.join(ts[i:i + 50]), redirects=1)['query']
        for x in r.get('normalized', []): red[x['from']] = x['to']
        for x in r.get('redirects', []): red[x['from']] = x['to']
        time.sleep(.2)
    fin = lambda t: red.get(red.get(t, t), red.get(t, t))
    tgt = sorted({fin(t) for t in ts})
    got = {}
    for i in range(0, len(tgt), 200):
        vals = ' '.join(json.dumps(t, ensure_ascii=False) + '@en' for t in tgt[i:i + 200])   # by page name: IRIs mangle apostrophes
        q = 'SELECT ?n ?sl WHERE { VALUES ?n {' + vals + '} ?a schema:name ?n ; schema:isPartOf <https://en.wikipedia.org/> ; schema:about ?p . ' + ('?p wdt:P31 wd:Q5 . ' if human else '') + '?p wikibase:sitelinks ?sl . }'
        for b in sparql(q): got[b['n']['value']] = int(b['sl']['value'])
        time.sleep(1)
    for t in ts:
        if fin(t) in got: out[t] = (fin(t), got[fin(t)])
    return out

SPORTLINK = re.compile(r'(?i)ball|hockey|tennis|golf|ski|athletics|racing|swimming|boxing|cricket|rugby|cycling|skating|wrestling|put$|jump|throw|running|rowing|sailing|gymnastics|handball|formula|motor|nascar|equestrian|fencing|judo|darts|snooker|lacrosse|netball|sprint|hurdl|marathon|biathlon|curling|surfing|diving|polo|badminton|squash|bowling|triathlon|weightlifting|bobsleigh|luge|archery|shooting|canoe|kayak|taekwondo|karate|martial arts|decathlon|heptathlon|pole vault|discus|javelin|hammer|track and field|speed skating|snowboard')
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
SORT = re.compile(r"\{\{\s*sort ?name\s*\|([^|}]*)\|([^|}]*)(?:\|([^|}]*))?[^}]*\}\}", re.I)
def refs(t): return re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', t, flags=re.S)
def people(s):
    out = []
    for m in re.finditer(LINK.pattern + '|' + SORT.pattern, s, re.I):
        if m.group(1) is not None: t = m.group(1).strip(); d = (m.group(2) or t).strip()
        else:
            f, l, t3 = m.group(3), m.group(4), m.group(5); d = (f.strip() + ' ' + l.strip()).strip()
            t = d if not t3 or t3.strip().lower() in ('nolink', 'dab', '') else t3.strip()
        if not t or t.startswith(('File:', 'Image:', 'Category:', ':', 'wikt:')): continue
        out.append(t[0].upper() + t[1:])
    return out
REL = r"(?i)\b(and|the|father|fathers|son|sons|daughters?|mother|brothers?|sisters?|cousins?|uncle|nephew|twins?|grand\w*|in-law|identical|half|step\w*|wife|husband|niece|aunt|siblings?|family|jr|sr)\b|'''?|[^A-Za-z]"
def namecell(c):
    x = re.sub(LINK.pattern + '|' + SORT.pattern, ' ', c, flags=re.I)
    x = re.sub(r'\([^)]*\)|\{\{[^}]*\}\}|\w+="[^"]*"', ' ', x)
    return len(re.sub(REL, '', x)) <= 12
def groups(title, first_only=False, skip=None, spans=None, keep=None):
    """one group per table row / bullet line: the people named in its name cells. spans: [(from heading, to heading)]
    keeps only those parts of the page (retired-number pages also list rings of honour and team halls of fame)"""
    w = wikitext(title)
    if spans: w = '\n'.join(w[w.index(a):w.index(b)] for a, b in spans)
    w = refs(w); gs = []
    for blk in re.split(r'\n\|-[^\n]*', w):
        if skip and re.search(skip, blk): continue
        lines = [l for l in blk.split('\n') if l.strip().startswith(('*', '|', '!'))]
        if any(l.strip().startswith('*') for l in lines):
            for l in lines:
                if not l.strip().startswith('*'): continue
                if keep and not keep(l): continue
                ps = people(l)[:1] if first_only else [p for c in [re.split(r'\.\s', l)[0]] for p in people(c)]
                if not first_only:
                    head = re.split(r'\.\s|;\s(?![^(]*\))', l.lstrip('*: '))[0]
                    ps = people(head) if namecell(head) or re.search(r'\((father|son|brother|sister|cousin|uncle|nephew|grand)', head) else people(head)[:6]
                if ps: gs.append(ps)
            continue
        cells = [c for l in lines for c in re.split(r'\|\||!!', l.strip().lstrip('|!'))]
        def body(c):   # drop a cell's attributes (style=...|), never a template's or link's pipes
            m = re.match(r'^\s*[a-z]+\s*=\s*"?[^|\[{]*\|(?!\|)', c)
            return c[m.end():] if m else c
        ps = [p for c in cells if namecell(body(c)) for p in people(body(c))]
        if first_only: ps = ps[:1]
        if ps: gs.append(ps)
    return gs

TWO_PAGES = ["List of athletes who competed in multiple sports at the Summer Olympic games", "List of athletes who competed in multiple sports at the Winter Olympic games",
             "List of athletes who competed in both the Summer and Winter Olympics", "List of athletes with Olympic medals in different sports",
             "List of Australian rules football and cricket players", "List of cricket and rugby league players", "List of cricket and rugby union players",
             "List of English cricket and football players", "List of New Zealand double-international sportspeople",
             "List of players who have converted from one football code to another", "List of mixed martial artists with professional boxing records"]
def two_sport(plist, out):
    # Sarah's rule: both sports at the pro or national-team level. "List of multi-sport athletes" is loose (people who were
    # only drafted, like Tom Brady, or played the other sport in college, like Sandy Koufax), so its lines count only when
    # Wikidata puts the person on pro / national teams of two sports (two_sport_teams, checked in build/fun_splice.py).
    # These lists are strict by definition (Olympians in two sports, first-class cricket + pro football, double internationals...).
    plist('two_sport', TWO_PAGES)
    plist('two_wrestle', ['List of gridiron football players who became professional wrestlers'])   # football side checked against NFL/CFL rosters
    # every line too: build/fun_splice.py keeps the rest only when our own league rosters show both (Danny Ainge: NBA + MLB)
    plist('two_sport_all', ['List of multi-sport athletes'], first_only=True)
    out['two_sport_teams'] = team_sports([p[0] for k in ('two_sport_all', 'two_sport', 'two_wrestle') for g in out[k] for p in g])

COLLEGE = re.compile(r"(?i)\b(college|university|high school|academy)\b|(men's|women's) (basketball|soccer|lacrosse|ice hockey|volleyball|track)|"
                     r"\s(football|basketball|baseball|softball|lacrosse|track and field|cross country)( team)?$")
def team_sports(titles):
    """Wikidata: title -> the sports of the pro / national teams the person was on (P54 member of sports team -> team P641).
    College and school teams don't count (Sarah: both sports at the pro or national-team level)."""
    C = json.load(open(WDC)) if os.path.exists(WDC) else {}; c = C.setdefault('teams', {})
    todo = sorted({t for t in titles if t not in c})
    for i in range(0, len(todo), 100):
        vals = ' '.join(json.dumps(t, ensure_ascii=False) + '@en' for t in todo[i:i + 100])
        q = ('SELECT ?n ?tl ?sl WHERE { VALUES ?n {' + vals + '} ?a schema:name ?n ; schema:isPartOf <https://en.wikipedia.org/> ; schema:about ?p . '
             '?p wdt:P54 ?t . ?t wdt:P641 ?s . ?t rdfs:label ?tl . FILTER(lang(?tl)="en") ?s rdfs:label ?sl . FILTER(lang(?sl)="en") }')
        got = collections.defaultdict(set)
        for b in sparql(q):
            if not COLLEGE.search(b['tl']['value']): got[b['n']['value']].add(b['sl']['value'])
        for t in todo[i:i + 100]: c[t] = sorted(got.get(t, ()))
        time.sleep(1)
    json.dump(C, open(WDC, 'w'))
    return {t: c[t] for t in titles if t in c}

RET = {'ret_nfl': ('List of NFL retired numbers', [('==Retired numbers==', '==See also==')]),
       'ret_nba': ('List of NBA retired numbers', [('==List==', '===Honored numbers===')]),
       'ret_mlb': ('List of Major League Baseball retired numbers', [('==List of all-time retired numbers==', '==List of pending'), ('==Former retired numbers==', '==Retired in honor')]),
       'ret_nhl': ('List of National Hockey League retired numbers', [('==Retired numbers==', '==Unofficially'), ('==Former retired numbers==', '==Former honoured')])}
def rets(out, plist):
    for k, (p, sp) in RET.items(): plist(k, [p], skip=r'(?i)will (be )?retire|plans to retire|to be retired', spans=sp)
def main():
    out = {}
    def plist(key, pages, **kw):
        gs = [g for p in pages for g in groups(p, **kw)]
        m = wd([t for g in gs for t in g])
        out[key] = [[[m[t][0], m[t][1]] for t in g if t in m] for g in gs]
        out[key] = [g for g in out[key] if g]
        print(key, len(out[key]), 'groups', len({p[0] for g in out[key] for p in g}), 'people', flush=True)
    plist('fam_nfl', ['List of second-generation NFL players', 'List of family relations in American football'])
    plist('fam_nba', ['List of second-generation NBA players'])
    plist('fam_mlb', ['List of second-generation Major League Baseball players'])
    plist('fam_nhl', ['List of family relations in the NHL'])
    # professional sports families: keep the sport cell so "a relative in another sport" can be told apart
    w = refs(wikitext('List of professional sports families')); fams = []
    for blk in re.split(r'\n\|-[^\n]*', w):
        cells = [c.strip() for c in re.split(r'\n\||\|\|', blk) if c.strip()]
        ps = [p for c in cells if '[[' in c and namecell(c) for p in people(c)]
        n_sp = len({t.lower() for c in cells for t in re.findall(r'\[\[([^\]|]+)', c) if SPORTLINK.search(t) and '(' not in t})
        if ps: fams.append([ps, n_sp])
    m = wd([t for g, _ in fams for t in g])
    out['fam_pro'] = [[[[m[t][0], m[t][1]] for t in g if t in m], n] for g, n in fams]
    out['fam_pro'] = [x for x in out['fam_pro'] if x[0]]
    print('fam_pro', len(out['fam_pro']), 'multi-sport families', sum(1 for g, n in out['fam_pro'] if n >= 2), flush=True)
    two_sport(plist, out)
    plist('two_mlbnfl', ['List of athletes who played in Major League Baseball and the National Football League'])
    rets(out, plist)
    SPORTW = r'(?i)athlete|player|boxer|wrestl|gymnast|skater|skier|swimmer|olympi|\bNFL\b|\bNBA\b|\bMLB\b|\bNHL\b|WNBA|football|basketball|baseball|hockey|soccer|tennis|golf|jockey|racing|driver|NASCAR|UFC|MMA|fighter|snowboard|surfer|sprinter|runner|track|volleyball|softball|diver|figure|quarterback|linebacker|receiver|running back|pitcher|cyclist|bobsled|fencer|rower|cricket|rugby|skateboard|weightlift|bodybuild|marathon|decathl|heptathl|judoka|martial'
    NOT = r'(?i)sports? ?caster|commentator|analyst|reporter|presenter|pundit|host|anchor|cheerleader|journalist|wife of|girlfriend|actor|actress|singer|rapper'
    def show(title, key):
        ls = refs(wikitext(title)).split('\n'); ps = []
        for i, l in enumerate(ls[:-1]):
            if l.startswith(('!', '|')) and re.search(r'sort ?name|\[\[', l, re.I) and namecell(l.lstrip('!| ')):
                nb = ls[i + 1]
                if re.search(SPORTW, nb) and not re.search(NOT, nb): ps += people(l)[:1]
        m = wd(ps); out[key] = sorted({tuple(m[t]) for t in ps if t in m}, key=lambda x: -x[1]); out[key] = [list(x) for x in out[key]]
        print(key, len(out[key]), flush=True)
    show('List of Dancing with the Stars (American TV series) competitors', 'dwts')
    show('List of Strictly Come Dancing contestants', 'strictly')
    ps = []
    for row in re.split(r'\n\|-', refs(wikitext('List of athletes on Wheaties boxes'))):
        cells = [c.strip() for c in re.split(r'\|\||\n\|', row) if c.strip()]
        if len(cells) >= 3 and not re.search(r'(?i)aviat|astronaut|actor|actress|singer|explorer|president|cartoon|\bteam\b|mascot', cells[2]): ps += people(cells[1])[:1]
    m = wd(ps); out['wheaties'] = sorted({tuple(m[t]) for t in ps if t in m}, key=lambda x: -x[1]); out['wheaties'] = [list(x) for x in out['wheaties']]
    print('wheaties', len(out['wheaties']), flush=True)
    # nicknames: * "Nick" = [[Person]] ; answers are the nicknames
    nk = []
    for l in refs(wikitext('List of sportspeople with nicknames')).split('\n'):
        mm = re.match(r'\*\s*"(.+?)"\s*(?:\([^)]*\))?\s*(?:=|–|-)\s*(.*)', l)
        if not mm: continue
        nick = re.sub(r"''+|\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', mm.group(1)).strip(' "')
        pp = people(mm.group(2))[:1]
        if nick and pp and len(nick) <= 40: nk.append([nick, pp[0]])
    m = wd([p for _, p in nk])
    out['nicks'] = [[n, m[p][0], m[p][1]] for n, p in nk if p in m]
    print('nicks', len(out['nicks']), flush=True)
    json.dump(out, open(os.path.join(ROOT, 'data', 'fun_wiki.json'), 'w'), ensure_ascii=False, indent=0)

if __name__ == '__main__' and not sys.argv[1:]:
    main()

# ---------- things (no Wikidata human check): mascots, pro leagues, women's pro leagues ----------
WOMEN = r"(?i)women|woman|ladies|lady|female|féminin|feminin|femenin|frauen|damen|dames|\bW(NBA|NBL|KBL|CBA)\b|\bNWSL\b|\bPWHL\b|\bLPGA\b|\bWTA\b|\bWPSL\b|\bAFLW\b|\bAFL Women|Liga F\b|Damallsvenskan|Toppserien|Kvindeligaen|Naisten|Unibet Women|Athletes Unlimited|Women's Super League"
def mascots():
    out = []
    def put(n, src):
        n = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', n)
        n = re.sub(r'<br\s*/?>', ',', n); n = re.sub(r'<[^>]*>|\s+[–—-]\s+.*$', '', n)
        for x in re.split(r',\s*|\s+and\s+|\s*&\s*|\s*/\s*', n):
            x = re.sub(r"''+|\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|\{\{[^}]*\}\}|\([^)]*\)|\"", lambda m: m.group(1) or '', x).strip(' .:-–')
            x = re.sub(r'^and\s+', '', x)
            if 2 < len(x) <= 40 and not re.search(r'(?i)^(none|no mascot|n/a|various|unnamed|tbd|mascot)$|file:', x): out.append([x, src])
    for page, lg in (('List of NFL mascots', 'NFL'), ('List of NBA mascots', 'NBA')):
        for blk in re.split(r'\n\|-[^\n]*', refs(wikitext(page))):
            cells = [c.strip() for c in re.split(r'\n\||\|\|', blk) if c.strip() and not c.strip().startswith(('!', '{'))]
            if len(cells) >= 2 and re.match(r'\[\[', cells[0]) and not cells[1].startswith('[[File'): put(cells[1].split('|', 1)[-1] if cells[1].startswith(('style', 'rowspan')) else cells[1], lg)
    for h in re.findall(r'\n===\s*(.+?)\s*\(([^)]+)\)\s*===', refs(wikitext('List of Major League Baseball mascots'))): put(h[0], 'MLB')
    for b in re.findall(r"\n(?:\{\{Anchor[^}]*\}\})?'''(?:\{\{Anchor[^}]*\}\})?([^'\n]{2,40})'''[^\n]{0,60}?\s(?:is|are|was|were)\b", refs(wikitext('List of NHL mascots'))): put(b, 'NHL')
    for l in refs(wikitext('List of college mascots in the United States')).split('\n'):
        m = re.match(r"\*\s*'''(.+?)(?:\s*[–-])?\s*'''", l)
        if m: put(m.group(1), 'college')
    seen, res = set(), []
    for n, s in out:
        k = re.sub(r'[^a-z0-9]', '', n.lower())
        if k and k not in seen: seen.add(k); res.append([n, s])
    return res
def leagues():
    pro, women = [], []
    for page in ('List of professional sports leagues', 'List of basketball leagues'):
        sec = ''
        for l in refs(wikitext(page)).split('\n'):
            if l.startswith('='): sec = l
            if not l.lstrip().startswith('*'): continue
            ps = people(l)[:1]
            if not ps: continue
            t = ps[0]
            if re.search(r'(?i)^(list of|category|\d{4}|template)|season$', t): continue
            pro.append(t)
            if re.search(WOMEN, t) or re.search(WOMEN, sec) or re.search(r"(?i)women's (major|top)|\(women", l): women.append(t)
    # soccer: List of association football competitions, every country's 1st/2nd-tier leagues (women's: 1st tier)
    for l in refs(wikitext('List of association football competitions')).split('\n'):
        if not l.startswith('|') or 'Cup' in l.split('||')[0]: continue
        cells = [c.strip() for c in l.strip('|').split('||')]
        for i, c in enumerate(cells):
            ps = people(c)
            if ps and c.startswith('[[') and i + 1 < len(cells):
                tier = cells[i + 1]
                if re.search(r"(?i)\b1st\b|\b1st-tier|\b2nd-tier|\b2nd\b", tier) and not re.search(r'(?i)cup|youth|u-?\d\d|reserve|futsal|beach|amateur', tier + ' ' + ps[0]):
                    women_row = re.search(r'(?i)women|Senior_Women', tier + ' ' + cells[0]) or re.search(WOMEN, ps[0])
                    if women_row:
                        if re.search(r'1st', tier): women.append(ps[0]); pro.append(ps[0])
                    else: pro.append(ps[0])
                break
    pro = [t for t in pro if not re.search(r'(?i)\bcup\b|championships?$|tournament|trophy|globe|invitation|\bNCAA\b|\bNAIA\b|\bNJCAA\b|super ?cup|series$(?<!Cup Series)', t) or re.search(r'(?i)league|liga', t)]
    women = [t for t in women if t in pro or re.search(r'(?i)league|liga|tour\b|association|bundesliga|serie', t)]
    women = [t for t in women if not re.search(r'(?i)\bcup\b|championships?\b|tournament|trophy|globe|invitation|\bNCAA\b|\bNAIA\b|\bNJCAA\b|champions league|winners|collegiate', t)]
    return sorted(set(pro)), sorted(set(women))
def things():
    f = os.path.join(ROOT, 'data', 'fun_wiki.json'); out = json.load(open(f)) if os.path.exists(f) else {}
    out['mascots'] = mascots(); print('mascots', len(out['mascots']), collections.Counter(s for _, s in out['mascots']))
    pro, women = leagues()
    m = wd(pro, human=False)
    out['leagues'] = sorted({m[t][0]: m[t][1] for t in pro if t in m}.items(), key=lambda x: -x[1])
    out['wleagues'] = sorted({m[t][0]: m[t][1] for t in women if t in m}.items(), key=lambda x: -x[1])
    print('leagues', len(out['leagues']), 'women', len(out['wleagues']))
    json.dump(out, open(f, 'w'), ensure_ascii=False, indent=0)
import collections
if __name__ == '__main__' and sys.argv[1:] == ['things']:
    things()
if __name__ == '__main__' and sys.argv[1:2] == ['ret']:   # 'ret two' reruns only the two-sport list   # rerun only the retired-number lists
    f = os.path.join(ROOT, 'data', 'fun_wiki.json'); out = json.load(open(f))
    def plist(key, pages, **kw):
        gs = [g for p in pages for g in groups(p, **kw)]
        m = wd([t for g in gs for t in g])
        out[key] = [g for g in ([[m[t][0], m[t][1]] for t in g if t in m] for g in gs) if g]
        print(key, len(out[key]), 'groups', flush=True)
    two_sport(plist, out) if sys.argv[2:] == ['two'] else rets(out, plist)
    json.dump(out, open(f, 'w'), ensure_ascii=False, indent=0)
