"""Niche MLB career rate questions for PLAY MLB (Sarah, Dec 18: "average stolen bases per game, average hits per game ...
more niche questions since these are for the true sports ball knowers", 75+ answers for sport-only games).
Career totals = Lahman Batting 1871-2020 (data/lahman) + MLB Stats API season hitting 2021-2026 (data/mlb_recent.json);
career games = data/career.json (Lahman Appearances + MLB Stats API). Negro Leagues stats (MLB-official since 2024) are not in
these sources yet. Tiers come from the player's best tier on our other baseball lists; the 100 = a sleeper on the fewest lists.
Usage: python3 build/rates_mlb.py   (idempotent: rewrites b_rt_* ids)"""
import csv, json, os, re, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
L = D + 'lahman/baseballdatabank-2021.2/core/'
DAY = 21
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
ppl = {r['playerID']: f"{r['nameFirst']} {r['nameLast']}".strip() for r in csv.DictReader(open(L + 'People.csv', encoding='latin-1'))}
tot = collections.defaultdict(lambda: collections.Counter()); disp = {}
for r in csv.DictReader(open(L + 'Batting.csv')):
    n = ppl.get(r['playerID']); k = r['playerID']
    if not n: continue
    disp[k] = n
    for f in ('G', 'AB', 'H', 'SB', 'HR', '2B', '3B'): tot[k][f] += int(r[f] or 0)
    tot[k]['last'] = max(tot[k]['last'], int(r['yearID']))
# 2021-2026: join to a Lahman player by name when that player was active in 2018-2020, else a new player
bykey = collections.defaultdict(list)
for k, n in disp.items(): bykey[key(n)].append(k)
R = json.load(open(D + 'mlb_recent.json')); CAR = json.load(open(D + 'career.json'))['baseball']
carg = {key(n): v[0] for n, v in CAR.items() if v and v[0]}
for y in range(2021, 2027):
    for line in R.get(f'hitting{y}', []):
        f = line.split('|'); n = f[0]
        ks = [k for k in bykey.get(key(n), []) if tot[k]['last'] >= 2018]
        k = ks[0] if len(ks) == 1 else ('api:' + n)
        disp.setdefault(k, n)
        tot[k]['HR'] += int(f[1]); tot[k]['SB'] += int(f[2]); tot[k]['H'] += int(f[3]); tot[k]['AB'] += int(f[5]); tot[k]['2B'] += int(f[7])
        tot[k]['last'] = max(tot[k]['last'], y); tot[k]['api'] = 1
def games(k):
    t = tot[k]
    if not t['api']: return t['G']
    g = carg.get(key(disp[k]))   # career.json: Lahman + API games (max of hitting/pitching per season)
    return g if g and len(bykey.get(key(disp[k]), [])) <= 1 else None
idx = json.load(open(S + 'index.json')); own = re.compile(r'^b_rt_')
best, seen_n = {}, collections.Counter()
for c in idx['cats']:
    if own.match(c['id']) or c.get('s') != 'baseball': continue
    p = S + f'c_{c["id"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p)): k = key(e[0]); best[k] = min(best.get(k, 9), min(e[1], 4)); seen_n[k] += 1
Q = [  # id, question, hint, test(totals, games)
 ('b_rt_hpg', 'Name an MLB player who averaged 1.2+ hits per game for his career (min. 500 games, all time).',
  'Career hits divided by career games played. Lahman + MLB Stats API, through 2026.', lambda t, g: g and g >= 500 and t['H'] / g >= 1.2),
 ('b_rt_sbpg', 'Name an MLB player who averaged 0.25+ stolen bases per game for his career (min. 500 games, all time).',
  'Career steals divided by career games. One steal every four games or better.', lambda t, g: g and g >= 500 and t['SB'] / g >= 0.25),
 ('b_rt_avg', 'Name an MLB player with a career batting average of .310 or better (min. 3,000 at-bats, all time).',
  'Career hits divided by career at-bats.', lambda t, g: t['AB'] >= 3000 and t['H'] / t['AB'] >= .310),
 ('b_rt_hrpg', 'Name an MLB player who averaged a home run every 5 games or better for his career (min. 500 games, all time).',
  'Career homers divided by career games: 0.2 or more.', lambda t, g: g and g >= 500 and t['HR'] / g >= 0.2),
 ('b_rt_xbh', 'Name an MLB player who averaged 0.4+ extra-base hits per game for his career (min. 500 games, all time).',
  'Doubles + triples + homers, divided by games.', lambda t, g: g and g >= 500 and (t['2B'] + t['3B'] + t['HR']) / g >= 0.4),
]
new = {}
for cid, q, hint, test in Q:
    rows = {}
    for k, t in tot.items():
        g = games(k)
        if test(t, g): n = disp[k]; rows[key(n)] = [n, min(best.get(key(n), 4), 4)]
    es = sorted(rows.values(), key=lambda e: (e[1], e[0]))
    print(f'{cid:10} {len(es):5}  {q}')
    if len(es) < 70: print('   skip'); continue
    cand = sorted((seen_n[key(e[0])], hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == max(x[1] for x in es))
    g = cand[0][2] if cand else None
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = dict(q=q, hint=hint, es=es, gem=g)
    print('    100:', g, '| top:', [e[0] for e in es if e[1] == 0][:6])
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if own.match(f[2:]) and f.startswith('c_'): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam='b_rt', label='Career rates', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='baseball', d=DAY, sd=DAY, so=1))   # sport games only (main game never plays it)
    if x['gem']: GEMS[cid] = x['gem']
    SJ[cid] = 'Lahman Batting 1871-2020 + MLB Stats API hitting 2021-2026 (data/mlb_recent.json) + career games (data/career.json), build/rates_mlb.py'; ADDED[cid] = DAY
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'rate questions')
