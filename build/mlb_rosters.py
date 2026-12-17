"""Every MLB team's full-season roster with each player's listed position, 1876-2026 (MLB Stats API:
teams?season=Y&sportId=1, then teams/{id}/roster?rosterType=fullSeason&season=Y). Feeds the team x position and
country/college x position questions in build/sport_bios.py (Sarah, Dec 17: "position for xyz team ... DR-born MLB player").
Writes data/mlb_rosters.json: {"teams": {franchise id: {"name": 2026 team name, "pos": {P|C|1B|2B|3B|SS|OF: [player ids]}}},
"pos": {player id: [every position he was listed at, any team]}}.
Usage: python3 build/mlb_rosters.py [cache dir]"""
import json, os, sys, collections, concurrent.futures as cf, requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/mlb_rosters'
os.makedirs(CACHE, exist_ok=True)
H = {'User-Agent': 'Mozilla/5.0'}
S = requests.Session()
def get(u):
    for _ in range(4):
        try:
            r = S.get(u, headers=H, timeout=60)
            if r.status_code == 200: return r.json()
        except Exception: pass
    return None
jobs = []
for y in range(1876, 2027):
    for tm in (get(f'https://statsapi.mlb.com/api/v1/teams?season={y}&sportId=1') or {}).get('teams', []):
        jobs.append((y, tm['id'], tm.get('teamName'), tm['name']))
def one(j):
    y, i, tn, nm = j
    f = os.path.join(CACHE, f'{y}_{i}.json')
    if not os.path.exists(f):
        d = get(f'https://statsapi.mlb.com/api/v1/teams/{i}/roster?rosterType=fullSeason&season={y}')
        json.dump({'y': y, 'id': i, 'tn': tn, 'nm': nm, 'r': [[p['person']['id'], p['person'].get('fullName', ''), p.get('position', {}).get('abbreviation', '')]
                   for p in (d or {}).get('roster', [])]}, open(f, 'w'))
    return json.load(open(f))
with cf.ThreadPoolExecutor(8) as ex: R = list(ex.map(one, jobs))
G = {'P': 'P', 'C': 'C', '1B': '1B', '2B': '2B', '3B': '3B', 'SS': 'SS', 'LF': 'OF', 'CF': 'OF', 'RF': 'OF', 'OF': 'OF'}
cur = {r['id']: r['tn'] for r in R if r['y'] == 2026}
teams = {i: {'name': n, 'pos': collections.defaultdict(set)} for i, n in cur.items()}
pos = collections.defaultdict(set)
for r in R:
    for pid, _, p in r['r']:
        if p not in G: continue
        pos[pid].add(G[p])
        if r['id'] in teams: teams[r['id']]['pos'][G[p]].add(pid)
out = {'teams': {str(i): {'name': t['name'], 'pos': {k: sorted(v) for k, v in sorted(t['pos'].items())}} for i, t in sorted(teams.items())},
       'pos': {str(k): sorted(v) for k, v in sorted(pos.items())}}
json.dump(out, open(os.path.join(ROOT, 'data', 'mlb_rosters.json'), 'w'), separators=(',', ':'))
print(len(R), 'team seasons,', len(pos), 'players')
