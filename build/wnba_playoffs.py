"""WNBA playoff players (Sarah, Dec 18: "what about 'has made a postseason'").
Source: ESPN box scores (site.api.espn.com), every completed WNBA playoff game (season type 3), 2002 on
(ESPN has no box scores before 2002). A player counts if she appears in a playoff box score.
Writes data/wnba_playoffs.json {year: [names as ESPN writes them]}.  Rerun after each WNBA season."""
import json, os, sys, time, datetime as dt, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
B = 'https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/'
OUT = D + 'wnba_playoffs.json'

def getj(path, **q):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(B + path + '?' + urllib.parse.urlencode(q), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 * (i + 1))
        except Exception: time.sleep(2 * (i + 1))
    return {}

def evs(day):
    return [(e['id'], int(e['season']['year'])) for e in getj('scoreboard', dates=day).get('events', [])
            if e.get('status', {}).get('type', {}).get('completed') and e.get('season', {}).get('type') == 3]

def names(eid):
    box = getj('summary', event=eid)
    return {a['athlete']['displayName'] for side in box.get('boxscore', {}).get('players', []) for st in side.get('statistics', [])
            for a in st.get('athletes', []) if a.get('athlete', {}).get('displayName') and (a.get('stats') or not a.get('didNotPlay'))
            and not a.get('didNotPlay')}

days = []
for y in range(2002, dt.date.today().year + 1):
    d = dt.date(y, 8, 10)
    while d <= min(dt.date(y, 10, 31), dt.date.today()): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
with ThreadPoolExecutor(8) as ex: games = sorted({g for l in ex.map(evs, days) for g in l})
print(len(games), 'playoff games', file=sys.stderr)
out = {}
with ThreadPoolExecutor(8) as ex:
    for (eid, y), ns in zip(games, ex.map(names, [g[0] for g in games])): out.setdefault(str(y), set()).update(ns)
json.dump({y: sorted(v) for y, v in sorted(out.items())}, open(OUT, 'w'), ensure_ascii=False, indent=0)
print({y: len(v) for y, v in sorted(out.items())}, '->', OUT)
