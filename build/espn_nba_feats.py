"""data/nba_feats_espn.json: NBA single-game feats from box scores, 1983-84 onwards (regular season, play-in, playoffs):
ESPN from 1993-94 (blank ESPN games filled from NBA.com), NBA.com box-score pages for 1983-84 to 1992-93.

Dec 12: nba.json 'stat' (NBA.com, 1983-84 on) turned out to be off by one for several feats (Shaq "6 steals": career high 5;
Durant, Luka, Giannis too). This file replaces its NBA lists for every season ESPN has box scores for.
Input: one file per season from fetch (python3 build/espn_nba_feats.py fetch 1994 2027 DIR), then
python3 build/espn_nba_feats.py summarize DIR -> data/nba_feats_espn.json."""
import json, os, sys, glob, datetime as dt, time, urllib.request, urllib.error, concurrent.futures as cf

B = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
TH = dict(p35=lambda p, r, a, b, s, t: p >= 35, p40=lambda p, r, a, b, s, t: p >= 40, p50=lambda p, r, a, b, s, t: p >= 50,
          td=lambda p, r, a, b, s, t: sum(x >= 10 for x in (p, r, a, b, s)) >= 3, r20=lambda p, r, a, b, s, t: r >= 20,
          a12=lambda p, r, a, b, s, t: a >= 12, a15=lambda p, r, a, b, s, t: a >= 15, t7=lambda p, r, a, b, s, t: t >= 7,
          t8=lambda p, r, a, b, s, t: t >= 8, b7=lambda p, r, a, b, s, t: b >= 7, s6=lambda p, r, a, b, s, t: s >= 6,
          pr2020=lambda p, r, a, b, s, t: p >= 20 and r >= 20, p30r15=lambda p, r, a, b, s, t: p >= 30 and r >= 15)


def g(u, tries=4):
    for k in range(tries):
        try: return json.load(urllib.request.urlopen(u, timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 + 3 * k)
        except Exception: time.sleep(2 + 3 * k)
    return None


def season(y, out):   # y = end year: 1994 = 1993-94
    f = os.path.join(out, f'nba_{y}.json')
    if os.path.exists(f) and y < 2027: return
    days, d = [], dt.date(y - 1, 10, 1)
    while d <= min(dt.date(y, 6, 30), dt.date.today()): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(1)
    bad, miss = [], []
    def evs(day):
        j = g(B + 'scoreboard?dates=' + day + '&limit=50')
        if j is None: bad.append(day); return []
        return [e['id'] for e in j.get('events', []) if e.get('status', {}).get('type', {}).get('completed')
                and e.get('season', {}).get('type') in (2, 3, 5)]
    with cf.ThreadPoolExecutor(12) as ex: ids = sorted({i for l in ex.map(evs, days) for i in l})
    def game(eid):
        b = g(B + 'summary?event=' + eid)
        if b is None: miss.append(eid); return []
        rows = []
        for side in b.get('boxscore', {}).get('players', []):
            for st in side.get('statistics', []):
                ks = st.get('keys') or []
                for a in st.get('athletes', []):
                    n = a.get('athlete', {}).get('displayName'); s = dict(zip(ks, a.get('stats') or []))
                    if not n or not s: continue
                    def v(k):
                        x = s.get(k, '0') or '0'
                        try: return int(str(x).split('-')[0])
                        except ValueError: return 0
                    rows.append((n, eid, v('points'), v('rebounds'), v('assists'), v('blocks'), v('steals'),
                                 v('threePointFieldGoalsMade-threePointFieldGoalsAttempted')))
        return rows
    rows = []
    with cf.ThreadPoolExecutor(12) as ex:
        for o in ex.map(game, ids): rows += o
    keep = [x for x in rows if x[2] >= 30 or x[3] >= 15 or x[4] >= 10 or x[5] >= 5 or x[6] >= 5 or x[7] >= 6
            or sum(t >= 10 for t in x[2:7]) >= 2]
    json.dump(dict(season=y, games=len(ids), bad_days=bad, missing_games=miss, lines=keep), open(f + '.tmp', 'w'))
    os.replace(f + '.tmp', f)
    print(y, len(ids), 'games', len(keep), 'lines', len(bad), 'bad days', len(miss), 'missing', flush=True)


PHANTOM = {'150611014', '190612021'}   # ESPN entries with no box score and no such game (Heat-Magic 1995 Finals, Suns-Blazers June 1999)
REAL_ODD = {'chahornets', 'vancouver'}   # ESPN's odd names for real 1998-2000 Hornets/Grizzlies games


def summarize(src):
    """Blank ESPN box scores (1,219, mostly 2012-13 to 2017-18) are filled from NBA.com box-score pages (build/espn_nba_holes.py:
    holes_<y>.json, fill_<y>.json); All-Star / Rising Stars / exhibition events (odd_events.json) never count."""
    odd = {e for e, day, nm in json.load(open(os.path.join(src, 'odd_events.json'))) if not REAL_ODD & set(nm)}
    feats = {k: set() for k in TH}; seasons = []
    for f in sorted(glob.glob(os.path.join(src, 'nba_*.json'))):
        d = json.load(open(f)); seasons.append(d['season'])
        assert not d['bad_days'] and not d['missing_games'], f
        h = json.load(open(os.path.join(src, f"holes_{d['season']}.json")))['empty']
        fl = os.path.join(src, f"fill_{d['season']}.json")
        fd = json.load(open(fl)) if os.path.exists(fl) else dict(unfilled=[], lines=[])
        left = [e for e in fd['unfilled'] if e not in odd and e not in PHANTOM]
        assert not left, (f, left)
        assert set(h) <= set(fd.get('unfilled', [])) | {e for e, _ in fd.get('filled', [])}, f
        for n, eid, p, r, a, b, s, t in d['lines'] + fd['lines']:
            if eid in odd: continue
            for k, ok in TH.items():
                if ok(p, r, a, b, s, t): feats[k].add(n)
    # 1983-84 to 1992-93: NBA.com box scores (build/nbacom_box_feats.py: nbacom_<y>.json regular season, nbacom_po_<y>.json playoffs)
    for f in sorted(glob.glob(os.path.join(src, 'nbacom_*.json'))):
        d = json.load(open(f)); seasons.append(d['season'])
        assert not d['errors'], f
        for n, gid, p, r, a, b, s, t in d['lines']:
            if not gid.startswith(('002', '004')): continue
            for k, ok in TH.items():
                if ok(p, r, a, b, s, t): feats[k].add(n)
    out = {k: sorted(v) for k, v in feats.items()}
    out['_seasons'] = [min(seasons), max(seasons)]
    with open(os.path.join(os.path.dirname(__file__), '..', 'data', 'nba_feats_espn.json'), 'w') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0)
    print({k: len(v) for k, v in out.items()})


if __name__ == '__main__':
    if sys.argv[1] == 'fetch':
        for y in range(int(sys.argv[2]), int(sys.argv[3]) + 1): season(y, sys.argv[4])
    else: summarize(sys.argv[2])
