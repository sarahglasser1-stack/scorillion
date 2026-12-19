"""NBA stat-ladder questions for PLAY NBA (Sarah, Dec 18 7:12 PM: "15+ rebounds, 15+ assists, 5+ blocks/steals, triple-doubles",
70+ answers OK in sport games). Source: the same box scores as data/nba_feats_espn.json (build/espn_nba_feats.py: ESPN 1993-94 on,
NBA.com 1983-84 to 1992-93; regular season, play-in, playoffs; All-Star/exhibitions dropped). The fetch kept every line with
30+ pts, 15+ reb, 10+ ast, 5+ blk, 5+ stl, 6+ threes or two 10s, so every ladder below is complete.
Usage: python3 build/nba_ladders.py DIR   (DIR = fetched season files, copy in /mnt/project-files/hoops-feats/)
-> data/nba_ladders.json + hl_* questions (idempotent)."""
import json, os, re, sys, glob, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
sys.path.insert(0, os.path.join(ROOT, 'build')); import espn_nba_feats as E
DAY, MIN = 21, 70
L = [  # id, test(p,r,a,b,s,t), question tail, label
    ('r15', lambda p, r, a, b, s, t: r >= 15, 'with a 15-rebound game', 'Glass cleaners'),
    ('r18', lambda p, r, a, b, s, t: r >= 18, 'with an 18-rebound game', 'Glass cleaners'),
    ('r25', lambda p, r, a, b, s, t: r >= 25, 'with a 25-rebound game', 'Glass cleaners'),
    ('a10', lambda p, r, a, b, s, t: a >= 10, 'with a 10-assist game', 'Dimes'),
    ('a18', lambda p, r, a, b, s, t: a >= 18, 'with an 18-assist game', 'Dimes'),
    ('a20', lambda p, r, a, b, s, t: a >= 20, 'with a 20-assist game', 'Dimes'),
    ('b5', lambda p, r, a, b, s, t: b >= 5, 'with 5 blocks in a game', 'Rim protectors'),
    ('b6', lambda p, r, a, b, s, t: b >= 6, 'with 6 blocks in a game', 'Rim protectors'),
    ('b8', lambda p, r, a, b, s, t: b >= 8, 'with 8 blocks in a game', 'Rim protectors'),
    ('b10', lambda p, r, a, b, s, t: b >= 10, 'with 10 blocks in a game', 'Rim protectors'),
    ('s5', lambda p, r, a, b, s, t: s >= 5, 'with 5 steals in a game', 'Pickpockets'),
    ('s7', lambda p, r, a, b, s, t: s >= 7, 'with 7 steals in a game', 'Pickpockets'),
    ('s8', lambda p, r, a, b, s, t: s >= 8, 'with 8 steals in a game', 'Pickpockets'),
    ('t6', lambda p, r, a, b, s, t: t >= 6, 'who made 6 threes in a game', 'From deep'),
    ('t9', lambda p, r, a, b, s, t: t >= 9, 'who made 9 threes in a game', 'From deep'),
    ('t10', lambda p, r, a, b, s, t: t >= 10, 'who made 10 threes in a game', 'From deep'),
    ('p30', lambda p, r, a, b, s, t: p >= 30, 'who scored 30 in a game', 'Big nights'),
    ('p45', lambda p, r, a, b, s, t: p >= 45, 'who scored 45 in a game', 'Big nights'),
    ('p55', lambda p, r, a, b, s, t: p >= 55, 'who scored 55 in a game', 'Big nights'),
    ('p30a10', lambda p, r, a, b, s, t: p >= 30 and a >= 10, 'with a 30-point, 10-assist game', 'Big nights'),
    ('p30r10', lambda p, r, a, b, s, t: p >= 30 and r >= 10, 'with a 30-point, 10-rebound game', 'Big nights'),
    ('p40r10', lambda p, r, a, b, s, t: p >= 40 and r >= 10, 'with a 40-point, 10-rebound game', 'Big nights'),
    ('p40a10', lambda p, r, a, b, s, t: p >= 40 and a >= 10, 'with a 40-point, 10-assist game', 'Big nights'),
    ('pr2015', lambda p, r, a, b, s, t: p >= 20 and r >= 15, 'with a 20-point, 15-rebound game', 'Big nights'),
    ('ra1510', lambda p, r, a, b, s, t: r >= 10 and a >= 10, 'with a 10-rebound, 10-assist game', 'Big nights'),
    ('td2', lambda p, r, a, b, s, t: sum(x >= 10 for x in (p, r, a, b, s)) >= 3 and p >= 20, 'with a triple-double with 20+ points', 'Big nights'),
    ('td30', lambda p, r, a, b, s, t: sum(x >= 10 for x in (p, r, a, b, s)) >= 3 and p >= 30, 'with a triple-double with 30+ points', 'Big nights'),
    ('dd_bs', lambda p, r, a, b, s, t: (b >= 5 and s >= 5), 'with 5 blocks and 5 steals in the same game', 'Rim protectors'),
    ('pbl', lambda p, r, a, b, s, t: p >= 20 and b >= 5, 'with 20 points and 5 blocks in the same game', 'Rim protectors'),
    ('pst', lambda p, r, a, b, s, t: p >= 20 and s >= 5, 'with 20 points and 5 steals in the same game', 'Pickpockets'),
]
def lines(src):
    odd = {e for e, day, nm in json.load(open(os.path.join(src, 'odd_events.json'))) if not E.REAL_ODD & set(nm)} if os.path.exists(os.path.join(src, 'odd_events.json')) else set()
    for f in sorted(glob.glob(os.path.join(src, 'nba_*.json'))):
        d = json.load(open(f)); fl = os.path.join(src, f"fill_{d['season']}.json")
        fd = json.load(open(fl)) if os.path.exists(fl) else dict(lines=[])
        for x in d['lines'] + fd['lines']:
            if x[1] in odd or x[1] in E.PHANTOM: continue
            yield x
    for f in sorted(glob.glob(os.path.join(src, 'nbacom_*.json'))):
        for x in json.load(open(f))['lines']:
            if x[1].startswith(('002', '004')): yield x
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
if __name__ == '__main__':
    src = sys.argv[1]
    cnt = {c: collections.Counter() for c, *_ in L}
    for n, eid, p, r, a, b, s, t in lines(src):
        for c, ok, *_ in L:
            if ok(p, r, a, b, s, t): cnt[c][n] += 1
    json.dump({c: dict(v) for c, v in cnt.items()}, open(D + 'nba_ladders.json', 'w'), ensure_ascii=False, indent=0)
    ALL = {key(e[0]): e for e in json.load(open(S + 'c_nba_all.json'))}
    idx = json.load(open(S + 'index.json')); have = {c['q'] for c in idx['cats']}
    own = re.compile(r'^hl_')
    GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
    ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
    for X in (GEMS, SJ, ADDED):
        for k in [k for k in X if own.match(k)]: del X[k]
    idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
    for f in os.listdir(S):
        if f.startswith('c_hl_'): os.remove(S + f)
    for c, ok, tail, label in L:
        es = []
        for n, k in cnt[c].items():
            a = ALL.get(key(n)); base = min(a[1], 4) if a else 4
            t = 4 if base >= 3 and k == 1 else base   # a one-off night by a role player reads deeper
            es.append([a[0] if a else n, t] + ([n] if a and a[0] != n else []) + ([x for x in a[2:] if isinstance(x, str)] if a else []))
        cid = 'hl_' + c
        q = f'Name an NBA player {tail} (1983-84 onwards).'
        if len(es) < MIN or q in have: print('  skip', cid, len(es)); continue
        es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
        g = sorted((cnt[c].get(e[0], 1), hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][2]
        for e in es:
            if e[0] == g: e[1] = 5
        json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
        idx['cats'].append(dict(id=cid, fam=cid, label=label, q=q, hint='NBA regular season or playoffs (play-in counts), from box scores.', n=len(es),
                                e=sum(1 for e in es if e[1] <= 1), s='basketball', d=DAY, sd=DAY, so=1))
        GEMS[cid] = g; ADDED[cid] = DAY
        SJ[cid] = 'ESPN box scores 1993-94 on + NBA.com box scores 1983-84 to 1992-93 (build/espn_nba_feats.py fetch), build/nba_ladders.py'
        print(cid, len(es), g, q)
    open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
    open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
    open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
    json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
