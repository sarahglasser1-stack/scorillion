"""World Series champions' players, every season 1903 to now, from MLB's own Stats API.
Sarah, Dec 18: Lahman stops at 2020, so the "won a World Series" list only had hand-picked names after that
(no 2021 Braves, 2026 Brewers, most of the 2022 Astros / 2025 Dodgers). Second source next to Lahman for every year.
Winner = the team that won the last World Series game (schedule gameType=W). Players = anyone who batted, pitched or
fielded for the winner that regular season (same rule as Lahman Appearances G_all > 0).
Writes data/mlb_ws_api.json {year: [team name, [[name, MLB id]]]}. Rerun after each World Series.
  python3 build/mlb_ws_api.py"""
import json, os, datetime, urllib.request
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
API = 'https://statsapi.mlb.com/api/v1/'
def get(u):
    err = None
    for _ in range(4):
        try: return json.load(urllib.request.urlopen(API + u, timeout=40))
        except Exception as e: err = e
    raise err
out = {}
for y in range(1903, datetime.date.today().year + 1):
    games = [g for d in get(f'schedule?sportId=1&season={y}&gameType=W').get('dates', []) for g in d['games'] if g['status'].get('abstractGameState') == 'Final']
    if not games: continue   # 1904, 1994, or this year's Series not played yet
    last = games[-1]['teams']
    win = next((last[s]['team'] for s in ('home', 'away') if last[s].get('isWinner')), None)
    if not win: continue
    names = {}
    for g in ('hitting', 'pitching', 'fielding'):
        st = get(f'stats?stats=season&group={g}&season={y}&teamId={win["id"]}&playerPool=ALL&limit=1000&gameType=R')
        for s in (st.get('stats') or [{}])[0].get('splits', []):
            if s.get('player', {}).get('fullName'): names[s['player']['id']] = s['player']['fullName']
    out[str(y)] = [win['name'], sorted([n, i] for i, n in names.items())]
    print(y, win['name'], len(names), flush=True)
json.dump(out, open(os.path.join(D, 'mlb_ws_api.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'champions', len({i for v in out.values() for n, i in v[1]}), 'players')
