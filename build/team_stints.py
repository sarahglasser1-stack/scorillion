"""How long each player played FOR EACH TEAM: python3 build/team_stints.py  ->  data/team_stints.json

Why (Sarah, Dec 15): "name a Warriors player" -> Jeremy Lin should score rarer than Lin on a Knicks question. He played
29 games for Golden State and was Linsanity in New York. build.py uses this on team questions from the Dec 17 game on.

Output: {"<sport>": {"<team full name>": {"<player>": [games or null, seasons]}}}, regular season, franchise history counts.
Sources (build/sources.json "_team_stints"):
  basketball  Wikipedia "<team> all-time roster" pages (one per NBA franchise): seasons + games with the team per player
  baseball    Lahman Appearances (G_all by team, franchises via Teams.csv, through 2020) + MLB Stats API season stats by team 2021-now
  hockey      NHL Stats API career totals per franchise (api.nhle.com skater/goalie summary, isAggregate, franchiseId)
  football    nflverse season rosters by franchise (data/nfl_franchise_seasons.json) for seasons; games with the team from
              nflverse weekly player_stats (data/player_stats.csv, 1999+) when every season is 1999 or later
"""
import collections, csv, datetime, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, 'data')
csv.field_size_limit(10 ** 8)
OUT = collections.defaultdict(lambda: collections.defaultdict(dict))


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scorillion-teams/1.0 (+https://scorillion.io)'}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:   # Wikipedia answers 429 with a Retry-After
            if k == tries - 1: raise
            time.sleep(int(e.headers.get('Retry-After') or 0) or (20 if e.code == 429 else 3) * (k + 1))
        except Exception:
            if k == tries - 1: raise
            time.sleep(3 * (k + 1))


def put(sport, team, name, games, seasons):
    name = (name or '').strip()
    if not name or not seasons: return
    old = OUT[sport][team].get(name)
    if old and (old[1], old[0] or 0) >= (seasons, games or 0): return     # namesakes on one team: keep the longer stint
    OUT[sport][team][name] = [games, seasons]


NBA = ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls', 'Cleveland Cavaliers', 'Dallas Mavericks',
       'Denver Nuggets', 'Detroit Pistons', 'Golden State Warriors', 'Houston Rockets', 'Indiana Pacers', 'Los Angeles Clippers',
       'Los Angeles Lakers', 'Memphis Grizzlies', 'Miami Heat', 'Milwaukee Bucks', 'Minnesota Timberwolves', 'New Orleans Pelicans',
       'New York Knicks', 'Oklahoma City Thunder', 'Orlando Magic', 'Philadelphia 76ers', 'Phoenix Suns', 'Portland Trail Blazers',
       'Sacramento Kings', 'San Antonio Spurs', 'Toronto Raptors', 'Utah Jazz', 'Washington Wizards']


def basketball():
    for team in NBA:
        cache = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'scorillion-rosters', team + '.txt')   # reruns skip pages already fetched
        if os.path.exists(cache): t = open(cache).read()
        else:
            d = get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='parse', page=team + ' all-time roster', prop='wikitext', format='json', formatversion=2, redirects=1)))
            t = d.get('parse', {}).get('wikitext', '')
            if t: os.makedirs(os.path.dirname(cache), exist_ok=True); open(cache, 'w').write(t); time.sleep(4)
        n = 0
        for row in t.split('\n|-'):
            m = re.search(r'\{\{sortname\|([^|}]*)\|([^|}]*)', row)
            if not m: continue
            name = (m.group(1) + ' ' + m.group(2)).strip()
            cells = [c.strip() for c in row.split('||')]
            yi = next((i for i, c in enumerate(cells) if 'nbay' in c or 'baay' in c), None)
            if yi is None: continue
            def num(c): c = re.sub(r'<[^>]*>|\{\{[^}]*\}\}|align="?\w+"?\|', '', c).replace(',', '').strip(); return int(c) if c.isdigit() else None
            seasons = num(cells[yi - 1]) if yi >= 1 else None
            games = num(cells[yi + 1]) if yi + 1 < len(cells) else None
            if not seasons: seasons = max(1, round((games or 0) / 82 + .49))
            put('basketball', team, name, games, seasons); n += 1
        print('  ', team, n, flush=True)


def baseball():
    core = os.path.join(DATA, 'lahman', 'baseballdatabank-2021.2', 'core')
    people = {r['playerID']: (r['nameFirst'] + ' ' + r['nameLast']).strip() for r in csv.DictReader(open(os.path.join(core, 'People.csv'), encoding='utf-8', errors='replace'))}
    fr = {(r['yearID'], r['teamID']): r['franchID'] for r in csv.DictReader(open(os.path.join(core, 'Teams.csv')))}
    fname = {r['franchID']: r['franchName'] for r in csv.DictReader(open(os.path.join(core, 'TeamsFranchises.csv')))}
    g = collections.defaultdict(lambda: [0, set()])        # (player name, franchise name) -> [games, years]
    for r in csv.DictReader(open(os.path.join(core, 'Appearances.csv'))):
        f = fr.get((r['yearID'], r['teamID']))
        if not f: continue
        x = g[(people.get(r['playerID'], r['playerID']), fname.get(f, f))]; x[0] += int(r['G_all'] or 0); x[1].add(r['yearID'])
    # 2021-now: MLB Stats API, one request per team-season and group
    teams = get('https://statsapi.mlb.com/api/v1/teams?sportId=1')['teams']
    alias = {'Oakland Athletics': 'Athletics', 'Cleveland Indians': 'Cleveland Guardians', 'Los Angeles Angels of Anaheim': 'Los Angeles Angels'}
    for yr in range(2021, datetime.date.today().year + 1):
        per = collections.defaultdict(lambda: collections.Counter())
        for tm in teams:
            for grp in ('hitting', 'pitching'):
                d = get(f'https://statsapi.mlb.com/api/v1/stats?stats=season&group={grp}&season={yr}&playerPool=ALL&sportId=1&teamId={tm["id"]}&limit=500')
                for s in (d['stats'][0]['splits'] if d.get('stats') else []):
                    k = (s['player']['fullName'], tm['name'])
                    per[k][grp] = max(per[k][grp], s['stat'].get('gamesPlayed') or s['stat'].get('gamesPitched') or 0)
        for (nm, tn), c in per.items():
            x = g[(nm, tn)]; x[0] += max(c.values()); x[1].add(str(yr))
    # Lahman franchise names -> today's names (Brooklyn Dodgers -> Los Angeles Dodgers), by the franchise's latest team name
    latest = {}
    for r in csv.DictReader(open(os.path.join(core, 'Teams.csv'))):
        if int(r['yearID']) >= latest.get(r['franchID'], (0, ''))[0]: latest[r['franchID']] = (int(r['yearID']), r['name'])
    to_now = {fname.get(f, f): alias.get(n, n) for f, (y, n) in latest.items()}
    tot = collections.defaultdict(lambda: [0, set()])          # merge a franchise's old and new names before saving
    for (nm, tn), (games, yrs) in g.items():
        x = tot[(nm, alias.get(to_now.get(tn, tn), to_now.get(tn, tn)))]; x[0] += games; x[1] |= yrs
    for (nm, tn), (games, yrs) in tot.items():
        put('baseball', tn, nm, games, len(yrs))


def hockey():
    fr = get('https://api.nhle.com/stats/rest/en/franchise?limit=100')['data']
    for f in fr:
        for kind, field in (('skater', 'skaterFullName'), ('goalie', 'goalieFullName')):
            start = 0
            while True:
                q = urllib.parse.quote(f'gameTypeId=2 and franchiseId={f["id"]} and seasonId<=20302031 and seasonId>=19171918')
                d = get(f'https://api.nhle.com/stats/rest/en/{kind}/summary?isAggregate=true&isGame=false&start={start}&limit=100&sort=playerId&cayenneExp={q}')
                rows = d.get('data', [])
                for r in rows:
                    gp = r.get('gamesPlayed') or 0
                    put('hockey', f['fullName'], r.get(field), gp, max(1, round(gp / 82 + .49)))
                start += len(rows)
                if not rows or start >= d.get('total', 0): break


def football():
    seasons = json.load(open(os.path.join(DATA, 'nfl_franchise_seasons.json')))
    games = collections.Counter(); first = {}
    alias = {'OAK': 'LV', 'SD': 'LAC', 'STL': 'LA', 'LAR': 'LA'}
    for r in csv.DictReader(open(os.path.join(DATA, 'player_stats.csv'))):
        if r.get('season_type', 'REG') != 'REG': continue
        games[(r['player_display_name'], alias.get(r['recent_team'], r['recent_team']))] += 1
    for team, by_year in seasons.items():
        yrs = collections.defaultdict(set)
        for y, names in by_year.items():
            for n in names: yrs[n].add(int(y))
        for n, ys in yrs.items():
            gm = games.get((n, team)) if min(ys) >= 1999 else None
            put('football', team, n, gm or None, len(ys))


if __name__ == '__main__':
    only = sys.argv[1:] or ['basketball', 'baseball', 'hockey', 'football']
    path = os.path.join(DATA, 'team_stints.json')
    old = json.load(open(path)) if os.path.exists(path) else {}
    for s in only:
        t = time.time(); globals()[s](); print(s, len(OUT[s]), 'teams', sum(len(v) for v in OUT[s].values()), 'stints', round(time.time() - t), 's')
    res = {k: v for k, v in old.items() if k not in OUT} | {k: {t: dict(sorted(p.items())) for t, p in sorted(v.items())} for k, v in OUT.items()}
    res['_built'] = datetime.date.today().isoformat()
    json.dump(res, open(path, 'w'), separators=(',', ':'), ensure_ascii=False)
