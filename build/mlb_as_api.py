"""Every MLB All-Star ever, from MLB's own Stats API (awards ALAS / NLAS, 1933 to this year).
Sarah, Dec 18: Edward Mujica (2013 NL) was missing because Lahman's AllstarFull skips some named All-Stars.
Writes data/mlb_as_api.json {year: [[name, MLB player id]]}. Rerun after each All-Star Game.
  python3 build/mlb_as_api.py"""
import json, os, datetime, urllib.request, urllib.error
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
def get(u):
    for _ in range(4):
        try: return json.load(urllib.request.urlopen(u, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}   # no game that year (1945, 2020)
            err = e
        except Exception as e: err = e
    raise err
out = {}
for y in range(1933, datetime.date.today().year + 1):
    names = {}
    for lg in ('ALAS', 'NLAS'):
        for a in get(f'https://statsapi.mlb.com/api/v1/awards/{lg}/recipients?season={y}').get('awards', []):
            p = a.get('player') or {}
            if p.get('nameFirstLast'): names[p['id']] = p['nameFirstLast']
    if names: out[str(y)] = sorted([n, i] for i, n in names.items())
json.dump(out, open(os.path.join(D, 'mlb_as_api.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'seasons', sum(map(len, out.values())), 'selections', len({i for v in out.values() for n, i in v}), 'players')
