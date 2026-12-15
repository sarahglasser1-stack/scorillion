"""Career length for every player we can source: python3 build/career.py  ->  data/career.json

Why (Sarah, Dec 14): a player on X guessed O'Koyea Dickson (7 MLB games, 7 at-bats) and asked how anything could be
rarer. Fame (Wikipedia reads) already ranks him deep, but how long someone actually played is a fact fans feel:
a cup-of-coffee player with a handful of games should read as deeper than a 10-year journeyman with the same reads.
build.py blends this in (see "career length" there) and nightly.py shows it next to the 100 candidates.

Output: {"<sport group>": {"<name>": [games or null, seasons, first year, last year]}}, regular season only.
(hockey has no first year, and last year is only set for players on an NHL roster in the last two seasons.)
Active players (last season 2025 or later) are NOT made deeper by a short career in build.py: a rookie star isn't obscure.
Sources (all real databases, see build/sources.json "_career"):
  baseball  Lahman Appearances (G_all, through 2020, data/lahman) + MLB Stats API season stats 2021-now (statsapi.mlb.com),
            games = max(hitting games, pitching games) per season
  hockey    NHL Stats API career totals, skaters + goalies (api.nhle.com/stats/rest/en/{skater,goalie}/summary, isAggregate)
  football  nflverse players.csv (data/nfl_players.csv): rookie_season..last_season; games from nflverse weekly
            player_stats (data/player_stats.csv, 1999+) where the player has a stat line
  basketball NBA.com / WNBA.com player index (data/nba.json pi + w): first..last season (games not reachable from the cloud)
A name shared by two players keeps the LONGER career, so a namesake never makes a known player look obscure.
"""
import collections, csv, datetime, json, os, sys, time, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, 'data')
csv.field_size_limit(10 ** 8)


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scorillion-career/1.0 (+https://scorillion.io)'}), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(3 * (k + 1))


OUT = collections.defaultdict(dict)
ACTIVE_YEAR = datetime.date.today().year   # stands in for the last season of NHL players on a recent roster


def put(g, name, games, seasons, y0, y1):
    name = (name or '').strip()
    if not name or not seasons: return
    old = OUT[g].get(name)
    if old and (old[1], old[0] or 0) >= (seasons, games or 0): return   # namesakes: keep the longer career
    OUT[g][name] = [games, seasons, y0, y1]


def baseball():
    core = os.path.join(DATA, 'lahman', 'baseballdatabank-2021.2', 'core')
    people = {r['playerID']: (r['nameFirst'] + ' ' + r['nameLast']).strip() for r in csv.DictReader(open(os.path.join(core, 'People.csv'), encoding='utf-8', errors='replace'))}
    by = collections.defaultdict(dict)      # name -> {year: games}; Lahman ids keep namesakes apart until the merge below
    pid_years = collections.defaultdict(lambda: collections.Counter())
    for r in csv.DictReader(open(os.path.join(core, 'Appearances.csv'))):
        pid_years[r['playerID']][int(r['yearID'])] += int(r['G_all'] or 0)
    names_l = {}
    for pid, ys in pid_years.items():
        names_l[pid] = people.get(pid, pid)
    # 2021-now from the MLB Stats API, by MLB person id
    recent = collections.defaultdict(lambda: collections.Counter()); rname = {}
    this = datetime.date.today().year
    for yr in range(2021, this + 1):
        for grp in ('hitting', 'pitching'):
            off = 0
            while True:
                d = get(f'https://statsapi.mlb.com/api/v1/stats?stats=season&group={grp}&season={yr}&playerPool=ALL&sportId=1&limit=1000&offset={off}')
                sp = d['stats'][0]['splits'] if d.get('stats') else []
                for s in sp:
                    p = s['player']; g = s['stat'].get('gamesPlayed') or s['stat'].get('gamesPitched') or 0
                    recent[p['id']][yr] = max(recent[p['id']][yr], g); rname[p['id']] = p['fullName']
                off += len(sp)
                if not sp or off >= d['stats'][0].get('totalSplits', 0): break
    # join recent ids to Lahman ids by name + continuity (a Lahman player whose name matches and who played 2019-20, or no Lahman match)
    lahman_by_name = collections.defaultdict(list)
    for pid, nm in names_l.items(): lahman_by_name[nm].append(pid)
    merged = {}
    for pid, ys in pid_years.items(): merged['L' + pid] = (names_l[pid], collections.Counter(ys))
    for mid, ys in recent.items():
        nm = rname[mid]
        cands = [p for p in lahman_by_name.get(nm, []) if max(pid_years[p]) >= 2015]
        if len(cands) == 1: merged['L' + cands[0]][1].update(ys)
        else: merged['M%d' % mid] = (nm, collections.Counter(ys))
    for nm, ys in merged.values():
        put('baseball', nm, sum(ys.values()), len(ys), min(ys), max(ys))


def hockey():
    ns = json.load(open(os.path.join(DATA, 'nhl_seasons.json')))
    recent = set().union(*(ns[k] for k in sorted(ns)[-2:]))        # NHL.com rosters of the last two seasons
    for kind, field in (('skater', 'skaterFullName'), ('goalie', 'goalieFullName')):
        start = 0
        while True:
            q = urllib.parse.quote('gameTypeId=2 and seasonId<=20302031 and seasonId>=19171918')
            d = get(f'https://api.nhle.com/stats/rest/en/{kind}/summary?isAggregate=true&isGame=false&start={start}&limit=100&sort=playerId&cayenneExp={q}')
            rows = d.get('data', [])
            for r in rows:
                gp = r.get('gamesPlayed') or 0
                put('hockey', r.get(field), gp, max(1, round(gp / 82 + .49)), None, ACTIVE_YEAR if r.get(field) in recent else None)   # seasons ~ games/82 (no per-season split in the aggregate)
            start += len(rows)
            if not rows or start >= d.get('total', 0): break


def football():
    games = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(DATA, 'player_stats.csv'))):
        if r.get('season_type', 'REG') == 'REG': games[r['player_id']].add((r['season'], r['week']))
    for r in csv.DictReader(open(os.path.join(DATA, 'nfl_players.csv'))):
        try: y0, y1 = int(r['rookie_season'] or 0), int(r['last_season'] or 0)
        except ValueError: continue
        if not y0 or not y1: continue
        g = len(games.get(r['gsis_id'], ())) or None
        if g is not None and y0 < 1999: g = None            # stat lines only cover 1999+
        put('football', r['display_name'], g, y1 - y0 + 1, y0, y1)


def basketball():
    nba = json.load(open(os.path.join(DATA, 'nba.json')))
    for key_ in ('pi', 'w'):
        for line in nba[key_].split('\n'):
            f = line.split('|')
            if len(f) < 11: continue
            try: y0, y1 = int(f[9]), int(f[10])
            except ValueError: continue
            put('basketball', (f[0] + ' ' + f[1]).strip(), None, y1 - y0 + 1, y0, y1)


if __name__ == '__main__':
    only = sys.argv[1:] or ['baseball', 'hockey', 'football', 'basketball']
    path = os.path.join(DATA, 'career.json')
    old = json.load(open(path)) if os.path.exists(path) else {}
    for s in only:
        t = time.time(); globals()[s](); print(s, len(OUT[s]), 'players', round(time.time() - t), 's')
    res = {k: v for k, v in old.items() if k not in OUT} | {k: dict(sorted(v.items())) for k, v in OUT.items()}
    res['_built'] = datetime.date.today().isoformat()
    json.dump(res, open(path, 'w'), separators=(',', ':'), ensure_ascii=False)
