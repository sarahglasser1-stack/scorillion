"""Single-season MLB questions for PLAY MLB once a season is final (Sarah, Dec 18: "will a season be over that we can do season
specific stats from?"; sport games may use single seasons from Dec 20). Source: MLB Stats API season stats, regular season
(statsapi.mlb.com/api/v1/stats?stats=season&group=hitting|pitching&season=Y&sportId=1&playerPool=all), saved to
data/mlb_season_<Y>.json. Every question 70+ answers (sport-game floor). Main game never plays them (no single-year questions there).
Usage: python3 build/mlb_season.py 2026   (idempotent: mlb_s<Y>_*)"""
import json, os, re, sys, unicodedata, hashlib, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
Y = int(sys.argv[1]); DAY, MIN = 21, 70
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
F = D + f'mlb_season_{Y}.json'
if not os.path.exists(F):
    out = {}
    for g in ('hitting', 'pitching'):
        u = f'https://statsapi.mlb.com/api/v1/stats?stats=season&group={g}&season={Y}&sportId=1&limit=5000&playerPool=all'
        sp = json.load(urllib.request.urlopen(u, timeout=60))['stats'][0]['splits']
        out[g] = [[s['player']['fullName'], s['player']['id'], s['stat']] for s in sp]
    json.dump(out, open(F, 'w'), ensure_ascii=False, separators=(',', ':'))
SD = json.load(open(F))
f = lambda x: float(x) if x not in (None, '', '-.--', '.---') else 0.0
H = [  # code, group, test, wording
    ('hr10', 'hitting', lambda s: s['homeRuns'] >= 10, 'hit 10+ home runs'), ('hr15', 'hitting', lambda s: s['homeRuns'] >= 15, 'hit 15+ home runs'),
    ('hr20', 'hitting', lambda s: s['homeRuns'] >= 20, 'hit 20+ home runs'), ('h120', 'hitting', lambda s: s['hits'] >= 120, 'had 120+ hits'),
    ('h130', 'hitting', lambda s: s['hits'] >= 130, 'had 130+ hits'), ('rbi60', 'hitting', lambda s: s['rbi'] >= 60, 'drove in 60+ runs'),
    ('rbi70', 'hitting', lambda s: s['rbi'] >= 70, 'drove in 70+ runs'), ('r70', 'hitting', lambda s: s['runs'] >= 70, 'scored 70+ runs'),
    ('sb10', 'hitting', lambda s: s['stolenBases'] >= 10, 'stole 10+ bases'), ('2b25', 'hitting', lambda s: s['doubles'] >= 25, 'hit 25+ doubles'),
    ('bb50', 'hitting', lambda s: s['baseOnBalls'] >= 50, 'drew 50+ walks'), ('so130', 'hitting', lambda s: s['strikeOuts'] >= 130, 'struck out 130+ times as a hitter'),
    ('pk100', 'pitching', lambda s: s['strikeOuts'] >= 100, 'struck out 100+ batters as a pitcher'), ('pk120', 'pitching', lambda s: s['strikeOuts'] >= 120, 'struck out 120+ batters as a pitcher'),
    ('hld10', 'pitching', lambda s: s['holds'] >= 10, 'had 10+ holds'), ('g60', 'pitching', lambda s: s['gamesPitched'] >= 60, 'pitched in 60+ games'),
    ('w8', 'pitching', lambda s: s['wins'] >= 8, 'won 8+ games as a pitcher'), ('ip120', 'pitching', lambda s: f(s['inningsPitched']) >= 120, 'threw 120+ innings'),
    ('gs25', 'pitching', lambda s: s['gamesStarted'] >= 25, 'started 25+ games as a pitcher'), ('sv3', 'pitching', lambda s: s['saves'] >= 3, 'earned 3+ saves'),
]
FAME = {key(e[0]): e for e in json.load(open(S + 'c_mlb_all.json'))}
idx = json.load(open(S + 'index.json')); own = re.compile(rf'^mlb_s{Y}_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith(f'c_mlb_s{Y}_'): os.remove(S + fn)
for code, grp, ok, what in H:
    es, gp = [], {}
    hit = [(n, pid, s) for n, pid, s in SD[grp] if ok(s)]
    STAT = dict(hitting='plateAppearances', pitching='battersFaced')[grp]   # playing time ranks fame within one season
    rk = {n: i / max(1, len(hit)) for i, (n, pid, s) in enumerate(sorted(hit, key=lambda x: -(x[2].get(STAT) or 0)))}
    for n, pid, s in hit:
        a = FAME.get(key(n)); r = rk[n]; rt = 1 if r < .1 else 2 if r < .3 else 3 if r < .6 else 4
        t = min(min(a[1], 4) if a else 4, rt)
        es.append([a[0] if a else n, t] + [x for x in (a[2:] if a else []) if isinstance(x, str)]); gp[es[-1][0]] = s.get('gamesPlayed', 0) or s.get('gamesPitched', 0)
    cid = f'mlb_s{Y}_{code}'
    if len(es) < MIN: print('  skip', cid, len(es)); continue
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((gp.get(e[0], 999), hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][2]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=f'mlb_s{Y}', label=f'{Y} season', q=f'Name an MLB player who {what} in the {Y} season.', hint=f'{Y} MLB regular season, any team (traded players: season totals).',
                            n=len(es), e=sum(1 for e in es if e[1] <= 1), s='baseball', d=DAY, sd=DAY, so=1))
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = f'MLB Stats API {Y} regular-season stats (data/mlb_season_{Y}.json), build/mlb_season.py'
    print(cid, len(es), g)
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
