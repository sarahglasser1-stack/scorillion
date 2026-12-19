"""Niche NFL career rate questions for PLAY NFL (Sarah, Dec 18: "average yards per carry, yards per catch, punter averaging over
xyz yards (75+ answers)"; "if 1999-2025 is faster for now ya do that, eventually go all time").
Source: nflverse stats_player_reg_<year>.csv (regular season, 1999-2025; github.com/nflverse/nflverse-data releases "stats_player"),
summed per player_id into data/nfl_rates.json (kept so a rebuild doesn't need the download). Pre-1999 needs Pro-Football-Reference.
Usage: python3 build/nfl_rates.py [fetch]   (fetch = download the season files again; idempotent splice of n_rt_* ids)"""
import csv, json, os, re, sys, unicodedata, hashlib, collections, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY, Y0, Y1 = 21, 1999, 2025
SPAN = f'({Y0}-{Y1} seasons)'
F = ['games', 'completions', 'attempts', 'passing_yards', 'passing_tds', 'passing_interceptions', 'carries', 'rushing_yards', 'receptions',
     'receiving_yards', 'def_sacks', 'fg_made', 'fg_att', 'pt_att', 'pt_yards', 'kickoff_returns', 'kickoff_return_yards', 'punt_returns', 'punt_return_yards', 'def_interceptions']
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
OUT = D + 'nfl_rates.json'
if 'fetch' in sys.argv or not os.path.exists(OUT):
    tot = {}
    for y in range(Y0, Y1 + 1):
        p = f'/tmp/nflv/stats_player_reg_{y}.csv'
        if not os.path.exists(p):
            os.makedirs('/tmp/nflv', exist_ok=True)
            urllib.request.urlretrieve(f'https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_reg_{y}.csv', p)
        for r in csv.DictReader(open(p)):
            if not r['player_id'] or not r['player_display_name']: continue
            t = tot.setdefault(r['player_id'], {'n': r['player_display_name'], **{f: 0.0 for f in F}})
            for f in F: t[f] += float(r[f] or 0)
    json.dump({k: [v['n']] + [round(v[f], 1) for f in F] for k, v in tot.items()}, open(OUT, 'w'), separators=(',', ':'))
T = [dict(zip(['n'] + F, v)) for v in json.load(open(OUT)).values()]
idx = json.load(open(S + 'index.json')); own = re.compile(r'^n_rt_')
best, seen_n = {}, collections.Counter()
for c in idx['cats']:
    if own.match(c['id']) or c.get('s') != 'football': continue
    pth = S + f'c_{c["id"]}.json'
    if os.path.exists(pth):
        for e in json.load(open(pth)): k = key(e[0]); best[k] = min(best.get(k, 9), min(e[1], 4)); seen_n[k] += 1
dv = lambda a, b: a / b if b else 0
Q = [
 ('n_rt_ypc', f'Name an NFL player who averaged 4.3+ yards per carry for his career (min. 300 carries, {SPAN}).', 'Rushing yards divided by carries, regular season.', lambda t: t['carries'] >= 300 and dv(t['rushing_yards'], t['carries']) >= 4.3),
 ('n_rt_ypr', f'Name an NFL player who averaged 14+ yards per catch for his career (min. 100 catches, {SPAN}).', 'Receiving yards divided by receptions, regular season.', lambda t: t['receptions'] >= 100 and dv(t['receiving_yards'], t['receptions']) >= 14),
 ('n_rt_rush50', f'Name an NFL player who averaged 50+ rushing yards per game for his career (min. 32 games, {SPAN}).', 'Rushing yards divided by games played.', lambda t: t['games'] >= 32 and dv(t['rushing_yards'], t['games']) >= 50),
 ('n_rt_rec55', f'Name an NFL player who averaged 55+ receiving yards per game for his career (min. 32 games, {SPAN}).', 'Receiving yards divided by games played.', lambda t: t['games'] >= 32 and dv(t['receiving_yards'], t['games']) >= 55),
 ('n_rt_catch4', f'Name an NFL player who averaged 4+ catches per game for his career (min. 32 games, {SPAN}).', 'Receptions divided by games played.', lambda t: t['games'] >= 32 and dv(t['receptions'], t['games']) >= 4),
 ('n_rt_ypa', f'Name an NFL quarterback who averaged 7.5+ yards per pass attempt for his career (min. 1,000 attempts, {SPAN}).', 'Passing yards divided by attempts.', lambda t: t['attempts'] >= 1000 and dv(t['passing_yards'], t['attempts']) >= 7.5),
 ('n_rt_tdint', f'Name an NFL quarterback who threw 2+ touchdowns for every interception in his career (min. 1,000 attempts, {SPAN}).', 'Passing TDs divided by interceptions: 2.0 or better.', lambda t: t['attempts'] >= 1000 and t['passing_tds'] >= 2 * max(t['passing_interceptions'], 1)),
 ('n_rt_punt', f'Name an NFL punter who averaged 43+ yards per punt for his career (min. 100 punts, {SPAN}).', 'Gross average: punt yards divided by punts.', lambda t: t['pt_att'] >= 100 and dv(t['pt_yards'], t['pt_att']) >= 43),
 ('n_rt_fg', f'Name an NFL kicker who made 80%+ of his field goals for his career (min. 50 attempts, {SPAN}).', 'Field goals made divided by attempted.', lambda t: t['fg_att'] >= 50 and dv(t['fg_made'], t['fg_att']) >= .8),
 ('n_rt_sack', f'Name an NFL player who averaged 0.4+ sacks per game for his career (min. 48 games, {SPAN}).', 'Sacks divided by games played.', lambda t: t['games'] >= 48 and dv(t['def_sacks'], t['games']) >= .4),
 ('n_rt_kr', f'Name an NFL player who averaged 24+ yards per kick return for his career (min. 50 returns, {SPAN}).', 'Kickoff return yards divided by returns.', lambda t: t['kickoff_returns'] >= 50 and dv(t['kickoff_return_yards'], t['kickoff_returns']) >= 24),
 ('n_rt_pr', f'Name an NFL player who averaged 9+ yards per punt return for his career (min. 50 returns, {SPAN}).', 'Punt return yards divided by returns.', lambda t: t['punt_returns'] >= 50 and dv(t['punt_return_yards'], t['punt_returns']) >= 9),
 ('n_rt_int', f'Name an NFL player who averaged an interception every 5 games for his career (min. 32 games, {SPAN}).', 'Interceptions divided by games: 0.2 or more.', lambda t: t['games'] >= 32 and dv(t['def_interceptions'], t['games']) >= .2),
]
new = {}
for cid, q, hint, test in Q:
    rows = {}
    for t in T:
        if test(t): rows.setdefault(key(t['n']), [t['n'], min(best.get(key(t['n']), 4), 4)])
    es = sorted(rows.values(), key=lambda e: (e[1], e[0]))
    if len(es) < 70: print(f'  skip {cid} {len(es)}'); continue
    deep = max(e[1] for e in es)
    g = sorted((seen_n[key(e[0])], hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][2]
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = dict(q=q, hint=hint + f' Only {Y0}-{Y1} regular-season stats count.', es=es, gem=g)
    print(f'{cid:12} {len(es):5}  100: {g:22} top: {[e[0] for e in es if e[1] == 0][:4]}')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if f.startswith('c_n_rt_'): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=cid, label='Career rates', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='football', d=DAY, sd=DAY, so=1))   # sport games only (main game never plays it)
    GEMS[cid] = x['gem']; ADDED[cid] = DAY
    SJ[cid] = f'nflverse stats_player_reg {Y0}-{Y1} (regular season), summed in data/nfl_rates.json, build/nfl_rates.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'NFL rate questions')
