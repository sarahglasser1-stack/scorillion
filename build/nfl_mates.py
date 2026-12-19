"""PLAY NFL: teammate-of-a-star and played-for-a-coach questions (Sarah, Dec 18 night, approved list: "teammate of a star",
"coached by a legend"). Sources: nflverse season rosters 1920-2026 (roster_<year>.csv, same team + same season = teammates),
counted only for players who played for that franchise (data/team_stints.json); head coach per team-season from nflverse
nfldata games.csv (home_coach/away_coach, every game 1999 on). Usage: python3 build/nfl_mates.py ROSTER_DIR GAMES_CSV"""
import csv, json, os, re, sys, glob, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY, MIN, MAIN = 21, 70, 100
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
sys.path.insert(0, os.path.join(ROOT, 'build'))
STARS = ['Tom Brady', 'Peyton Manning', 'Aaron Rodgers', 'Patrick Mahomes', 'Drew Brees', 'Brett Favre', 'Jerry Rice', 'Joe Montana', 'Dan Marino',
         'John Elway', 'Emmitt Smith', 'Barry Sanders', 'Walter Payton', 'Ray Lewis', 'Lawrence Taylor', 'Randy Moss', 'Travis Kelce', 'J.J. Watt',
         'Aaron Donald', 'Adrian Peterson', 'LaDainian Tomlinson', 'Calvin Johnson', 'Larry Fitzgerald', 'Rob Gronkowski', 'Russell Wilson', 'Ben Roethlisberger',
         'Eli Manning', 'Philip Rivers', 'Matthew Stafford', 'Josh Allen', 'Lamar Jackson', 'Joe Burrow', 'Justin Jefferson', 'Derrick Henry', 'Tyreek Hill',
         'Deion Sanders', 'Reggie White', 'Troy Aikman', 'Steve Young', 'Jim Kelly', 'Terrell Owens', 'Marshawn Lynch', 'Tony Gonzalez', 'Odell Beckham Jr.',
         'Julio Jones', 'Cam Newton', 'Michael Vick', 'Kirk Cousins', 'Saquon Barkley', 'Jalen Hurts', 'Christian McCaffrey', 'T.J. Watt', 'Micah Parsons']
PLAYED = {key(n) for t in json.load(open(D + 'team_stints.json'))['football'].values() for n in t}
idx = json.load(open(S + 'index.json')); FAME = {}
for c in idx['cats']:
    if c['s'] != 'football' or c['id'].startswith(('nm_', 'nx_', 'n_born', 'n_mate', 'n_coach_')): continue
    try: es = json.load(open(S + f"c_{c['id']}.json"))
    except Exception: continue
    for e in es:
        k = key(e[0]); FAME[k] = min(FAME.get(k, 9), min(e[1], 4)); FAME.setdefault('n:' + k, e[0])
ROS = collections.defaultdict(dict); seasons_of = collections.defaultdict(lambda: collections.Counter())
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'roster_*.csv'))):
    y = int(re.search(r'(\d{4})', f).group(1))
    for x in csv.DictReader(open(f)):
        n = x['full_name']; pid = x['gsis_id'] or x['pfr_id'] or (key(n) + str(x['birth_date']))
        if not n: continue
        ROS[(y, x['team'])][pid] = n; seasons_of[key(n)][pid] += 1
def entries(d):
    out = {}
    for pid, n in d.items():
        k = key(n)
        if k not in PLAYED: continue
        out[k] = [FAME.get('n:' + k, n), FAME.get(k, 4)] + ([n] if FAME.get('n:' + k, n) != n else [])
    return list(out.values())
new = {}
for star in STARS:
    k = key(star); pids = seasons_of.get(k)
    if not pids: print('  no roster', star); continue
    pid = pids.most_common(1)[0][0]
    mates = {}
    for (y, t), d in ROS.items():
        if pid in d:
            for p, n in d.items():
                if p != pid: mates[p] = n
    es = entries(mates)
    if len(es) >= MIN: new['n_mate_' + k] = (f'Name an NFL player who was a teammate of {star} (same team, same season, all time).', es, 'n_mate', 'nflverse season rosters 1920-2026 (same team + season) x team_stints, build/nfl_mates.py')
    else: print('  few', star, len(es))
TS = collections.defaultdict(set)
for g in csv.DictReader(open(sys.argv[2])):
    if g['game_type'] != 'REG' and g['game_type'] not in ('WC', 'DIV', 'CON', 'SB'): continue
    if not g['home_score']: continue
    for side in ('home', 'away'):
        if g[side + '_coach']: TS[g[side + '_coach']].add((int(g['season']), g[side + '_team']))
for coach, ts in TS.items():
    if len({y for y, t in ts}) < 6: continue
    pl = {}
    for y, t in ts:
        d = ROS.get((y, t)) or ROS.get((y, {'LV': 'OAK', 'LAC': 'SD', 'LA': 'STL'}.get(t, t))) or {}
        pl.update(d)
    es = entries(pl); ys = sorted({y for y, t in ts})
    if len(es) >= MIN: new['n_coach_' + key(coach)] = (f'Name an NFL player who played for head coach {coach} (his teams, {max(1999, ys[0])}-{ys[-1]} seasons).', es, 'n_coachby', 'nflverse games.csv head coach per team-season (1999 on) x season rosters x team_stints, build/nfl_mates.py')
print(len(new), collections.Counter(v[2] for v in new.values()))
own = re.compile(r'^n_(mate|coach)_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith('c_') and own.match(fn[2:]): os.remove(S + fn)
for cid, (q, es, fam, src) in new.items():
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=fam, label='Teammates' if fam == 'n_mate' else 'Coached by', q=q, hint='Regular season or playoffs, any season they overlapped on the same NFL team.' if fam == 'n_mate' else 'Any season on one of his teams while he was head coach.',
                            n=len(es), e=sum(1 for e in es if e[1] <= 1), s='football', d=DAY, sd=DAY, so=1))
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = src
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for cid in ['n_mate_tombrady', 'n_coach_billbelichick']:
    if cid in new: print(cid, len(new[cid][1]), new[cid][0], [e[0] for e in new[cid][1][:8]])
