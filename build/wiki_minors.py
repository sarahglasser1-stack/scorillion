"""Minor league and other pro teams + their home venues, from Wikipedia -> data/minors.json.

python3 build/wiki_minors.py [cache_dir]      (needs pandas + lxml; the game build only reads the JSON)

Sarah (Dec 7, 2026): minor league teams count as pro sports, and some pro teams/venues were missing
(SeatGeek Stadium, home of Chicago Fire FC II and the Chicago Hounds, was rejected on the venue prompt).
Current teams of: Triple-A, Double-A, High-A, Single-A (MiLB), AHL, ECHL, NBA G League, MLS Next Pro,
USL Championship, USL League One; venues also from MLS, NWSL, WNBA and Major League Rugby.
Run again each offseason: minor league teams rename and move a lot (2025-26 alone: Clingstones,
Springbirds, Turbo Tubs, Highlanders, Hammers...). Wikipedia rate-limits (429), so it sleeps between pages.
"""
import io, json, os, re, sys, time
import requests

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
UA = {'User-Agent': 'scorillion-build/1.0 (sports trivia data build)'}
CACHE = sys.argv[1] if len(sys.argv) > 1 else None


def html(page):
    fn = CACHE and os.path.join(CACHE, page.replace("'", '%27') + '.json')
    if fn and os.path.exists(fn): return json.load(open(fn))['parse']['text']
    for i in range(6):
        r = requests.get('https://en.wikipedia.org/w/api.php', params=dict(action='parse', page=page, prop='text', format='json', formatversion=2, redirects=1), headers=UA, timeout=60)
        if r.status_code == 200 and 'parse' in r.text: time.sleep(10); return r.json()['parse']['text']
        time.sleep(30 * (i + 1))
    raise RuntimeError(f'{page}: HTTP {r.status_code}')


def tables(page):
    import pandas as pd
    out = []
    for t in pd.read_html(io.StringIO(html(page))):
        if isinstance(t.columns, pd.MultiIndex): t.columns = [' '.join(dict.fromkeys(map(str, c))) for c in t.columns]
        t.columns = [re.sub(r'\s.*', '', str(c)) for c in t.columns]   # "Team Eastern Conference ..." -> "Team"
        out.append(t)
    return out


def clean(s):
    s = re.sub(r'\[[^\]]*\]', '', str(s)).replace('‡', '').strip()
    return '' if s in ('nan', 'NaN') or s.endswith(' Division') or s.endswith(' Conference') else s


def rows(page, team_col, venue_col, min_rows=5, which=None):
    """(team, venue) pairs from the first table (or table #which) that has both columns."""
    for i, t in enumerate(tables(page)):
        if which is not None and i != which: continue
        if team_col in t.columns and venue_col in t.columns and len(t) >= min_rows:
            out = [(clean(a), clean(b)) for a, b in zip(t[team_col], t[venue_col])]
            return [(a, b) for a, b in out if a and a != b]
    raise RuntimeError(f'{page}: no {team_col}/{venue_col} table')


TEAMS, VENUES = [], []   # (team, league), venue names
for lvl in ('Triple-A', 'Double-A', 'High-A', 'Single-A'):
    for t in tables(f'List_of_{lvl}_baseball_stadiums'):
        if 'Name' in t.columns and 'Team' in t.columns:
            for v, tm in zip(t['Name'], t['Team']):
                VENUES.append(clean(v))
                for x in clean(tm).split(', '): TEAMS.append((x, 'MiLB'))   # Jupiter Hammerheads, Palm Beach Cardinals share a park
for page, lg, tc, vc, w in [('American_Hockey_League', 'AHL', 'Team', 'Arena', None), ('ECHL', 'ECHL', 'Team', 'Arena', None),
                            ('NBA_G_League', 'G League', 'Team', 'Arena', 1), ('NBA_G_League', 'G League', 'Team', 'Arena', 2),
                            ('MLS_Next_Pro', 'MLS Next Pro', 'Team', 'Stadium', None), ('USL_Championship', 'USL Championship', 'Team', 'Stadium', 2),
                            ('USL_League_One', 'USL League One', 'Team', 'Stadium', None)]:
    for tm, v in rows(page, tc, vc, which=w):
        TEAMS.append((tm, lg)); VENUES.append(v)
for page, tc, vc, w in [('List_of_Major_League_Soccer_stadiums', 'Team', 'Stadium', None), ("List_of_National_Women's_Soccer_League_stadiums", 'Team', 'Stadium', None),
                        ("Women's_National_Basketball_Association", 'Team', 'Arena', None), ('Major_League_Rugby', 'Club', 'Stadium', 1)]:
    for tm, v in rows(page, tc, vc, which=w): VENUES.append(v)
# a venue cell that lists two parks, a park "(Commerce City)", or "Multiple venues" is not one answer
# (two names run together like "Allianz FieldNational Sports Center"), and generic names like "City Stadium" are left out
GENERIC = {'City Stadium', 'Public Auditorium', 'Centennial Stadium', 'Veterans Memorial Stadium', 'Premier Sports Campus'}
# renamed venues the venue prompt already has under the old name: more.py adds these as aliases instead (VAL)
RENAMED = {'Mortgage Matchup Center', 'Inter.co Stadium', 'Sporting Park', 'ScottsMiracle-Gro Field'}
VENUES = [v for v in dict.fromkeys(VENUES) if v and '(' not in v and 'Multiple' not in v and not re.search(r'(Field|Stadium|Park|Center|Centre)[A-Z]', v)
          and v not in GENERIC and v not in RENAMED and v != 'Isotopes Park']   # Isotopes Park = the Albuquerque park's alias below

# --- hand tiers: 0 warm-up ... 4 deep. Everything not named here is 3 (MiLB/AHL) or 4 (the rest). ---
T0 = 'Durham Bulls;Toledo Mud Hens;Hershey Bears;Rocket City Trash Pandas;Jacksonville Jumbo Shrimp;Brooklyn Cyclones;Buffalo Bisons;Lehigh Valley IronPigs;Amarillo Sod Poodles'
T1 = ('Iowa Cubs;Nashville Sounds;Albuquerque Isotopes;Las Vegas Aviators;Round Rock Express;Sacramento River Cats;Syracuse Mets;Worcester Red Sox;Charlotte Knights;'
      'Indianapolis Indians;Columbus Clippers;Louisville Bats;Memphis Redbirds;St. Paul Saints;Rochester Red Wings;Norfolk Tides;Omaha Storm Chasers;Sugar Land Space Cowboys;'
      'El Paso Chihuahuas;Binghamton Rumble Ponies;Hartford Yard Goats;Montgomery Biscuits;Richmond Flying Squirrels;Chicago Wolves;Charlotte Checkers;Toronto Marlies;'
      'Rochester Americans;Grand Rapids Griffins;Providence Bruins;Hartford Wolf Pack;Long Island Nets;Westchester Knicks;Windy City Bulls;Santa Cruz Warriors;Raptors 905;'
      'Akron RubberDucks;Lansing Lugnuts;Fort Wayne TinCaps;Dayton Dragons;Portland Sea Dogs;Reading Fightin Phils;Birmingham Barons;Tulsa Drillers;Frisco RoughRiders;'
      'Salt Lake Bees;Tacoma Rainiers;Reno Aces;Oklahoma City Comets;Gwinnett Stripers;Scranton/Wilkes-Barre Highlanders;Greenville Drive;Charleston RiverDogs')
T2 = ('Pensacola Blue Wahoos;Biloxi Shuckers;Chattanooga Lookouts;Knoxville Smokies;Northwest Arkansas Naturals;Arkansas Travelers;Midland RockHounds;'
      'San Antonio Missions;Corpus Christi Hooks;Erie SeaWolves;Altoona Curve;Harrisburg Senators;Somerset Patriots;New Hampshire Fisher Cats;'
      'Chesapeake Baysox;South Bend Cubs;West Michigan Whitecaps;Great Lakes Loons;Wisconsin Timber Rattlers;Cedar Rapids Kernels;Quad Cities River Bandits;'
      'Peoria Chiefs;Beloit Sky Carp;Lake County Captains;Eugene Emeralds;Everett AquaSox;Spokane Indians;Vancouver Canadians;Hillsboro Hops;'
      'Asheville Tourists;Bowling Green Hot Rods;Greensboro Grasshoppers;Winston-Salem Dash;Hudson Valley Renegades;Jersey Shore BlueClaws;'
      'Wilmington Blue Rocks;Frederick Keys;Hickory Crawdads;Myrtle Beach Pelicans;Augusta GreenJackets;Delmarva Shorebirds;Fresno Grizzlies;San Jose Giants;'
      'Cleveland Monsters;Milwaukee Admirals;Iowa Wild;Manitoba Moose;Texas Stars;San Diego Gulls;Ontario Reign;Bakersfield Condors;Henderson Silver Knights;'
      'Coachella Valley Firebirds;Springfield Thunderbirds;Lehigh Valley Phantoms;Wilkes-Barre/Scranton Penguins;Syracuse Crunch;Utica Comets;Laval Rocket;'
      'Colorado Eagles;Rockford IceHogs;San Jose Barracuda;Florida Everblades;Greenville Swamp Rabbits;Fort Wayne Komets;Toledo Walleye;Tulsa Oilers;'
      'Idaho Steelheads;Maine Celtics;Grand Rapids Gold;Wisconsin Herd;Capital City Go-Go;Austin Spurs;Oklahoma City Blue;Salt Lake City Stars;'
      'Sioux Falls Skyforce;Rio Grande Valley Vipers;Memphis Hustle;Stockton Kings;Texas Legends;Mexico City Capitanes;Sacramento Republic FC;'
      'Louisville City FC;Tampa Bay Rowdies;Indy Eleven;Phoenix Rising FC;New Mexico United;Detroit City FC;New York Cosmos;Chicago Fire FC II')
TIER = {n: 0 for n in T0.split(';')} | {n: 1 for n in T1.split(';')} | {n: 2 for n in T2.split(';')}
MILB_AHL = {n for n, lg in TEAMS if lg in ('MiLB', 'AHL')}

# former names a fan might still type (each old name redirects to the current team's Wikipedia page)
FORMER = {'Hill City Howlers': ['Lynchburg Hillcats'], 'Scranton/Wilkes-Barre Highlanders': ['Scranton/Wilkes-Barre RailRiders', 'RailRiders'],
          'Ozarks Springbirds': ['Springfield Cardinals'], 'Wichita Turbo Tubs': ['Wichita Wind Surge', 'Wind Surge'], 'Oklahoma City Comets': ['Oklahoma City Dodgers'],
          'Rome Emperors': ['Rome Braves'], 'Ventura County FC': ['LA Galaxy II', 'Los Angeles Galaxy II'],
          'Salem RidgeYaks': ['Salem Red Sox'], 'Gwinnett Stripers': ['Gwinnett Braves'], 'Knoxville Smokies': ['Tennessee Smokies']}
# (renames only: a team that moved, like the Mississippi Braves to Columbus, has its own page and isn't the same team)

def nickname_aliases(n, lg):
    """'Jacksonville Jumbo Shrimp' -> 'Jumbo Shrimp'. One-word nicknames already work on their own (judge() matches the last word on team prompts)."""
    if lg in ('MLS Next Pro', 'USL Championship', 'USL League One'): return []
    w = n.split()
    two = ' '.join(w[-2:]) if len(w) >= 3 else None
    return [two] if two and not re.match(r'^(City|Valley|Bay|Lake|Grande|Lakes|Coast|Island|County|Wilkes-Barre|Scranton/Wilkes-Barre)\b', two) else []

teams = []
for n, lg in dict.fromkeys(TEAMS):
    t = TIER.get(n, 3 if n in MILB_AHL else 4)
    teams.append([n, t, lg] + nickname_aliases(n, lg) + FORMER.get(n, []))
missing = [n for n in TIER if n not in {t[0] for t in teams}]
if missing: raise SystemExit(f'hand-tiered teams not on the current lists (renamed or moved?): {missing}')

# venues: tiers by how known the park is; aliases = the old/short name after " at " (Hadlock Field, Isotopes Park...)
VT2 = {'Durham Bulls Athletic Park', 'Sahlen Field', 'SeatGeek Stadium', 'Toyota Stadium', 'Shell Energy Stadium', 'Nu Stadium', 'CPKC Stadium', 'Wintrust Arena',
       'Michelob Ultra Arena', 'Coca-Cola Park', 'Giant Center', 'Allstate Arena', 'Maimonides Park', 'Hodgetown', 'Toyota Field', 'Las Vegas Ballpark', 'Polar Park'}
VT3 = {'Principal Park', 'First Horizon Park', 'Dell Diamond', 'Sutter Health Park', 'CHS Field', 'Fifth Third Field', 'Victory Field', 'Louisville Slugger Field',
       'Huntington Park', 'AutoZone Park', 'Cheney Stadium', 'Van Andel Arena', 'Hersheypark Arena', 'Blue Cross Arena', 'PPL Center', 'Truist Field', 'CareFirst Arena',
       'Coca-Cola Coliseum', 'DCU Center', 'Mohegan Sun Arena', 'WakeMed Soccer Park', 'Hinchliffe Stadium', 'Al Lang Stadium', 'AutoZone Park', 'Rio Grande Credit Union Field at Isotopes Park'}
AT_OK = re.compile(r'\b(Field|Stadium|Park|Auditorium)$')
SKIP_AT = {'Cedar Park'}  # a city, not the old park name
SEATGEEK_FORMER = ['Toyota Park']   # SeatGeek Stadium's name 2006-2018 (Wikipedia infobox)
venues = []
for v in VENUES:
    al = []
    if ' at ' in v:
        tail = re.sub(r'^the ', '', v.split(' at ', 1)[1])
        if AT_OK.search(tail) and tail not in SKIP_AT: al.append(tail)
    if v == 'SeatGeek Stadium': al += SEATGEEK_FORMER
    venues.append([v, 2 if v in VT2 else 3 if v in VT3 else 4] + al)

json.dump(dict(source='Wikipedia team/stadium lists, fetched ' + time.strftime('%Y-%m-%d'), teams=teams, venues=venues), open(D + 'minors.json', 'w'), indent=0, ensure_ascii=False)
print(len(teams), 'teams,', len(venues), 'venues ->', D + 'minors.json')
