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
           'Las Vegas Seagulls players', 'Las Vegas Quicksilvers players', 'Las Vegas Locomotives players'],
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
}
# nflverse team codes while the team played in each city: (code, first season, last season)
NFL = {'lv': [('LV', 2020, THIS_YEAR)],
       'la': [('RAM', 1946, 1994), ('LA', 1946, 1994), ('LA', 2016, THIS_YEAR), ('RAI', 1982, 1994), ('CHR', 1960, 1960),
              ('LAC', 2017, THIS_YEAR), ('DON', 1946, 1949)],
       'chi': [('CHB', 1946, 1959), ('CHI', 1960, THIS_YEAR), ('CHC', 1946, 1959)],
       'ny': [('NYG', 1946, THIS_YEAR), ('NYJ', 1963, THIS_YEAR), ('NYT', 1960, 1962), ('NYY', 1946, 1951), ('NYB', 1949, 1949), ('NY', 1952, 1959), ('BRK', 1946, 1948)],
       'bos': [('NE', 1971, THIS_YEAR), ('BOS', 1946, 1970)],
       'phi': [('PHI', 1946, THIS_YEAR)]}


def nfl(city):
    names = set()
    for y in sorted({y for _, a, b in NFL[city] for y in range(a, b + 1)}):
        codes = {c for c, a, b in NFL[city] if a <= y <= b}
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
    for city in only or WIKI:
        out[city] = {c: category(c) for c in WIKI[city]}
        out[city]['nflverse'] = nfl(city)
        print(city, {k: len(v) for k, v in out[city].items()}, flush=True)
    if not only or 'lv' in only: out['lv']['espn_aces'] = aces()
    json.dump(out, open(D + 'cities.json', 'w'), ensure_ascii=False, indent=0, sort_keys=True)
