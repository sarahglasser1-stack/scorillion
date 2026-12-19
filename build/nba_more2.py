"""Non-team NBA questions for PLAY NBA (Sarah, Dec 18: "have 100+ non team NBA questions built", "as niche as possible",
75+ answers for sport-only games). Sources: NBA.com all-time player index (data/nba.json "pi": draft year/round/pick, career ppg,
first/last season, nationality), career ppg for active players (data/nba_career_ppg.json) and Basketball-Reference career games/points (data/bbref_nba_career.json, through 2026-27).
Tiers come from the player's best tier on our other basketball lists; the 100 = a sleeper on the fewest lists.
Usage: python3 build/nba_more2.py   (idempotent: rewrites hx_* ids)"""
import json, os, re, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
def fl(x):
    try: return float(x)
    except ValueError: return None
N = json.load(open(D + 'nba.json'))
P = []
for l in N['pi'].strip().split('\n'):
    f = l.split('|')
    if len(f) < 11: continue
    P.append(dict(n=f'{f[0]} {f[1]}'.strip(), col=f[3], nat=f[4], dy=f[5], rd=f[6], pk=f[7], ppg=fl(f[8]), fr=int(f[9]) if f[9].isdigit() else None, to=int(f[10]) if f[10].isdigit() else None))
# NBA.com's index shows the CURRENT season's average for active players (the old h_ppg15 bug): use career ppg where we have it
CP = {key(k): v for k, v in json.load(open(D + 'nba_career_ppg.json')).items()}
for p in P:
    if p['to'] and p['to'] >= 2025:
        p['ppg'] = CP.get(key(p['n'])) if key(p['n']) in CP else None   # active and no career number: leave out of ppg questions
    if p['fr'] and p['fr'] >= 2026: p['ppg'] = None   # rookies this season: too few games for a career average
B = {}
for v in json.load(open(D + 'bbref_nba_career.json')).values():
    k = key(v[0]); B[k] = None if k in B else v   # a shared name (two players) gets no games/points: never guess
for p in P:
    b = B.get(key(p['n'])); p['g'], p['pts'] = (b[1], b[2]) if b else (None, None)
    if p['g'] and p['g'] >= 20 and not (p['fr'] and p['fr'] >= 2026): p['ppg'] = round(p['pts'] / p['g'], 1)   # Basketball-Reference career points / games
idx = json.load(open(S + 'index.json')); own = re.compile(r'^hx_')
best, seen_n = {}, collections.Counter()
for c in idx['cats']:
    if own.match(c['id']) or c.get('s') != 'basketball': continue
    pth = S + f'c_{c["id"]}.json'
    if os.path.exists(pth):
        for e in json.load(open(pth)): k = key(e[0]); best[k] = min(best.get(k, 9), min(e[1], 4)); seen_n[k] += 1
PL = 'Played in an NBA game (regular season or playoffs, no preseason).'
ORD = lambda n: f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'
Q = []
for pk in range(6, 21):
    Q.append((f'hx_pk{pk}', f'Name an NBA player who was the No. {pk} overall pick in the draft (all time).', 'The ' + ORD(pk) + ' pick overall, any year. ' + PL,
              lambda p, pk=pk: p['rd'] == '1' and p['pk'] == str(pk)))
Q += [
 ('hx_ppg15', 'Name an NBA player who averaged 15+ points a game for his career (all time).', 'Career regular-season scoring average. ' + PL, lambda p: (p['ppg'] or 0) >= 15),
 ('hx_ppg18', 'Name an NBA player who averaged 18+ points a game for his career (all time).', 'Career regular-season scoring average.', lambda p: (p['ppg'] or 0) >= 18),
 ('hx_ppg20', 'Name an NBA player who averaged 20+ points a game for his career (all time).', 'Career regular-season scoring average.', lambda p: (p['ppg'] or 0) >= 20),
 ('hx_pts10k', 'Name an NBA player with 10,000 career points (all time, regular season).', 'Regular-season points through the 2026-27 season so far.', lambda p: (p['pts'] or 0) >= 10000),
 ('hx_pts15k', 'Name an NBA player with 15,000 career points (all time, regular season).', 'Regular-season points through the 2026-27 season so far.', lambda p: (p['pts'] or 0) >= 15000),
 ('hx_g1000', 'Name an NBA player who played 1,000+ regular-season games (all time).', 'Career regular-season games.', lambda p: (p['g'] or 0) >= 1000),
 ('hx_g1100', 'Name an NBA player who played 1,100+ regular-season games (all time).', 'Career regular-season games.', lambda p: (p['g'] or 0) >= 1100),
 ('hx_lt10', 'Name an NBA player who played fewer than 10 regular-season games in his whole career (all time).', 'A cup of coffee: 1 to 9 games.', lambda p: p['g'] is not None and 0 < p['g'] < 10),
 ('hx_one', 'Name an NBA player whose whole career lasted one season (all time).', 'Played in only one NBA season. ' + PL, lambda p: p['fr'] and p['fr'] == p['to'] and (p['to'] or 0) < 2026),
 ('hx_r2_10', 'Name an NBA second-round pick who averaged 10+ points a game for his career (all time).', 'Drafted in round 2, career scoring average 10+.', lambda p: p['rd'] == '2' and (p['ppg'] or 0) >= 10),
 ('hx_ud_8', 'Name an undrafted NBA player who averaged 8+ points a game for his career (all time).', 'Never drafted by an NBA team. Career scoring average 8+.', lambda p: p['rd'] == '' and p['dy'] == '' and (p['ppg'] or 0) >= 8),
 ('hx_top3', 'Name an NBA player who was a top-3 pick in the draft (all time).', 'No. 1, 2 or 3 overall, any year.', lambda p: p['rd'] == '1' and p['pk'] in ('1', '2', '3')),
 ('hx_lot_bust', 'Name a top-10 NBA draft pick who averaged under 6 points a game for his career (all time).', 'Picked 1-10 overall, career scoring average below 6.', lambda p: p['rd'] == '1' and p['pk'].isdigit() and int(p['pk']) <= 10 and p['ppg'] is not None and p['ppg'] < 6 and (p['to'] or 0) < 2026),
 ('hx_intl10', 'Name an NBA player from outside the USA who averaged 10+ points a game for his career (all time).', 'Nationality on NBA.com, not birthplace.', lambda p: p['nat'] not in ('USA', '') and (p['ppg'] or 0) >= 10),
]
for d0 in range(1960, 2030, 10):
    rng = f'{d0}s ({d0}-{d0 + 9 if d0 < 2020 else 2026})'
    Q.append((f'hx_dec{d0}_10', f'Name an NBA player whose career started in the {rng} and who averaged 10+ points a game for his career.',
              'First NBA season in that decade. Career scoring average 10+.', lambda p, d0=d0: p['fr'] and d0 <= p['fr'] < d0 + 10 and (p['ppg'] or 0) >= 10))
new = {}
for cid, q, hint, test in Q:
    rows = {}
    for p in P:
        if test(p): rows.setdefault(key(p['n']), [p['n'], min(best.get(key(p['n']), 4), 4)])
    es = sorted(rows.values(), key=lambda e: (e[1], e[0]))
    if len(es) < 70: print(f'  skip {cid} {len(es)}'); continue
    deep = max(e[1] for e in es)
    cand = sorted((seen_n[key(e[0])], hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)
    g = cand[0][2]
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = dict(q=q, hint=hint, es=es, gem=g)
    print(f'{cid:12} {len(es):5}  100: {g:24} top: {[e[0] for e in es if e[1] == 0][:4]}')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if f.startswith('c_hx_'): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    fam = re.sub(r'\d+.*$', '', cid) if cid.startswith(('hx_pk', 'hx_dec')) else cid
    idx['cats'].append(dict(id=cid, fam=fam, label='NBA deep cuts', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='basketball', d=DAY, sd=DAY, so=1))   # sport games only (main game never plays it)
    GEMS[cid] = x['gem']; ADDED[cid] = DAY
    SJ[cid] = 'NBA.com all-time player index (data/nba.json pi) + Basketball-Reference career games/points (data/bbref_nba_career.json), build/nba_more2.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'NBA questions')
