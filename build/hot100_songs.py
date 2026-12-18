"""Hot 100 songs that name-drop a pro athlete, team or stadium (Sarah, Dec 17).

Sources (no hand-written answers):
  1. Billboard Hot 100, every chart since 1958-08-04 (utdata/rwd-billboard-data on GitHub, hot-100-current.csv).
  2. Lyrics from LRCLIB (lrclib.net, free open lyrics database). Lyrics are only scanned, never stored in the repo.
  3. Our own sourced lists in site/data: every NBA/NFL/MLB/NHL player + c_athletes, c_teams/c_wteams, c_venue.
  4. Wikipedia wikitext (index.php?action=raw) for every matched person: the article's infobox or its
     categories must say pro athlete (Michael Jackson the singer, Tom Ford the designer don't count).
Rules (all mechanical):
  - Full names match anywhere. Single-word nicknames (Kobe, Shaq) only for the most famous tier, and never
    a dictionary word or common first name.
  - A name that is also an everyday phrase (Will Grant, Ray Guy) needs a top-tier athlete.
  - A Wikipedia disambiguation name (Matt Ryan, David Lee) needs a top-tier athlete.
  - Team nicknames alone (Knicks, Padres, Red Wings) need the city or a sports word within 8 words,
    and never a common Spanish word (padres = fathers).
  - A song's own performer doesn't count as a mention.
Writes data/songs_hot100.json = [{t, a, peak, wks, yr, m: [[name, kind, sport], ...]}].
Usage: python3 build/hot100_songs.py   (needs github raw, lrclib.net, en.wikipedia.org; ~40 min cold)
Env CACHE=/dir keeps lyrics.db and wiki caches between runs.
"""
import csv, io, json, os, re, sqlite3, time, unicodedata, urllib.parse, urllib.request
import concurrent.futures as cf
from collections import defaultdict, Counter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SD = os.path.join(ROOT, 'site', 'data'); CACHE = os.environ.get('CACHE', '/tmp/hot100_cache'); os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'scorillion-build/1.0 (https://scorillion.io)'}
HOT = 'https://raw.githubusercontent.com/utdata/rwd-billboard-data/main/data-out/hot-100-current.csv'

def get(u, js=True):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as f:
                b = f.read(); return json.loads(b) if js else b.decode()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 * (i + 1))
        except Exception: time.sleep(3 * (i + 1))
    return 'ERR'

def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace("'", '').replace('.', '')
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

def prim(p): return re.split(r'\s+(?:Featuring|Feat\.?|Ft\.?|With|X|x|&|And|,|Duet With)\s+', p)[0].strip()

# ---------- 1. chart history ----------
def songs():
    txt = get(HOT, js=False); S = {}
    for r in csv.DictReader(io.StringIO(txt)):
        s = S.setdefault((r['title'], r['performer']), {'peak': 999, 'wks': 0, 'yr': r['chart_week'][:4]})
        s['peak'] = min(s['peak'], int(r['peak_pos'] or 999)); s['wks'] = max(s['wks'], int(r['wks_on_chart'] or 0)); s['yr'] = min(s['yr'], r['chart_week'][:4])
    return S

# ---------- 2. lyrics (cached in CACHE/lyrics.db, never committed) ----------
def lyrics(S):
    db = sqlite3.connect(os.path.join(CACHE, 'lyrics.db'), check_same_thread=False)
    db.execute('create table if not exists l(title,performer,peak,first,status,lrc_track,lrc_artist,lyrics,primary key(title,performer))')
    done = {(a, b) for a, b, st in db.execute('select title,performer,status from l') if st != 'err'}
    def one(k):
        t, p = k; a = prim(p)
        d = get('https://lrclib.net/api/get?' + urllib.parse.urlencode({'track_name': t, 'artist_name': a}))
        if d == 'ERR': return k, 'err', None
        if not d or not d.get('plainLyrics'):
            res = get('https://lrclib.net/api/search?' + urllib.parse.urlencode({'track_name': t, 'artist_name': a})); d = None
            for x in res if isinstance(res, list) else []:
                if x.get('plainLyrics') and norm(x['trackName']).replace(' ', '').startswith(norm(t).replace(' ', '')[:12]) and norm(a).replace(' ', '')[:6] in norm(x['artistName']).replace(' ', ''):
                    d = x; break
        return k, ('ok' if d else 'miss'), d
    todo = [k for k in S if k not in done]
    with cf.ThreadPoolExecutor(6) as ex:
        for i, (k, st, d) in enumerate(ex.map(one, todo)):
            db.execute('insert or replace into l values(?,?,?,?,?,?,?,?)', (k[0], k[1], S[k]['peak'], S[k]['yr'], st, d and d.get('trackName'), d and d.get('artistName'), d and d.get('plainLyrics')))
            if i % 500 == 0: db.commit()
    db.commit(); return db

# ---------- 3. name index from our own lists ----------
def index():
    from english_words import get_english_words_set as g
    from wordfreq import zipf_frequency as zf
    low = {w for w in g(['web2'], lower=False) if w.islower()}
    common1 = lambda a: a in low or a.rstrip('s') in low or (a.endswith('es') and a[:-2] in low) or zf(a, 'en') >= 4.0
    load = lambda f: json.load(open(os.path.join(SD, f)))
    L = {'nba': load('c_nba_all.json'), 'mlb': load('c_mlb_all.json'), 'nhl': load('c_nhl_all.json'), 'nfl': load('f_nfl_alltime.json')['p'], 'all': load('c_athletes.json')}
    have = {norm(x[0]) for x in L['nfl']}
    L['nfl'] += [[p, 4] for p in json.load(open(os.path.join(ROOT, 'data', 'nfl_everyone.json')))['players'] if norm(p) not in have]
    first = Counter(norm(x[0]).split()[0] for v in L.values() for x in v if norm(x[0]))
    idx = defaultdict(set); best = {}
    global ALL; ALL = {x[0] for x in L['all']}
    def add(ph, it):
        if ph and len(ph) >= 3: idx[ph].add(it)
    phrase = lambda n: len(n.split()) == 2 and all(zf(w, 'en') >= 4.0 for w in n.split())
    for lg, rows in L.items():
        for x in rows:
            name, tier, als = x[0], x[1], x[2:]; n = norm(name)
            best[name] = min(best.get(name, 9), tier)
            if len(n.split()) >= 2 and len(n.split()[0]) > 1: add(n, ('athlete', name))
            for a in als:
                a2 = norm(a)
                if len(a2.split()) >= 2 and len(a2.split()[0]) > 1 and a2.split()[0] not in ('the', 'a', 'big', 'king', 'old', 'new', 'el', 'la'): add(a2, ('athlete', name))
                elif len(a2.split()) == 1 and tier == 0 and lg != 'all' and not common1(a2) and zf(a2, 'en') < 3.95 and len(a2) >= 4: add(a2, ('athlete1', name))
    VW = re.compile(r'\b(stadium|field|park|arena|garden|center|centre|coliseum|dome|speedway|bowl|ballpark|forum|superdome|astrodome)\b')
    team_lg = {}
    for lg, f in (('nfl', 'f_nfl_alltime.json'), ('nfl', 'f_nfl_draftteam.json'), ('nba', 'f_nba_team.json'), ('mlb', 'f_mlb_team.json'), ('nhl', 'f_nhl_team.json')):
        for v in load(f)['v']: team_lg[re.sub(r'\s*\(.*$', '', v['v'])] = lg
    for f, kind in (('c_teams.json', 'team'), ('c_wteams.json', 'wteam'), ('c_venue.json', 'venue')):
        for x in load(f):
            nm = norm(x[0])
            if kind == 'venue':
                # single-word venues (Wimbledon, Olympia, Valhalla) are places or words first: left out
                ok = lambda v: len(v.split()) >= 2 and v.split()[0] not in ('the', 'a') and not phrase(v)
                if ok(nm): add(nm, ('venue', x[0]))
                for a in x[2:]:
                    if VW.search(norm(a)) and ok(norm(a)): add(norm(a), ('venue', x[0]))
                continue
            if len(nm.split()) >= 2 and not phrase(nm): add(nm, ('team', x[0]))   # one-word names (Vinyl, Laces, Athletics) are words first
            if kind == 'team':
                for a in x[2:]:
                    if len(norm(a).split()) >= 2: add(norm(a), ('team', x[0]))
                t = x[0].split(); nick = norm(' '.join(t[-2:]) if t[-1] in ('Sox', 'Jays', 'Wings', 'Leafs', 'Jackets', 'Blazers', 'Knights') else t[-1])
                sg = nick[:-1] if nick.endswith('s') else nick
                if nick not in low and zf(sg, 'en') < 3.6 and zf(nick, 'en') < 4.1 and zf(nick, 'es') < 3.0: add(nick, ('nick', x[0]))
    return idx, best, team_lg, phrase

# ---------- 4. Wikipedia: is this person a pro athlete? ----------
SPORT_IB = re.compile(r'\{\{\s*Infobox\s+(MLB|NHL|NBA|WNBA|basketball|NFL|gridiron|American football|baseball|ice hockey|boxer|football biography|tennis|golfer|racing driver|NASCAR|professional wrestler|martial artist)', re.I)
def wiki(names, team_names):
    cf_ = os.path.join(CACHE, 'wiki3.json'); C = json.load(open(cf_)) if os.path.exists(cf_) else {}
    pro = re.compile(r'\[\[Category:[^\]]*(heavyweight boxing champions|International Boxing Hall of Fame|National Football League|American Football League|Pro Bowl|National Basketball Association|NBA|Major League Baseball|National Hockey League|NFL|'
                     r'American football (quarterbacks|running backs|wide receivers|tight ends|defensive|offensive|linebackers|cornerbacks|safeties|tackles|centers|guards|placekickers|punters)|'
                     + '|'.join(re.escape(t) for t in team_names) + r') players', re.I)
    for t in names:
        if t in C: continue
        u = 'https://en.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(t.replace(' ', '_'))
        w = get(u, js=False) or ''
        m = re.match(r'\s*#REDIRECT\s*\[\[([^\]#|]+)', w, re.I)
        C[t + '|title'] = m.group(1).strip() if m else t
        if m: w = get('https://en.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(m.group(1).replace(' ', '_')), js=False) or ''
        if w == 'ERR': continue
        if re.search(r'\{\{\s*(disambiguation|disambig|dab|hndis|human name disambiguation|set index)', w, re.I): C[t] = 'disambig'
        else:
            ib = SPORT_IB.search(w[:30000]); cats = re.findall(r'\[\[Category:([^\]|]+)', w)
            sp = ''
            blob = (ib.group(1) if ib else '') + ' ' + ' '.join(c for c in cats if pro.search('[[Category:' + c + ']]'))
            if ib or pro.search(w):
                b = blob.lower()
                sp = 'nba' if re.search(r'basketball|national basketball|\bnba\b', b) else 'nfl' if re.search(r'gridiron|american football|national football|\bnfl\b|pro bowl', b) else \
                     'mlb' if re.search(r'baseball|\bmlb\b', b) else 'nhl' if re.search(r'hockey|\bnhl\b', b) else 'other'
                if not ib and sp == 'other':   # a "<team> players" category: take the team's league
                    sp = 'other'
            C[t] = sp or 'no'
        time.sleep(0.4)
    for t in names:   # daily reads of the article this exact name lands on (redirects followed): how famous the name is
        if C.get(t) in (None, 'no', 'disambig') or (t + '|reads') in C: continue
        d = get('https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/'
                + urllib.parse.quote(C.get(t + '|title', t).replace(' ', '_'), safe='') + '/monthly/20251101/20261130')
        v = [x['views'] for x in d.get('items', [])] if isinstance(d, dict) else []
        C[t + '|reads'] = round(sum(v) / 395) if v else 0
        time.sleep(0.2)
    json.dump(C, open(cf_, 'w'), indent=0); return C

SPORTW = set('game games team jersey jerseys fitted season court playoffs playoff mvp draft drafted stadium arena dunk dunked hoop hoops championship finals coach traded uniform pinstripes touchdown quarterback homerun slam courtside tickets seats ball hat cap play played playin'.split())
def main():
    global zf
    from wordfreq import zipf_frequency as zf
    S = songs(); db = lyrics(S); idx, best, team_lg, phrase = index()
    maxn = min(6, max(len(k.split()) for k in idx))
    hits = {}; ctx = defaultdict(bool)
    for t, p, lyr in db.execute("select title,performer,lyrics from l where status='ok'"):
        w = norm(lyr).split(); pn = norm(p); h = set(); wl = ' '.join(w)
        cw = re.sub(r'[^A-Za-z0-9]+', ' ', unicodedata.normalize('NFKD', lyr).encode('ascii', 'ignore').decode().replace("'", '').replace('.', '')).split()
        cap = [x[:1].isupper() and zf(x.lower(), 'en') < 4.5 for x in cw] if len(cw) == len(w) else [False] * len(w)   # a capitalized rare word = part of a name
        starts = set(); pos = 0
        for line in lyr.split('\n'):
            starts.add(pos); pos += len(norm(line).split())
        for i in range(len(w)):
            for k in range(1, maxn + 1):
                ph = ' '.join(w[i:i + k])
                for kind, name in idx.get(ph, ()):
                    if ph in pn: continue
                    # a one-word nickname inside a longer name (Shafek Kareem, Kobe Smith) is someone else
                    if kind == 'athlete1' and ((i > 0 and i not in starts and cap[i - 1]) or (i + 1 < len(w) and (i + 1) not in starts and cap[i + 1])): continue
                    if kind == 'nick':
                        if not set(w[max(0, i - 8):i + k + 8]) & SPORTW: continue   # Rockies of Colorado is a mountain range
                    if set(w[max(0, i - 8):i + k + 8]) & SPORTW: ctx[(t, p, name)] = True
                    h.add((kind, name, ph))
        if h: hits[(t, p)] = h
    names = sorted({n for h in hits.values() for kd, n, ph in h if kd.startswith('athlete')})
    W = wiki(names, [t.split()[-1] for t in team_lg] + list(team_lg))
    out = []
    for (t, p), h in hits.items():
        m = {}
        for kind, name, ph in h:
            if kind.startswith('athlete'):
                v = W.get(name, 'no'); tier = best.get(name, 9)
                if v == 'no': continue
                if v == 'disambig' and tier > 1: continue
                if phrase(ph) and tier > 1: continue
                reads = W.get(name + '|reads', 0)
                if reads < 300 and not ctx[(t, p, name)]: continue   # lesser-known names (Lou Say, Dave Mays) need a sports word within 8 words
                sp = v if v != 'disambig' else None
                if sp is None: continue   # disambig + top tier: no single article, so no sport; leave out
                m[name] = [name, 'athlete', sp]
            elif kind in ('team', 'nick'):
                lg = team_lg.get(name) or next((v for k2, v in team_lg.items() if name.endswith(' ' + k2)), 'other')
                m[name] = [name, 'team', lg]
            else: m[name] = [name, 'venue', 'venue']
        if m:
            s = S[(t, p)]; out.append({'t': t, 'a': p, 'peak': s['peak'], 'wks': s['wks'], 'yr': s['yr'], 'm': sorted(m.values())})
    out.sort(key=lambda x: (x['peak'], -x['wks']))
    json.dump(out, open(os.path.join(ROOT, 'data', 'songs_hot100.json'), 'w'), indent=0, ensure_ascii=False)
    print(len(out), 'songs;', Counter(sp for x in out for sp in {mm[2] for mm in x['m']}))

if __name__ == '__main__': main()
