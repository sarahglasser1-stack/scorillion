"""Weekly raw-data refresh for Scorillion: python3 build/refresh.py [source ...]

One fetcher per raw file (or file group) listed in REFRESH.md. Each fetcher
returns {filename: bytes} in exactly the format of the file it replaces.
A file is replaced only if the new content is at least 90% of the old size;
if a source fails or is unreachable the old file is kept and the reason is
printed. Nothing is ever invented: every row comes from the source.
Sources: nhl epl mlb nba nfl_feats nflverse lahman awards (default: all).
"""
import collections, csv, io, json, os, re, sys, time, traceback, zipfile
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('SCORILLION_DATA', os.path.join(os.path.dirname(HERE), 'data')) + '/'
S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def get(url, params=None, headers=None, tries=4, timeout=60, **kw):
    for i in range(tries):
        try:
            r = S.get(url, params=params, headers=headers, timeout=timeout, **kw)
            if r.status_code == 200: return r
            if r.status_code in (403, 404): r.raise_for_status()
        except requests.HTTPError: raise
        except requests.RequestException:
            if i == tries - 1: raise
        time.sleep(2 * (i + 1))
    r.raise_for_status(); return r


def getj(url, params=None, **kw): return get(url, params, **kw).json()


def jdump(o):  # compact JSON like the original files (", " / ": " separators, unicode kept)
    return json.dumps(o, ensure_ascii=False).encode()


def season_now():  # first year of the current or most recent season for Oct-June leagues
    t = time.gmtime(); return t.tm_year if t.tm_mon >= 9 else t.tm_year - 1


# ---------- NHL: api.nhle.com stats REST (regular season, 1917-18 to today) ----------
def nhl_rows(rep, cay, sort, game=False, agg=False):
    out, start = [], 0
    while True:
        d = getj('https://api.nhle.com/stats/rest/en/' + rep, dict(isAggregate=str(agg).lower(), isGame=str(game).lower(), start=start, limit=100,
                 sort=json.dumps(sort), cayenneExp=cay))
        out += d['data']; start += 100
        if start >= d['total'] or not d['data']: return out


def fetch_nhl():
    """nhl_all.txt: one line per player, sorted by playerId.
    skater: id|name|pos|GP|G|A|PTS|firstSeason|lastSeason|TEAMS|hatTricks|50-goal season|100-point season|0
    goalie: id|name|G|GP|W|SO|firstSeason|lastSeason|TEAMS|hatTricks|0|0|40-win season
    nhl_teams_2016.json: {team abbrev: [everyone who played for it, 2016-17 to today]}"""
    rs = 'gameTypeId=2 and seasonId>=19171918'
    by_id = [{'property': 'playerId', 'direction': 'ASC'}]
    sk = {r['playerId']: r for r in nhl_rows('skater/summary', rs, by_id, agg=True)}
    gk = {r['playerId']: r for r in nhl_rows('goalie/summary', rs, by_id, agg=True)}
    seasons = collections.defaultdict(list)  # playerId -> [(seasonId, teams, goals, points, wins)]
    last = season_now()
    for y in range(1917, last + 1):
        sid = f'gameTypeId=2 and seasonId={y}{y + 1}'
        for r in nhl_rows('skater/summary', sid, by_id): seasons[r['playerId']].append((r['seasonId'], r['teamAbbrevs'] or '', r['goals'] or 0, r['points'] or 0, 0))
        for r in nhl_rows('goalie/summary', sid, by_id): seasons[r['playerId']].append((r['seasonId'], r['teamAbbrevs'] or '', 0, 0, r['wins'] or 0))
    ht = collections.Counter(r['playerId'] for r in nhl_rows('skater/summary', rs + ' and goals>=3', by_id + [{'property': 'gameDate', 'direction': 'ASC'}], game=True))
    lines, t16 = [], collections.defaultdict(list)
    for pid in sorted(set(sk) | set(gk)):
        ss = sorted(seasons.get(pid, []))
        if not ss: continue
        teams = []
        for s in ss:
            for t in s[1].split(','):
                if t and t not in teams: teams.append(t)
        first, lastyr = str(ss[0][0])[:4], str(ss[-1][0])[:4]
        g50 = int(any(s[2] >= 50 for s in ss)); p100 = int(any(s[3] >= 100 for s in ss)); w40 = int(any(s[4] >= 40 for s in ss))
        if pid in gk and (pid not in sk or gk[pid]['gamesPlayed'] >= sk[pid]['gamesPlayed']):  # mostly a goalie
            r = gk[pid]; name = r['goalieFullName']
            f = [pid, name, 'G', r['gamesPlayed'], r['wins'] or 0, r['shutouts'] or 0, first, lastyr, ','.join(teams), ht[pid], 0, 0, w40]
        else:
            r = sk[pid]; name = r['skaterFullName']
            f = [pid, name, r['positionCode'], r['gamesPlayed'], r['goals'], r['assists'], r['points'], first, lastyr, ','.join(teams), ht[pid], g50, p100, 0]
        lines.append('|'.join(str(x) for x in f))
        for s in ss:
            if s[0] >= 20162017:
                for t in s[1].split(','):
                    if t and name not in t16[t]: t16[t].append(name)
    # nhl_seasons.json: {"2009-10": [everyone who played that regular season]}, 1995-96 through the last finished season
    byseason = collections.defaultdict(set)
    for f in lines:
        f = f.split('|')
        for s in seasons.get(int(f[0]), []):
            y = int(str(s[0])[:4])
            if 1995 <= y < last: byseason[f'{y}-{str(y + 1)[2:]}'].add(f[1])
    # nhl_pim.json: {name: career regular-season penalty minutes} for skaters with 500+
    pim = {r['skaterFullName']: r['penaltyMinutes'] for r in sk.values() if (r.get('penaltyMinutes') or 0) >= 500}
    return {'nhl_all.txt': '\n'.join(lines).encode(), 'nhl_teams_2016.json': jdump(dict(t16)),
            'nhl_seasons.json': jdump({k: sorted(v) for k, v in sorted(byseason.items())}), 'nhl_pim.json': jdump(dict(sorted(pim.items())))}


def fetch_nhl_po():
    """nhl_playoff_ht.json: [[playerId, name, game date]] for every Stanley Cup playoff hat trick, 1917-18 on
    (nhl_all.txt counts regular-season hat tricks only; Sarah, Dec 8: playoffs count everywhere)."""
    r = nhl_rows('skater/summary', 'gameTypeId=3 and seasonId>=19171918 and goals>=3', [{'property': 'gameDate', 'direction': 'ASC'}, {'property': 'playerId', 'direction': 'ASC'}], game=True)
    return {'nhl_playoff_ht.json': jdump([[x['playerId'], x['skaterFullName'], x['gameDate']] for x in r])}


# ---------- Premier League: footballapi.pulselive.com (the premierleague.com data API), 1992-93 to today ----------
PL = 'https://footballapi.pulselive.com/football/'


def pl_page_all(path, params, key=None):
    out, page = [], 0
    while True:
        d = getj(PL + path, dict(params, page=page, pageSize=100))
        blk = d[key] if key else d
        out += blk['content']; page += 1
        if page >= blk['pageInfo']['numPages']: return out


def fetch_epl():
    """epl_all.txt: id|name|apps|goals|firstSeason|lastSeason|club;club|games with 2+ goals|games with 3+ goals
    (own goals excluded; seasons by starting year; players with at least one appearance).
    epl_teams_2016.json: {club: [everyone who appeared for it, 2016-17 to today]}"""
    club = lambda n: n.replace(' & ', ' and ')
    seasons = []
    for c in getj(PL + 'competitions/1/compseasons', dict(page=0, pageSize=100))['content']:
        y = re.search(r'(19|20)\d\d', c['label'])
        if y: seasons.append((int(y.group(0)), int(c['id'])))
    seasons.sort()
    name, apps, goals = {}, collections.Counter(), collections.Counter()
    yrs, clubs, t16 = collections.defaultdict(set), collections.defaultdict(list), collections.defaultdict(list)
    multi = collections.Counter(); hat = collections.Counter()
    for y, cs in seasons:
        for t in pl_page_all('teams', dict(comps=1, compSeasons=cs)):
            for r in pl_page_all('stats/ranked/players/appearances', dict(comps=1, compSeasons=cs, teams=int(t['id'])), 'stats'):
                if not r['value']: continue
                pid = int(r['owner']['id']); name[pid] = r['owner']['name']['display']
                apps[pid] += int(r['value']); yrs[pid].add(y)
                cn = club(t['name'])
                if cn not in clubs[pid]: clubs[pid].append(cn)
                if y >= 2016 and name[pid] not in t16[cn]: t16[cn].append(name[pid])
        for fx in pl_page_all('fixtures', dict(comps=1, compSeasons=cs, statuses='C')):
            g = collections.Counter(int(x['personId']) for x in fx.get('goals') or [] if x.get('type') != 'O' and x.get('personId'))
            for pid, n in g.items():
                goals[pid] += n
                if n >= 2: multi[pid] += 1
                if n >= 3: hat[pid] += 1
    lines = [f'{pid}|{name[pid]}|{apps[pid]}|{goals[pid]}|{min(yrs[pid])}|{max(yrs[pid])}|{";".join(clubs[pid])}|{multi[pid]}|{hat[pid]}'
             for pid in sorted(name)]
    return {'epl_all.txt': '\n'.join(lines).encode(), 'epl_teams_2016.json': jdump(dict(t16)), 'epl_red.json': jdump(epl_red())}


def epl_red():
    """epl_red.json: {name: Premier League red cards, 1992-93 to today} for everyone sent off at least once."""
    out = {}
    for r in pl_page_all('stats/ranked/players/red_card', dict(comps=1), 'stats'):
        if r['value']: out[r['owner']['name']['display']] = out.get(r['owner']['name']['display'], 0) + int(r['value'])
    return dict(sorted(out.items()))


# ---------- MLB: statsapi.mlb.com (MLB Stats API), 2021 to today; Lahman covers 1871-2020 ----------
MLB = 'https://statsapi.mlb.com/api/v1/'


def mlb_stats(group, season, pool):
    return getj(MLB + 'stats', dict(stats='season', group=group, season=season, playerPool=pool, sportId=1, limit=5000))['stats'][0]['splits']


def mlb_hit(s, last='triples'):  # the all-player lists keep a 0 placeholder in the last field, as the original file does
    t = s['stat']; return '|'.join([s['player']['fullName']] + [str(t.get(k, 0)) for k in ('homeRuns', 'stolenBases', 'hits', 'rbi', 'atBats', 'avg', 'doubles')] + [str(t.get(last, 0)) if last else '0'])


def mlb_pit(s):
    t = s['stat']; return '|'.join([s['player']['fullName']] + [str(t.get(k, 0)) for k in ('strikeOuts', 'wins', 'saves', 'inningsPitched', 'era')])


def fetch_mlb():
    """mlb_recent.json: {hitting<Y>: ["name|HR|SB|H|RBI|AB|AVG|2B|3B"], pitching<Y>: ["name|SO|W|SV|IP|ERA"]} for every
    player (playerPool=ALL), 2021 to the latest season, in the API's default order.
    mlb_teams_recent.json: {teams: {team name: [everyone on a full-season roster, 2021 to today]},
    rec: carried over from the existing file}.
    mlb_years_recent.json: {year: [everyone who played that season]}.
    mlb_pos_recent.json: {name: [primary position abbreviations MLB listed, 2021 to now]}."""
    t = time.gmtime(); last = t.tm_year if t.tm_mon >= 4 else t.tm_year - 1
    years = list(range(2021, last + 1))
    rec, yrs, pos = {}, {}, {}
    for y in years:
        rec[f'hitting{y}'] = [mlb_hit(s, None) for s in mlb_stats('hitting', y, 'ALL')]
        rec[f'pitching{y}'] = [mlb_pit(s) for s in mlb_stats('pitching', y, 'ALL')]
        ppl = getj(MLB + 'sports/1/players', dict(season=y))['people']
        yrs[str(y)] = [p['fullName'] for p in ppl]
        for p in ppl:
            ab = p.get('primaryPosition', {}).get('abbreviation')
            if ab and ab not in pos.setdefault(p['fullName'], []): pos[p['fullName']].append(ab)
    teams, tname = {}, {}  # keyed by team id, named by the latest season's team name (Indians -> Guardians)
    for y in years:
        for tm in getj(MLB + 'teams', dict(sportId=1, season=y))['teams']:
            tname[tm['id']] = tm['teamName']
            names = teams.setdefault(tm['id'], set())
            for r in getj(MLB + f'teams/{tm["id"]}/roster', dict(rosterType='fullSeason', season=y)).get('roster', []):
                names.add(r['person']['fullName'])
    teams = {tname[i]: sorted(v) for i, v in teams.items()}  # API team order
    # 'rec' (a leaders list the build does not read) has no reproducible query, so it is carried over unchanged
    q = json.load(open(D + 'mlb_teams_recent.json')).get('rec', {}) if os.path.exists(D + 'mlb_teams_recent.json') else {}
    yrs = {k: yrs[k] for k in sorted(yrs, key=lambda y: (y == '2021', y))}  # original key order: 2022..latest, then 2021
    return {'mlb_recent.json': jdump(rec), 'mlb_teams_recent.json': jdump(dict(teams=teams, rec=q)), 'mlb_years_recent.json': jdump(yrs),
            'mlb_pos_recent.json': jdump(dict(sorted(pos.items())))}


# ---------- NBA + WNBA: stats.nba.com ----------
def fetch_nba():
    """nba.json (keys pi, w, draft, fp, wfp, stat) comes from stats.nba.com endpoints that refuse cloud
    connections. Until it is reachable from the refresh environment, keep the existing file."""
    try:
        get('https://stats.nba.com/stats/playerindex', dict(LeagueID='00', Season='2026-27', Historical=1), tries=1, timeout=30,
            headers={'Referer': 'https://www.nba.com/', 'x-nba-stats-origin': 'stats', 'x-nba-stats-token': 'true'})
    except Exception as e:
        raise RuntimeError(f'stats.nba.com unreachable ({type(e).__name__})')
    raise RuntimeError('stats.nba.com reachable, but the nba.json fetcher is not written yet (needs a run where the host answers)')


# ---------- NFL single-game feats since 2025: ESPN box scores (site.api.espn.com) ----------
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/'
FEATS = ('rush150', 'rec150', 'td3', 'ptd3', 'scrim200', 'rec12', 'rush100', 'rush200', 'rec100', 'rec200', 'pass300', 'pass400', 'ptd4', 'ptd5')


def fetch_nfl_feats():
    """nfl_feats_recent.txt: name|season|week|feat,feat  (regular season and playoffs (week P1-P5), 2025 to this week; nflverse
    player_stats.csv covers 1999-2024). Feats: see FEATS. nfl_season_recent.json: {season: {name: [rush yds, rec yds,
    pass yds, rec TDs]}} regular-season totals from the same box scores."""
    t = time.gmtime(); last = t.tm_year if t.tm_mon >= 9 else t.tm_year - 1
    lines = []; tot = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0, 0]))
    for season in range(2025, last + 1):
        for stype, week in [(2, w) for w in range(1, 19)] + [(3, w) for w in range(1, 6)]:   # playoffs too (Sarah, Dec 8)
            evs = getj(ESPN + 'scoreboard', dict(seasontype=stype, week=week, dates=season)).get('events', [])
            for ev in sorted(evs, key=lambda e: (e['date'], e['id'])):
                if not ev['status']['type'].get('completed'): continue
                st = collections.defaultdict(lambda: collections.Counter()); order = []
                for side in getj(ESPN + 'summary', dict(event=ev['id']))['boxscore'].get('players', []):
                    for cat in side['statistics']:
                        if cat['name'] not in ('passing', 'rushing', 'receiving'): continue
                        for a in cat['athletes']:
                            n = a['athlete']['displayName']
                            if n not in order: order.append(n)
                            v = dict(zip(cat['keys'], a['stats']))
                            num = lambda k: int(v[k]) if re.fullmatch(r'-?\d+', v.get(k, '') or '') else 0
                            if cat['name'] == 'passing': st[n]['ptd'] += num('passingTouchdowns'); st[n]['py'] += num('passingYards')
                            elif cat['name'] == 'rushing': st[n]['ry'] += num('rushingYards'); st[n]['td'] += num('rushingTouchdowns')
                            else: st[n]['cy'] += num('receivingYards'); st[n]['td'] += num('receivingTouchdowns'); st[n]['rec'] += num('receptions'); st[n]['ctd'] += num('receivingTouchdowns')
                for n in order:
                    s = st[n]
                    ok = dict(rush150=s['ry'] >= 150, rec150=s['cy'] >= 150, td3=s['td'] >= 3, ptd3=s['ptd'] >= 3, scrim200=s['ry'] + s['cy'] >= 200, rec12=s['rec'] >= 12,
                              rush100=s['ry'] >= 100, rush200=s['ry'] >= 200, rec100=s['cy'] >= 100, rec200=s['cy'] >= 200,
                              pass300=s['py'] >= 300, pass400=s['py'] >= 400, ptd4=s['ptd'] >= 4, ptd5=s['ptd'] >= 5)
                    if stype == 2: t_ = tot[str(season)][n]; t_[0] += s['ry']; t_[1] += s['cy']; t_[2] += s['py']; t_[3] += s['ctd']
                    fs = [f for f in FEATS if ok[f]]
                    if fs: lines.append(f'{n}|{season}|{week if stype == 2 else "P" + str(week)}|{",".join(fs)}')
    return {'nfl_feats_recent.txt': '\n'.join(lines).encode(), 'nfl_season_recent.json': jdump({y: dict(sorted(v.items())) for y, v in tot.items()})}


# ---------- nflverse releases on GitHub ----------
NFLV = 'https://github.com/nflverse/nflverse-data/releases/download/'


def fetch_nflverse():
    """nfl_players.csv = nflverse players/players.csv; player_stats.csv = nflverse player_stats/player_stats.csv
    (weekly stats 1999-2024; later weeks come from nfl_feats_recent.txt). Both are copied byte for byte."""
    return {'nfl_players.csv': get(NFLV + 'players/players.csv', timeout=300).content,
            'player_stats.csv': get(NFLV + 'player_stats/player_stats.csv', timeout=600).content}


# ---------- Lahman baseball database (Chadwick Bureau baseballdatabank on GitHub) ----------
def fetch_lahman():
    """lahman/baseballdatabank-2021.2/core/*.csv, the release build.py reads (1871-2020; 2021 on comes from the
    MLB Stats API). Re-downloads that pinned release and replaces the CSVs byte for byte."""
    z = zipfile.ZipFile(io.BytesIO(get('https://github.com/chadwickbureau/baseballdatabank/archive/refs/tags/v2021.2.zip', timeout=300).content))
    out = {}
    for n in z.namelist():
        m = re.search(r'/core/([^/]+\.(csv|txt))$', n)
        if m: out['lahman/baseballdatabank-2021.2/core/' + m.group(1)] = z.read(n)
    return out


# ---------- Wikipedia award and champions lists ----------
def fetch_awards():
    """awards.json: 27 hand-assembled lists (title coaches, finals MVPs, MVPs, rookies) from many Wikipedia pages.
    There is no parser that reproduces them exactly, so new winners are added by hand after fact-checking."""
    raise RuntimeError('no automatic fetcher: update awards.json by hand when a new champion, MVP or rookie is named')


# ---------- NBA technicals, flagrants and ejections: ESPN play-by-play, 2002-03 to today ----------
ESPN_NBA = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'


def nba_disc_season(y):
    """{'tech'|'flag'|'eject': {name: count}} for the regular season and playoffs starting in fall of year y."""
    import concurrent.futures as cf, datetime as dt
    days, d = [], dt.date(y, 10, 1)
    while d <= dt.date(y + 1, 6, 30): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
    def evs(day):
        return [e['id'] for e in getj(ESPN_NBA + 'scoreboard', dict(dates=day)).get('events', [])
                if e.get('status', {}).get('type', {}).get('completed') and e.get('season', {}).get('type') in (2, 3)]
    with cf.ThreadPoolExecutor(8) as ex: ids = sorted({i for l in ex.map(evs, days) for i in l})
    def game(eid):
        d = getj(ESPN_NBA + 'summary', dict(event=eid)); nm = {}
        for side in d.get('boxscore', {}).get('players', []):
            for st in side.get('statistics', []):
                for a in st.get('athletes', []):
                    if a.get('athlete', {}).get('displayName'): nm[a['athlete']['id']] = a['athlete']['displayName']
        out = []
        for pl in d.get('plays', []):
            t = pl.get('type', {}).get('text', ''); tl = t.lower(); txt = pl.get('text', '').lower()
            if 'free throw' in tl or tl.startswith('no ') or 'no ejection' in txt: continue
            kind = ('flag' if tl.startswith('flagrant foul') else 'tech' if tl in ('technical foul', 'double technical foul') else
                    'eject' if 'eject' in tl or ' ejected' in txt else None)
            if kind:
                # the fouling player comes first; a flagrant's second participant is the player fouled
                for x in pl.get('participants', [])[:2 if tl == 'double technical foul' else 1]:
                    n = nm.get(x.get('athlete', {}).get('id'))
                    if n: out.append((kind, n))
        return out
    res = {'tech': collections.Counter(), 'flag': collections.Counter(), 'eject': collections.Counter()}
    with cf.ThreadPoolExecutor(8) as ex:
        for out in ex.map(game, ids):
            for k, n in out: res[k][n] += 1
    return {k: dict(sorted(v.items())) for k, v in res.items()} | {'games': len(ids)}


def fetch_nba_disc():
    """nba_disc.json: {season start year: nba_disc_season()}. Earlier seasons are kept; only the
    last two are fetched again, so the weekly refresh stays quick."""
    path = D + 'nba_disc.json'
    old = json.load(open(path)) if os.path.exists(path) else json.load(open(path + '.partial')) if os.path.exists(path + '.partial') else {}
    t = time.gmtime(); cur = t.tm_year if t.tm_mon >= 10 else t.tm_year - 1
    for y in range(2002, cur + 1):
        if str(y) not in old or y >= cur - 1:
            old[str(y)] = nba_disc_season(y); print(f'  [nba_disc] {y}: {old[str(y)]["games"]} games', flush=True)
            with open(path + '.partial', 'w') as fh: json.dump(old, fh)  # resume point if a long first run dies
    return {'nba_disc.json': jdump(dict(sorted(old.items())))}


# ---------- NBA + WNBA playoff (and recent regular-season) game-log feats: ESPN box scores ----------
ESPN_WNBA = 'https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/'


def espn_feats(base, start, end, types):
    """{feat id: sorted names} from every completed ESPN game between two dates whose season type is in types
    (2 regular season, 3 playoffs, 5 play-in). Same thresholds as nba.json 'stat'."""
    import concurrent.futures as cf, datetime as dt
    days, d = [], start
    while d <= end: days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
    def evs(day):
        return [e['id'] for e in getj(base + 'scoreboard', dict(dates=day)).get('events', [])
                if e.get('status', {}).get('type', {}).get('completed') and e.get('season', {}).get('type') in types]
    with cf.ThreadPoolExecutor(8) as ex: ids = sorted({i for l in ex.map(evs, days) for i in l})
    def game(eid):
        out = []
        try: box = getj(base + 'summary', dict(event=eid))
        except requests.HTTPError: return out   # ESPN has no summary for a few games (WNBA 2025 Commissioner's Cup final)
        for side in box.get('boxscore', {}).get('players', []):
            for st in side.get('statistics', []):
                ks = st.get('keys') or []
                for a in st.get('athletes', []):
                    n = a.get('athlete', {}).get('displayName'); s = dict(zip(ks, a.get('stats') or []))
                    if not n or not s: continue
                    def v(k):
                        x = s.get(k, '0') or '0'
                        try: return int(x.split('-')[0])
                        except ValueError: return 0
                    p, r, a_, b, stl = v('points'), v('rebounds'), v('assists'), v('blocks'), v('steals')
                    t3 = v('threePointFieldGoalsMade-threePointFieldGoalsAttempted')
                    f = dict(p35=p >= 35, p40=p >= 40, p50=p >= 50, td=sum(x >= 10 for x in (p, r, a_, b, stl)) >= 3,
                             r20=r >= 20, a12=a_ >= 12, a15=a_ >= 15, t7=t3 >= 7, t8=t3 >= 8, b7=b >= 7, s6=stl >= 6,
                             pr2020=p >= 20 and r >= 20, p30r15=p >= 30 and r >= 15)
                    out += [(k, n) for k, ok in f.items() if ok]
        return out
    res = collections.defaultdict(set)
    with cf.ThreadPoolExecutor(8) as ex:
        for out in ex.map(game, ids):
            for k, n in out: res[k].add(n)
    return {k: sorted(v) for k, v in sorted(res.items())} | {'games': len(ids)}


def fetch_hoops_extra():
    """hoops_extra.json: game-log feats nba.json 'stat' leaves out, keyed 'nba|playoffs|2002' etc.
    nba.json comes from regular-season logs only, so a player whose 40 came in the playoffs (Ayo Dosunmu, 43 in
    April 2026) was missing; it also stops before the current season. ESPN has box scores from 2002 on.
    Seasons already saved are kept; the last two are fetched again."""
    import datetime as dt
    path = D + 'hoops_extra.json'
    old = json.load(open(path)) if os.path.exists(path) else json.load(open(path + '.partial')) if os.path.exists(path + '.partial') else {}
    today = dt.date.today(); cur = season_now()
    jobs = []
    for y in range(2002, cur + 1):
        jobs.append((f'nba|playoffs|{y}', ESPN_NBA, dt.date(y + 1, 4, 8), dt.date(y + 1, 6, 30), (3, 5), y))
        jobs.append((f'wnba|playoffs|{y}', ESPN_WNBA, dt.date(y, 8, 10), dt.date(y, 10, 31), (3,), y))
    for y in range(cur - 1, cur + 1):
        jobs.append((f'nba|regular|{y}', ESPN_NBA, dt.date(y, 10, 1), dt.date(y + 1, 4, 20), (2,), y))
        jobs.append((f'wnba|regular|{y}', ESPN_WNBA, dt.date(y, 5, 1), dt.date(y, 9, 30), (2,), y))
    for k, base, a, b, types, y in jobs:
        if a > today or (k in old and y < cur - 1): continue
        old[k] = espn_feats(base, a, min(b, today), types); print(f'  [hoops_extra] {k}: {old[k]["games"]} games', flush=True)
        with open(path + '.partial', 'w') as fh: json.dump(old, fh)
    if os.path.exists(path + '.partial'): os.remove(path + '.partial')
    return {'hoops_extra.json': jdump(dict(sorted(old.items())))}


def fetch_nba_rosters10():
    """nba_teams_2010.json: {current team name: [everyone who played for that franchise, 2010-11 through 2015-16,
    regular season or playoffs]}, from ESPN box scores (a player listed as DNP doesn't count). nba_teams_2016.json
    covers 2016-17 on; Sarah (Dec 7-8) wants NBA team prompts to run "since the 2010-11 season"."""
    import concurrent.futures as cf, datetime as dt
    cur = {t['team']['id']: t['team']['displayName'] for t in getj(ESPN_NBA + 'teams')['sports'][0]['leagues'][0]['teams']}
    days = []
    for y in range(2010, 2016):
        d = dt.date(y, 10, 20)
        while d <= dt.date(y + 1, 6, 25): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
    def evs(day):
        return [e['id'] for e in getj(ESPN_NBA + 'scoreboard', dict(dates=day)).get('events', [])
                if e.get('status', {}).get('type', {}).get('completed') and e.get('season', {}).get('type') in (2, 3)]
    with cf.ThreadPoolExecutor(8) as ex: ids = sorted({i for l in ex.map(evs, days) for i in l})
    def game(eid):
        try: box = getj(ESPN_NBA + 'summary', dict(event=eid))
        except requests.HTTPError: return []
        out = []
        for side in box.get('boxscore', {}).get('players', []):
            tm = cur.get(side.get('team', {}).get('id'))
            for st in side.get('statistics', [])[:1]:
                for a in st.get('athletes', []):
                    n = a.get('athlete', {}).get('displayName')
                    if tm and n and not a.get('didNotPlay'): out.append((tm, n))
        return out
    res = collections.defaultdict(set)
    with cf.ThreadPoolExecutor(8) as ex:
        for out in ex.map(game, ids):
            for tm, n in out: res[tm].add(n)
    print(f'  [nba_rosters10] {len(ids)} games', flush=True)
    return {'nba_teams_2010.json': jdump({k: sorted(v) for k, v in sorted(res.items())})}


def fetch_rosters10():
    """2010-11 to 2015-16 team rosters for the other "since 2010" team prompts (Sarah, Dec 7-8: since 2016 is too few
    for every sport). Only those six seasons; 2016 on stays in the *_teams_2016.json files.
    nhl_teams_2010.json: {team abbrev: [players]} (NHL stats API, regular season, skaters and goalies);
    epl_teams_2010.json: {club: [players with an appearance]} (Premier League API);
    wnba_teams_2010.json: {current team name: [players]} (ESPN box scores, 2010-2015, regular season or playoffs)."""
    import concurrent.futures as cf, datetime as dt
    out = {}
    nhl = collections.defaultdict(set)
    for y in range(2010, 2016):
        sid = f'gameTypeId=2 and seasonId={y}{y + 1}'
        for rep, nm in (('skater/summary', 'skaterFullName'), ('goalie/summary', 'goalieFullName')):
            for r in nhl_rows(rep, sid, [{'property': 'playerId', 'direction': 'ASC'}]):
                for t in (r.get('teamAbbrevs') or '').split(','):
                    if t: nhl[t.strip()].add(r[nm])
    out['nhl_teams_2010.json'] = jdump({k: sorted(v) for k, v in sorted(nhl.items())})
    club = lambda n: n.replace(' & ', ' and ')
    epl = collections.defaultdict(set)
    for c in getj(PL + 'competitions/1/compseasons', dict(page=0, pageSize=100))['content']:
        y = re.search(r'(19|20)\d\d', c['label'])
        if not y or not 2010 <= int(y.group(0)) <= 2015: continue
        for t in pl_page_all('teams', dict(comps=1, compSeasons=int(c['id']))):
            for r in pl_page_all('stats/ranked/players/appearances', dict(comps=1, compSeasons=int(c['id']), teams=int(t['id'])), 'stats'):
                if r['value']: epl[club(t['name'])].add(r['owner']['name']['display'])
    out['epl_teams_2010.json'] = jdump({k: sorted(v) for k, v in sorted(epl.items())})
    cur = {t['team']['id']: t['team']['displayName'] for t in getj(ESPN_WNBA + 'teams')['sports'][0]['leagues'][0]['teams']}
    days = []
    for y in range(2010, 2016):
        d = dt.date(y, 5, 1)
        while d <= dt.date(y, 10, 31): days.append(d.strftime('%Y%m%d')); d += dt.timedelta(days=1)
    def evs(day):
        return [e['id'] for e in getj(ESPN_WNBA + 'scoreboard', dict(dates=day)).get('events', [])
                if e.get('status', {}).get('type', {}).get('completed') and e.get('season', {}).get('type') in (2, 3)]
    with cf.ThreadPoolExecutor(8) as ex: ids = sorted({i for l in ex.map(evs, days) for i in l})
    def game(eid):
        try: box = getj(ESPN_WNBA + 'summary', dict(event=eid))
        except requests.HTTPError: return []
        res = []
        for side in box.get('boxscore', {}).get('players', []):
            tm = cur.get(side.get('team', {}).get('id')) or side.get('team', {}).get('displayName')   # Sun: not in ESPN's current list
            for st in side.get('statistics', [])[:1]:
                for a in st.get('athletes', []):
                    n = a.get('athlete', {}).get('displayName')
                    if tm and n and not a.get('didNotPlay'): res.append((tm, n))
        return res
    w = collections.defaultdict(set)
    with cf.ThreadPoolExecutor(8) as ex:
        for res in ex.map(game, ids):
            for tm, n in res: w[tm].add(n)
    print(f'  [rosters10] WNBA {len(ids)} games', flush=True)
    out['wnba_teams_2010.json'] = jdump({k: sorted(v) for k, v in sorted(w.items())})
    return out


# ---------- NFL penalties and ejections: nflverse play-by-play, 1999 to this week ----------
def fetch_nfl_pen():
    """nfl_pen.json: {season: {penalty type: {gsis_id: count}, 'Ejected': {gsis_id: count}}}, regular season and
    playoffs. Earlier seasons are kept; only the last two are fetched again."""
    import gzip
    path = D + 'nfl_pen.json'
    old = json.load(open(path)) if os.path.exists(path) else {}
    t = time.gmtime(); cur = t.tm_year if t.tm_mon >= 9 else t.tm_year - 1
    for y in range(1999, cur + 1):
        if str(y) in old and y < cur - 1: continue
        raw = gzip.decompress(get(NFLV + f'pbp/play_by_play_{y}.csv.gz', timeout=600).content).decode()
        out = collections.defaultdict(collections.Counter)
        for r in csv.DictReader(io.StringIO(raw)):
            pid = r.get('penalty_player_id') or ''
            if r.get('penalty') == '1' and pid and r.get('penalty_type'): out[r['penalty_type']][pid] += 1
            if 'eject' in (r.get('desc') or '').lower() and pid: out['Ejected'][pid] += 1
        old[str(y)] = {k: dict(sorted(v.items())) for k, v in sorted(out.items())}; print(f'  [nfl_pen] {y}', flush=True)
    return {'nfl_pen.json': jdump(dict(sorted(old.items())))}


def fetch_nfl_pos():
    """nfl_pos.json: {gsis_id: [every position and depth-chart position nflverse seasonal rosters list, 1974 on]}.
    players.csv keeps one position per player, so a 3-4 outside linebacker it calls a DE (Ryan Kerrigan,
    Za'Darius Smith) would miss "Name an NFL linebacker". Position prompts accept any position a player was listed at."""
    t = time.gmtime(); cur = t.tm_year if t.tm_mon >= 9 else t.tm_year - 1
    pos = collections.defaultdict(set)
    for y in range(1974, cur + 1):
        for r in csv.DictReader(io.StringIO(get(NFLV + f'rosters/roster_{y}.csv', timeout=300).text)):
            if r.get('gsis_id'):
                for k in ('position', 'depth_chart_position'):
                    if r.get(k): pos[r['gsis_id']].add(r[k])
    return {'nfl_pos.json': jdump({k: sorted(v) for k, v in sorted(pos.items())})}


def fetch_nfl_def():
    """nfl_def.json: {season: {gsis_id: [sacks, interceptions, defensive TDs, best sacks in a game, best INTs in a game]}},
    regular season. nflverse player_stats_def.csv covers 1999-2024; stats_player_week_YYYY.csv covers 2025 on.
    'names': {gsis_id: display name} for ids nflverse players.csv may not know yet.
    nfl_off_recent.json: {season: {name: [position, pass TDs, rush TDs, rec TDs]}}, regular season 2025 on
    (player_stats.csv has 1999-2024), for the broad-prompt variations (QB who ran for a TD...)."""
    t = time.gmtime(); cur = t.tm_year if t.tm_mon >= 9 else t.tm_year - 1
    srcs = [get(NFLV + 'player_stats/player_stats_def.csv', timeout=600).text]
    for y in range(2025, cur + 1):
        srcs.append(get(NFLV + f'stats_player/stats_player_week_{y}.csv', timeout=600).text)
    out = collections.defaultdict(dict); names = {}; off = collections.defaultdict(dict)
    for raw in srcs[1:]:
        for r in csv.DictReader(io.StringIO(raw)):
            if r.get('season_type') != 'REG': continue
            f = lambda k: int(float(r.get(k) or 0)); t = (f('passing_tds'), f('rushing_tds'), f('receiving_tds'))
            if not any(t): continue
            v = off[r['season']].setdefault(r['player_display_name'], [r['position'], 0, 0, 0])
            for i in range(3): v[i + 1] += t[i]
    post = {}   # playoff games (Sarah, Dec 8): {gsis_id: [best sacks in a game, best INTs in a game, defensive TDs]}
    for raw in srcs:
        for r in csv.DictReader(io.StringIO(raw)):
            if not r.get('player_id'): continue
            f = lambda k: float(r.get(k) or 0)
            sk, it, td = f('def_sacks'), f('def_interceptions'), f('def_tds')
            if not (sk or it or td): continue
            pid = r['player_id']; names[pid] = r['player_display_name']
            if r.get('season_type') == 'POST':
                p_ = post.setdefault(pid, [0, 0, 0]); p_[0] = max(p_[0], sk); p_[1] = max(p_[1], it); p_[2] += td
                continue
            if r.get('season_type') != 'REG': continue
            v = out[r['season']].setdefault(pid, [0, 0, 0, 0, 0])
            v[0] += sk; v[1] += it; v[2] += td; v[3] = max(v[3], sk); v[4] = max(v[4], it)
    seasons = {y: {k: [round(x, 1) if x % 1 else int(x) for x in v] for k, v in sorted(d.items())} for y, d in sorted(out.items())}
    post = {k: [round(x, 1) if x % 1 else int(x) for x in v] for k, v in sorted(post.items())}
    return {'nfl_def.json': jdump(dict(seasons=seasons, names=dict(sorted(names.items())), post=post)),
            'nfl_off_recent.json': jdump({y: dict(sorted(v.items())) for y, v in sorted(off.items())})}


def fetch_epl_info():
    """epl_info.json: {player id: [nationality, position G/D/M/F]} for everyone in epl_all.txt, from the same
    Premier League appearance pages (nationality as the Premier League lists it)."""
    from concurrent.futures import ThreadPoolExecutor
    seasons = [int(c['id']) for c in getj(PL + 'competitions/1/compseasons', dict(page=0, pageSize=100))['content'] if re.search(r'(19|20)\d\d', c['label'])]
    jobs = [(cs, int(t['id'])) for cs in seasons for t in pl_page_all('teams', dict(comps=1, compSeasons=cs))]
    info = {}
    def one(job):
        cs, tm = job
        return [(int(r['owner']['id']), (r['owner'].get('nationalTeam') or {}).get('country', ''), (r['owner'].get('info') or {}).get('position', ''))
                for r in pl_page_all('stats/ranked/players/appearances', dict(comps=1, compSeasons=cs, teams=tm), 'stats') if r['value']]
    with ThreadPoolExecutor(8) as ex:
        for rows in ex.map(one, jobs):
            for pid, nat, pos in rows:
                old = info.get(str(pid), ['', ''])
                info[str(pid)] = [nat or old[0], pos or old[1]]
    return {'epl_info.json': jdump(dict(sorted(info.items(), key=lambda kv: int(kv[0]))))}


def fetch_nba_feats_espn():
    """data/nba_feats_espn.json (NBA single-game feats from real box scores, PR 206 + Dec 14): adds this season's new
    feat names from ESPN box scores (build/espn_nba_feats.py). Append-only: past seasons come from the full summarize run
    (raw files in the project's hoops-feats folder)."""
    import tempfile, subprocess, importlib.util
    path = D + 'nba_feats_espn.json'
    if not os.path.exists(path): raise RuntimeError('nba_feats_espn.json missing')
    tmp = tempfile.mkdtemp(); y = season_now() + 1
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_nba_feats.py'), 'fetch', str(y), str(y), tmp], check=True)
    spec = importlib.util.spec_from_file_location('enf', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_nba_feats.py'))
    enf = importlib.util.module_from_spec(spec); spec.loader.exec_module(enf)
    cur = json.load(open(os.path.join(tmp, f'nba_{y}.json')))
    out = json.load(open(path))
    for n, eid, p_, r_, a_, b_, s_, t_ in cur['lines']:
        for k, ok in enf.TH.items():
            if ok(p_, r_, a_, b_, s_, t_) and n not in out[k]: out[k] = sorted(out[k] + [n])
    return {'nba_feats_espn.json': json.dumps(out, ensure_ascii=False, indent=0).encode()}


def fetch_nba_career():
    """data/nba_career_ppg.json: ESPN career ppg for current NBA players (NBA.com's index shows their current season)."""
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_nba_career.py')], check=True)
    return {'nba_career_ppg.json': open(D + 'nba_career_ppg.json', 'rb').read()}


def fetch_nba_weights():
    """data/nba_weights_espn.json: current NBA rosters' listed weights (ESPN), for hn_w250 (Sarah, Dec 16)."""
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_nba_weights.py')], check=True)
    return {'nba_weights_espn.json': open(D + 'nba_weights_espn.json', 'rb').read()}


FETCHERS = dict(nhl=fetch_nhl, nhl_po=fetch_nhl_po, epl=fetch_epl, mlb=fetch_mlb, nba=fetch_nba, nfl_feats=fetch_nfl_feats, nba_disc=fetch_nba_disc, hoops_extra=fetch_hoops_extra, nba_rosters10=fetch_nba_rosters10, rosters10=fetch_rosters10, nfl_pen=fetch_nfl_pen, nfl_def=fetch_nfl_def, nfl_pos=fetch_nfl_pos, epl_info=fetch_epl_info,
                nflverse=fetch_nflverse, lahman=fetch_lahman, awards=fetch_awards,
                nba_feats_espn=fetch_nba_feats_espn, nba_career=fetch_nba_career, nba_weights=fetch_nba_weights)


def save(name, data):
    path = D + name; old = os.path.getsize(path) if os.path.exists(path) else 0
    if len(data) < 0.9 * old:
        return f'kept old {name}: new is {len(data)} bytes vs {old} (under 90%)'
    if os.path.exists(path) and open(path, 'rb').read() == data:
        return f'{name}: unchanged'
    tmp = path + '.tmp'
    open(tmp, 'wb').write(data); os.replace(tmp, path)
    return f'{name}: updated ({old} -> {len(data)} bytes)'


def main(names):
    ok = True
    for n in names or FETCHERS:
        t = time.time()
        try:
            files = FETCHERS[n]()
        except Exception as e:
            ok = False
            print(f'[{n}] FAILED, old files kept: {e}'.strip())
            if not isinstance(e, (RuntimeError, requests.RequestException)): traceback.print_exc()
            continue
        for fn, data in files.items(): print(f'[{n}] ' + save(fn, data))
        print(f'[{n}] done in {time.time() - t:.0f}s')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
