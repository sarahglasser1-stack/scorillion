"""data/cities.json: who played for a pro team while it was in Las Vegas or Los Angeles (Sarah, Dec 8).

{city: {source: [names]}}, merged by more.py with the Lahman, NHL and WNBA franchise lists it already has.
Sources, each counting the city years only:
  - Wikipedia player categories. Wikipedia splits relocated franchises by city ("Los Angeles Lakers players"
    leaves out the Minneapolis Lakers, "Los Angeles Chargers players" leaves out San Diego), so a category
    holds only that city's years. Minor and smaller leagues come from here too.
  - nflverse: seasonal rosters (active players) before 2013 and snap counts (anyone who took a snap) from 2013.
  - ESPN box scores: Las Vegas Aces, 2018 to today (the franchise was in Utah and San Antonio before).
Run: python3 build/wiki_cities.py   (about 5 minutes; curl, because urllib hangs on chunked reads via the proxy)
"""
import csv, html, io, json, os, re, subprocess, sys, time, urllib.parse
import concurrent.futures as cf

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
UA = 'scorillion-build/1.0 (https://scorillion.io)'
NFLV = 'https://github.com/nflverse/nflverse-data/releases/download/'
THIS_YEAR = 2026


def curl(url, tries=6):
    ua = ['-A', UA] if 'wikipedia.org' in url else []   # ESPN refuses that user agent (403)
    for i in range(tries):
        r = subprocess.run(['curl', '-sL', '-m', '120', *ua, '-w', '\n%{http_code}', url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition('\n')
        if code == '200': return body
        if code == '404': return ''
        time.sleep(5 * (i + 1))
    raise SystemExit('gave up ' + url)


def category(cat):
    """Article titles in a Wikipedia category (index.php HTML; api.php rate-limits the cloud)."""
    out, url = [], 'https://en.wikipedia.org/w/index.php?title=Category:' + urllib.parse.quote(cat.replace(' ', '_'))
    while url:
        h = curl(url)
        i = h.find('id="mw-pages"'); p = h[i:h.find('class="printfooter"', i)] if i >= 0 else ''
        out += [html.unescape(t) for t in re.findall(r'<li><a href="/wiki/[^"]*" title="([^"]+)"', p)]
        m = re.search(r'<a href="(/w/index\.php\?title=Category:[^"]*pagefrom=[^"]*)"[^>]*>next page</a>', p)
        url = 'https://en.wikipedia.org' + html.unescape(m.group(1)) if m else None
    return sorted({re.sub(r' \([^)]*\)$', '', t) for t in out if not re.match(r'(List|Lists|Template|Category|Portal) ', t)})


WIKI = {
    'lv': ['Vegas Golden Knights players', 'Henderson Silver Knights players', 'Las Vegas Aviators players', 'Las Vegas 51s players',
           'Las Vegas Stars (baseball) players', 'Las Vegas Wranglers players', 'Las Vegas Thunder players', 'Las Vegas Lights FC players',
           'Las Vegas Outlaws (XFL) players', 'Las Vegas Outlaws (arena football) players', 'Vegas Vipers players', 'Las Vegas Posse players',
           'Las Vegas Gladiators players', 'Las Vegas Sting players', 'Las Vegas Silver Bandits players', 'Las Vegas Dustdevils players',
           'Las Vegas Seagulls players', 'Las Vegas Quicksilvers players', 'Las Vegas Locomotives players',
           'Vegas Knight Hawks players', 'Vegas Thrill players', 'Vegas Vanguards players', 'Las Vegas Coyotes players',
           'Las Vegas Flash players'],
    'la': ['Los Angeles Lakers players', 'Los Angeles Clippers players', 'Los Angeles Rams players', 'Los Angeles Raiders players',
           'Los Angeles Chargers players', 'Los Angeles Dodgers players', 'Los Angeles Angels players', 'Los Angeles Kings players',
           'Los Angeles Sparks players', 'LA Galaxy players', 'Los Angeles FC players', 'Chivas USA players', 'Angel City FC players',
           'Los Angeles Aztecs players', 'Los Angeles Sol players', 'Los Angeles Wolves players', 'Los Angeles Toros players',
           'Los Angeles Skyhawks players', 'Los Angeles Salsa players', 'Los Angeles Force players', 'Los Angeles Lazers players',
           'Los Angeles Express players', 'Los Angeles Xtreme players', 'Los Angeles Wildcats players', 'Los Angeles Avengers players',
           'Los Angeles Kiss players', 'Los Angeles Dons players', 'Los Angeles Bulldogs players', 'Los Angeles Buccaneers players',
           'Los Angeles Sharks players', 'Los Angeles Blades players', 'Los Angeles Monarchs players', 'Los Angeles Ice Dogs players',
           'Los Angeles D-Fenders players', 'Los Angeles Stars players', 'Hollywood Stars players', 'Los Angeles Riptide players'],
    'chi': ['Chicago Bears players', 'Chicago Cardinals players', 'Chicago Bulls players', 'Chicago Cubs players', 'Chicago White Sox players',
            'Chicago Blackhawks players', 'Chicago Sky players', 'Chicago Fire FC players', 'Chicago Red Stars players', 'Chicago Stars FC players',
            'Chicago Wolves players', 'Chicago Rush players', 'Chicago Sting players', 'Chicago Stags players', 'Chicago Zephyrs players',
            'Chicago Packers players', 'Chicago American Giants players', 'Chicago Whales players', 'Chicago Dogs players', 'Chicago Hounds players',
            'Chicago Bruisers players', 'Chicago Blitz players', 'Chicago Enforcers players', 'Chicago Machine players'],
    'ny': ['New York Yankees players', 'New York Mets players', 'New York Giants (NL) players', 'Brooklyn Dodgers players', 'Brooklyn Robins players',
           'Brooklyn Superbas players', 'New York Giants players', 'New York Jets players', 'New York Titans (AFL) players', 'New York Knicks players',
           'Brooklyn Nets players', 'New York Nets players', 'New York Rangers players', 'New York Islanders players', 'New York Americans players',
           'New York Liberty players', 'New York City FC players', 'New York Red Bulls players', 'MetroStars players', 'NJ/NY Gotham FC players',
           'Sky Blue FC players', 'New York Cosmos players', 'New York Cosmos (2010) players', 'New York Lizards players', 'New York Riptide players',
           'Brooklyn Dodgers (NFL) players', 'New York Yankees (AAFC) players', 'New York Bulldogs players', 'New York Yanks players',
           'Staten Island Yankees players', 'Brooklyn Cyclones players', 'New York Black Yankees players', 'New York Cubans players',
           'Brooklyn Eagles players', 'New York Sirens players', 'PWHL New York players'],
    'bos': ['Boston Red Sox players', 'Boston Braves players', 'Boston Beaneaters players', 'Boston Celtics players', 'Boston Bruins players',
            'New England Patriots players', 'Boston Patriots players', 'New England Revolution players', 'Boston Breakers players',
            'Boston Breakers (WUSA) players', 'Boston Pride players', 'Boston Fleet players', 'PWHL Boston players', 'Boston Cannons players',
            'Boston Yanks players', 'Boston Redskins players', 'Boston Legacy FC players', 'Boston Minutemen players', 'Boston Blazers players'],
    'phi': ['Philadelphia Phillies players', 'Philadelphia Athletics players', 'Philadelphia Eagles players', 'Philadelphia 76ers players',
            'Philadelphia Warriors players', 'Philadelphia Flyers players', 'Philadelphia Union players', 'Philadelphia Wings players',
            'Philadelphia Soul players', 'Philadelphia Stars players', 'Philadelphia Atoms players', 'Philadelphia Phantoms players',
            'Philadelphia Fury players', 'Philadelphia Independence players', 'Philadelphia Quakers (NHL) players', 'Philadelphia Blazers players',
            'Philadelphia Bell players', 'Frankford Yellow Jackets players', 'Philadelphia Stars (USFL) players', 'Philadelphia Charge players'],
    'dal': ['Dallas Cowboys players', 'Dallas Texans (NFL) players', 'Dallas Texans (AFL) players', 'Dallas Mavericks players', 'Texas Rangers players',
            'Dallas Stars players', 'Dallas Wings players', 'FC Dallas players', 'Dallas Burn players', 'Dallas Chaparrals players', 'Dallas Sidekicks players',
            'Dallas Tornado players', 'Frisco RoughRiders players', 'Texas Legends players', 'Dallas Desperados players', 'Dallas Renegades players',
            'Arlington Renegades players', 'Dallas Trinity FC players', 'Texas Stars players'],
    'mia': ['Miami Dolphins players', 'Miami Heat players', 'Florida Marlins players', 'Miami Marlins players', 'Florida Panthers players',
            'Inter Miami CF players', 'Miami Fusion players', 'Miami Floridians players', 'Miami Sol players', 'Miami Seahawks players', 'Miami Toros players'],
    'pit': ['Pittsburgh Steelers players', 'Pittsburgh Pirates players', 'Pittsburgh Penguins players', 'Pittsburgh Pirates (NHL) players',
            'Pittsburgh Riverhounds SC players', 'Pittsburgh Crawfords players', 'Homestead Grays players', 'Pittsburgh Pipers players',
            'Pittsburgh Condors players', 'Pittsburgh Maulers players', 'Pittsburgh Power players', 'Pittsburgh Gladiators players', 'Pittsburgh Spirit players'],
    'det': ['Detroit Lions players', 'Detroit Tigers players', 'Detroit Pistons players', 'Detroit Red Wings players', 'Detroit Shock players',
            'Detroit City FC players', 'Detroit Stars players', 'Detroit Wolverines players', 'Detroit Falcons (NHL) players', 'Detroit Cougars players',
            'Detroit Express players', 'Detroit Fury players', 'Detroit Drive players', 'Detroit Panthers (NFL) players', 'Detroit Heralds players'],
    'tor': ['Toronto Blue Jays players', 'Toronto Raptors players', 'Toronto Maple Leafs players', 'Toronto Argonauts players', 'Toronto FC players',
            'Toronto Huskies players', 'Toronto St. Patricks players', 'Toronto Arenas players', 'Toronto Marlies players', 'Toronto Blizzard players',
            'Toronto Rock players', 'Toronto Tempo players', 'PWHL Toronto players', 'Toronto Sceptres players', 'Toronto Toros players', 'Toronto Furies players'],
    'was': ['Washington Commanders players', 'Washington Redskins players', 'Washington Football Team players', 'Washington Nationals players',
            'Washington Senators (1901–1960) players', 'Washington Senators (1961–1971) players', 'Washington Wizards players', 'Washington Bullets players',
            'Washington Capitals players', 'Washington Mystics players', 'D.C. United players', 'Washington Spirit players', 'Washington Freedom players',
            'Washington Diplomats players', 'Washington Capitols players', 'Washington Homestead Grays players'],
    'atl': ['Atlanta Falcons players', 'Atlanta Braves players', 'Atlanta Hawks players', 'Atlanta Flames players', 'Atlanta Thrashers players',
            'Atlanta Dream players', 'Atlanta United FC players', 'Atlanta Chiefs players', 'Atlanta Gladiators players', 'Atlanta Beat players',
            'Atlanta Crackers players', 'Atlanta Silverbacks players', 'Atlanta Glory players'],
    'den': ['Denver Broncos players', 'Denver Nuggets players', 'Colorado Rockies players', 'Colorado Avalanche players', 'Colorado Rapids players',
            'Denver Rockets players', 'Colorado Rockies (NHL) players', 'Denver Spurs players', 'Denver Gold players', 'Colorado Crush players',
            'Colorado Mammoth players', 'Denver Bears players', 'Denver Outlaws players'],
    'sea': ['Seattle Seahawks players', 'Seattle Mariners players', 'Seattle SuperSonics players', 'Seattle Kraken players', 'Seattle Storm players',
            'Seattle Sounders FC players', 'Seattle Sounders (1974–1983) players', 'OL Reign players', 'Seattle Reign FC players', 'Seattle Pilots players',
            'Seattle Rainiers players', 'Seattle Thunderbirds players', 'Seattle Totems players', 'Seattle Dragons players', 'Seattle Metropolitans players'],
    'hou': ['Houston Texans players', 'Houston Oilers players', 'Houston Astros players', 'Houston Colt .45s players', 'Houston Rockets players',
            'Houston Comets players', 'Houston Dynamo FC players', 'Houston Dash players', 'Houston Aeros players', 'Houston Gamblers players',
            'Houston Roughnecks players', 'Houston Mavericks players', 'Houston Hurricane players', 'Houston Stars players'],
    'sf': ['San Francisco 49ers players', 'San Francisco Giants players', 'Golden State Warriors players', 'San Francisco Warriors players',
           'San Jose Sharks players', 'Oakland Athletics players', 'Oakland Raiders players', 'San Jose Earthquakes players',
           'Golden State Valkyries players', 'Bay FC players', 'California Golden Seals players', 'Oakland Seals players', 'San Francisco Seals (baseball) players',
           'Oakland Oaks (PCL) players', 'Oakland Roots SC players', 'Oakland Invaders players', 'San Francisco Demons players', 'San Jose SaberCats players',
           'San Jose Clash players', 'San Francisco Dons football players', 'Oakland Stompers players', 'Golden Bay Earthquakes players'],
    'min': ['Minnesota Vikings players', 'Minnesota Twins players', 'Minnesota Timberwolves players', 'Minnesota Wild players', 'Minnesota North Stars players',
            'Minnesota Lynx players', 'Minnesota United FC players', 'Minneapolis Lakers players', 'Minnesota Kicks players', 'Minnesota Pipers players',
            'Minnesota Muskies players', 'Minnesota Fighting Saints players', 'Minnesota Frost players', 'PWHL Minnesota players', 'Minnesota Strikers players'],
    'phx': ['Arizona Cardinals players', 'Phoenix Cardinals players', 'Phoenix Suns players', 'Arizona Diamondbacks players', 'Arizona Coyotes players',
            'Phoenix Coyotes players', 'Phoenix Mercury players', 'Phoenix Rising FC players', 'Arizona Rattlers players', 'Phoenix Roadrunners players'],
    'cle': ['Cleveland Browns players', 'Cleveland Guardians players', 'Cleveland Indians players', 'Cleveland Naps players', 'Cleveland Cavaliers players',
            'Cleveland Rockers players', 'Cleveland Barons (NHL) players', 'Cleveland Rams players', 'Cleveland Monsters players', 'Cleveland Force players',
            'Cleveland Gladiators players', 'Cleveland Buckeyes players', 'Lake Erie Monsters players'],
    'stl': ['St. Louis Cardinals players', 'St. Louis Cardinals (football) players', 'St. Louis Rams players', 'St. Louis Blues players', 'St. Louis Browns players',
            'St. Louis Hawks players', 'St. Louis City SC players', 'St. Louis Battlehawks players', 'St. Louis Spirits players', 'St. Louis Stars players',
            'St. Louis Steamers players', 'St. Louis Eagles players', 'St. Louis Bombers players'],
    'kc': ['Kansas City Chiefs players', 'Kansas City Royals players', 'Kansas City Athletics players', 'Kansas City Monarchs players', 'Sporting Kansas City players',
           'Kansas City Wizards players', 'Kansas City Current players', 'Kansas City Kings players', 'Kansas City Scouts players', 'Kansas City Comets players',
           'Kansas City Brigade players', 'Kansas City Command players', 'FC Kansas City players'],
    'bal': ['Baltimore Ravens players', 'Baltimore Orioles players', 'Baltimore Colts players', 'Baltimore Bullets (1963–1973) players', 'Baltimore Bullets (1944–1954) players',
            'Baltimore Blast players', 'Baltimore Stars players', 'Baltimore Stallions players', 'Baltimore Elite Giants players', 'Baltimore Black Sox players',
            'Baltimore Clippers players', 'Baltimore Skipjacks players', 'Baltimore Bays players'],
    'mil': ['Milwaukee Bucks players', 'Milwaukee Brewers players', 'Milwaukee Braves players', 'Milwaukee Admirals players', 'Milwaukee Hawks players',
            'Milwaukee Wave players', 'Milwaukee Badgers players', 'Milwaukee Bears players', 'Milwaukee Mustangs players'],
    'tb': ['Tampa Bay Buccaneers players', 'Tampa Bay Rays players', 'Tampa Bay Devil Rays players', 'Tampa Bay Lightning players', 'Tampa Bay Rowdies players',
           'Tampa Bay Mutiny players', 'Tampa Bay Storm players', 'Tampa Bay Bandits players', 'Tampa Bay Sun FC players'],
    'sd': ['San Diego Chargers players', 'San Diego Padres players', 'San Diego Clippers players', 'San Diego Rockets players', 'San Diego FC players',
           'San Diego Wave FC players', 'San Diego Gulls players', 'San Diego Sockers players', 'San Diego Conquistadors players', 'San Diego Mariners players',
           'San Diego Seals players', 'San Diego Fleet players', 'San Diego Padres (PCL) players'],
    'cin': ['Cincinnati Bengals players', 'Cincinnati Reds players', 'Cincinnati Royals players', 'FC Cincinnati players', 'Cincinnati Stingers players',
            'Cincinnati Cyclones players', 'Cincinnati Tigers players', 'Cincinnati Bengals (AFL) players', 'Cincinnati Red Stockings players'],
    'ind': ['Indianapolis Colts players', 'Indiana Pacers players', 'Indiana Fever players', 'Indy Eleven players', 'Indianapolis Racers players',
            'Indianapolis Indians players', 'Indianapolis Clowns players', 'Indianapolis ABCs players', 'Indianapolis Ice players', 'Indianapolis Olympians players'],
    'clt': ['Carolina Panthers players', 'Charlotte Hornets players', 'Charlotte Bobcats players', 'Charlotte FC players',
            'Charlotte Sting players', 'Charlotte Checkers players', 'Charlotte Knights players', 'Charlotte Eagles players'],
    'mtl': ['Montreal Canadiens players', 'Montreal Expos players', 'CF Montréal players', 'Montreal Impact players', 'Montreal Alouettes players',
            'Montreal Maroons players', 'Montreal Wanderers players', 'Montreal Royals players', 'PWHL Montreal players', 'Montréal Victoire players', 'Montreal Manic players'],
    'van': ['Vancouver Canucks players', 'Vancouver Grizzlies players', 'Vancouver Whitecaps FC players', 'Vancouver Whitecaps (1974–1984) players',
            'BC Lions players', 'Vancouver Canadians players', 'Vancouver Millionaires players', 'Vancouver Blazers players', 'Vancouver Goldeneyes players'],
    'nsh': ['Tennessee Titans players', 'Tennessee Oilers players', 'Nashville Predators players', 'Nashville SC players', 'Nashville Sounds players',
            'Nashville Kats players', 'Nashville Elite Giants players'],
    'nola': ['New Orleans Saints players', 'New Orleans Pelicans players', 'New Orleans Hornets players', 'New Orleans Jazz players', 'New Orleans Buccaneers players',
             'New Orleans Breakers players', 'New Orleans VooDoo players', 'New Orleans Zephyrs players', 'New Orleans Pelicans (baseball) players'],
    'pdx': ['Portland Trail Blazers players', 'Portland Timbers players', 'Portland Thorns FC players', 'Portland Winterhawks players', 'Portland Beavers players',
            'Portland Fire players', 'Portland Pirates players', 'Portland Breakers players', 'Portland Steel players'],
    'slc': ['Utah Jazz players', 'Utah Mammoth players', 'Utah Hockey Club players', 'Real Salt Lake players', 'Utah Royals FC players', 'Utah Starzz players',
            'Utah Stars players', 'Utah Grizzlies players', 'Salt Lake Bees players', 'Salt Lake City Stars players', 'Utah Blaze players'],
}
CLUBS = ['Real Madrid CF players', 'FC Barcelona players', 'Manchester United F.C. players', 'Liverpool F.C. players', 'Arsenal F.C. players',
         'Chelsea F.C. players', 'Manchester City F.C. players', 'Tottenham Hotspur F.C. players', 'Juventus FC players', 'AC Milan players',
         'Inter Milan players', 'FC Bayern Munich footballers', 'Borussia Dortmund players', 'Paris Saint-Germain FC players', 'Atlético Madrid footballers',
         'AFC Ajax players', 'Celtic F.C. players', 'Rangers F.C. players', 'S.L. Benfica footballers', 'FC Porto players', 'Olympique de Marseille players',
         'AS Roma players', 'SSC Napoli players', 'LA Galaxy players', 'Inter Miami CF players', 'Club América footballers', 'Boca Juniors footballers',
         'Club Atlético River Plate footballers', 'CR Flamengo footballers', 'Santos FC players', 'Al-Nassr FC players', 'Newcastle United F.C. players',
         'Everton F.C. players', 'Aston Villa F.C. players', 'West Ham United F.C. players', 'Sevilla FC players', 'Valencia CF players',
         'Bayer 04 Leverkusen players', 'PSV Eindhoven players', 'Feyenoord players', 'Galatasaray S.K. footballers', 'Fenerbahçe S.K. footballers',
         'Sporting CP footballers', 'SS Lazio players', 'ACF Fiorentina players', 'Olympique Lyonnais players', 'AS Monaco FC players']
# nflverse team codes while the team played in each city: (code, first season, last season)
NFL = {'lv': [('LV', 2020, THIS_YEAR)],
       'la': [('RAM', 1946, 1994), ('LA', 1946, 1994), ('LA', 2016, THIS_YEAR), ('RAI', 1982, 1994), ('CHR', 1960, 1960),
              ('LAC', 2017, THIS_YEAR), ('DON', 1946, 1949)],
       'chi': [('CHB', 1946, 1959), ('CHI', 1960, THIS_YEAR), ('CHC', 1946, 1959)],
       'ny': [('NYG', 1946, THIS_YEAR), ('NYJ', 1963, THIS_YEAR), ('NYT', 1960, 1962), ('NYY', 1946, 1951), ('NYB', 1949, 1949), ('NY', 1952, 1959), ('BRK', 1946, 1948)],
       'bos': [('NE', 1971, THIS_YEAR), ('BOS', 1946, 1970)],
       'phi': [('PHI', 1946, THIS_YEAR)],
       'dal': [('DAL', 1960, THIS_YEAR), ('COW', 1960, 1962), ('TEX', 1960, 1962), ('DAL', 1952, 1952)], 'mia': [('MIA', 1966, THIS_YEAR)],
       'pit': [('PIT', 1946, THIS_YEAR)], 'det': [('DET', 1946, THIS_YEAR)], 'was': [('WAS', 1946, THIS_YEAR)], 'atl': [('ATL', 1966, THIS_YEAR)],
       'den': [('DEN', 1960, THIS_YEAR)], 'sea': [('SEA', 1976, THIS_YEAR)], 'hou': [('HOU', 1960, THIS_YEAR), ('HST', 2002, 2015)],
       'sf': [('SF', 1946, THIS_YEAR), ('OAK', 1960, 1981), ('OAK', 1995, 2019)], 'min': [('MIN', 1961, THIS_YEAR)], 'tor': [],
       'phx': [('PHO', 1988, 1993), ('ARI', 1994, THIS_YEAR), ('ARZ', 2002, 2015)], 'cle': [('CLE', 1946, THIS_YEAR), ('CLV', 2002, 2015)],
       'stl': [('STL', 1960, 2015), ('SL', 2002, 2015)], 'kc': [('KC', 1963, THIS_YEAR)], 'bal': [('BAL', 1947, THIS_YEAR), ('BLT', 2002, 2015)],
       'tb': [('TB', 1976, THIS_YEAR)], 'sd': [('SD', 1961, 2016)], 'cin': [('CIN', 1968, THIS_YEAR)], 'ind': [('IND', 1984, THIS_YEAR)],
       'clt': [('CAR', 1995, THIS_YEAR)], 'nsh': [('TEN', 1997, THIS_YEAR)], 'nola': [('NO', 1967, THIS_YEAR)]}


# Teams with no player category: the roster on the team's own article (Sarah, Dec 9: lacrosse, team tennis, women's hockey)
ROSTERS = {'lv': ['Las Vegas Desert Dogs', 'Vegas Rollers', 'Vegas Vanguards']}


def roster(title):
    """Player names from a team article's roster (NLL {{player}}, Ice hockey team player first/last, bulleted [[links]])."""
    t = curl('https://en.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(title.replace(' ', '_')))
    names = [re.sub(r'\[\[(?:[^]|]*\|)?([^]]*)\]\]', r'\1', m).strip() for m in re.findall(r'\{\{player\|[^|}]*\|[^|}]*\|([^}]*)\}\}', t)]
    for b in re.findall(r'\{\{Ice hockey team player(.*?)\n\}\}', t, re.S):
        f, l = re.search(r'first\s*=\s*([^|\n]*)', b), re.search(r'last\s*=\s*([^|\n]*)', b)
        if f and l: names.append(f.group(1).strip() + ' ' + l.group(1).strip())
    i = t.find('roster'); sec = t[i:t.find('==References', i)] if i >= 0 else ''
    names += [m for m in re.findall(r'^\*.*?\[\[(?:[^]|]*\|)?([^]]*)\]\]\s*$', sec, re.M) if 'Coach' not in m]
    return sorted({n for n in names if n and len(n.split()) > 1})


def nfl(city):
    names = set()
    for y in sorted({y for _, a, b in NFL.get(city, []) for y in range(a, b + 1)}):
        codes = {c for c, a, b in NFL.get(city, []) if a <= y <= b}
        if y >= 2013:   # snap counts: only players who got on the field
            for r in csv.DictReader(io.StringIO(curl(NFLV + f'snap_counts/snap_counts_{y}.csv'))):
                if r['team'] in codes and r['game_type'] != 'SB': names.add(r['player'])   # Super Bowl rows carry the wrong team
        else:
            for r in csv.DictReader(io.StringIO(curl(NFLV + f'rosters/roster_{y}.csv'))):
                if r['team'] in codes and r['status'] in ('ACT', 'TRC', 'TRD', 'TRT', 'TRL', 'RES'): names.add(r['full_name'])
    return sorted(names)


def aces():
    """Everyone who got into a Las Vegas Aces game (regular season or playoffs), 2018 to today."""
    B = 'https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/'
    ids = set()
    for y in range(2018, THIS_YEAR + 1):
        for st in (2, 3):
            for e in json.loads(curl(B + f'teams/17/schedule?season={y}&seasontype={st}') or '{}').get('events', []):
                if e.get('competitions', [{}])[0].get('status', {}).get('type', {}).get('completed'): ids.add(e['id'])
    def game(i):
        d = json.loads(curl(B + f'summary?event={i}') or '{}')
        return [a['athlete']['displayName'] for t in d.get('boxscore', {}).get('players', []) if t['team'].get('id') == '17'
                for s in t.get('statistics', []) for a in s.get('athletes', []) if not a.get('didNotPlay')]
    with cf.ThreadPoolExecutor(8) as ex: return sorted({n for l in ex.map(game, sorted(ids)) for n in l})


if __name__ == '__main__':
    only = sys.argv[1:]                    # e.g. chi ny: rebuild just those cities and keep the rest of cities.json
    out = json.load(open(D + 'cities.json', encoding='utf-8')) if only and os.path.exists(D + 'cities.json') else {}
    for city in [c for c in (only or WIKI) if c in WIKI]:
        out[city] = {c: category(c) for c in WIKI[city]}
        out[city]['nflverse'] = nfl(city)
        for t in ROSTERS.get(city, []): out[city]['roster: ' + t] = roster(t)
        print(city, {k: len(v) for k, v in out[city].items()}, flush=True)
    if not only or 'lv' in only: out['lv']['espn_aces'] = aces()
    if not only or 'clubs' in only:
        out['clubs'] = {c: category(c) for c in CLUBS}
        print('clubs', {k: len(v) for k, v in out['clubs'].items()}, flush=True)
    json.dump(out, open(D + 'cities.json', 'w'), ensure_ascii=False, indent=0, sort_keys=True)
