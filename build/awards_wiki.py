"""Award questions for the sport games (Sarah, Dec 18: "missing awards": NFL MVP/Player of the Year, Heisman, Cy Young, NHL awards,
NBA awards, Slam Dunk Contest, Gold Glove, Silver Slugger). Source: each award's Wikipedia page (index.php?action=raw), winners
read from the tables ({{sortname}} templates and person links), kept only if the name is in that sport's all-time player list
(so teams, schools and seasons never slip in). Usage: python3 build/awards_wiki.py CACHE_DIR (idempotent: aw_*)"""
import json, os, re, sys, time, unicodedata, hashlib, collections, urllib.request, urllib.parse, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
CACHE = sys.argv[1]; os.makedirs(CACHE, exist_ok=True)
DAY, MIN, MAIN = 21, 70, 100
UA = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
def raw(t):
    f = os.path.join(CACHE, re.sub(r'[^\w.-]', '_', t) + '.txt')
    if os.path.exists(f): return open(f).read()
    for k in range(8):
        try:
            r = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title=t, action='raw')), headers=UA), timeout=40).read().decode()
            m = re.match(r'#REDIRECT\s*\[\[([^\]|#]+)', r, re.I)
            if m: r = raw(m.group(1).strip())
            open(f, 'w').write(r); return r
        except urllib.error.HTTPError as e:
            if e.code == 404: open(f, 'w').write(''); return ''
            time.sleep(3 + 5 * k)
        except Exception: time.sleep(3 + 5 * k)
    return ''
def master(ids):
    M = {}
    for i in ids:
        for e in json.load(open(S + f'c_{i}.json')):
            for a in [e[0]] + [x for x in e[2:] if isinstance(x, str)]: M.setdefault(key(a), e)
    return M
def catnames(t):
    f = os.path.join(CACHE, re.sub(r'[^\w.-]', '_', t) + '.html')
    if not os.path.exists(f):
        open(f, 'w').write(urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title=t)), headers=UA), timeout=40).read().decode())
    h = open(f).read(); i = h.find('id="mw-pages"'); sec = h[i:h.find('id="catlinks"') if 'id="catlinks"' in h else None]
    return [re.sub(r'\s*\([^)]*\)$', '', x) for x in re.findall(r'<li><a href="/wiki/[^"]+" title="([^"]+)"', sec) if not x.startswith(('List of', 'Template:', 'Category:'))]
def names(t):
    if t.startswith('Category:'): return catnames(t)
    w = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', raw(t), flags=re.S); out = []
    rows = '\n'.join(l for l in w.split('\n') if l.lstrip().startswith(('|', '!')) or '||' in l)
    for m in re.finditer(r'\{\{\s*(?:sortname|sort name)\s*\|\s*([^|{}]+)\|\s*([^|{}]+)', rows, re.I): out.append(m.group(1).strip() + ' ' + m.group(2).strip())
    for m in re.finditer(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', rows):
        out.append(re.sub(r'\s*\([^)]*\)$', '', m.group(1).strip())); out.append((m.group(2) or '').strip())
    return out
Q = [  # id, sport, master lists, pages, question, sport-only
    ('aw_nba_roy', 'basketball', ['nba_all'], ['NBA Rookie of the Year Award'], 'Name an NBA Rookie of the Year (all time).'),
    ('aw_nba_3', 'basketball', ['nba_all'], ['NBA Sixth Man of the Year Award', 'NBA Most Improved Player Award', 'NBA Defensive Player of the Year Award'], 'Name an NBA Sixth Man of the Year, Most Improved Player or Defensive Player of the Year (all time).'),
    ('aw_nba_mvps', 'basketball', ['nba_all'], ['NBA Most Valuable Player Award', 'Bill Russell NBA Finals Most Valuable Player Award', 'Kobe Bryant NBA All-Star Game Most Valuable Player Award'], 'Name an NBA MVP, Finals MVP or All-Star Game MVP (all time).'),
    ('aw_nba_dunk', 'basketball', ['nba_all'], ['Slam Dunk Contest'], 'Name a player who was in the NBA Slam Dunk Contest (all time).'),
    ('aw_nba_skills', 'basketball', ['nba_all'], ['Skills Challenge (NBA)', 'NBA Skills Challenge'], 'Name a player who was in the NBA All-Star Skills Challenge (all time).'),
    ('aw_nfl_poy', 'football', None, ['AP NFL Most Valuable Player', 'AP NFL Offensive Player of the Year Award', 'AP NFL Defensive Player of the Year Award'], 'Name an AP NFL MVP, Offensive Player of the Year or Defensive Player of the Year (all time).'),
    ('aw_nfl_roy', 'football', None, ['AP NFL Offensive Rookie of the Year Award', 'AP NFL Defensive Rookie of the Year Award'], 'Name an NFL Offensive or Defensive Rookie of the Year (all time, AP and earlier rookie awards).'),
    ('aw_nfl_heisman', 'football', None, ['Category:Heisman Trophy winners'], 'Name a Heisman Trophy winner (all time).'),
    ('aw_nfl_cpoy', 'football', None, ['AP NFL Comeback Player of the Year Award'], 'Name an AP NFL Comeback Player of the Year (all time).'),
    ('aw_mlb_cy', 'baseball', ['mlb_all'], ['Cy Young Award'], 'Name a Cy Young Award winner (all time).'),
    ('aw_mlb_gg', 'baseball', ['mlb_all'], ['List of Gold Glove Award winners at pitcher', 'List of Gold Glove Award winners at catcher', 'List of Gold Glove Award winners at first base',
        'List of Gold Glove Award winners at second base', 'List of Gold Glove Award winners at third base', 'List of Gold Glove Award winners at shortstop', 'List of Gold Glove Award winners at outfield'], 'Name an MLB Gold Glove winner (all time).'),
    ('aw_mlb_ss', 'baseball', ['mlb_all'], ['List of Silver Slugger Award winners at catcher', 'List of Silver Slugger Award winners at first base', 'List of Silver Slugger Award winners at second base',
        'List of Silver Slugger Award winners at third base', 'List of Silver Slugger Award winners at shortstop', 'List of Silver Slugger Award winners at outfield',
        'List of Silver Slugger Award winners at designated hitter', 'List of Silver Slugger Award winners at pitcher'], 'Name an MLB Silver Slugger winner (all time).'),
    ('aw_nhl_big4', 'hockey', ['nhl_all'], ['Hart Memorial Trophy', 'Vezina Trophy', 'James Norris Memorial Trophy', 'Calder Memorial Trophy'], 'Name a Hart, Vezina, Norris or Calder Trophy winner (NHL MVP, top goalie, top defenseman or top rookie, all time).'),
    ('aw_nhl_more', 'hockey', ['nhl_all'], ['Conn Smythe Trophy', 'Art Ross Trophy', 'Lady Byng Memorial Trophy', 'Selke Trophy', 'Ted Lindsay Award', 'Bill Masterton Memorial Trophy'], 'Name a Conn Smythe, Art Ross, Lady Byng, Selke, Ted Lindsay or Masterton Trophy winner (NHL, all time).'),
]
idx = json.load(open(S + 'index.json'))
NFLM = {}
for c in idx['cats']:
    if c['s'] == 'football' and not c['id'].startswith(('nm_', 'nx_', 'n_born', 'n_mate', 'n_coach_', 'aw_')):
        try:
            for e in json.load(open(S + f"c_{c['id']}.json")):
                for a in [e[0]] + [x for x in e[2:] if isinstance(x, str)]:
                    if key(a) not in NFLM or e[1] < NFLM[key(a)][1]: NFLM[key(a)] = e
        except Exception: pass
import csv, glob
ROSN = {}
for f in glob.glob('/tmp/nflr/roster_*.csv'):
    for x in csv.DictReader(open(f)):
        if x['full_name']: ROSN.setdefault(key(x['full_name']), x['full_name'])
NFLM = {k: (NFLM[k] if k in NFLM else [n, 4]) for k, n in ROSN.items()}   # people only: every name on an NFL season roster 1920-2026
have = {c['q'] for c in idx['cats'] if not c['id'].startswith('aw_')}
new = {}
for cid, sp, ms, pages, q in Q:
    M = master(ms) if ms else NFLM
    es = {}
    for t in pages:
        for n in names(t):
            e = M.get(key(n))
            if not e and t.startswith('Category:') and n: e = NFLM.get(key(n)) or [n, 3]   # category members are the winners themselves
            if e: es[e[0]] = [e[0], min(e[1], 4)] + [x for x in e[2:] if isinstance(x, str)]
    if cid == 'aw_nfl_heisman':   # Heisman winners who never reached the NFL are still winners: keep every sortname/person row from the winners table
        pass
    print(cid, len(es), [t for t in pages if not raw(t)])
    if len(es) >= MIN and q not in have: new[cid] = (sp, q, list(es.values()), pages)
own = re.compile(r'^aw_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith('c_aw_'): os.remove(S + fn)
for cid, (sp, q, es, pages) in new.items():
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    c = dict(id=cid, fam=cid, label='Awards', q=q, hint='Winners (and, for contests, participants) as listed on Wikipedia.', n=len(es), e=sum(1 for e in es if e[1] <= 1), s=sp, d=DAY, sd=DAY)
    c['so'] = 1   # sport games only for now: new main-game questions reshuffle every unlocked main day (and the Q1 swaps Sarah approved)
    idx['cats'].append(c); GEMS[cid] = g; ADDED[cid] = DAY
    SJ[cid] = 'Wikipedia: ' + '; '.join(pages) + ' (winners checked against our all-time player lists), build/awards_wiki.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
