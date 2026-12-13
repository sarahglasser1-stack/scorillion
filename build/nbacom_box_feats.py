"""NBA single-game feat lines for 1983-84 to 1992-93 (before ESPN's box scores) from NBA.com box-score pages
(www.nba.com/game/<id>/box-score, __NEXT_DATA__). Game ids: regular season 002YY0NNNN, playoffs 004YY00RSG.
python3 build/nbacom_box_feats.py <season end year> <out dir>  ->  nbacom_<y>.json (same line format as espn_nba_feats.py)."""
import json, re, sys, os, time, urllib.request, urllib.error, concurrent.futures as cf


def page(gid):
    for k in range(4):
        try:
            s = urllib.request.urlopen(urllib.request.Request(f'https://www.nba.com/game/{gid}/box-score',
                                       headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read().decode()
            m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', s)
            return (json.loads(m.group(1))['props']['pageProps'].get('game') or {}) if m else {}
        except urllib.error.HTTPError as e:
            if e.code == 404 or (e.code == 503 and k >= 1): return {}   # NBA.com answers a game id that doesn't exist with 503
            time.sleep(2 + 3 * k)
        except Exception: time.sleep(2 + 3 * k)
    return None


def lines(gid):
    g = page(gid)
    if g is None: return gid, None, []
    out = []
    for side in ('homeTeam', 'awayTeam'):
        for p in (g.get(side) or {}).get('players', []):
            st = p.get('statistics', {})
            out.append([(p.get('firstName', '') + ' ' + p.get('familyName', '')).strip(), gid, st.get('points', 0), st.get('reboundsTotal', 0),
                        st.get('assists', 0), st.get('blocks', 0), st.get('steals', 0), st.get('threePointersMade', 0)])
    return gid, sum(l[2] for l in out), out


def season(y, outdir):
    yy = f'{(y - 1) % 100:02d}'
    teams = 23 if y <= 1988 else 25 if y == 1989 else 27   # 1983-84..1987-88: 23 teams; 1988-89: 25; 1989-90..1992-93: 27
    reg = [f'002{yy}0{n:04d}' for n in range(1, teams * 41 + 1)]
    po = []   # playoffs: see playoffs()
    res = []
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(lines, reg + po))
    err = [g for g, t, _ in res if t is None]
    played = [(g, t) for g, t, _ in res if t]
    blank = [g for g, t, l in res if t == 0 and l]
    keep = [x for _, t, l in res if t for x in l
            if x[2] >= 30 or x[3] >= 15 or x[4] >= 10 or x[5] >= 5 or x[6] >= 5 or x[7] >= 6 or sum(v >= 10 for v in x[2:7]) >= 2]
    json.dump(dict(season=y, games=len(played), reg=sum(g.startswith('002') for g, _ in played), errors=err, blank=blank, lines=keep),
              open(os.path.join(outdir, f'nbacom_{y}.json'), 'w'))
    print(y, 'games', len(played), 'reg', sum(g.startswith('002') for g, _ in played), 'errors', len(err), 'blank', len(blank), flush=True)


def playoff_ids(y):
    """Playoff game ids differ by era (0048300079, 0048400142...), so read them off NBA.com's daily schedule pages."""
    import datetime as dt
    days, d = [], dt.date(y, 4, 10)
    while d <= dt.date(y, 6, 30): days.append(d.isoformat()); d += dt.timedelta(1)
    def ids(day):
        for k in range(4):
            try:
                s = urllib.request.urlopen(urllib.request.Request(f'https://www.nba.com/games?date={day}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read().decode()
                return set(re.findall(r'"gameId":"(004\d{7})"', s))
            except Exception: time.sleep(2 + 3 * k)
        raise RuntimeError('schedule page failed: ' + day)
    with cf.ThreadPoolExecutor(6) as ex: return sorted(set().union(*ex.map(ids, days)))


def playoffs(y, outdir):
    po = playoff_ids(y)
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(lines, po))
    err = [g for g, t, _ in res if t is None]; blank = [g for g, t, _ in res if t == 0]
    keep = [x for _, t, l in res if t for x in l
            if x[2] >= 30 or x[3] >= 15 or x[4] >= 10 or x[5] >= 5 or x[6] >= 5 or x[7] >= 6 or sum(v >= 10 for v in x[2:7]) >= 2]
    json.dump(dict(season=y, games=len(po), errors=err, blank=blank, lines=keep), open(os.path.join(outdir, f'nbacom_po_{y}.json'), 'w'))
    print(y, 'playoff games', len(po), 'errors', len(err), 'blank', len(blank), flush=True)


if __name__ == '__main__':
    (playoffs if sys.argv[1] == 'po' else season)(int(sys.argv[-2]), sys.argv[-1])
