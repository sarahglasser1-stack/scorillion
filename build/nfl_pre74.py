"""NFL players 1920-1973 in nflverse players.csv form, so every "NFL player" question can go all time.
Sarah, Dec 18 (card: "Yes, all time from 1920"): nflverse players.csv starts in 1974 and has no draft data before then
(Terry Bradshaw, Joe Namath and Franco Harris showed up as "undrafted").

Sources:
  - nflverse seasonal rosters 1920-1973 (rosters/roster_<year>.csv): name, birth date, listed position group
    (QB RB WR TE OL DL LB DB K P), height, weight, team, every season he was listed active or traded mid-season.
  - Wikipedia NFL drafts 1936-1973 + AFL drafts 1960-1966 (build/wiki_nfl_drafts.py -> data/nfl_drafts_wiki.json):
    draft year, round, pick, team, college. Joined on the name when the draft year is 0-6 seasons before his first
    season (closest year wins; Jim Brown = 1957 Browns, not the 1956 UCLA guard).
Writes data/nfl_players_pre74.csv: one row per player not already in players.csv (id 'pre74-<n>'), plus 'fix' rows
for players.csv veterans whose rookie_season was cut to 1974 (real first season, draft). build/nfl_rows.py merges them.
  python3 build/nfl_pre74.py [roster dir]"""
import collections, csv, io, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
NFLV = 'https://github.com/nflverse/nflverse-data/releases/download/'
GROUP = {'QB': 'QB', 'RB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OL': 'OL', 'DL': 'DL', 'LB': 'LB', 'DB': 'DB', 'K': 'SPEC', 'P': 'SPEC'}
def key(n): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower().replace(' jr.', '').replace(' sr.', ''))

def roster(y):
    if len(sys.argv) > 1: return list(csv.DictReader(open(f'{sys.argv[1]}/r{y}.csv', encoding='utf-8')))
    from wiki_cities import curl
    return list(csv.DictReader(io.StringIO(curl(NFLV + f'rosters/roster_{y}.csv'))))

P = {}   # (name, birth) -> info
for y in range(1920, 1974):
    for r in roster(y):
        if r['status'] in ('RES', 'PUP', 'RET', 'NWT') or not r['full_name'].strip() or not re.match(r'[A-Za-z]', r['full_name'].strip()): continue
        if len(r['full_name'].split()) < 2: continue   # surname only ("? Ward", "Stewart")
        k = (r['full_name'].strip(), r['birth_date'] or '')
        p = P.setdefault(k, dict(first=r['first_name'], last=r['last_name'], seasons=set(), pos=collections.Counter(), team='', ht='', wt=''))
        p['seasons'].add(y); p['team'] = r['team']
        if r['position']: p['pos'][r['position']] += 1
        if r['height']: p['ht'] = r['height']
        if r['weight']: p['wt'] = r['weight']

drafts = collections.defaultdict(list)
DW = json.load(open(D + 'nfl_drafts_wiki.json'))
teams = collections.defaultdict(set)
for row in DW: teams[(row[0], row[1])].add(row[4])
for row in DW:   # tables without a Round column: round from the overall pick and the number of teams drafting
    if not str(row[2]).isdigit() and str(row[3]).isdigit() and teams[(row[0], row[1])]:
        row[2] = str((int(row[3]) - 1) // len(teams[(row[0], row[1])]) + 1)
    drafts[key(row[5])].append(row)
# drafting team -> today's franchise code, as players.csv draft_team (defunct teams: Yanks, Dodgers, 1947-50 Colts -> '')
CODE = {'Rams': 'LA', 'Bengals': 'CIN', 'Patriots': 'NE', 'Steelers': 'PIT', 'Pirates': 'PIT', 'Packers': 'GB', 'Cowboys': 'DAL', 'Bills': 'BUF',
        '49ers': 'SF', 'Dolphins': 'MIA', 'Jets': 'NYJ', 'Titans': 'NYJ', 'Vikings': 'MIN', 'Chargers': 'LAC', 'Falcons': 'ATL', 'Chiefs': 'KC',
        'Texans': 'KC', 'Giants': 'NYG', 'Lions': 'DET', 'Eagles': 'PHI', 'Bears': 'CHI', 'Raiders': 'LV', 'Broncos': 'DEN', 'Browns': 'CLE',
        'Saints': 'NO', 'Redskins': 'WAS', 'Colts': 'IND', 'Cardinals': 'ARI', 'Oilers': 'TEN'}
def team_code(t, y):
    nick = (t or '').split()[-1] if t else ''
    if nick == 'Colts' and y < 1953: return ''
    return CODE.get(nick, '')
def draft_of(name, first):
    c = [r for r in drafts.get(key(name), []) if first - 6 <= r[0] <= first]
    if not c: return None
    return min(c, key=lambda r: (first - r[0], r[1] != 'NFL'))

AFL = {'BOS', 'BUF', 'DEN', 'TEX', 'HOU', 'LAC', 'CHR', 'SD', 'NYT', 'OAK', 'KC', 'NYJ', 'MIA', 'CIN'}
LASTI = collections.defaultdict(set)   # last name -> draft years: Bill/William, Red/Bill Conkright forms
for row in DW:
    t = row[5].split()
    if len(t) >= 2: LASTI[key(t[-1])].add(row[0])
def unsure(name, first, team):
    t = name.split()
    if len(t) >= 2 and any(first - 6 <= y <= first for y in LASTI.get(key(t[-1]), ())): return True
    # "undrafted" only when the draft existed and Wikipedia's lists are complete: no draft before 1936, a namesake
    # drafted any year might be him, and the early AFL drafts (1960-62) are barely listed on Wikipedia
    return first < 1937 or key(name) in drafts or (first <= 1963 and team in AFL)
cur = list(csv.DictReader(open(D + 'nfl_players.csv')))
FIELDS = list(cur[0].keys())
have = {(r['display_name'], r['birth_date']): r for r in cur}
have_name = collections.Counter(r['display_name'] for r in cur)
out = []; n = 0; fixes = 0
for (name, birth), p in sorted(P.items(), key=lambda x: (min(x[1]['seasons']), x[0])):
    first, last = min(p['seasons']), max(p['seasons'])
    d = draft_of(name, first)
    old = have.get((name, birth)) if birth else (have.get((name, '')) if have_name[name] == 1 else None)
    if old is None and birth == '' and have_name[name] == 1: old = next(r for r in cur if r['display_name'] == name)
    if old is not None:   # a veteran players.csv already has from 1974: give him his real first season and draft
        if (old['rookie_season'] or '9999') > str(first):
            row = {f: '' for f in FIELDS}; row.update(gsis_id=old['gsis_id'] or 'fix', display_name=name, rookie_season=str(first))
            if not d and not old['draft_year'] and unsure(name, first, p['team']): row['draft_round'] = '?'
            if d and not old['draft_year']: row.update(draft_year=str(d[0]), draft_round=d[2] or '0', draft_pick=d[3], draft_team=team_code(d[4], d[0]))
            row['status'] = 'fix'; out.append(row); fixes += 1
        continue
    n += 1
    pos = p['pos'].most_common(1)[0][0] if p['pos'] else ''
    row = {f: '' for f in FIELDS}
    row.update(gsis_id=f'pre74-{n}', display_name=name, first_name=p['first'], last_name=p['last'], birth_date=birth,
               position=pos, position_group=GROUP.get(pos, ''), height=p['ht'], weight=p['wt'], rookie_season=str(first),
               last_season=str(last), latest_team=p['team'], years_of_experience=str(len(p['seasons'])), status='RET')
    if d: row.update(draft_year=str(d[0]), draft_round=d[2] or '0', draft_pick=d[3], draft_team=team_code(d[4], d[0]), college_name=d[8])
    elif unsure(name, first, p['team']): row['draft_round'] = '?'   # can't call him undrafted
    out.append(row)
with open(D + 'nfl_players_pre74.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(out)
print(n, 'pre-1974 players,', fixes, 'players.csv veterans fixed,', sum(1 for r in out if r['draft_year']), 'with a draft')
