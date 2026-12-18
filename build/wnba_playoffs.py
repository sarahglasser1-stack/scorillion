"""Playoff players, WNBA + NWSL (Sarah, Dec 18: "has made a postseason", "name a WNBA team in playoff. do this for NWSL too").
Source: ESPN (site.api.espn.com) box scores of every completed playoff game.
  WNBA: season type 3, 2002 on (ESPN has no WNBA box scores before 2002). Played = in the box score, not DNP.
  NWSL: playoff rounds (season slug has playoff/final/semi/quarter), 2013 on. Played = started or subbed in.
Writes data/wnba_playoffs.json {year: {team: [names as ESPN writes them]}} and data/nwsl_playoffs.json (same shape).
Rerun after each season."""
import json, os, re, sys, time, datetime as dt, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
E = 'https://site.api.espn.com/apis/site/v2/sports/'

def getj(url, **q):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(url + '?' + urllib.parse.urlencode(q), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 * (i + 1))
        except Exception: time.sleep(2 * (i + 1))
    return {}

def run(base, first, months, is_po, players, out):
    days = []
    for y in range(first, dt.date.today().year + 1):
        d = dt.date(y, *months[0])
        while d <= min(dt.date(y, *months[1]), dt.date.today()): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
    def fin(e):   # the championship series: "WNBA Finals - Game 4" / "FINALS" (not "Western Conference Finals")
        h = ' '.join(n.get('headline') or '' for n in e.get('competitions', [{}])[0].get('notes', []))
        return bool(re.match(r'\s*(WNBA |NWSL )?(Finals|FINALS|Championship|Final)\b', h))
    def evs(day):
        return [(e['id'], int(e['season']['year']), fin(e)) for e in getj(base + 'scoreboard', dates=day).get('events', [])
                if e.get('status', {}).get('type', {}).get('completed') and is_po(e)]
    with ThreadPoolExecutor(8) as ex: games = sorted({g for l in ex.map(evs, days) for g in l})
    res, fn = {}, {}
    with ThreadPoolExecutor(8) as ex: boxes = list(ex.map(lambda g: players(getj(base + 'summary', event=g[0])), games))
    pair = [frozenset(t for t, _ in tp) for tp in boxes]
    for y in {g[1] for g in games}:   # no "Finals" note (2002): the final series = the year's last matchup (East vs West only meet there)
        ix = [i for i, g in enumerate(games) if g[1] == y]
        if not any(games[i][2] for i in ix) and ix:
            last = pair[max(ix, key=lambda i: games[i][0])]
            for i in ix:
                if pair[i] == last: games[i] = games[i][:2] + (True,)
    if True:
        for (eid, y, f), tp in zip(games, boxes):
            for team, ns in tp:
                res.setdefault(str(y), {}).setdefault(team, set()).update(ns)
                if f: fn.setdefault(str(y), {}).setdefault(team, set()).update(ns)
    json.dump({y: {t: sorted(v) for t, v in sorted(ts.items())} for y, ts in sorted(fn.items())}, open(D + out.replace('playoffs', 'finals'), 'w'), ensure_ascii=False, indent=0)
    json.dump({y: {t: sorted(v) for t, v in sorted(ts.items())} for y, ts in sorted(res.items())}, open(D + out, 'w'), ensure_ascii=False, indent=0)
    print(out, len(games), 'games', {y: sum(len(v) for v in ts.values()) for y, ts in sorted(res.items())}, file=sys.stderr)

def wnba_players(box):
    return [(side['team']['displayName'], {a['athlete']['displayName'] for st in side.get('statistics', []) for a in st.get('athletes', [])
             if a.get('athlete', {}).get('displayName') and not a.get('didNotPlay')}) for side in box.get('boxscore', {}).get('players', [])]
def nwsl_players(box):
    return [(t['team']['displayName'], {p['athlete']['displayName'] for p in t.get('roster', []) if p.get('starter') or p.get('subbedIn')})
            for t in box.get('rosters', [])]

run(E + 'basketball/wnba/', 2002, ((8, 10), (10, 31)), lambda e: e.get('season', {}).get('type') == 3, wnba_players, 'wnba_playoffs.json')
run(E + 'soccer/usa.nwsl/', 2013, ((8, 15), (12, 10)), lambda e: re.search(r'playoff|final|semi|quarter', e.get('season', {}).get('slug') or ''),
    nwsl_players, 'nwsl_playoffs.json')
