"""data/regions.json: NFL and NBA players by US Census region of the team they played for (Sarah, Dec 16:
"areas like midwest north south for sports teams").

Regions are the four US Census Bureau regions (Northeast, Midwest, South, West), by the state the team played in THAT
season, so relocations land where the team was at the time: St. Louis Rams = Midwest, Baltimore Colts = South,
Minneapolis Lakers = Midwest, Seattle SuperSonics = West. Canadian teams (Toronto Huskies, Raptors, Vancouver
Grizzlies) are in no Census region.

NFL: nflverse seasonal rosters 1920-2012 (listed active or traded mid-season, like build/nfl_franchises.py) and snap
counts from 2013 (took a snap; Super Bowl rows skipped). Team code + season -> city below. AAFC teams (1946-49) are in
nflverse's rosters and count, same as every other NFL list built from nflverse.
NBA: NBA.com franchise player lists (data/nba.json "fp", NBA games only, no ABA) for franchises that never left their
region; relocated franchises are split by Wikipedia's era player categories (Minneapolis Lakers players, Seattle
SuperSonics players...); defunct BAA/NBA teams from their Wikipedia player categories, kept only if NBA.com lists the
player (drops NBL-only players). A relocated-franchise player Wikipedia has in none of the era categories counts for
every region that franchise played in.
Output: {'nfl': {region: {name: seasons there}}, 'nba': {region: [names]}}.
Run: python3 build/regions.py [roster cache dir]   (about 10 minutes with no cache)
"""
import csv, io, json, os, re, sys, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D, NFLV, THIS_YEAR
from wiki_cats import members

NE, MW, S, W = 'Northeast', 'Midwest', 'South', 'West'

def nfl_region(c, y):
    """nflverse team code + season -> Census region (None = not a US team / unknown)."""
    if c in ('NE', 'BOS', 'BRK', 'BUF', 'FYJ', 'HAR', 'NEW', 'NY', 'NYG', 'NYB', 'NYJ', 'NYT', 'NYY', 'ORG', 'P-P', 'PHI', 'PIT',
             'POT', 'PRO', 'ROC', 'SI', 'TON'): return [NE]
    if c == 'C-P': return [MW, NE]                      # 1944 Card-Pitt: Chicago Cardinals + Steelers
    if c in ('AKR', 'CAN', 'CHB', 'CHC', 'CHH', 'CHS', 'CHT', 'CHI', 'CIN', 'CLE', 'CLV', 'COL', 'DAY', 'DEC', 'DET', 'DUL',
             'ECG', 'GB', 'HAM', 'IND', 'KEN', 'MIL', 'MIN', 'MUN', 'OOR', 'POR', 'RAC', 'RI', 'TOL', 'SL'): return [MW]
    if c == 'CHR': return [W] if y == 1960 else [MW]    # 1960 LA Chargers; 1946-49 Chicago Rockets/Hornets
    if c == 'KC': return [MW]                           # 1924-26 Kansas City Blues/Cowboys, Chiefs from 1963
    if c == 'STL': return [MW]                          # All-Stars 1923, Gunners 1934, Cardinals 1960-87, Rams 1995-2015
    if c in ('ATL', 'BAL', 'BLT', 'CAR', 'COW', 'DAL', 'HST', 'HOU', 'JAX', 'LOU', 'MIA', 'NO', 'TB', 'TEN', 'TEX', 'WAS'): return [S]
    if c in ('ARI', 'ARZ', 'PHO', 'DEN', 'DON', 'LA', 'LAC', 'LAR', 'LV', 'OAK', 'RAI', 'RAM', 'SD', 'SEA', 'SF'): return [W]
    return None

NBA_FIXED = {'Boston Celtics': NE, 'Brooklyn Nets': NE, 'New York Knicks': NE, 'Philadelphia 76ers': NE,
             'Chicago Bulls': MW, 'Cleveland Cavaliers': MW, 'Detroit Pistons': MW, 'Indiana Pacers': MW, 'Milwaukee Bucks': MW,
             'Minnesota Timberwolves': MW, 'Charlotte Hornets': S, 'Dallas Mavericks': S, 'Miami Heat': S, 'New Orleans Pelicans': S,
             'Orlando Magic': S, 'San Antonio Spurs': S, 'Denver Nuggets': W, 'Phoenix Suns': W, 'Portland Trail Blazers': W}
NBA_ERAS = {   # franchise -> [(Wikipedia player category, region)]
    'Los Angeles Lakers': [('Minneapolis Lakers players', MW), ('Los Angeles Lakers players', W)],
    'Sacramento Kings': [('Rochester Royals players', NE), ('Cincinnati Royals players', MW), ('Kansas City Kings players', MW), ('Sacramento Kings players', W)],
    'Atlanta Hawks': [('Tri-Cities Blackhawks players', MW), ('Milwaukee Hawks players', MW), ('St. Louis Hawks players', MW), ('Atlanta Hawks players', S)],
    'Golden State Warriors': [('Philadelphia Warriors players', NE), ('San Francisco Warriors players', W), ('Golden State Warriors players', W)],
    'LA Clippers': [('Buffalo Braves players', NE), ('San Diego Clippers players', W), ('Los Angeles Clippers players', W)],
    'Utah Jazz': [('New Orleans Jazz players', S), ('Utah Jazz players', W)],
    'Houston Rockets': [('San Diego Rockets players', W), ('Houston Rockets players', S)],
    'Washington Wizards': [('Chicago Packers players', MW), ('Chicago Zephyrs players', MW), ('Baltimore Bullets (1963–1973) players', S),
                           ('Capital Bullets players', S), ('Washington Bullets players', S), ('Washington Wizards players', S)],
    'Oklahoma City Thunder': [('Seattle SuperSonics players', W), ('Oklahoma City Thunder players', S)],
    'Memphis Grizzlies': [('Vancouver Grizzlies players', None), ('Memphis Grizzlies players', S)],
    'Toronto Raptors': []}
NBA_DEFUNCT = {'Anderson Packers players': MW, 'Baltimore Bullets (1944–1954) players': S, 'Chicago Stags players': MW, 'Cleveland Rebels players': MW,
               'Denver Nuggets (1948–1950) players': W, 'Detroit Falcons (basketball) players': MW, 'Indianapolis Jets players': MW,
               'Indianapolis Olympians players': MW, 'Pittsburgh Ironmen players': NE, 'Providence Steamrollers players': NE,
               'St. Louis Bombers (NBA) players': MW, 'Sheboygan Red Skins players': MW, 'Washington Capitols players': S, 'Waterloo Hawks players': MW}

def key(n):
    n = unicodedata.normalize('NFKD', re.sub(r'\s*\([^)]*\)$', '', n)).encode('ascii', 'ignore').decode().lower()
    t = re.sub(r"[.'’]", ' ', n).replace('-', ' ').split()
    t = t[:1] + [w for w in t[1:] if w not in ('jr', 'sr', 'ii', 'iii', 'iv')]
    return re.sub(r'\b(\w) (?=\w\b)', r'\1', ' '.join(t))   # J. R. Reid = J.R. Reid = JR Reid

def nfl(cache):
    out = collections.defaultdict(lambda: collections.defaultdict(set)); unk = collections.Counter()   # region -> name -> seasons
    def get(name):
        p = os.path.join(cache, name) if cache else None
        if p and os.path.exists(p): return open(p, encoding='utf-8').read()
        t = curl(NFLV + ('rosters/' if name.startswith('roster') else 'snap_counts/') + name.replace('snap_', 'snap_counts_'))
        if p: open(p, 'w', encoding='utf-8').write(t)
        return t
    for y in range(1920, THIS_YEAR + 1):
        if y >= 2013:
            for r in csv.DictReader(io.StringIO(get(f'snap_{y}.csv'))):
                if r['game_type'] == 'SB': continue
                rg = nfl_region(r['team'], y)
                if rg is None: unk[(r['team'], y)] += 1; continue
                for g in rg: out[g][r['player']].add(y)
        else:
            for r in csv.DictReader(io.StringIO(get(f'roster_{y}.csv'))):
                if r['status'] not in ('ACT', 'TRC', 'TRD', 'TRT', 'TRL'): continue
                rg = nfl_region(r['team'], y)
                if rg is None: unk[(r['team'], y)] += 1; continue
                for g in rg: out[g][r['full_name']].add(y)
    if unk: print('  unmapped NFL codes', dict(unk))
    return out

def nba():
    NB = json.load(open(D + 'nba.json', encoding='utf-8'))
    fp = {k: set(v.split(';')) for k, v in NB['fp'].items()}
    pi = {}
    for line in NB['pi'].split('\n'):
        f = line.split('|')
        if len(f) >= 11: pi.setdefault(key((f[0] + ' ' + f[1]).strip()), (f[0] + ' ' + f[1]).strip())
    out = collections.defaultdict(set); fallback = 0
    for f, rg in NBA_FIXED.items(): out[rg] |= fp[f]
    for f, eras in NBA_ERAS.items():
        if not eras: continue
        bykey = {}
        for cat, rg in eras:
            for t in members(cat) or (): bykey.setdefault(key(t), set()).add(rg)
        regs = {rg for _, rg in eras if rg}
        for n in fp[f]:
            got = bykey.get(key(n))
            if got is None: fallback += 1; got = regs      # Wikipedia has no era for him: every region the franchise played in
            for rg in got:
                if rg: out[rg].add(n)
    for cat, rg in NBA_DEFUNCT.items():
        for t in members(cat) or ():
            n = pi.get(key(t))
            if n: out[rg].add(n)
    print('  NBA relocated-franchise players with no Wikipedia era (all their regions):', fallback)
    return out

if __name__ == '__main__':
    cache = sys.argv[1] if len(sys.argv) > 1 else None
    # NFL: name -> seasons played in that region (rarity: time spent there, Sarah Dec 15)
    res = {'nfl': {k: {n: len(y) for n, y in sorted(v.items())} for k, v in sorted(nfl(cache).items())}, 'nba': {k: sorted(v) for k, v in sorted(nba().items())}, 'through': THIS_YEAR}
    json.dump(res, open(D + 'regions.json', 'w'), ensure_ascii=False, indent=0)
    print({lg: {k: len(v) for k, v in res[lg].items()} for lg in ('nfl', 'nba')})
