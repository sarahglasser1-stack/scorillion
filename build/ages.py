"""Birthdates and team histories for the age and "fun" prompts (Sarah, Dec 13): python3 build/ages.py

Writes data/ages.json. Every list comes from a real source:
  nba_now      ESPN team rosters today + everyone in a 2026-27 NBA regular season/playoff box score (ESPN), with ESPN birthdates
  wnba_2026    everyone in a 2026 WNBA regular season/playoff box score (ESPN), with ESPN birthdates
  nhl_now      ESPN NHL team rosters today, with birthdates
  nfl_2026     everyone with a snap in a 2026 NFL game (nflverse snap counts), birthdates from nflverse players.csv
  mlb          every MLB player 1876-2026 (MLB Stats API sports/1/players by season): birth date, debut date, last game date
  nfl_draft    first day of each NFL draft 2000-2026 (Wikipedia "<year> NFL draft" infobox)
  nfl_fr       NFL franchises each player suited up for, 1974 onwards (nflverse season rosters before 2012, snap counts from 2012)
ESPN's athlete endpoint writes birthdates day/month/year.
"""
import concurrent.futures as cf, csv, datetime as dt, glob, io, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'data') + '/'
TMP = os.environ.get('AGES_TMP', '/tmp/ages_raw') + '/'
os.makedirs(TMP, exist_ok=True)
SEASON_NBA = (dt.date(2026, 10, 1), dt.date.today())      # 2026-27 NBA season so far
SEASON_WNBA = (dt.date(2026, 5, 1), dt.date(2026, 10, 31))
NFL_YEAR, MLB_YEAR = 2026, 2026


def curl(u, binary=False):
    for _ in range(4):
        r = subprocess.run(['curl', '-sL', '-m', '120', u], capture_output=True)
        if r.returncode == 0 and r.stdout:
            if binary: return r.stdout
            try: return json.loads(r.stdout)
            except Exception: pass
    return b'' if binary else {}


E = 'https://site.api.espn.com/apis/site/v2/sports/'


def espn_rosters(lg):
    teams = curl(E + lg + '/teams')['sports'][0]['leagues'][0]['teams']
    def one(t):
        a = curl(E + lg + f"/teams/{t['team']['id']}/roster").get('athletes', [])
        items = [x for g in a for x in g['items']] if a and 'items' in a[0] else a
        return [(x['fullName'], x['dateOfBirth'][:10]) for x in items if x.get('dateOfBirth')]
    with cf.ThreadPoolExecutor(8) as ex: return dict(p for r in ex.map(one, teams) for p in r)


def espn_box(lg, a, b):
    days = [a + dt.timedelta(i) for i in range((b - a).days + 1)]
    def sb(d): return [e['id'] for e in curl(E + f'basketball/{lg}/scoreboard?dates={d:%Y%m%d}&limit=50').get('events', [])
                       if e['competitions'][0]['status']['type']['completed']]
    with cf.ThreadPoolExecutor(8) as ex: games = sorted({g for r in ex.map(sb, days) for g in r})
    def box(g):
        s = curl(E + f'basketball/{lg}/summary?event={g}')
        if s.get('header', {}).get('season', {}).get('type') not in (2, 3): return []     # preseason doesn't count
        return [(at['athlete']['id'], at['athlete']['displayName']) for t in s.get('boxscore', {}).get('players', [])
                for grp in t.get('statistics', []) for at in grp.get('athletes', []) if not at.get('didNotPlay') and at.get('stats')]
    with cf.ThreadPoolExecutor(8) as ex: ppl = dict(p for r in ex.map(box, games) for p in r)
    def dob(i):
        s = curl(f'https://site.api.espn.com/apis/common/v3/sports/basketball/{lg}/athletes/{i}').get('athlete', {}).get('displayDOB')
        if not s: return None
        d_, m_, y_ = map(int, s.split('/')); return dt.date(y_, m_, d_).isoformat()
    with cf.ThreadPoolExecutor(10) as ex: dobs = dict(zip(ppl, ex.map(dob, ppl)))
    print(f'  {lg}: {len(games)} games, {len(ppl)} players, {sum(1 for v in dobs.values() if not v)} without a birthdate', file=sys.stderr)
    return {ppl[i]: dobs[i] for i in ppl if dobs[i]}


NFLV = 'https://github.com/nflverse/nflverse-data/releases/download/'


def main():
    out = {}
    out['nba_now'] = espn_box('nba', *SEASON_NBA); out['nba_now'].update(espn_rosters('basketball/nba'))
    out['wnba_2026'] = espn_box('wnba', *SEASON_WNBA)
    out['nhl_now'] = espn_rosters('hockey/nhl')
    pl = list(csv.DictReader(open(D + 'nfl_players.csv')))
    pf = {r['pfr_id']: r for r in pl if r['pfr_id']}
    snaps = {}
    for y in list(range(2012, NFL_YEAR + 1)):
        snaps[y] = list(csv.DictReader(io.StringIO(curl(NFLV + f'snap_counts/snap_counts_{y}.csv', True).decode())))
    out['nfl_2026'] = {pf[r['pfr_player_id']]['display_name']: pf[r['pfr_player_id']]['birth_date'] for r in snaps[NFL_YEAR]
                       if r['pfr_player_id'] in pf and pf[r['pfr_player_id']]['birth_date']}
    # franchises: relocated teams count once (nflverse abbreviations differ by era)
    FR = {'OAK': 'LV', 'LVR': 'LV', 'RAI': 'LV', 'LAR': 'LA', 'RAM': 'LA', 'SD': 'LAC', 'SDG': 'LAC', 'OIL': 'TEN', 'PHO': 'ARI', 'ARZ': 'ARI',
          'BOS': 'NE', 'NWE': 'NE', 'CLV': 'CLE', 'HST': 'HOU', 'BLT': 'BAL', 'GNB': 'GB', 'KAN': 'KC', 'NOR': 'NO', 'SFO': 'SF', 'TAM': 'TB', 'JAC': 'JAX'}
    def fr(t, y):
        if t == 'STL': return 'ARI' if y <= 1987 else 'LA'       # Cardinals until 1987, Rams 1995-2015
        if t == 'HOU' and y <= 1996: return 'TEN'                 # Oilers
        if t == 'BAL' and y <= 1983: return 'IND'                 # Colts
        return FR.get(t, t)
    teams = {}
    for y in range(1974, 2012):
        for r in csv.DictReader(io.StringIO(curl(NFLV + f'rosters/roster_{y}.csv', True).decode())):
            if r['status'] in ('ACT', 'INA', 'TRD', 'TRC', 'TRT') and r['gsis_id']: teams.setdefault(r['gsis_id'], set()).add(fr(r['team'], y))
    for y, rows in snaps.items():
        for r in rows:
            p = pf.get(r['pfr_player_id'])
            if p: teams.setdefault(p['gsis_id'], set()).add(fr(r['team'], y))
    out['nfl_fr'] = {g: sorted(t) for g, t in sorted(teams.items()) if 5 <= len(t) <= 13}   # 14+ is a data glitch (one placeholder id has 31)
    out['nfl_draft'] = {}
    for y in range(2000, NFL_YEAR + 1):
        t = curl(f'https://en.wikipedia.org/w/index.php?title={y}_NFL_draft&action=raw', True).decode()
        m = re.search(r'(?m)^\|\s*date\s*=\s*(\w+) (\d+)', t)
        out['nfl_draft'][str(y)] = dt.datetime.strptime(f'{m.group(1)} {m.group(2)} {y}', '%B %d %Y').date().isoformat()
    mlb = {}
    def season(y): return curl(f'https://statsapi.mlb.com/api/v1/sports/1/players?season={y}').get('people', [])
    with cf.ThreadPoolExecutor(8) as ex:
        for y, ppl in zip(range(1876, MLB_YEAR + 1), ex.map(season, range(1876, MLB_YEAR + 1))):
            for p in ppl:
                mlb[str(p['id'])] = [p['fullName'], p.get('birthDate'), p.get('mlbDebutDate'), p.get('lastPlayedDate'), max(y, mlb.get(str(p['id']), [0] * 5)[4])]
    out['mlb'] = mlb
    out['_built'] = dt.date.today().isoformat()
    json.dump(out, open(D + 'ages.json', 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print({k: len(v) for k, v in out.items() if isinstance(v, dict)})


if __name__ == '__main__':
    main()
