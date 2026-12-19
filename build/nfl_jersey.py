"""NFL jersey-number questions for PLAY NFL (Sarah, Dec 18 7:12 PM: "jersey numbers per team", 70+ answers OK in sport games).
Source: nflverse season rosters (github.com/nflverse/nflverse-data releases, roster_<year>.csv), which list a jersey number
for nearly every player from 1996 on (1995 and earlier are mostly blank). A player counts if a season roster listed him
in that number. Tiers: the player's lowest tier across our NFL lists (fame), else 4.
Usage: python3 build/nfl_jersey.py ROSTER_DIR   (idempotent: nx_jn_* league-wide numbers, nx_jt_* team x number group)"""
import csv, json, os, re, sys, glob, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
DAY, MIN, Y0 = 21, 70, 1996
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
TEAM = dict(ARI='Arizona Cardinals', ATL='Atlanta Falcons', BAL='Baltimore Ravens', BUF='Buffalo Bills', CAR='Carolina Panthers', CHI='Chicago Bears',
            CIN='Cincinnati Bengals', CLE='Cleveland Browns', DAL='Dallas Cowboys', DEN='Denver Broncos', DET='Detroit Lions', GB='Green Bay Packers',
            HOU='Houston Texans', IND='Indianapolis Colts', JAX='Jacksonville Jaguars', KC='Kansas City Chiefs', LV='Las Vegas Raiders', OAK='Las Vegas Raiders',
            LAC='Los Angeles Chargers', SD='Los Angeles Chargers', LA='Los Angeles Rams', LAR='Los Angeles Rams', STL='Los Angeles Rams', MIA='Miami Dolphins',
            MIN='Minnesota Vikings', NE='New England Patriots', NO='New Orleans Saints', NYG='New York Giants', NYJ='New York Jets', PHI='Philadelphia Eagles',
            PIT='Pittsburgh Steelers', SF='San Francisco 49ers', SEA='Seattle Seahawks', TB='Tampa Bay Buccaneers', TEN='Tennessee Titans', WAS='Washington Commanders')
TEAM['HOU'] = 'Houston Texans'
idx = json.load(open(S + 'index.json'))
FAME = {}
for c in idx['cats']:
    if c['s'] != 'football' or c['id'].startswith(('nm_', 'nx_')): continue
    try: es = json.load(open(S + f"c_{c['id']}.json"))
    except Exception: continue
    for e in es:
        k = key(e[0]); FAME[k] = min(FAME.get(k, 9), min(e[1], 4)); FAME.setdefault('n:' + k, e[0])
num = collections.defaultdict(dict); grp = collections.defaultdict(dict); seasons = collections.Counter()
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'roster_*.csv'))):
    y = int(re.search(r'(\d{4})', f).group(1))
    if y < Y0: continue
    for x in csv.DictReader(open(f)):
        j = x['jersey_number']; n = x['full_name']
        if j in ('', 'NA') or not n: continue
        j = int(float(j)); pid = x['gsis_id'] or x['pfr_id'] or key(n)
        if j == 0 and y < 2023: continue   # No. 0 was not allowed 1973-2022; a 0 there is a blank
        num[j][pid] = n; seasons[(pid, j)] += 1
        t = TEAM.get(x['team'])
        if t:
            if j < 10: grp[(t, 'single')][pid] = n
            if 80 <= j <= 89: grp[(t, '80s')][pid] = n
            if 20 <= j <= 29: grp[(t, '20s')][pid] = n
YR = f'({Y0}-2026 rosters)'
new = {}
def entries(d):
    es = []
    for pid, n in d.items():
        t = FAME.get(key(n), 4); es.append([FAME.get('n:' + key(n), n), t] + ([n] if FAME.get('n:' + key(n), n) != n else []))
    return es
def add(cid, fam, q, hint, es):
    seen = set(); es = [e for e in es if not (e[0] in seen or seen.add(e[0]))]
    if len(es) < MIN: return
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = dict(q=q, hint=hint, es=es, gem=g, fam=fam)
for j, d in sorted(num.items()):
    add(f'nx_jn_{j}', 'nx_jn', f'Name an NFL player who wore No. {j} {YR}.', 'Any team, any season he was on an NFL roster in that number.', entries(d))
WHAT = dict(single='a single-digit number (0-9)', **{'80s': 'a number in the 80s (80-89)', '20s': 'a number in the 20s (20-29)'})
for (t, g), d in sorted(grp.items()):
    nick = t.split()[-1]
    add(f'nx_jt_{g}_{key(nick)}', f'nx_jt_{g}', f'Name a player who wore {WHAT[g]} for the {t} {YR}.', f'Any season he was on the {nick} roster in that number (old names and cities count).', entries(d))
print(len(new), collections.Counter(v['fam'] for v in new.values()))
own = re.compile(r'^nx_j[nt]_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if f.startswith('c_') and own.match(f[2:]): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label='Numbers', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='football', d=DAY, sd=DAY, so=1))
    GEMS[cid] = x['gem']; ADDED[cid] = DAY
    SJ[cid] = f'nflverse season rosters {Y0}-2026 (github.com/nflverse/nflverse-data, roster_<year>.csv jersey_number), build/nfl_jersey.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for cid in ['nx_jn_12', 'nx_jn_0', 'nx_jt_single_cowboys', 'nx_jt_80s_cowboys']:
    if cid in new: x = new[cid]; print(cid, len(x['es']), x['gem'], x['q'], [e[0] for e in x['es'][:6]])
