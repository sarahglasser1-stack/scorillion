"""Nickname questions (Sarah, Dec 18 night: "nicknames", main game + sport games). Source: Wikipedia "List of nicknames in basketball"
(Players section) and "List of baseball nicknames" (Player nicknames section), raw wikitext. The answer is the player; typing the
nickname itself also counts (nicknames shared by two players are left out as aliases). Tier = that player's tier in the sport's
all-time list (4 if not there). Usage: python3 build/nick_wiki.py   (idempotent: nk_*)"""
import json, os, re, hashlib, unicodedata, urllib.request, urllib.parse, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21
UA = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
def raw(t): return urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title=t, action='raw')), headers=UA), timeout=60).read().decode()
def rows(t, start, stop, MT={}):
    w = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', raw(t), flags=re.S)
    i = w.find(start); w = w[i:]; j = w.find(stop, len(start)) if stop else -1; w = w[:j] if j > 0 else w
    out = []
    for l in w.split('\n'):
        h = re.match(r"^\|\{\{sortname\|([^|}]+)\|([^|}]+)(?:\|([^|}]+))?[^}]*\}\}\|\|[^|]*\|\|(.*?)(?:\|\||$)", l)   # Hall of Fame table rows
        if h:
            nk = re.findall(r'"([^"]{2,40})"', h.group(4))
            g3 = re.sub(r'\s*\([^)]*\)$', '', h.group(3) or '').strip()
            if g3.startswith('dab='): g3 = ''
            cands = ([g3] if g3 else []) + [h.group(1).split()[0] + ' ' + h.group(2)] + [n + ' ' + h.group(2) for n in nk] + [h.group(1) + ' ' + h.group(2)]
            if nk: out.append((next((c for c in cands if key(c) in MT), cands[0]).strip(), nk))
            continue
        m = re.match(r"^\*\s*\[\[([^\]|]+)(?:\|([^\]]+))?\]\](.*)$", l)
        if not m: continue
        name = re.sub(r'\s*\([^)]*\)$', '', m.group(1)).strip()
        nicks = [re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|'''|''", r'\1', n).strip() for n in re.findall(r'"([^"]{2,40})"', m.group(3))]
        if nicks: out.append((name, [n for n in nicks if n]))
    return out
def tiers(ids):
    T = {}
    for i in ids:
        for e in json.load(open(S + f'c_{i}.json')): T.setdefault(key(e[0]), min(e[1], 4))
    return T
Q = [('nk_bball', 'basketball', rows('List of nicknames in basketball', '==Players==', '\n==Coaches=='), tiers(['nba_all']),
      'Name a basketball player with a famous nickname, like Karl Malone ("The Mailman"). Typing the nickname counts.',
      'Anyone on Wikipedia\'s List of nicknames in basketball (players), any league, all time.'),
     ('nk_mlb', 'baseball', rows('List of baseball nicknames', '==Hall of Fame inductees==', '\n== See also', tiers(['mlb_all'])), tiers(['mlb_all']),
      'Name a baseball player with a famous nickname, like Randy Johnson ("The Big Unit"). Typing the nickname counts.',
      'Anyone on Wikipedia\'s List of baseball nicknames (player nicknames), all time.')]
idx = json.load(open(S + 'index.json')); own = re.compile(r'^nk_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for cid, sp, R, T, q, hint in Q:
    who = collections.Counter(key(n) for _, ns in R for n in set(ns))
    d = {}
    for name, ns in R:
        if re.search(r'\d', name) or (sp == 'baseball' and key(name) not in T): continue   # baseball: players only (managers, umpires, team seasons out)
        e = d.setdefault(name, [name, T.get(key(name), 4)])
        for n in ns:
            if who[key(n)] == 1 and key(n) != key(name) and len(key(n)) >= 2 and n not in e: e.append(n)
    es = sorted(d.values(), key=lambda e: (e[1], e[0]))
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == es[-1][1])[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam='nk_' + cid.split('_')[1], label='Nicknames', q=q, hint=hint, n=len(es), e=sum(1 for e in es if e[1] <= 1), s=sp, d=DAY))
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = 'Wikipedia "List of nicknames in basketball" / "List of baseball nicknames" (raw wikitext), build/nick_wiki.py'
    print(cid, len(es), 'e', sum(1 for e in es if e[1] <= 1), 'gem', g, es[:6])
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
