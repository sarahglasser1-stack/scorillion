"""Broadcaster questions (Sarah, Dec 18 night: "broadcasting", main game + sport games). Source: Wikipedia category tree
(Category:NBA broadcasters, NFL announcers, Major League Baseball broadcasters, National Hockey League broadcasters, College football
announcers, with their team/network subcategories two levels down; public-address announcers and list pages left out).
"Former player turned broadcaster" = the broadcaster is also in that league's all-time player list. Tier = how many of the tree's
categories list the person (national + team + network = better known). Usage: python3 build/broadcast_wiki.py CACHE_DIR (idempotent: bc_*)"""
import json, os, re, sys, time, hashlib, unicodedata, html, urllib.request, urllib.parse, urllib.error, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
CACHE = sys.argv[1]; os.makedirs(CACHE, exist_ok=True)
DAY = 21
UA = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
def get(q):
    f = os.path.join(CACHE, hashlib.md5(q.encode()).hexdigest() + '.html')
    if os.path.exists(f): return open(f).read()
    for k in range(6):
        try:
            h = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + q, headers=UA), timeout=40).read().decode()
            open(f, 'w').write(h); time.sleep(.3); return h
        except Exception: time.sleep(3 + 5 * k)
    return ''
SKIP = re.compile(r'public address|Lists of|stubs|mass media$|by sport|by nationality|executives|owners|journalists|writers|reporters|sideline', re.I)
def cat(t, depth, seen, out):
    if t in seen: return
    seen.add(t); frm = None
    while True:
        h = get(urllib.parse.urlencode(dict(title=t, **({'pagefrom': frm} if frm else {}))))
        i = h.find('id="mw-subcategories"'); j = h.find('id="mw-pages"'); e = h.find('id="catlinks"')
        if depth > 0 and i >= 0 and frm is None:
            for s in re.findall(r'<a href="/wiki/Category:[^"]+" title="(Category:[^"]+)"', h[i:j if j > i else e]):
                if not SKIP.search(s): cat(html.unescape(s), depth - 1, seen, out)
        if j < 0: break
        sec = h[j:e]
        for x in re.findall(r'<li><a href="/wiki/[^"]+" title="([^"]+)"', sec):
            x = html.unescape(x)
            if not x.startswith(('List of', 'Template:', 'Category:')): out[re.sub(r'\s*\([^)]*\)$', '', x)].add(t); TITLE[re.sub(r'\s*\([^)]*\)$', '', x)] = x
        m = re.search(r'<a href="[^"]*pagefrom=([^"&#]+)[^"]*"[^>]*>next page', sec)
        if not m: break
        frm = urllib.parse.unquote_plus(html.unescape(m.group(1)))
TITLE = {}
def raw(t):
    return get(urllib.parse.urlencode(dict(title=t, action='raw')))
PLAYER_CAT = {'nba': r'NBA|National Basketball Association|basketball players', 'nfl': r'American football|NFL|National Football League', 'mlb': r'baseball players|Major League Baseball|pitchers|League (?:Baseball|baseball)', 'nhl': r'ice hockey players|National Hockey League|NHL'}
def played(n, lg):   # the broadcaster's own page puts them in a player category (rules out namesakes like Charlie Jones)
    cats = re.findall(r'\[\[Category:([^\]|]+)', raw(TITLE.get(n, n)))
    return any(re.search(r'(players|pitchers|catchers|outfielders|infielders|quarterbacks|backs|receivers|linemen|linebackers|kickers|centers|guards|forwards|goaltenders|defencemen)$', c) and re.search(PLAYER_CAT[lg], c) for c in cats)
def tree(root):
    out = collections.defaultdict(set); cat(root, 2, set(), out)
    return out
def master(i):
    M = {}
    if i == 'nfl_all':   # nflverse weekly/season rosters 1920-2026 (ROSTER_DIR = /tmp/nflr, same files as build/nfl_jersey.py)
        import csv, glob
        for f in glob.glob(os.environ.get('ROSTER_DIR', '/tmp/nflr') + '/roster_*.csv'):
            for r in csv.DictReader(open(f)):
                if r.get('full_name'): M.setdefault(key(r['full_name']), r['full_name'])
        return M
    for e in json.load(open(S + f'c_{i}.json')):
        for a in [e[0]] + [x for x in e[2:] if isinstance(x, str)]: M.setdefault(key(a), e[0])
    return M
L = [('nba', 'basketball', 'Category:NBA broadcasters', 'nba_all', 'NBA'),
     ('nfl', 'football', 'Category:NFL announcers', 'nfl_all', 'NFL'),
     ('mlb', 'baseball', 'Category:Major League Baseball broadcasters', 'mlb_all', 'MLB'),
     ('nhl', 'hockey', 'Category:National Hockey League broadcasters', 'nhl_all', 'NHL'),
     ('cfb', 'football', 'Category:College football announcers', None, 'college football')]
Q = []
for lg, sp, root, mid, nm in L:
    T = tree(root); M = master(mid) if mid else {}
    def tier(n, c): return 1 if root in c and len(c) >= 2 else 2 if root in c or len(c) >= 3 else 3 if len(c) >= 2 else 4   # national (top category) + team = best known
    es = [[n, tier(n, c)] for n, c in T.items() if len(n) > 3 and ' ' in n]
    Q.append((f'bc_{lg}', sp, es, f'Name {"a" if nm.startswith("c") else "an"} {nm} broadcaster (TV or radio announcer or analyst, all time).',
              f'Anyone in Wikipedia\'s {root[9:]} category or its team and network subcategories.', 0))
    if M:
        ex = [[M[key(n)], t] for n, t in es if key(n) in M and played(n, lg)]
        Q.append((f'bc_{lg}_ex', sp, ex, f'Name a former {nm} player who became a {nm} broadcaster (all time).',
                  f'Played in the {nm} and is in Wikipedia\'s {root[9:]} category tree.', 0))
idx = json.load(open(S + 'index.json')); own = re.compile(r'^bc_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for cid, sp, es, q, hint, so in Q:
    d = {}
    for n, t in es: d[n] = min(t, d.get(n, 9))
    es = sorted([[n, t] for n, t in d.items()], key=lambda e: (e[1], e[0]))
    if len(es) < 70: print('skip', cid, len(es)); continue
    deepest = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deepest)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    c = dict(id=cid, fam='bc_' + cid.split('_')[1], label='Broadcasters', q=q, hint=hint, n=len(es), e=sum(1 for e in es if e[1] <= 1), s=sp, d=DAY)
    if len(es) < 100: c['so'] = 1
    idx['cats'].append(c)
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = 'Wikipedia broadcaster/announcer category tree (2 levels of team + network subcategories), build/broadcast_wiki.py'
    print(cid, len(es), 'e', c['e'], 'gem', g, [e[0] for e in es[:10]])
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
