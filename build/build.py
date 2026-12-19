"""Build Ballion's data.json from hand lists + real sports databases."""
import csv, json, re, unicodedata, sys, collections, os, math, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from hand2 import get as hand2
D = os.environ.get('SCORILLION_DATA', os.path.join(ROOT, 'data')) + '/'  # raw data folder
L = D + 'lahman/baseballdatabank-2021.2/core/'

LETTERS = str.maketrans({'ø': 'o', 'æ': 'ae', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'þ': 'th', 'œ': 'oe', 'ı': 'i'})
def norm(s):
    s = unicodedata.normalize('NFD', s.lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('ß', 'ss').replace('&', ' and ')
    s = s.translate(LETTERS)  # letters NFD can't split: Ødegaard, Bjørgen, Dæhlie, Włodarczyk
    s = re.sub(r"['’`.]", '', s); s = re.sub(r'[^a-z0-9]+', ' ', s)
    s = re.sub(r'\b(the|jr|sr|iii|ii|iv)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()
def key(s): return norm(s).replace(' ', '')
def tcase(n):
    return ' '.join(w.capitalize() if (w.isupper() and len(w) > 1) else w for w in n.split())

def parse_tiers(t):
    out = []
    for tier, s in enumerate(t):
        for raw in s.split(';'):
            raw = raw.strip()
            if not raw or raw.endswith('?') or re.search(r'\bdupe?\b', raw): continue
            parts = [p.strip() for p in raw.split('|') if p.strip() and not p.strip().endswith('?')]
            if parts: out.append([parts[0], tier] + parts[1:])
    return out

JUNK = re.compile(r'^(Template|Category|Portal|Wikipedia):|^List of |^All-time .* roster$| all-time roster$', re.I)

class Cat:
    def __init__(s, id, label, q, hint, fam=None):
        s.id, s.label, s.q, s.hint, s.fam = id, label, q, hint, fam or id
        s.e = collections.OrderedDict()   # key -> [name,tier,alts...]
    def add(s, name, tier, alts=()):
        name = name.strip()
        if not name or JUNK.search(name): return   # Wikipedia page titles that leaked in from categories (Template:..., All-time X roster)
        k = key(name)
        if not k: return
        if k in s.e:
            cur = s.e[k]; cur[1] = min(cur[1], tier)
            for a in alts:
                if a and a not in cur[2:] and a != cur[0]: cur.append(a)
        else: s.e[k] = [name, tier] + [a for a in alts if a and a != name]
    def out(s):
        d = dict(id=s.id, fam=s.fam, label=s.label, q=s.q, hint=s.hint, e=list(s.e.values()))
        if getattr(s, 'vr', 0): d['vr'] = 1
        if getattr(s, 'once', 0): d['x'] = 1   # deep cut: plays once, never repeats   # a variation of a broad prompt: rests 4+ weeks after its parent (slateFor VAR_GAP)
        return d

CATS = []
old = json.load(open(os.path.join(HERE, 'old_cats.json')))
HAND = {c['id']: c for c in old + hand2()}
def hand_entries(cid): return parse_tiers(HAND[cid]['t'])

# fame maps for overriding data tiers: full-name key -> best tier (also first+last key)
def fame_from(*cids):
    m = {}
    for cid in cids:
        for e in hand_entries(cid):
            for n in [e[0]] + e[2:]:
                k = key(n); m[k] = min(m.get(k, 9), e[1])
    return m
def fl_key(name):
    t = norm(re.sub(r'\(.*?\)', '', name)).split()
    return (t[0] + t[-1]) if len(t) >= 2 else ''.join(t)
# Same person, different first-name form across lists (Sarah, Dec 11: "Alexander Ovechkin" on the Conn Smythe list
# never matched "Alex Ovechkin" on the NHL list, so a household name played as a sleeper). Fallback only, after an exact match.
FIRST_EQ = {}
for _grp in ('alexander alex aleksander alexandr', 'michael mike', 'matthew matt', 'christopher chris', 'nicholas nick nicolas',
             'daniel dan danny', 'thomas tom tommy', 'joseph joe joey', 'james jim jimmy', 'william bill billy will willie',
             'robert bob bobby rob robbie', 'david dave', 'steven steve stephen', 'anthony tony', 'edward ed eddie', 'benjamin ben',
             'samuel sam', 'zachary zach zack', 'jacob jake', 'nathan nate nathaniel', 'andrew andy', 'gregory greg', 'jeffrey jeff',
             'patrick pat', 'richard rick rich ricky', 'ronald ron ronnie', 'kenneth ken kenny', 'lawrence larry', 'frederick fred freddie',
             'charles charlie chuck', 'vincent vince', 'jonathan jon', 'timothy tim', 'douglas doug', 'gerald jerry', 'raymond ray'):
    _w = _grp.split()
    for _x in _w: FIRST_EQ[_x] = _w[0]
def canon_key(name):
    t = norm(re.sub(r'\(.*?\)', '', name)).split()
    if len(t) >= 2: t[0] = FIRST_EQ.get(t[0], t[0])
    return ''.join(t)

# ---------- static hand categories (those not superseded by data) ----------
data_backed = {'f1', 'wc', 'mlb', 'qb', 'nba'}
for cid, c in HAND.items():
    cat = Cat(cid, c['label'], c['q'], c.get('hint', ''))
    for e in hand_entries(cid): cat.add(e[0], e[1], e[2:])
    if cid in data_backed:
        cat.id = cid + '_hand'; cat.fam = cid   # keep, but data versions below add more
    CATS.append(cat)
# The old hand NBA (All-Star) list stays as its own prompt; mark others to be replaced
CATS = [c for c in CATS if c.id not in ('f1_hand', 'wc_hand', 'qb_hand')]
for c in CATS:
    if c.id == 'nba_hand': c.id = 'nba'; c.fam = 'nba_as'
    if c.id == 'mlb_hand': c.id = 'mlb'; c.fam = 'mlb_as'

# Sarah, Dec 9: hand lists get a real source (build/wiki_lists.py, build/wiki_cats.py). A source name whose words match an
# existing answer in another order (Ko Jin-young / Jin Young Ko) becomes that answer's alias instead of a second answer.
NOT_SAME_CLUB = {'AFC Wimbledon', 'A.F.C. Blackpool', 'A.F.C. Liverpool', 'FC Lyon', "FC Rànger's", 'BK Derby', 'CD Villa'}   # separate clubs that share a core name
def add_source(cid, names, tier=4, strict=False, uniq_alias=False):
    c = [x for x in CATS if x.id == cid][0]
    tok = lambda n: tuple(sorted(re.findall(r'[a-z0-9]+', norm(n).replace('-', ' '))))
    have = {tok(n): e for e in c.e.values() for n in [e[0]] + e[2:]}
    # strict sources: "FC Bayern Munich" / "SSC Napoli" are the hand entry's club under its formal name, not a new
    # deep cut (else the formal name scored 85 while "Bayern" scored 10); club-type words are dropped to compare
    TYPE = r'\b(fc|cf|afc|acf|sc|ac|ssc|sv|bk|fk|if|cd|ud|sd|rc|rcd|as|ss|us|calcio|football club|de)\b'
    tok2 = lambda n: tuple(sorted(re.findall(r'[a-z0-9]+', re.sub(TYPE, ' ', norm(n).replace('-', ' ').replace('.', ' ')))))
    hand2 = {tok2(e[0]): e for e in c.e.values() if tok2(e[0]) and e[1] < 4} if strict else {}   # primary names of tiered hand entries only
    names = list(names)
    # uniq_alias (school lists): an alias shared by two source entries ("Spartans": Michigan State, San Jose State,
    # Norfolk State...) can't identify a hand entry, else San Jose State's names were filed under Michigan State.
    # Rivalries keep merging on shared aliases (football/basketball articles of one rivalry).
    acnt = {}
    for n, al in names:
        for x in {tok(a) for a in al}: acnt[x] = acnt.get(x, 0) + 1
    for n, al in names:
        e = next((have[tok(x)] for x in ([n] if strict else [n] + [a for a in al if not uniq_alias or acnt.get(tok(a), 0) < 2]) if tok(x) in have), None)
        if e is None and strict and tok2(n) and n not in NOT_SAME_CLUB: e = hand2.get(tok2(n))
        if e is None: c.add(n, tier); e = have[tok(n)] = c.e[key(n)]
        for x in [n] + list(al):
            if strict and have.get(tok(x), e) is not e: continue   # "Arsenal" (FK Arsenal Tivat's short name) stays Arsenal's
            if key(x) != key(e[0]) and x not in e[2:]: e.append(x)
            have.setdefault(tok(x), e)
def source_names(f):
    out = {}
    for v in json.load(open(f)).values():
        for n in v: out.setdefault(n, set()).update(v[n] if isinstance(v, dict) else ())
    return sorted(out.items())
if os.path.exists(D + 'nick_wiki.json'): add_source('nick', [(n, ()) for n in json.load(open(D + 'nick_wiki.json'))['nick']])
def rivalry_names(f):
    """Wikipedia rivalry category articles -> (name, aliases): "Celtics–Lakers rivalry" also answers to
    Celtics vs Lakers / Lakers vs Celtics / Celtics Lakers; "Holy War (BYU–Utah)" to Holy War and BYU vs Utah."""
    out = {}
    import html
    for cat, titles in json.load(open(f)).items():
        cat = html.unescape(cat); titles = [html.unescape(t) for t in titles]
        if re.search(r'high school|chess|esports|squash|video game|television|culture|Sport in', cat, re.I): continue
        for t in titles:
            if re.search(r'^\d|^(List|History|Template|Portal)|Test,| series$|\bfinal\b|knockout|season|team in| in \d{4}|Festival|stadium|League$|Cup$ ', t): continue
            if re.search(r'\d{4}', t) and not re.search(r'rivalry|derby', t, re.I): continue
            core = re.sub(r'\s+(?:(?:college |men\'s |women\'s |international |club )?(?:football|basketball|soccer|hockey|ice hockey|baseball|rugby union|rugby league|rugby|sports|cricket)\s+)?(rivalry|rivalries)$', '', t).strip()
            al = set()
            m = re.match(r'^(.*?)\s*\(([^)]+)\)$', core)
            if m and not re.search(r'[A-Za-z]', m.group(2)): m = None; core = re.sub(r'\s*\([^)]*\)$', '', core)
            pair = m.group(2) if m else core
            if m: al.add(m.group(1))
            if pair.count('–') == 1 and len(pair) < 60:
                a, b = [x.strip() for x in pair.split('–')]
                al |= {f'{a} vs {b}', f'{b} vs {a}', f'{a} {b}', f'{b} {a}', f'{a}-{b}'}
            if core != t: al.add(core)
            out.setdefault(t, set()).update(x for x in al if x and x != t)
    return sorted(out.items())
if os.path.exists(D + 'rivalry_wiki.json'): add_source('rivalry', rivalry_names(D + 'rivalry_wiki.json'))
# Sarah, Dec 18 (Bhaag Milkha Bhaag): sports movies from Wikipedia's whole Category:Sports films tree (every country/language)
# + the "List of <sport> films" pages (build/wiki_films.py); build/movies_merge.py patches a live c_movies.json the same way
if os.path.exists(D + 'movies_wiki.json'):
    from wiki_films_names import film_names
    _fn = film_names(D + 'movies_wiki.json'); add_source('movies', _fn)
    from wiki_films_names import norm as _fnorm
    _ok = {_fnorm(x) for n, al in _fn for x in [n, *al]}
    _mc = [x for x in CATS if x.id == 'movies'][0]   # sourced lists only (Sarah, Dec 16): hand titles Wikipedia doesn't list drop out
    for _k in [k for k, e in _mc.e.items() if not any(_fnorm(x) in _ok for x in [e[0]] + e[2:])]: del _mc.e[_k]
def club_names(f):
    """build/wiki_clubs.py: clubs in top-flight season tables + league club categories. "Arsenal F.C.|Arsenal" ->
    Arsenal (aliases Arsenal F.C.); "FC Basel" also answers to Basel."""
    d = json.load(open(f)); out = {}
    links = [x for L in d.get('seasons', {}).values() for v in L.values() for x in v] + [x for v in d.get('cats', {}).values() for x in v] + [x for v in d.get('lists', {}).values() for x in v]
    for x in links:
        tgt, _, disp = x.partition('|')
        tgt = re.sub(r'^:[a-z]{2}:', '', tgt).strip(); full = re.sub(r'\s*\([^)]*\)$', '', tgt).strip()
        if not full or re.search(r'^:?(List|Template|Category)|football clubs$|national|League|Division|season', full) or re.search(r'football clubs$', full, re.I): continue
        if re.search(r'\s(B|C|II|III|Reserves|U\d\d)$|^Jong ', full): continue   # reserve / B teams
        full = re.sub(r'^(?:Football Club|Futbol Club|Fußball-Club)\s+', '', full)
        name = re.sub(r'\s+(F\.C\.|A\.F\.C\.|FC|AFC|C\.F\.|CF|F\.K\.|S\.C\.|Football Club|Football|Club)$', '', full).strip()
        if len(name) < 4 or name.lower() in ('football', 'united', 'city', 'town', 'club', 'athletic', 'sporting', 'rovers', 'wanderers', 'real', 'calcio'): continue
        al = out.setdefault(name, set())
        if full != name: al.add(full)
        if disp and disp.strip() != name: al.add(re.sub(r"'''?", '', disp).strip())
        m = re.match(r'^(?:1\. FC|FC|SC|SV|FK|NK|SK|AC|AS|KS|PFC|MFK|HNK|GNK|RNK|AFC|CF|CD|UD|RC|RCD|SD|US|SSC|SS|ACF|VfL|VfB|TSG|BSC|KSV|KV|KRC|RSC|R\.|IF|IK|BK|FF|PAOK|AO|GS|FCSB)\s+(.{4,})$', name)
        if m: al.add(m.group(1))
        m = re.match(r'^(.{4,}?)\s+(?:IF|IS|IK|BK|FF|SK|JK|J\.K\.|S\.K\.|A\.Ş\.|CF|C\.F\.|SAD|KV|FK|BV|SC|AC|FC|1909|1905|05)$', name)
        if m: al.add(m.group(1))
        m = re.match(r'^(?:C\.F\.|S\.C\.|A\.C\.|F\.C\.|Stade Malherbe|Stade|Olympique de|Olympique|Racing Club de|Real Club|Club)\s+(.{4,})$', name)
        if m: al.add(m.group(1))
    return sorted((n, {a for a in al if a and a != n}) for n, al in out.items())
if os.path.exists(D + 'clubs_wiki.json'): add_source('clubs', club_names(D + 'clubs_wiki.json'), strict=True)
# Dec 11 audit: "Olympiakos" is Olympiacos Piraeus's spelling, not only Olympiakos Nicosia's alias
for c in CATS:
    if c.id != 'clubs': continue
    DROP = {'Olympiakos Nicosia': {'Olympiakos'}}
    ADD = {'Olympiacos': ['Olympiakos', 'Olympiakos Piraeus', 'Olympiacos Piraeus']}
    for e in c.e.values():
        if e[0] in DROP: e[2:] = [x for x in e[2:] if x not in DROP[e[0]]]
        for x in ADD.get(e[0], []):
            if x not in e[2:]: e.append(x)
for _cid, _f in (('golf', 'golf'), ('tennis', 'tennis'), ('nba', 'nba_as'), ('d1hoops', 'd1hoops')):
    if os.path.exists(D + _f + '_wiki.json'): add_source(_cid, source_names(D + _f + '_wiki.json'), uniq_alias=_cid == 'd1hoops')
# "plays in NCAA Division I" is present tense: programs that left D1 (Hartford, Centenary...) no longer count
if os.path.exists(D + 'd1hoops_wiki.json'):
    _c = [x for x in CATS if x.id == 'd1hoops'][0]
    _tok = lambda n: tuple(sorted(re.findall(r'[a-z0-9]+', norm(n).replace('-', ' '))))
    _ok = {_tok(x) for n, al in source_names(D + 'd1hoops_wiki.json') for x in [n] + list(al)}
    for _k in [k for k, e in _c.e.items() if not any(_tok(x) in _ok for x in [e[0]] + e[2:])]: del _c.e[_k]
# Women's soccer = every player in Wikipedia's women's league,
# World Cup and national-team player categories (build/wiki_cats.py wsoccer).
if os.path.exists(D + 'wsoccer_wiki.json'):
    _ws = [c for c in CATS if c.id == 'wsoccer'][0]
    for t in sorted({t for v in json.load(open(D + 'wsoccer_wiki.json')).values() for t in v}):
        if re.match(r'(List of|Template|Wikipedia|Portal)', t): continue
        n = re.sub(r'\s*\([^)]*\)$', '', t).strip()
        if len(n.split()) >= 2 or (len(n) >= 4 and n[0].isupper()): _ws.add(n, 4)

FAMS = []  # templated families

# ---------- NBA: every player (nba_api static) ----------
from nba_api.stats.static import players as nbap
fame = fame_from('nba')
nba = Cat('nba_all', 'NBA', 'Name anyone who has played in the NBA.', 'All 75+ seasons. Benchwarmers count.')
for e in hand_entries('nba'): nba.add(e[0], e[1], e[2:])
extra_nba = {"Jalen Green":2,"Coby White":3,"Austin Reaves":2,"Cooper Flagg":1,"Dylan Harper":2,"Ace Bailey":2,"Stephon Castle":2,"Zaccharie Risacher":3,"Amen Thompson":2,"Ausar Thompson":3,"Chet Holmgren":2,"Jalen Duren":3,"Franz Wagner":2,"Moritz Wagner":3,"Josh Giddey":2,"Josh Hart":2,"OG Anunoby":2,"Mikal Bridges":2,"Derrick White":2,"Marcus Smart":2,"Lonzo Ball":2,"LaMelo Ball":1,"Bronny James":1,"Jamal Murray":2,"Aaron Gordon":2,"Michael Porter Jr.":2,"Dennis Schroder":3,"Buddy Hield":3,"Bogdan Bogdanovic":3,"Jonas Valanciunas":3,"Steven Adams":2,"Kelly Oubre Jr.":3,"Tobias Harris":3,"Tyler Herro":2,"Duncan Robinson":3,"Jordan Poole":2,"Andrew Wiggins":2,"Jonathan Kuminga":3,"Brandin Podziemski":3,"Alex Caruso":2,"Jarrett Allen":3,"Max Strus":3,"De'Aaron Fox":2,"Keegan Murray":3,"Malik Monk":3,"Zach LaVine":2,"Nikola Vucevic":2,"Lu Dort":3,"Isaiah Hartenstein":3,"Naz Reid":3,"Rudy Gobert":2,"Mike Conley":2,"Julius Randle":2,"Jaden McDaniels":3,"Deni Avdija":3,"Shaedon Sharpe":3,"Scoot Henderson":3,"Anfernee Simons":3,"Jusuf Nurkic":3,"Jerami Grant":3,"Kyle Kuzma":3,"Jordan Clarkson":3,"Collin Sexton":3,"Walker Kessler":3,"Keyonte George":3,"Brandon Miller":2,"Miles Bridges":3,"Terry Rozier":3,"Mark Williams":3,"RJ Barrett":2,"Immanuel Quickley":3,"Jakob Poeltl":3,"Gradey Dick":3,"Jabari Smith Jr.":3,"Jalen Suggs":3,"Wendell Carter Jr.":3,"Herbert Jones":3,"Trey Murphy III":3,"Dejounte Murray":2,"Zach Edey":2,"Desmond Bane":2,"Santi Aldama":3,"Ja Morant":1,"Bilal Coulibaly":3,"Alex Sarr":3,"Jordan Hawkins":3,"Onyeka Okongwu":3,"Jalen Johnson":2,"Dyson Daniels":3,"Clint Capela":3,"Bobby Portis":3,"Brook Lopez":2,"Kevin Huerter":3,"Daniel Gafford":3,"Dereck Lively II":3,"P.J. Washington":3,"Klay Thompson":1,"Jaden Ivey":3,"Ausar":3,"Tari Eason":3,"Fred VanVleet":2,"Victor Oladipo":2,"Lonnie Walker IV":4,"Ben Simmons":2,"Cam Thomas":3,"Nic Claxton":3,"Spencer Dinwiddie":3,"Cam Johnson":3,"Norman Powell":3,"Ivica Zubac":3,"Kris Dunn":3,"Russell Westbrook":1,"Bradley Beal":2,"Grayson Allen":3,"Royce O'Neale":4,"Nick Richards":4,"Jalen Brunson":1,"Mitchell Robinson":3,"Karl-Anthony Towns":1,"Kel'el Ware":3,"Nikola Jovic":3,"Jaime Jaquez Jr.":3,"Andrew Nembhard":3,"Bennedict Mathurin":3,"Pascal Siakam":2,"Myles Turner":2,"T.J. McConnell":3,"Obi Toppin":3,"Aaron Nesmith":3,"Kawhi Leonard":1,"James Harden":1,"Kris Middleton":2,"Malik Beasley":3,"Gary Trent Jr.":3,"Damian Lillard":1,"Kevin Porter Jr.":3,"Matas Buzelis":3,"Josh Green":4,"Cason Wallace":3,"Kon Knueppel":2,"VJ Edgecombe":2,"Tre Johnson":3,"Egor Demin":3,"Jeremiah Fears":3,"Collin Murray-Boyles":3,"Khaman Maluach":3,"Derik Queen":3,"Kasparas Jakucionis":3}
for n, t in extra_nba.items(): nba.add(n, t)
for p in nbap.get_players():
    n = p['full_name']; k = key(n)
    t = fame.get(k, fame.get(fl_key(n)))
    if t is None: t = 3 if p['is_active'] else 4
    nba.add(n, t)
CATS.append(nba)

# ---------- NFL (nflverse players) ----------
# Sarah, Dec 18: all time. nflverse players.csv (1974 on) + 1920-73 rosters and Wikipedia drafts (build/nfl_pre74.py)
from nfl_rows import nfl_rows
nfl = nfl_rows()
star = {  # hand fame for non-QBs
 0: "Jerry Rice;Randy Moss;Travis Kelce;Rob Gronkowski;Justin Jefferson;Tyreek Hill;Emmitt Smith;Barry Sanders;Walter Payton;Adrian Peterson;Christian McCaffrey;Derrick Henry;Saquon Barkley;Lawrence Taylor;Ray Lewis;J.J. Watt;Aaron Donald;Deion Sanders;Reggie White;Justin Tucker;Adam Vinatieri;Pat McAfee;Ja'Marr Chase;Calvin Johnson",
 1: "Larry Fitzgerald;Terrell Owens;Tony Gonzalez;Davante Adams;CeeDee Lamb;Cooper Kupp;Puka Nacua;Odell Beckham Jr.;Julio Jones;Antonio Brown;DK Metcalf;Stefon Diggs;A.J. Brown;Amon-Ra St. Brown;Marvin Harrison;Michael Irvin;Cris Carter;Steve Smith Sr.;Chad Johnson;Ochocinco;Megatron;LaDainian Tomlinson;Marshawn Lynch;Bijan Robinson;Jahmyr Gibbs;Ashton Jeanty;Eric Dickerson;Marcus Allen;Bo Jackson;Marshall Faulk;Edgerrin James;Frank Gore;Le'Veon Bell;Ezekiel Elliott;Alvin Kamara;Josh Jacobs;Jonathan Taylor;Shaun Alexander;Thurman Thomas;Curtis Martin;Tony Dorsett;Earl Campbell;Terrell Davis;Jamal Lewis;Priest Holmes;Clinton Portis;Reggie Bush;Micah Parsons;T.J. Watt;Myles Garrett;Ed Reed;Troy Polamalu;Brian Urlacher;Charles Woodson;Champ Bailey;Darrelle Revis;Richard Sherman;Michael Strahan;Bruce Smith;Derrick Thomas;Junior Seau;Von Miller;Nick Bosa;Sauce Gardner;Jalen Ramsey;Ronnie Lott;Mike Singletary;Jason Taylor;Dwight Freeney;Julius Peppers;Jared Allen;Khalil Mack;Sean Taylor;Bobby Wagner;Luke Kuechly;Patrick Willis;Jevon Kearse;Warren Sapp;Ndamukong Suh;Joey Bosa;Aidan Hutchinson;Maxx Crosby;Fred Warner;Derwin James;Jalen Carter;Chris Jones;Morten Andersen;Ray Guy;Sebastian Janikowski;Shane Lechler;Brandon Aubrey;Harrison Butker;Jason Elam;Gary Anderson;George Kittle;Mark Andrews;Brock Bowers;Sam LaPorta;Trey McBride;Jason Witten;Antonio Gates;Shannon Sharpe;Jimmy Graham;Greg Olsen;Zach Ertz;Kellen Winslow;Mike Ditka;Malik Nabers;Garrett Wilson;Chris Olave;Drake London;Nico Collins;Mike Evans;Chris Godwin;DeVonta Smith;Jaylen Waddle;Deebo Samuel;Brandon Aiyuk;Tee Higgins;Rashee Rice;Xavier Worthy;Brian Thomas Jr.;Ladd McConkey;Jaxon Smith-Njigba;Zay Flowers;Terry McLaurin;DJ Moore;Keenan Allen;Mike Williams;Amari Cooper;Jarvis Landry;Tyler Lockett;Adam Thielen;Hines Ward;Wes Welker;Julian Edelman;Andre Johnson;Reggie Wayne;Torry Holt;Isaac Bruce;Andre Reed;James Lofton;Tim Brown;Sterling Sharpe;Herman Moore;Joe Horn;DeAndre Hopkins;Demaryius Thomas;Dez Bryant;Josh Gordon;Alshon Jeffery;Brandon Marshall;Vincent Jackson;Roddy White;Victor Cruz;Kenny Golladay;Allen Robinson;Kenny Stills? ;Breece Hall;Kyren Williams;James Cook;De'Von Achane;Jalen? ;Joe Mixon;Aaron Jones;Nick Chubb;Dalvin Cook;Austin Ekeler;David Johnson;Todd Gurley;Leonard Fournette;Kareem Hunt;Melvin Gordon;Chris Johnson;Arian Foster;Ray Rice;Maurice Jones-Drew;Steven Jackson;Brian Westbrook;Willis McGahee;Fred Taylor;Ricky Williams;Corey Dillon;Jerome Bettis;Eddie George;Ahman Green;Tiki Barber;Warrick Dunn;Garrison Hearst;Ricky Watters;Barry Foster;Natrone Means;Herschel Walker;Roger Craig;John Riggins;Franco Harris;O.J. Simpson;Larry Csonka;Jim Brown;Gale Sayers;Kenny Easley? "}
starfame = {}
for t, s in star.items():
    for n in s.split(';'):
        n = n.strip()
        if n and not n.endswith('?'): starfame[key(n)] = t
qbfame = fame_from('qb')
def nfl_tier(r):
    n = r['display_name']; k = key(n)
    for m in (qbfame, starfame):
        if k in m: return m[k]
    try: yrs = int(r['last_season'] or r['rookie_season'] or 0) - int(r['rookie_season'] or 0) + 1
    except: yrs = 1
    rnd = r['draft_round']
    if yrs >= 11 or (rnd == '1' and yrs >= 7): return 2
    if yrs >= 5 or rnd == '1': return 3
    return 4
POS = {
 'qb':('Quarterbacks','Name a quarterback who has played in an NFL game.','Since 1974 in the database, plus the legends.',{'QB'}),
 'nfl_wr':('Receivers','Name an NFL wide receiver or tight end.','Anyone who has suited up, stars to special teamers.',{'WR','TE'}),
 'nfl_rb':('Running backs','Name an NFL running back or fullback.','Bell cows, scatbacks, goal-line guys.',{'RB','FB'}),
 'nfl_def':('Defense','Name an NFL defensive player.','Linemen, linebackers, corners, safeties.',{'DE','DT','NT','DL','LB','OLB','ILB','MLB','DB','CB','S','SAF','FS'}),
 'nfl_st':('Special teams','Name an NFL kicker, punter or long snapper.','The most niche prompt in the building.',{'K','P','LS'}),
 'nfl_ol':('O-line','Name an NFL offensive lineman.','Tackles, guards and centers. Respect the big guys.',{'OT','G','C','OL','T'}),
}
# every position nflverse seasonal rosters list: two-way players (Travis Hunter) and 3-4 OLBs count at each
NPOS_ALL = json.load(open(D + 'nfl_pos.json')) if os.path.exists(D + 'nfl_pos.json') else {}
for cid,(lab,q,h,ps) in POS.items():
    c = Cat(cid, lab, q, h)
    if cid == 'qb':
        for e in hand_entries('qb'): c.add(e[0], e[1], e[2:])
    for n, t in starfame.items(): pass
    for r in nfl:
        if ps & ({r['position']} | set(NPOS_ALL.get(r['gsis_id'], []))): c.add(r['display_name'], nfl_tier(r))
    if cid == 'nfl_rb':
        for n in star[1].split(';'):
            pass
    CATS.append(c)
# hand-add pre-1974 legends to positions
pre = {'nfl_rb':"Jim Brown;Gale Sayers;O.J. Simpson;Larry Csonka;Franco Harris;Paul Hornung;Jim Taylor;Lenny Moore;Hugh McElhenny;Joe Perry;Marion Motley;Steve Van Buren;Ollie Matson;Red Grange;Bronko Nagurski;Jim Thorpe;Ernie Nevers",
       'nfl_wr':"Don Hutson;Lance Alworth;Raymond Berry;Paul Warfield;Fred Biletnikoff;Charley Taylor;Bob Hayes;Elroy Hirsch;Mike Ditka;John Mackey;Kellen Winslow;Dave Casper;Lynn Swann;John Stallworth;Steve Largent;Charlie Joiner;Drew Pearson",
       'nfl_def':"Dick Butkus;Deacon Jones;Merlin Olsen;Joe Greene;Jack Lambert;Jack Ham;Mel Blount;Ray Nitschke;Chuck Bednarik;Night Train Lane;Dick LeBeau;Willie Lanier;Bob Lilly;Alan Page;Carl Eller;Willie Davis;Herb Adderley;Sam Huff;Gino Marchetti;Jack Youngblood;Lee Roy Selmon;Ted Hendricks;Mike Curtis",
       'nfl_st':"Jan Stenerud;Lou Groza;George Blanda;Tom Dempsey;Garo Yepremian;Nick Lowery;Pat Summerall;Mark Moseley;Ray Guy;Sammy Baugh",
       'nfl_ol':"Anthony Munoz;Jim Otto;Forrest Gregg;Art Shell;Gene Upshaw;John Hannah;Larry Allen;Jonathan Ogden;Walter Jones;Orlando Pace;Bruce Matthews;Mike Webster;Dwight Stephenson;Jim Parker;Joe Thomas;Jason Kelce;Zack Martin;Trent Williams;Quenton Nelson;Lane Johnson;Tyron Smith;Penei Sewell;Jordan Mailata;Michael Oher;Will Shields;Randall McDaniel;Tony Boselli;Steve Hutchinson;Alan Faneca;Kevin Mawae;Jeff Saturday;Maurkice Pouncey;Travis Frederick;Creed Humphrey;Frank Ragnow;Andrew Whitworth;Jahri Evans;Logan Mankins;Marshal Yanda;Chris Samuels;Willie Roaf;Gary Zimmerman;Russ Grimm;Joe Jacoby;Jackie Slater;Ron Yary;Mike Munchak;Jerry Kramer;Ray? "}
for c in CATS:
    if c.id in pre:
        for n in pre[c.id].split(';'):
            n = n.strip()
            if n and not n.endswith('?'): c.add(n, 1 if key(n) in starfame and starfame[key(n)] <= 1 else 2)
    if c.id == 'nfl_ol':
        for n in pre['nfl_ol'].split(';')[:4]: c.add(n.strip(), 1)
    # kickers/punters listed K or P on nflverse seasonal rosters 1920-1973 (Sarah, Dec 13 preview: Don Chandler, Tommy Davis, Ben Agajanian bricked)
    if c.id == 'nfl_st' and os.path.exists(D + 'nfl_st_pre74.json'):
        for n, yrs in sorted(json.load(open(D + 'nfl_st_pre74.json')).items()): c.add(n, 3 if len(yrs) >= 5 else 4)
    # long snappers before nflverse had an LS position (listed C/TE/LB/G): Wikipedia "American football long snappers"
    # (data/ls_wiki.json) when the name matches exactly one nflverse player (Trey Junkin, Steve DeOssie; Sarah, Dec 14)
    if c.id == 'nfl_st' and os.path.exists(D + 'ls_wiki.json'):
        byn = collections.Counter(key(r['display_name']) for r in nfl)
        LS_TIER = {'Mike Webster': 2, 'Rob Ninkovich': 3}
        for t_ in json.load(open(D + 'ls_wiki.json')):
            n = re.sub(r'\s*\(.*\)$', '', t_)
            if byn[key(n)] == 1 or n in ('Mike Morris', 'Ryan Benjamin'): c.add(n, LS_TIER.get(n, 4))
# Transfers nflverse misses (it often keeps only the last school: Feleipe Franks = Arkansas, never Florida; Sarah, Dec 15).
# Wikipedia "<Team> football players" categories (build/wiki_college_players.py fb -> data/college_wiki_fb.json) add the
# player at every school he played for (appended to his college_name). Each category is matched to nflverse's school name by majority vote of its
# unique-name players. A title is added to another school only when it is one nflverse player (no namesake), has no
# suffix/disambiguator that contradicts him, and the same Wikipedia article is also in a category of a school nflverse
# already lists for him (no school in nflverse = skipped). That cross-check keeps namesakes out (John Brantley the Gators QB
# is not the 1989 Georgia linebacker).
CFB_TRANSFERS = collections.defaultdict(set)
if os.path.exists(D + 'college_wiki_fb.json'):
    _byk = collections.defaultdict(list)
    for r in nfl: _byk[key(r['display_name'])].append(r)
    POSW = {'QB': 'quarterback', 'RB': 'running back', 'FB': 'fullback', 'WR': 'wide receiver', 'TE': 'tight end', 'OL': 'lineman', 'T': 'tackle',
            'DL': 'lineman', 'LB': 'linebacker', 'DB': 'back', 'CB': 'cornerback', 'S': 'safety', 'SAF': 'safety', 'K': 'kicker', 'P': 'punter',
            'DE': 'defensive end', 'DT': 'defensive tackle', 'OT': 'tackle', 'G': 'guard', 'OG': 'guard', 'C': 'center', 'LS': 'long snapper', 'SPEC': 'kicker'}
    def _cols(r): return {c.strip() for c in r['college_name'].split(';') if c.strip() and c.strip() != 'NA'}
    def _match(t):
        m = re.match(r'^(.*?)(?:\s*\(([^)]*)\))?$', t); base, dis = m.group(1), (m.group(2) or '')
        rs = _byk.get(key(base), [])
        if len(rs) != 1: return None
        r = rs[0]
        suf = re.search(r'\b(II|III|IV|V)$', base)
        if suf and not r['display_name'].endswith(suf.group(1)): return None
        if dis:
            d_ = dis.lower(); yr = re.search(r'born (\d{4})', d_)
            if yr and r['birth_date'][:4] != yr.group(1): return None
            if re.search(r'coach|executive|official|politician|baseball|basketball|actor|wrestler', d_): return None
            rest = re.sub(r',?\s*born \d{4}', '', d_).strip(' ,')
            pw = {POSW.get(r['position'], '?'), POSW.get(r['position_group'], '?')}
            if rest and rest not in ('american football', 'gridiron football', 'football', 'american football player') and not any(w in rest for w in pw):
                return None
        return r
    _cw = json.load(open(D + 'college_wiki_fb.json', encoding='utf-8'))
    _hits, _school = {}, {}
    for cat_, titles in _cw.items():
        hs = [(t_, _match(t_)) for t_ in titles]; hs = [(t_, r) for t_, r in hs if r]
        votes = collections.Counter(c for _, r in hs for c in _cols(r))
        if not votes: continue
        sc, nv = votes.most_common(1)[0]
        if nv >= 3 and nv >= 0.5 * len(hs): _school[cat_] = sc; _hits[cat_] = hs
    _title_schools = collections.defaultdict(set)
    for cat_, hs in _hits.items():
        for t_, _ in hs: _title_schools[t_].add(_school[cat_])
    _add = []
    for cat_, hs in _hits.items():
        sc = _school[cat_]
        for t_, r in hs:
            have = _cols(r)
            if sc in have: continue
            if not have or not (have & _title_schools[t_]): continue   # no school to cross-check (Tyler Moore, 2026 TE, is not the
            # Florida/Nebraska lineman), or the cross-check failed: likely a namesake
            CFB_TRANSFERS[sc].add(r['display_name']); _add.append((r, sc))
    for r, sc in _add:   # every later use of college_name (nfl_college, conferences, D3, more.py) sees the transfer school
        if sc not in _cols(r): r['college_name'] = (r['college_name'] + '; ' + sc) if _cols(r) else sc
    print('  cfb transfers from Wikipedia:', sum(len(v) for v in CFB_TRANSFERS.values()), 'adds over', len(CFB_TRANSFERS), 'schools')
# NFL college template
fam_rows = collections.defaultdict(set)
for r in nfl:
    # transfers list every school ("Florida State; Oregon State; Clemson"): count the player at each one
    for c in r['college_name'].split(';'):
        if c.strip(): fam_rows[c.strip()].add(r['display_name'])
# the schools (and their order) stay exactly as they were before transfers were split, so no prompt is added
# and played days never reshuffle
NFL_COLLEGES = ['Pittsburgh', 'Nebraska', 'Clemson', 'Tennessee', 'Notre Dame', 'Florida State', 'Syracuse', 'Michigan', 'Texas A&M', 'USC',
                'Texas', 'Penn State', 'Ohio State', 'LSU', 'Georgia', 'Oklahoma State', 'Stanford', 'Miami', 'Alabama', 'Florida']
people = {}
for r in nfl:
    people[r['display_name']] = min(people.get(r['display_name'], 9), nfl_tier(r))
FAMS.append(dict(fam='nfl_college', label='NFL by college', q='Name an NFL player who played college football at {v}.', hint='Any position, any NFL era since 1974.',
                 people=people, variants={v: fam_rows[v] for v in NFL_COLLEGES}, known=5))

# ---------- MLB (Lahman 1871-2021) ----------
P = {r['playerID']: r for r in csv.DictReader(open(L + 'People.csv'))}
AS = collections.Counter(r['playerID'] for r in csv.DictReader(open(L + 'AllstarFull.csv')))
HOF = {r['playerID'] for r in csv.DictReader(open(L + 'HallOfFame.csv')) if r['inducted'] == 'Y' and r['category'] == 'Player'}
G = collections.Counter(); TEAMS = collections.defaultdict(set)
franch = {}; fname = {}
for r in csv.DictReader(open(L + 'Teams.csv')):
    franch[(r['yearID'], r['teamID'])] = r['franchID']
    if int(r['yearID']) >= 2015: fname[r['franchID']] = r['name']
for r in csv.DictReader(open(L + 'Appearances.csv')):
    G[r['playerID']] += int(r['G_all'] or 0)
    f = franch.get((r['yearID'], r['teamID']))
    if f: TEAMS[f].add(r['playerID'])
W = collections.Counter(); HR = collections.Counter()
for r in csv.DictReader(open(L + 'Pitching.csv')): W[r['playerID']] += int(r['W'] or 0)
for r in csv.DictReader(open(L + 'Batting.csv')): HR[r['playerID']] += int(r['HR'] or 0)
mfame = fame_from('mlb')
def mname(pid):
    p = P[pid]; return f"{p['nameFirst']} {p['nameLast']}".strip()
def mtier(pid):
    n = mname(pid); k = key(n)
    if k in mfame: return mfame[k]
    a = AS[pid]
    if pid in HOF: return 1
    if a >= 5: return 2
    if a >= 1 or G[pid] >= 1500: return 3
    return 4
# Sarah, Dec 9: the "MLB All-Star or Hall of Famer" prompt (hand list) gets every Lahman All-Star and Hall of Fame
# player, plus 2021+ All-Star rosters from Wikipedia (build/wiki_lists.py mlb_as)
_mas = [x for x in CATS if x.id == 'mlb'][0]
for pid in set(AS) | HOF:
    if pid in P and P[pid]['nameFirst'].strip(): _mas.add(mname(pid), mtier(pid))
if os.path.exists(D + 'mlb_as_wiki.json'):
    add_source('mlb', [(n, ()) for v in json.load(open(D + 'mlb_as_wiki.json')).values() for n in v], 3)
# Sarah, Dec 18: Lahman's AllstarFull skips some named All-Stars (Edward Mujica 2013, Chone Figgins 2009) and stops
# in 2019, so MLB's own Stats API award lists (ALAS/NLAS, every year since 1933) count too (build/mlb_as_api.py)
# A player Lahman knows (MLB id -> Chadwick register -> Lahman) goes in under his Lahman name with MLB's as an alias
# (Al Dark / Alvin Dark), so nobody is listed twice.
def _mlb_as_api():
    if not os.path.exists(D + 'mlb_as_api.json'): return {}
    import glob as _g
    bb2pid = {r['bbrefID']: pid for pid, r in P.items()}
    m2pid = {}
    for f in sorted(_g.glob(D + 'reg/p*.csv')):
        for r in csv.DictReader(open(f, encoding='utf-8')):
            if r['key_mlbam'] and r['key_bbref'] in bb2pid: m2pid[r['key_mlbam']] = bb2pid[r['key_bbref']]
    out = {}   # shown name -> [aliases, selections]
    for v in json.load(open(D + 'mlb_as_api.json')).values():
        for n, i in v:
            pid = m2pid.get(str(i)); shown = mname(pid) if pid in P and P[pid]['nameFirst'].strip() else n
            o = out.setdefault(shown, [set(), 0]); o[1] += 1
            if n != shown: o[0].add(n)
    return out
MLB_AS_API = _mlb_as_api()
def as_api_tier(n, a): return min(mfame.get(key(n), 4), 1 if a >= 10 else 2 if a >= 5 else 3 if a >= 2 else 4)
def add_mlb_as_api(cid):
    for _t in (1, 2, 3, 4):
        add_source(cid, [(n, sorted(al)) for n, (al, a) in MLB_AS_API.items() if as_api_tier(n, a) == _t], _t)
add_mlb_as_api('mlb')
mall = Cat('mlb_all', 'MLB', 'Name anyone who has played in Major League Baseball.', 'Every big leaguer since 1871 counts. Yes, even the cup-of-coffee guys.')
for e in hand_entries('mlb'): mall.add(e[0], e[1], e[2:])
for pid in P:
    if G[pid] > 0 and P[pid]['nameFirst'].strip(): mall.add(mname(pid), mtier(pid))
# Chadwick register (keyed to MLB's own player IDs) adds everyone through the latest season
import glob
lahman_by_bbref = {r['bbrefID']: pid for pid, r in P.items()}
CHAD = []
for f in sorted(glob.glob(D + 'reg/p*.csv')):
    for r in csv.DictReader(open(f, encoding='utf-8')):
        if r['mlb_played_first'] and r['name_last']:
            CHAD.append(r)
for r in CHAD:
    first = (r['name_first'] or '').strip()
    if not first: continue
    n = f"{first} {r['name_last']}".replace('  ', ' ').strip()
    pid = lahman_by_bbref.get(r['key_bbref'])
    if pid and pid in P: continue   # already added with Lahman stats
    span = int(r['mlb_played_last']) - int(r['mlb_played_first']) + 1
    t = mfame.get(key(n), 3 if span >= 8 else 4)
    mall.add(n, t)
# Sarah, Dec 18: cross-check with a second database. Retrosheet rosters 1871-now (build/retrosheet_players.py) add the
# Negro Leagues MLB recognizes (1920-48: Biz Mackey, Leon Day, Jud Wilson...) and Retrosheet's name forms as aliases
# (Giovanny Urshela, Jake Latz, Louie Varland). Joined on Lahman retroID / Chadwick key_retro so nobody is listed twice.
RETRO = json.load(open(D + 'retro_players.json')) if os.path.exists(D + 'retro_players.json') else {}
def _retro_join():
    r2n = {}
    for r in CHAD:
        first = (r['name_first'] or '').strip()
        if r.get('key_retro') and first: r2n[r['key_retro']] = f"{first} {r['name_last']}".replace('  ', ' ').strip()
    for pid, r in P.items():
        if r.get('retroID') and r['nameFirst'].strip() and G[pid] > 0: r2n[r['retroID']] = mname(pid)
    return r2n
RETRO_NAME = _retro_join()
RETRO_TAKEN = set(RETRO_NAME.values())   # names an id-joined Retrosheet player already owns
_primary = set(mall.e)
for rid, (n1, n2, y0, y1, hof, tms) in RETRO.items():
    shown = RETRO_NAME.get(rid)
    if not (shown and key(shown) in mall.e):   # no id join: the same man under his other Retrosheet form (Pop Lloyd)
        shown = next((n for n in (n2, n1) if n and key(n) in mall.e and RETRO_NAME.get(rid) is None and n not in RETRO_TAKEN), None)
    # an alias that is another player's own name would score him with this one's rarity: leave it out
    als = [a for a in (n1, n2) if a and (key(a) not in _primary or (shown and key(a) == key(shown)))]
    if shown: mall.add(shown, 4, als)
    else: mall.add(n1, mfame.get(key(n1), 2 if hof else 3 if y1 - y0 >= 7 else 4), [a for a in als if a != n1])
CATS.append(mall)
w = Cat('mlb_wins', 'Pitching', 'Name an MLB pitcher with 100 or more career wins.', 'Starters from every era. 300-game winners are chalk.')
for pid, v in W.items():
    if v >= 100:
        k = key(mname(pid)); t = mfame.get(k, 1 if v >= 300 else 2 if v >= 220 else 3 if v >= 150 else 4)
        w.add(mname(pid), t)
for n in ['Clayton Kershaw','Justin Verlander','Max Scherzer','Zack Greinke','Gerrit Cole','Chris Sale','Madison Bumgarner','Adam Wainwright','Jon Lester','Cole Hamels','Johnny Cueto','Yu Darvish','Masahiro Tanaka','Sonny Gray','Charlie Morton','Lance Lynn','Kyle Hendricks','Jose Quintana','Jacob deGrom']:
    w.add(n, mfame.get(key(n), 2))
for n in ['Nolan Ryan','Cy Young','Clayton Kershaw','Randy Johnson','Greg Maddux','Pedro Martinez','Sandy Koufax','Roger Clemens']:
    w.add(n, 0)
CATS.append(w)
h = Cat('mlb_hr', 'Power', 'Name an MLB hitter with 200 or more career home runs.', 'Sluggers from the dead-ball era to the launch-angle era.')
for pid, v in HR.items():
    if v >= 200:
        k = key(mname(pid)); t = mfame.get(k, 1 if v >= 500 else 2 if v >= 380 else 3 if v >= 280 else 4)
        h.add(mname(pid), t)
for n, t in [('Aaron Judge',0),('Shohei Ohtani',0),('Kyle Schwarber',2),('Pete Alonso',2),('Juan Soto',1),('Bryce Harper',1),('Mookie Betts',1),('Rafael Devers',2),('Matt Olson',3),('Austin Riley',3),('Christian Yelich',2),('Marcell Ozuna',3),('Jose Ramirez',2),('Corey Seager',2),('Manny Machado',1),('Fernando Tatis Jr',2),('Ronald Acuna Jr',2),('Vladimir Guerrero Jr',1),('Cal Raleigh',2),('Eugenio Suarez',3),('Salvador Perez',2),('Mike Trout',0),('Giancarlo Stanton',1),('Nolan Arenado',2),('Paul Goldschmidt',2)]:
    h.add(n, t)
CATS.append(h)
# MLB franchise template + birth-country template
active = {'ANA':'Angels','ARI':'Diamondbacks','ATL':'Braves','BAL':'Orioles','BOS':'Red Sox','CHC':'Cubs','CHW':'White Sox','CIN':'Reds','CLE':'Guardians','COL':'Rockies','DET':'Tigers','FLA':'Marlins','HOU':'Astros','KCR':'Royals','LAD':'Dodgers','MIL':'Brewers','MIN':'Twins','NYM':'Mets','NYY':'Yankees','OAK':'Athletics','PHI':'Phillies','PIT':'Pirates','SDP':'Padres','SEA':'Mariners','SFG':'Giants','STL':'Cardinals','TBD':'Rays','TEX':'Rangers','TOR':'Blue Jays','WSN':'Nationals (or Expos)'}
mpeople = {mname(pid): mtier(pid) for pid in P if G[pid] > 0}
for e in hand_entries('mlb'): mpeople.setdefault(e[0], e[1])
mlbv = {nm: {mname(p) for p in TEAMS[f] if p in P} for f, nm in active.items()}
# 2022 to now: official MLB Stats API full-season rosters
RT = json.load(open(D + 'mlb_teams_recent.json'))['teams'] if os.path.exists(D + 'mlb_teams_recent.json') else {}
for nick, names in RT.items():
    tgt = next((v for v in mlbv if v == nick or v.startswith(nick + ' ')), None)
    if not tgt: continue
    for n in names:
        mlbv[tgt].add(n); mpeople.setdefault(n, mfame.get(key(n), 3))
FAMS.append(dict(fam='mlb_team', label='MLB by team', q='Name a player who has played for the {v}.', hint='Franchise history counts (Brooklyn Dodgers, Montreal Expos...).',
                 people=mpeople, variants=mlbv))
for c in CATS:
    if c.id == 'mlb_all':
        for names in RT.values():
            for n in names: c.add(n, mfame.get(key(n), 4))
bc = collections.defaultdict(set)
for pid, p in P.items():
    if G[pid] > 0 and p['birthCountry'] and p['birthCountry'] != 'USA': bc[p['birthCountry']].add(mname(pid))
cmap = {'D.R.':'the Dominican Republic','P.R.':'Puerto Rico','CAN':'Canada','Venezuela':'Venezuela','Cuba':'Cuba','Mexico':'Mexico','Japan':'Japan','Panama':'Panama','Colombia':'Colombia','Nicaragua':'Nicaragua','Curacao':'Curaçao','Australia':'Australia','South Korea':'South Korea','Germany':'Germany','Ireland':'Ireland','United Kingdom':'the United Kingdom'}
FAMS.append(dict(fam='mlb_born', label='MLB around the world', q='Name an MLB player born in {v}.', hint='Big leaguers from outside the U.S.',
                 people=mpeople, variants={cmap[c]: s for c, s in bc.items() if c in cmap and len(s) >= 30}))

# ---------- World Cup (men 1930-2022, women 1991-2019) ----------
wpl = {r['player_id']: r for r in csv.DictReader(open(D + 'wc_players.csv'))}
def wname(r):
    g, f = r['given_name'], r['family_name']
    if g in ('', 'not applicable'): return f
    return f"{g} {f}"
goals = collections.Counter(r['player_id'] for r in csv.DictReader(open(D + 'wc_goals.csv')) if r['own_goal'] == '0')
wfame = fame_from('wc', 'epl', 'wsoccer')
def wtier(pid):
    r = wpl[pid]; n = wname(r); k = key(n)
    if k in wfame: return wfame[k]
    if fl_key(n) in wfame: return wfame[fl_key(n)]
    g = goals[pid]; tc = int(r['count_tournaments'] or 1)
    if g >= 8: return 1
    if g >= 3 or tc >= 4: return 2
    if g >= 1 or tc >= 3: return 3
    return 4
wsc = Cat('wc', 'World Cup', "Name a player who has scored at a men's or women's FIFA World Cup.", "Group stage tap-ins count. Own goals don't.")
for e in hand_entries('wc'): wsc.add(e[0], e[1], e[2:])
for pid, g in goals.items():
    if pid in wpl: wsc.add(wname(wpl[pid]), wtier(pid))
CATS.append(wsc)
wro = Cat('wc_roster', 'World Cup rosters', 'Name a player who was on a World Cup roster.', "Men's 1930-2026, women's 1991-2023. Backup keepers count.")
squads = list(csv.DictReader(open(D + 'wc_squads.csv')))
for e in hand_entries('wc'): wro.add(e[0], e[1], e[2:])
for r in squads:
    pid = r['player_id']
    if pid in wpl: wro.add(wname(wpl[pid]), wtier(pid))
CATS.append(wro)
byteam = collections.defaultdict(set); wpeople = {}
for r in squads:
    pid = r['player_id']
    if pid in wpl:
        n = wname(wpl[pid]); byteam[r['team_name']].add(n); wpeople[n] = min(wpeople.get(n, 9), wtier(pid))
apps = collections.Counter()
for (t, tour) in {(r['team_name'], r['tournament_id']) for r in squads}: apps[t] += 1
TEAMFIX = {'USA':'United States','China PR':'China','Korea Republic':'South Korea','Republic of Ireland':'Ireland','IR Iran':'Iran',"Côte d'Ivoire":'Ivory Coast','Türkiye':'Turkey','Czechia':'Czech Republic','Cabo Verde':'Cape Verde','Curaçao':'Curacao','Congo DR':'DR Congo'}
def wc_extra(path):
    out = []
    if not os.path.exists(path): return out
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 3 or not p[0]: continue
        out.append((tcase(p[0]), TEAMFIX.get(p[1], p[1]), int(p[2] or 0)))
    return out
WCSTAR = {key(n): t for n, t in [('Lamine Yamal',1),('Erling Haaland',0),('Jude Bellingham',1),('Kylian Mbappe',0),('Lionel Messi',0),('Cristiano Ronaldo',0),('Harry Kane',1),('Vinicius Junior',1),('Jamal Musiala',1),('Florian Wirtz',1),('Pedri',1),('Ousmane Dembele',1),('Bukayo Saka',1),('Lautaro Martinez',1),('Julian Alvarez',1),('Mohamed Salah',1),('Achraf Hakimi',1),('Christian Pulisic',1),('Son Heungmin',1),('Kai Havertz',2),('Cody Gakpo',2),('Romelu Lukaku',1),('Kevin De Bruyne',1),('Luka Modric',1),('Virgil Van Dijk',1),('Neymar Jr',1),('Alexis Mac Allister',2),('Enzo Fernandez',2),('Mikel Oyarzabal',2),('Aitana Bonmati',1),('Alexia Putellas',1),('Sam Kerr',1),('Alex Morgan',0),('Megan Rapinoe',0),('Trinity Rodman',1),('Lauren James',1),('Alessia Russo',1),('Mary Earps',1),('Lucy Bronze',1),('Marta',0),('Christine Sinclair',1),('Hinata Miyazawa',2),('Salma Paralluelo',2),('Linda Caicedo',2)]}
for path in [D + 'wwc2023.tsv', D + 'wc2026.tsv']:
    for n, team, g in wc_extra(path):
        k = key(n); t = min(WCSTAR.get(k, 9), wfame.get(k, wfame.get(fl_key(n), 2 if g >= 3 else 3 if g >= 1 else 4)))
        wro.add(n, t)
        if g > 0: wsc.add(n, t)
        byteam[team].add(n); wpeople[n] = min(wpeople.get(n, 9), t)
    for team in {x[1] for x in wc_extra(path)}: apps[team] += 1
FAMS.append(dict(fam='wc_team', label='World Cup by country', q='Name a player who represented {v} at a World Cup.', hint="Men's or women's squads. Any tournament.",
                 people=wpeople, variants={v: s for v, s in byteam.items() if len(s) >= 70}))
wn = Cat('wc_nations', 'World Cup nations', "Name a country that has played at a men's or women's World Cup.", 'Defunct nations count (Zaire, Yugoslavia, Soviet Union).')
for t, n in apps.items():
    wn.add(t, 0 if t in ('Brazil', 'Germany', 'Argentina', 'France', 'Italy', 'England', 'Spain') else 1 if n >= 14 else 2 if n >= 8 else 3 if n >= 3 else 4)
for a, b in [('United States', 'USA'), ('West Germany', 'Germany'), ('Netherlands', 'Holland'), ('South Korea', 'Korea Republic'), ('Ivory Coast', "Côte d'Ivoire")]:
    if key(a) in wn.e: wn.e[key(a)].append(b)
CATS.append(wn)

# ---------- Olympics 1896-2016 ----------
noc = {}
with open(D + 'noc.csv', newline='') as f:
    for r in csv.DictReader(f): noc[r['NOC']] = r['region']
ostar = {0: "Michael Phelps;Usain Bolt;Simone Biles;Katie Ledecky;Carl Lewis;Jesse Owens;Nadia Comaneci;Mark Spitz",
         1: "Florence Griffith Joyner;Jackie Joyner-Kersee;Eliud Kipchoge;Mo Farah;Allyson Felix;Shelly-Ann Fraser-Pryce;Michael Johnson;Sebastian Coe;Paavo Nurmi;Emil Zatopek;Larisa Latynina;Bjorn Daehlie;Marit Bjorgen;Ole Einar Bjorndalen;Apolo Anton Ohno;Eric Heiden;Bonnie Blair;Katarina Witt;Sonja Henie;Kristi Yamaguchi;Yuzuru Hanyu;Shaun White;Lindsey Vonn;Mikaela Shiffrin;Jean-Claude Killy;Hermann Maier;Bode Miller;Ian Thorpe;Ryan Lochte;Missy Franklin;Dara Torres;Natalie Coughlin;Greg Louganis;Mary Lou Retton;Shawn Johnson;Nastia Liukin;Gabby Douglas;Aly Raisman;Kerri Strug;Olga Korbut;Vera Caslavska;Haile Gebrselassie;Kenenisa Bekele;Abebe Bikila;David Rudisha;Wayde van Niekerk;Gail Devers;Edwin Moses;Bob Beamon;Dick Fosbury;Al Oerter;Bruce Jenner;Daley Thompson;Steve Redgrave;Chris Hoy;Bradley Wiggins;Jason Kenny;Laura Kenny;Ben Ainslie;Cathy Freeman;Dawn Fraser;Kosuke Kitajima;Sun Yang;Lin Dan;Zhang Yining;Ma Long;Deng Yaping;Guo Jingjing;Yao Ming;LeBron James;Kobe Bryant;Kevin Durant;Lisa Leslie;Diana Taurasi;Sue Bird;Teddy Riner;Mijain Lopez;Aleksandr Karelin;Teofilo Stevenson;Vasyl Lomachenko;Oscar De La Hoya;Muhammad Ali;Andre Ward;Laszlo Papp;Rafer Johnson;Bob Mathias;Valeriy Borzov;Sergey Bubka;Yelena Isinbayeva;Javier Sotomayor;Kenenisa dupe;Tirunesh Dibaba;Vivian Cheruiyot;Allyson dupe;Sanya Richards-Ross;Veronica Campbell-Brown;Merlene Ottey;Asafa Powell;Yohan Blake;Justin Gatlin;Maurice Greene;Donovan Bailey;Linford Christie;Ashton Eaton;Jessica Ennis-Hill;Kelly Holmes;Paula Radcliffe;Hicham El Guerrouj;Noah Ngeny;Ezekiel Kemboi;Galen Rupp;Meb Keflezighi"}
osf = {}; ostar_name = {}
for t, s in ostar.items():
    for n in s.split(';'):
        n = n.strip()
        if n and 'dupe' not in n:
            osf[key(n)] = t; osf[fl_key(n)] = min(osf.get(fl_key(n), 9), t); ostar_name[fl_key(n)] = n
def _oclean(n):
    n = re.sub(r'\s*\(.*?\)', '', n); n = re.sub(r',\s*(Jr\.?|Sr\.?|II|III|IV)$', '', n).strip()
    m = re.search(r'"([^"]+)"', n)
    if m: return m.group(1).strip() + ' ' + n.split()[-1]
    n = n.replace('"', '')
    t = n.split()
    if len(t) > 2 and not any(w.lower() in ('van','de','da','der','von','dos','del','la','le','di') for w in t[1:-1]): n = t[0] + ' ' + t[-1]
    return n
# oly.csv lost every non-ASCII letter ('Ireen Wst'); put them back from Olympedia names (data/oly_names_fix.json)
OFIX = json.load(open(D + 'oly_names_fix.json', encoding='utf-8'))
# Dec 9: oly.csv has full legal names, and first + last drops the name people know (Yolanda Gail Devers -> "Yolanda Devers",
# William Bruce Jenner, Delorez Florence Griffith Joyner). oraw_alts() gives the middle-name forms; a star listed in ostar
# under one of them takes that name, and the cats also accept every form.
def _oraw(n):
    n = re.sub(r'\s*\(.*?\)', '', n); n = re.sub(r',\s*(Jr\.?|Sr\.?|II|III|IV)$', '', n).replace('"', '').strip()
    return n.split()
def oraw_alts(raw):
    t = _oraw(raw)
    if len(t) < 3: return []
    mid = [w for w in t[1:-1] if len(w.strip('.')) > 1 and not re.search(r'(vich|vych|ovna|evna|yevna|ivna|ich|oglu|ogly|kyzy)$', w, re.I)]
    a = [w + ' ' + t[-1] for w in mid] + [w + ' ' + t[-2] for w in mid if w != t[-2]] + [t[0] + ' ' + t[-2]]
    return [x for x in dict.fromkeys(a) if x.split()[0] != x.split()[-1]]
STARK = {}
for t, s in ostar.items():
    for x in s.split(';'):
        x = x.strip()
        if x and 'dupe' not in x: STARK.setdefault(key(x), x)
def oclean(n):
    raw = n; n = OFIX.get(_oclean(n), _oclean(n))
    if key(n) not in STARK and fl_key(n) not in ostar_name:
        t = _oraw(raw)
        for a in oraw_alts(raw) + [' '.join(t[1:]), ' '.join(t[1:-1][-1:] + t[-1:])]:
            if key(a) in STARK: return STARK[key(a)]
    return n
OAKA = {'Bruce Jenner': ['Caitlyn Jenner'], 'Steffi Graf': ['Stephanie Graf'], 'Florence Griffith Joyner': ['Flo-Jo', 'Flo Jo', 'FloJo', 'Florence Griffith-Joyner']}
oly = list(csv.DictReader(open(D + 'oly.csv')))
# Dec 18 (Neymar missed Rio 2016: oly.csv has "Neymar da Silva Santos Jnior", ú dropped): team-sport medalists also answer to
# the name on their Wikipedia Olympic roster (data/oly_ball.json, build/oly_ball.py). Safe match only: same sport, every word of
# the roster name is a whole word of the oly.csv name, and exactly one roster name fits.
def _ball_aka():
    if not os.path.exists(D + 'oly_ball.json'): return
    w = lambda x: re.findall(r'[a-z]+', norm(x))
    by = collections.defaultdict(list)
    for n, sps in json.load(open(D + 'oly_ball.json', encoding='utf-8'))['people']:
        for sp in sps: by[sp].append((n, set(w(n)), (w(n) or [''])[0]))
    claim = collections.defaultdict(set); seen = set()
    for r in oly:
        if r['Medal'] == 'NA' or r['Sport'] not in by or r['ID'] in seen: continue
        seen.add(r['ID']); rw = w(re.sub(r'\(.*?\)|"[^"]*"', ' ', r['Name']))
        if not rw: continue
        # the roster name starts with the athlete's given name and all its words are in the oly.csv name
        hits = [n for n, nw, f in by[r['Sport']] if f == rw[0] and nw <= set(rw) and (len(nw) >= 2 or len(f) >= 5)]
        if len(hits) == 1: claim[hits[0]].add(r['Name'])
    for n, raws in claim.items():
        if len(raws) != 1: continue   # two medalists fit one roster name (Ronaldo Nazario / Ronaldo de Assis Moreira): neither gets it
        n0 = oclean(next(iter(raws)))
        if key(n) != key(n0): OAKA.setdefault(n0, []).append(n)
med = collections.defaultdict(set); ath = {}
for r in oly:
    # Dec 16 (Clara Hughes miss): each medal keeps its own sport and NOC. ath[i] is the athlete's LAST row, so multi-sport
    # athletes (Hughes: cycling 1996 then speed skating 2002-2010, last row 2012 cycling) were filed under one sport/season only.
    if r['Medal'] != 'NA': med[r['ID']].add((r['Games'], r['Event'], r['Medal'], r['Sport'], r['NOC']))
for r in oly: ath[r['ID']] = r
def otier(i):
    n = oclean(ath[i]['Name']); k = key(n)
    for kk in (k, fl_key(n)):
        if kk in osf: return osf[kk]
    m = len(med[i])
    return 1 if m >= 7 else 2 if m >= 4 else 3 if m >= 2 else 4
def oalts(n):
    t = n.split()
    a = []
    if len(t) > 2: a += [t[0] + ' ' + t[-1], t[0] + ' ' + t[1]]
    if len(t) >= 2 and t[-1].count('-') == 1:   # double surnames both ways: Rothenburger-Luding = Luding-Rothenburger
        x, y = t[-1].split('-'); a.append(' '.join(t[:-1] + [y + '-' + x]))
    return a
_ball_aka()
def ocat(cid, label, q, hint, pred):
    c = Cat(cid, label, q, hint)
    for i, ms in med.items():
        r = ath[i]
        if pred(r, ms):
            n = oclean(r['Name']); al = oalts(n) + [x for x in oraw_alts(r['Name']) if key(x) != key(n)] + OAKA.get(n, [])
            if n != OFIX.get(_oclean(r['Name']), _oclean(r['Name'])): al = [OFIX.get(_oclean(r['Name']), _oclean(r['Name']))] + al
            if fl_key(n) in ostar_name and ostar_name[fl_key(n)] != n: al = [n] + al; n = ostar_name[fl_key(n)]
            c.add(n, otier(i), al)
    names = {key(e[0]) for e in c.e.values()}
    for e in c.e.values():   # a middle-name form never shadows another medalist's own name
        e[2:] = [x for x in e[2:] if key(x) not in names or key(x) == key(e[0])]
    return c
CATS.append(ocat('oly_gold', 'Olympic gold', 'Name an Olympic gold medalist.', 'Summer or Winter, any sport, 1896 to Milano Cortina 2026.', lambda r, ms: any(m[2] == 'Gold' for m in ms)))
CATS.append(ocat('oly_track', 'Track & field', 'Name an Olympic medalist in athletics (track and field).', 'Sprinters, throwers, jumpers, marathoners. 1896 to Paris 2024.', lambda r, ms: any(m[3] == 'Athletics' for m in ms)))
CATS.append(ocat('oly_swim', 'Swimming', 'Name an Olympic medalist in swimming or diving.', 'The pool is deep. So is this list.', lambda r, ms: any(m[3] in ('Swimming', 'Diving') for m in ms)))
CATS.append(ocat('oly_gym', 'Gymnastics', 'Name an Olympic gymnastics medalist.', 'Artistic, rhythmic or trampoline.', lambda r, ms: any(m[3] in ('Gymnastics', 'Rhythmic Gymnastics', 'Trampolining') for m in ms)))
CATS.append(ocat('oly_winter', 'Winter Olympics', 'Name a Winter Olympics medalist.', 'Skiing, skating, sliding, curling, hockey.', lambda r, ms: any(m[0].endswith('Winter') for m in ms)))
# recent stars (2020/2022/2024/2026) by hand into those cats
recent = {'oly_gold': "Leon Marchand;Noah Lyles;Julien Alfred;Mondo Duplantis|Armand Duplantis;Sydney McLaughlin-Levrone|Sydney McLaughlin;Faith Kipyegon;Rebeca Andrade;Sunisa Lee|Suni Lee;Caeleb Dressel;Ariarne Titmus;Summer McIntosh;Pan Zhanle;Kaylia Nemour;Shinji? ;Jakob Ingebrigtsen;Karsten Warholm;Femke Bol;Letsile Tebogo;Arshad Nadeem;Neeraj Chopra;Tamirat Tola;Sifan Hassan;Beatrice Chebet;Yulimar Rojas;Elaine Thompson-Herah;Hidilyn Diaz;Novak Djokovic;Zheng Qinwen;Rayssa? ;Arisa Trew;Keegan Palmer;Yuto Horigome;Ayumu Hirano;Eileen Gu;Chloe Kim;Su Yiming;Nathan Chen;Kamila? ;Johannes Thingnes Boe;Therese Johaug;Kaillie Humphries;Erin Jackson;Ireen Wust;Nils van der Poel;Marco Odermatt;Mikaela? ;Lara Gut-Behrami;Federica Brignone;Breezy Johnson;Gabby Thomas;Cole Hocker;Quincy Hall;Masai Russell;Valarie Allman;Ryan Crouser;Tara Davis-Woodhall;Rai Benjamin;Grant Holloway;Tobi Amusan? ;Torri Huske;Kate Douglass;Regan Smith;Bobby Finke;Gretchen Walsh? ;Jordan Chiles? ;Jade Carey;Hezly Rivera? ;Paul Chelimo? ;Kipchoge dupe",
          'oly_track': "Noah Lyles;Julien Alfred;Mondo Duplantis|Armand Duplantis;Sydney McLaughlin-Levrone|Sydney McLaughlin;Faith Kipyegon;Jakob Ingebrigtsen;Karsten Warholm;Femke Bol;Letsile Tebogo;Arshad Nadeem;Neeraj Chopra;Sifan Hassan;Beatrice Chebet;Yulimar Rojas;Elaine Thompson-Herah;Gabby Thomas;Sha'Carri Richardson;Fred Kerley;Kishane Thompson;Cole Hocker;Quincy Hall;Masai Russell;Valarie Allman;Ryan Crouser;Tara Davis-Woodhall;Rai Benjamin;Grant Holloway;Athing Mu;Marileidy Paulino;Andre De Grasse;Lamont Marcell Jacobs;Mutaz Essa Barshim;Gianmarco Tamberi;Nafissatou Thiam;Katarina Johnson-Thompson;Damian Warner;Joshua Cheptegei;Peres Jepchirchir;Tamirat Tola",
          'oly_swim': "Leon Marchand;Caeleb Dressel;Ariarne Titmus;Summer McIntosh;Pan Zhanle;Torri Huske;Kate Douglass;Regan Smith;Bobby Finke;Gretchen Walsh;Kaylee McKeown;Mollie O'Callaghan;Emma McKeon;Adam Peaty;Tom Dean;Duncan Scott;David Popovici;Kristof Milak;Evgeny Rylov;Lydia Jacoby;Quan Hongchan;Chen Yuxi;Tom Daley",
          'oly_gym': "Rebeca Andrade;Sunisa Lee|Suni Lee;Kaylia Nemour;Jordan Chiles;Jade Carey;Hezly Rivera;Daiki Hashimoto;Shinnosuke Oka;Rhys McClenaghan;Carlos Yulo;Nina Derwael;Alice D'Amato;Manila Esposito;Zou Jingyuan;Max Whitlock",
          'oly_winter': "Eileen Gu;Chloe Kim;Su Yiming;Nathan Chen;Johannes Thingnes Boe;Therese Johaug;Kaillie Humphries;Erin Jackson;Ireen Wust;Nils van der Poel;Marco Odermatt;Lara Gut-Behrami;Federica Brignone;Breezy Johnson;Ilia Malinin;Alysa Liu;Jordan Stolz;Mark McMorris;Jamie Anderson;Red Gerard;Anna Gasser;Zoi Sadowski-Synnott;Ester Ledecka;Sofia Goggia;Petra Vlhova;Jessie Diggins;Klaebo|Johannes Hosflot Klaebo;Shaun White;Mikaela Shiffrin;Yuzuru Hanyu;Kamila Valieva"}
for c in CATS:
    if c.id in recent:
        for raw in recent[c.id].split(';'):
            raw = raw.strip()
            if not raw or raw.endswith('?') or 'dupe' in raw: continue
            ps = raw.split('|'); c.add(ps[0], osf.get(key(ps[0]), 2), ps[1:])
        for k, t in osf.items():  # boost known stars present
            if k in c.e: c.e[k][1] = min(c.e[k][1], t)
for c in CATS:
    if c.id == 'oly_winter':
        for n in ['Shaun White','Lindsey Vonn','Mikaela Shiffrin','Apolo Anton Ohno','Chloe Kim','Eileen Gu','Yuzuru Hanyu']: c.add(n, 0)
# fl-key boosts for stars
for c in CATS:
    if c.id.startswith('oly_'):
        for k, e in c.e.items():
            fk = fl_key(e[0])
            if fk in osf: e[1] = min(e[1], osf[fk])
# ---- 2018-2026 medalists, every event incl. team rosters (Wikipedia medal-winner lists; breakers from olympics.com) ----
import os
OCODE = {'ATH':'Athletics','SWM':'Swimming','DIV':'Diving','OWS':'Swimming','GAR':'Gymnastics','GRY':'Rhythmic Gymnastics','GTR':'Trampolining',
 'WRE':'Wrestling','FEN':'Fencing','BOX':'Boxing','JUD':'Judo','SHO':'Shooting','ROW':'Rowing','CSP':'Canoeing','CSL':'Canoeing','TTE':'Table Tennis',
 'BDM':'Badminton','WLF':'Weightlifting','TKW':'Taekwondo','ARC':'Archery','ARC-O':'Archery','CTR':'Cycling','CRD':'Cycling','MTB':'Cycling','BMX':'Cycling','BMF':'Cycling',
 'TRI':'Triathlon','GLF':'Golf','TEN':'Tennis','MPN':'Modern Pentathlon','SKB':'Skateboarding','SRF':'Surfing','CLB':'Sport Climbing','KTE':'Karate','BKG':'Breaking','EQU':'Equestrianism','SAL':'Sailing',
 'ALP':'Alpine Skiing','CCS':'Cross Country Skiing','BTH':'Biathlon','SSK':'Speed Skating','STK':'Short Track Speed Skating','FSK':'Figure Skating','SBD':'Snowboarding','FRS':'Freestyle Skiing',
 'LUG':'Luge','BOB':'Bobsleigh','SKN':'Skeleton','SJP':'Ski Jumping','NCB':'Nordic Combined','CUR':'Curling','SMT':'Ski Mountaineering',
 'IHO':'Ice Hockey','BKB':'Basketball','FBL':'Football','HOC':'Hockey','HBL':'Handball','VVO':'Volleyball','VBV':'Beach Volleyball','WPO':'Water Polo',
 'RU7':'Rugby Sevens','BSB':'Baseball','SBL':'Softball','SWA':'Synchronized Swimming'}
WINTER = {'ALP','CCS','BTH','SSK','STK','FSK','SBD','FRS','LUG','BOB','SKN','SJP','NCB','CUR','SMT','IHO'}
NOCX = {'ROC':'Russia','OAR':'Russia','AIN':None,'EOR':None,'TPE':'Taiwan','HKG':'China'}
RECENT = []
if os.path.exists(D + 'oly_recent.json'):
    for games, rows in json.load(open(D + 'oly_recent.json')).items():
        for row in rows:
            n, rnoc, codes, medals = (row.split('\t') + ['', '', '', ''])[:4]
            n = tcase(n); codes = codes.split('/')
            RECENT.append(dict(n=n, noc=rnoc, codes=codes, m=medals, games=games))
def rtier(r):
    k = key(r['n'])
    if k in osf: return osf[k]
    if fl_key(r['n']) in osf: return osf[fl_key(r['n'])]
    g = r['m'].count('G'); tot = len(r['m'])
    return 2 if g >= 3 else 3 if tot >= 2 or g >= 1 else 4
for c in CATS:
    if not c.id.startswith('oly_') or c.id == 'oly_sports': continue
    for r in RECENT:
        cs = set(r['codes']); t = rtier(r)
        ok = {'oly_gold': 'G' in r['m'], 'oly_track': 'ATH' in cs, 'oly_swim': bool(cs & {'SWM','DIV','OWS'}),
              'oly_gym': bool(cs & {'GAR','GRY','GTR'}), 'oly_winter': bool(cs & WINTER)}.get(c.id, False)
        if ok: c.add(r['n'], t, oalts(r['n']))
# Dec 9 (Sarah): Wikipedia's medalist lists fix oly.csv's names. It lost accented letters ("Flix Snchez") and keeps
# legal/married names ("Grete Andersen-Waitz", "Seb Coe"), so "Félix Sánchez", "Grete Waitz" or "Sebastian Coe" missed.
# Each list name joins its medalist as the shown name (accent repair) or an alias; medalists only Wikipedia has are added.
if os.path.exists(D + 'oly_wiki_lists.json'):
    import unicodedata
    def _ascii_only(s): return ''.join(ch for ch in s if ord(ch) < 128)
    def _norm(s): return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    def _toks(s): return [w for w in re.split(r'[\s\-]+', re.sub(r"[.,'’]", '', _norm(s) if s == _ascii_only(s) else s.lower())) if w and w not in ('jr', 'sr', 'ii', 'iii')]
    regions = {v for v in noc.values() if v} | {'Soviet Union', 'East Germany', 'West Germany', 'Great Britain', 'Unified Team', 'United States', 'Czechoslovakia', 'Yugoslavia'}
    for c in CATS:
        pairs = json.load(open(D + 'oly_wiki_lists.json', encoding='utf-8')).get(c.id)
        if not pairs: continue
        idx = {}; bylast = collections.defaultdict(set); firsts = collections.defaultdict(set)
        for k, e in c.e.items():
            for n in [e[0]] + e[2:]:
                idx.setdefault(key(n), k); tt = _toks(n)
                if len(tt) > 1:
                    firsts[k].add(tt[0])
                    for w in tt[1:]: bylast[w].add(k)
        for title, shown in pairs:
            if title in regions or shown in regions: continue
            forms = [x for x in dict.fromkeys([title, shown]) if len(x.split()) > 1]
            k = next((idx[key(x)] for x in forms if key(x) in idx), None)
            if k is None:   # garbled accents ("Flix Snchez"), married/legal names ("Grete Andersen-Waitz"), short forms ("Seb Coe")
                cands = set()
                for x in forms:
                    for v in (x, _ascii_only(x), _norm(x)):
                        tt = _toks(v)
                        if len(tt) < 2: continue
                        for kk in bylast.get(tt[-1], ()):
                            if any(f.startswith(tt[0][:3]) or tt[0].startswith(f[:3]) for f in firsts[kk]): cands.add(kk)
                if not cands:   # transliterations: "Yuriy Sedykh" = "Yuriy Siedykh", "Myer Prinstein" = "Meyer Prinstein"
                    import difflib
                    R = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
                    for x in forms:
                        tt = _toks(_norm(x))
                        if len(tt) < 2: continue
                        for kk, e in c.e.items():
                            for f in (_toks(_norm(n)) for n in [e[0]] + e[2:]):
                                if len(f) > 1 and (f[0][:3] == tt[0][:3] and R(f[-1], tt[-1]) > .8 or f[-1] == tt[-1] and R(f[0], tt[0]) > .7):
                                    cands.add(kk); break
                if len(cands) == 1:
                    k = cands.pop()
                    if _ascii_only(title) == c.e[k][0] != title:   # oly.csv's garbled spelling gives way to the real one
                        e = c.e[k]; e[0] = title; e[2:] = [a for a in e[2:] if a != title]
            if k is None:
                c.add(title, osf.get(key(title), 4), [x for x in forms if x != title]); continue
            e = c.e[k]
            if key(title) != key(e[0]):   # show the name Wikipedia uses ("Sebastian Coe", "Ruth Beitia"); keep the old one as an alias
                old_n = e[0]; e[0] = title; e[2:] = [x for x in e[2:] if key(x) != key(title)] + [old_n]
            for x in forms:
                if key(x) != key(e[0]) and x not in e[2:]: e.append(x)
            for x in forms: idx.setdefault(key(x), k)
        # Sarah, Dec 9: official medalists only. Drop anyone whose only medals were stripped (not in Wikipedia's current
        # medalist tables, but struck through there or named on "List of stripped Olympic medals"): Marion Jones, Savinova...
        W = json.load(open(D + 'oly_wiki_lists.json', encoding='utf-8'))
        official = {key(x) for p_ in pairs for x in p_}
        gone = {key(x) for x in W.get(c.id + ':stripped', []) + W.get('stripped', [])}
        for k_ in [k_ for k_, e in c.e.items() if any(key(x) in gone for x in [e[0]] + e[2:]) and not any(key(x) in official for x in [e[0]] + e[2:])]:
            del c.e[k_]
# Dec 14 (Sarah: every missing source goes into the build): the same Wikipedia medalist tables for EVERY sport
# (oly_wiki_lists.json 'all', build/wiki_oly_lists.py) repair names on every other Olympic prompt too. Safe matches only:
# the exact name, or oly.csv's accent-stripped spelling ("Flix Snchez" -> "Félix Sánchez"); and anyone whose only medals
# were stripped (struck through in those tables or on "List of stripped Olympic medals") is dropped, like oly_track.
OLY_ALL = {}
if os.path.exists(D + 'oly_wiki_lists.json'):
    _W = json.load(open(D + 'oly_wiki_lists.json', encoding='utf-8'))
    _pairs = _W.get('all', []) + _W.get('oly_track', [])
    _ascii = lambda s_: ''.join(ch for ch in s_ if ord(ch) < 128)
    OLY_ALL = dict(official={key(x) for p_ in _pairs for x in p_},
                   gone={key(x) for x in _W.get('stripped', []) + _W.get('all:stripped', []) + _W.get('oly_track:stripped', [])},
                   garbled={}, forms=collections.defaultdict(set))
    for t_, sh_ in _pairs:
        if len(t_.split()) < 2: continue
        if _ascii(t_) != t_: OLY_ALL['garbled'].setdefault(re.sub(r'\s+', ' ', _ascii(t_)).strip(), t_)
        for x in (t_, sh_):
            if len(x.split()) > 1 and key(x) != key(t_): OLY_ALL['forms'][key(t_)].add(x)
def oly_repair(n):
    """(name to show, extra aliases) for an Olympic answer"""
    if not OLY_ALL: return n, []
    t_ = OLY_ALL['garbled'].get(n, n)
    return t_, sorted(OLY_ALL['forms'].get(key(t_), ())) + ([n] if t_ != n else [])
def oly_stripped_only(names):
    return OLY_ALL and any(key(x) in OLY_ALL['gone'] for x in names) and not any(key(x) in OLY_ALL['official'] for x in names)
if OLY_ALL:
    for c in CATS:
        if not c.id.startswith('oly_') or c.id in ('oly_sports', 'oly_track'): continue
        for k_ in list(c.e):
            e = c.e[k_]
            if oly_stripped_only([e[0]] + e[2:]): del c.e[k_]; continue
            t_, al_ = oly_repair(e[0])
            if t_ != e[0]:
                old_ = e[0]; e[0] = t_; e[2:] = [x for x in e[2:] if key(x) != key(t_)] + [old_]
            for x in al_:
                if key(x) != key(e[0]) and x not in e[2:]: e.append(x)
# Olympic sports ever + templates
osp = Cat('oly_sports', 'Olympic history', 'Name a sport that has been on the Olympic program, ever.', 'Including the ones they dropped (tug of war, art competitions).')
spc = collections.Counter(r['Sport'] for r in oly)
for s, n in spc.items():
    osp.add(s, 0 if s in ('Athletics', 'Swimming', 'Gymnastics', 'Basketball', 'Football', 'Ice Hockey') else 1 if n > 8000 else 2 if n > 2500 else 3 if n > 300 else 4,
            {'Athletics': ['Track and Field'], 'Football': ['Soccer'], 'Tug-Of-War': ['Tug of War'], 'Art Competitions': ['Art', 'Arts'], 'Jeu De Paume': ['Real Tennis'], 'Motorboating': ['Powerboating'], 'Military Ski Patrol': ['Ski Patrol'], 'Basque Pelota': ['Pelota'], 'Table Tennis': ['Ping Pong'], 'Ice Hockey': ['Hockey']}.get(s, []))
for s, t in [('Skateboarding', 2), ('Surfing', 2), ('Sport Climbing', 2), ('Breaking', 2), ('Karate', 3), ('Baseball/Softball', 3), ('Flag Football', 2), ('Cricket (2028)', 3), ('Squash', 3), ('Lacrosse (2028)', 3), ('BMX', 2), ('Ski Mountaineering', 4), ('3x3 Basketball', 2), ('Freestyle Skiing', 2), ('Snowboarding', 1)]:
    osp.add(s, t)
CATS.append(osp)
opeople = {}; bysport = collections.defaultdict(set); bycountry = collections.defaultdict(set)
for i, ms in med.items():
    r = ath[i]; n = oclean(r['Name']); opeople[n] = min(opeople.get(n, 9), otier(i))
    for m in ms:
        bysport[m[3]].add(n); reg = noc.get(m[4], r['Team'] if m[4] == r['NOC'] else None)
        if reg and reg != 'NA': bycountry[reg].add(n)
for r in RECENT:
    t = rtier(r); opeople[r['n']] = min(opeople.get(r['n'], 9), t)
    for cd in r['codes']:
        if cd in OCODE: bysport[OCODE[cd]].add(r['n'])
    reg = NOCX.get(r['noc'], noc.get(r['noc']))
    if reg and reg != 'NA': bycountry[reg].add(r['n'])
FAMS.append(dict(fam='oly_sport', label='Olympic medalists', q='Name an Olympic medalist in {v}.', hint='1896 to 2026, any country.',
                 people=opeople, variants={('soccer' if s == 'Football' else 'field hockey' if s == 'Hockey' else s.lower()): v for s, v in bysport.items() if len(v) >= 120 and s not in ('Art Competitions',)}))
FAMS.append(dict(fam='oly_country', label='Olympians by country', q='Name an Olympic medalist from {v}.', hint='Any sport, 1896 to 2026.',
                 people=opeople, variants={('the USA' if c == 'USA' else 'Great Britain' if c == 'UK' else 'the Netherlands' if c == 'Netherlands' else c): v for c, v in bycountry.items() if len(v) >= 120}))

# ---------- F1 (f1db, through 2025) ----------
if not os.path.isdir(D + 'f1'):  # f1db ships zipped
    import zipfile; zipfile.ZipFile(D + 'f1db.zip').extractall(D + 'f1')
fd = list(csv.DictReader(open(D + 'f1/f1db-drivers.csv')))
ffame = fame_from('f1')
fc = Cat('f1', 'Formula 1', 'Name a driver who has started a Formula 1 Grand Prix.', 'Champions, backmarkers, one-race wonders.')
for e in hand_entries('f1'): fc.add(e[0], e[1], e[2:])
fpeople = {}; fnat = collections.defaultdict(set)
for r in fd:
    if int(r['totalRaceStarts'] or 0) < 1: continue
    n = r['name']; k = key(n)
    t = ffame.get(k, 1 if int(r['totalChampionshipWins'] or 0) else 2 if int(r['totalRaceWins'] or 0) >= 5 else 3 if int(r['totalPodiums'] or 0) >= 1 else 4)
    fc.add(n, t, [r['fullName']] if r['fullName'] != n else []); fpeople[n] = t; fnat[r['nationalityCountryId']].add(n)
CATS.append(fc)
cons = Cat('f1_teams', 'F1 teams', 'Name a Formula 1 constructor, past or present.', 'Works teams, privateers, short-lived disasters.')
for r in csv.DictReader(open(D + 'f1/f1db-constructors.csv')):
    if int(r['totalRaceStarts'] or 0) < 1: continue
    wins = int(r['totalRaceWins'] or 0); n = r['name']
    t = 0 if n in ('Ferrari', 'McLaren', 'Mercedes', 'Red Bull', 'Williams') else 1 if wins >= 30 else 2 if wins >= 5 else 3 if wins >= 1 or int(r['totalRaceStarts']) >= 100 else 4
    cons.add(n, t, [r['fullName']] if r['fullName'] != n else [])
for a, b in [('Red Bull', 'Red Bull Racing'), ('RB', 'Racing Bulls'), ('Haas', 'Haas F1'), ('Sauber', 'Kick Sauber'), ('Cadillac', 'Cadillac F1')]:
    if key(a) in cons.e: cons.e[key(a)].append(b)
cons.add('Cadillac', 2); cons.add('Audi', 2)
CATS.append(cons)
circ = Cat('f1_tracks', 'Circuits', 'Name a circuit that has hosted a Formula 1 World Championship race.', 'Street circuits and long-gone tracks count.')
for r in csv.DictReader(open(D + 'f1/f1db-circuits.csv')):
    n = r['name']; held = int(r['totalRacesHeld'] or 0)
    t = 0 if n in ('Monaco', 'Monza', 'Silverstone', 'Spa-Francorchamps') else 1 if held >= 30 else 2 if held >= 10 else 3 if held >= 3 else 4
    circ.add(n, t, [x for x in [r['fullName'], r['placeName']] if x and x != n])
CATS.append(circ)
natname = {'united-kingdom':'the UK','italy':'Italy','france':'France','united-states-of-america':'the USA','germany':'Germany','brazil':'Brazil','argentina':'Argentina','switzerland':'Switzerland','belgium':'Belgium','japan':'Japan','australia':'Australia','netherlands':'the Netherlands','south-africa':'South Africa','austria':'Austria','spain':'Spain','sweden':'Sweden','canada':'Canada','finland':'Finland','mexico':'Mexico','new-zealand':'New Zealand'}
FAMS.append(dict(fam='f1_nat', label='F1 by nationality', q='Name a Formula 1 driver from {v}.', hint='Anyone who started a Grand Prix.',
                 people=fpeople, variants={natname[c]: s for c, s in fnat.items() if c in natname and len(s) >= 12}))


# ---------- more templated prompts (so daily slates don't repeat for months) ----------
# MLB by debut decade + home state (Lahman + Chadwick)
deb = collections.defaultdict(set)
for pid, pr in P.items():
    if G[pid] > 0 and pr['nameFirst'].strip() and pr['debut'][:4].isdigit():
        deb[pr['debut'][:3] + '0s'].add(mname(pid))
for r in CHAD:
    if r['name_first'] and r['mlb_played_first'] and int(r['mlb_played_first']) >= 2021:   # Lahman 2021.2 stops at the 2020 season
        n = f"{r['name_first']} {r['name_last']}".strip(); deb['2020s'].add(n); mpeople.setdefault(n, 4)
# Sarah, Dec 9: say "played", not "debuted": anyone whose first-to-last big-league game span touches the decade; the prompt set stays the debut one
deb = {d: v for d, v in deb.items() if len(v) >= 150}
for pid, pr in P.items():
    if G[pid] > 0 and pr['nameFirst'].strip() and pr['debut'][:4].isdigit() and pr['finalGame'][:4].isdigit():
        for y in range(int(pr['debut'][:4]), int(pr['finalGame'][:4]) + 1):
            if str(y)[:3] + '0s' in deb: deb[str(y)[:3] + '0s'].add(mname(pid))
FAMS.append(dict(fam='mlb_decade', label='MLB by decade', q='Name an MLB player who played in the {v}.', hint='Any big-league game in that decade.',
                 people=mpeople, variants=deb))
STATES = {'AL':'Alabama','AZ':'Arizona','AR':'Arkansas','CA':'California','CO':'Colorado','CT':'Connecticut','DE':'Delaware','FL':'Florida','GA':'Georgia','HI':'Hawaii','ID':'Idaho','IL':'Illinois','IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana','ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota','MS':'Mississippi','MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada','NH':'New Hampshire','NJ':'New Jersey','NM':'New Mexico','NY':'New York','NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma','OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina','SD':'South Dakota','TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont','VA':'Virginia','WA':'Washington State','WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming','DC':'Washington, D.C.'}
bst = collections.defaultdict(set)
for pid, pr in P.items():
    if G[pid] > 0 and pr['birthCountry'] == 'USA' and pr['birthState'] in STATES and pr['nameFirst'].strip():
        bst[STATES[pr['birthState']]].add(mname(pid))
FAMS.append(dict(fam='mlb_state', label='MLB hometowns', q='Name an MLB player born in {v}.', hint='Any era. Their birthplace, not where they played.',
                 people=mpeople, variants={st: v for st, v in bst.items() if len(v) >= 60}))
# NFL by rookie decade, and position group by decade
rdec = collections.defaultdict(set); pdec = collections.defaultdict(set)
GROUP = {'QB':'quarterback','WR':'wide receiver','TE':'tight end','RB':'running back','LB':'linebacker','OLB':'linebacker','ILB':'linebacker','MLB':'linebacker','CB':'cornerback','DB':'defensive back','S':'safety','SAF':'safety','FS':'safety','DE':'defensive end','DT':'defensive tackle','NT':'defensive tackle','K':'kicker','P':'punter'}
for r in nfl:
    y = r['rookie_season']
    if y and y.isdigit():
        d = y[:3] + '0s'; rdec[d].add(r['display_name'])
        g = GROUP.get(r['position'])
        if g: pdec[(g, d)].add(r['display_name'])
pbase = {k for k, v in pdec.items() if len(v) >= 60}
pdec_base = {k: set(v) for k, v in pdec.items()}   # the prompt set is decided from players.csv positions alone (famout 'base')
for r in nfl:
    y = r['rookie_season']
    if y and y.isdigit():
        for g in {GROUP.get(p) for p in NPOS_ALL.get(r['gsis_id'], [])} - {None}:
            if (g, y[:3] + '0s') in pbase: pdec[(g, y[:3] + '0s')].add(r['display_name'])
pdec = {k: v for k, v in pdec.items() if k in pbase}
# Sarah, Dec 9: say "played", not "debuted": any season from rookie_season to last_season in the decade counts; prompt sets stay the debut ones
rdec = {d: v for d, v in rdec.items() if len(v) >= 150}
# Dec 14: Wikipedia position categories too (build/wiki_nfl_pos.py), when the nflverse position group fits: pre-2000 players
# are mostly a bare 'DB'/'DL' in nflverse (Kenny Easley, safety). Same rule as more.py's n_saf / n_lb / n_dl / n_te.
_NWP = json.load(open(D + 'nfl_wiki_pos.json', encoding='utf-8')) if os.path.exists(D + 'nfl_wiki_pos.json') else {}
_NWK = {p_: {key(re.sub(r'\s*\(.*?\)$', '', n_)) for n_ in v_} for p_, v_ in _NWP.items() if p_ != 'no1'}
# namesakes can't be told apart by name alone (Aaron Smith the 1999 DE vs other Aaron Smiths): only names that belong to exactly
# one nflverse player and one Wikipedia article across these categories
_nc = collections.Counter(key(r['display_name']) for r in nfl)
_wc = collections.Counter(key(re.sub(r'\s*\(.*?\)$', '', n_)) for n_ in {t_ for p_, v_ in _NWP.items() if p_ != 'no1' for t_ in v_})
_NWK = {p_: {k_ for k_ in v_ if _nc[k_] == 1 and _wc[k_] == 1} for p_, v_ in _NWK.items()}
_WG = {'S': ('safety', {'DB'}), 'CB': ('cornerback', {'DB'}), 'LB': ('linebacker', {'LB', 'DL'}), 'DE': ('defensive end', {'DL', 'LB'}),
       'DT': ('defensive tackle', {'DL'}), 'TE': ('tight end', {'TE'})}
for r in nfl:
    a, b = r['rookie_season'], r['last_season'] or r['rookie_season']
    if not (a.isdigit() and b.isdigit()): continue
    gs = {GROUP.get(p) for p in {r['position']} | set(NPOS_ALL.get(r['gsis_id'], []))} - {None}
    gs |= {g_ for p_, (g_, grp_) in _WG.items() if key(r['display_name']) in _NWK.get(p_, ()) and r.get('position_group') in grp_}
    for y in range(int(a), int(b) + 1):
        d = str(y)[:3] + '0s'
        if d in rdec: rdec[d].add(r['display_name'])
        for g in gs:
            if (g, d) in pdec: pdec[(g, d)].add(r['display_name'])
FAMS.append(dict(fam='nfl_decade', label='NFL by decade', q='Name an NFL player who played in the {v}.', hint='Any position, any season in that decade.',
                 people=people, variants=rdec))
# Sarah's calls (kept on rebuilds): J.J. Watt counts on 2010s linebackers (PR 50, played OLB in Houston's 3-4); Darius Leonard
for g_, d_, n_ in [('linebacker', '2010s', 'J.J. Watt'), ('linebacker', '2010s', 'Darius Leonard')]:
    if (g_, d_) in pdec: pdec[(g_, d_)].add(n_); people.setdefault(n_, 1)
FAMS.append(dict(fam='nfl_posdec', label='NFL eras', q='Name an NFL {v}.', hint='Any season in that decade. Any team.',
                 people=people, variants={f"{g} who debuted in the {d}": v for (g, d), v in pdec.items() if len(v) >= 60},
                 base={f"{g} who debuted in the {d}": v for (g, d), v in pdec_base.items() if len(v) >= 60}))
# World Cup by tournament
bytour = collections.defaultdict(set)
for r in squads:
    pid = r['player_id']
    if pid in wpl: bytour[r['tournament_name'].replace('FIFA ', '')].add(wname(wpl[pid]))
for path, lab in [(D + 'wwc2023.tsv', "2023 Women's World Cup"), (D + 'wc2026.tsv', "2026 Men's World Cup")]:
    for n, team, g in wc_extra(path): bytour[lab].add(n)
FAMS.append(dict(fam='wc_tour', label='World Cup history', q='Name a player who was on a squad at the {v}.', hint='Any country. Stars and backups both count.',
                 people=wpeople, variants={t.replace("Men's World Cup", "men's World Cup").replace("Women's World Cup", "women's World Cup"): v for t, v in bytour.items() if len(v) >= 100}))
# Olympics by Games, and sport x country
bygames = collections.defaultdict(set); sc = collections.defaultdict(set)
for i, ms in med.items():
    r = ath[i]; n = oclean(r['Name']); reg = noc.get(r['NOC'], r['Team'])
    for g in {m[0] for m in ms}:
        bygames[f"{g} ({r['City'] if g == r['Games'] else ''})".replace(' ()', '')].add(n)
    for m in ms:
        reg = noc.get(m[4], r['Team'] if m[4] == r['NOC'] else None)
        if reg and reg != 'NA': sc[(m[3], reg)].add(n)
games_city = {}
for r in oly: games_city[r['Games']] = r['City']
bygames2 = collections.defaultdict(set)
for i, ms in med.items():
    n = oclean(ath[i]['Name'])
    for g in {m[0] for m in ms}: bygames2[f"{games_city.get(g, '')} {g.split()[0]} {g.split()[1]} Games"].add(n)
RG = {'pyeongchang-2018':'PyeongChang 2018 Winter Games','tokyo-2020':'Tokyo 2020 Summer Games','beijing-2022':'Beijing 2022 Winter Games','paris-2024':'Paris 2024 Summer Games','milano-cortina-2026':'Milano Cortina 2026 Winter Games'}
for r in RECENT:
    bygames2[RG[r['games']]].add(r['n'])
    reg = NOCX.get(r['noc'], noc.get(r['noc']))
    for cd in r['codes']:
        if cd in OCODE and reg: sc[(OCODE[cd], reg)].add(r['n'])
bygames2 = {g.replace('Antwerpen', 'Antwerp').replace('Athina', 'Athens').replace('Roma', 'Rome').replace('Moskva', 'Moscow').replace('Torino','Turin').replace('Sankt Moritz','St. Moritz'): v for g, v in bygames2.items()}
sc = {(('field hockey' if sp == 'Hockey' else sp), ('the Netherlands' if c == 'Netherlands' else c)): v for (sp, c), v in sc.items()}
FAMS.append(dict(fam='oly_games', label='Olympic Games', q='Name a medalist from the {v}.', hint='Any sport, any country.',
                 people=opeople, variants={g.strip(): v for g, v in bygames2.items() if len(v) >= 60}))
CNAME = {'USA':'the USA','UK':'Great Britain'}
FAMS.append(dict(fam='oly_sc', label='Olympic deep cuts', q='Name an Olympic {v}.', hint='Any Games, 1896 to 2026.',
                 people=opeople, variants={f"{sp.lower()} medalist from {CNAME.get(c, c)}": v for (sp, c), v in sc.items() if len(v) >= 45 and sp != 'Art Competitions'}))
# Dec 14: same Wikipedia repair for the Olympic families (accent fixes, stripped-only medalists out). They share opeople.
if OLY_ALL:
    _ren = {}
    for n_ in list(opeople):
        if oly_stripped_only([n_]): _ren[n_] = None
        else:
            t_, _ = oly_repair(n_)
            if t_ != n_: _ren[n_] = t_
    for n_, t_ in _ren.items():
        tier_ = opeople.pop(n_)
        if t_: opeople[t_] = min(opeople.get(t_, 9), tier_)
    # in place: more.py adds more oly_sport variants straight from bysport later
    for s_ in [s_ for f_ in FAMS if f_['fam'].startswith('oly_') for s_ in f_['variants'].values()] + list(bysport.values()) + list(bycountry.values()):
        for n_ in [n_ for n_ in s_ if n_ in _ren]:
            s_.discard(n_)
            if _ren[n_]: s_.add(_ren[n_])

# ---------- big-sport broad prompts (lots of answers, real warm-ups) ----------
# Olympians across multiple Games
pg = {}   # athlete -> dict(n, games:set, medals:int, golds:set(games), sports:set, tier)
for i, ms in med.items():
    r = ath[i]; n = oclean(r['Name']); k = fl_key(n)
    if k in ostar_name: n = ostar_name[k]
    # Sarah, Dec 16 (standing rule): an athlete counts ALL their medals, every Games and every sport (Clara Hughes:
    # 2 cycling + 4 speed skating = 6), so one entry per athlete, not per sport
    # keyed by the athlete's oly.csv ID, so namesakes (Aleksandr Popov the swimmer vs the biathlete) never merge
    d = pg.setdefault('id:' + i, dict(n=n, games=set(), medals=0, golds=set(), t=otier(i), fk=k, sports={m[3] for m in ms}))
    d['games'] |= {m[0] for m in ms}; d['medals'] += len(ms); d['golds'] |= {m[0] for m in ms if m[2] == 'Gold'}
    d['t'] = min(d['t'], otier(i))
pg_fk = collections.defaultdict(list)
for d in pg.values(): pg_fk[d['fk']].append(d)
for r in RECENT:
    sp = {OCODE.get(c) for c in r['codes']} - {None}
    # 2018-2026 medals join the same athlete's earlier medals: same name + same sport first, else the only medalist with that name
    same = pg_fk.get(fl_key(r['n']), [])
    hits = [d for d in same if d['sports'] & sp] or (same if len(same) == 1 else [])
    if len(hits) > 1: hits = [max(hits, key=lambda d: max(g[:4] for g in d['games']))]   # namesakes in one sport: the most recent one (Aldo Montano 2004-2020, not his grandfather)
    hit = hits[0] if len(hits) == 1 else pg.setdefault('r:' + fl_key(r['n']) + '|' + ','.join(sorted(sp)), dict(n=r['n'], games=set(), medals=0, golds=set(), t=rtier(r)))
    hit['games'].add(r['games']); hit['medals'] += len(r['m'])
    if 'G' in r['m']: hit['golds'].add(r['games'])
    hit['t'] = min(hit['t'], rtier(r))
OWARM = ['Michael Phelps','Simone Biles','Usain Bolt','Katie Ledecky','Allyson Felix','Carl Lewis','Shaun White','Mikaela Shiffrin','Apolo Anton Ohno','Lindsey Vonn','Chloe Kim','Ryan Lochte','Shelly-Ann Fraser-Pryce','Kevin Durant','LeBron James','Diana Taurasi','Sue Bird','Serena Williams','Venus Williams','Andy Murray','Novak Djokovic','Rafael Nadal','Mo Farah','Eliud Kipchoge','Sydney McLaughlin-Levrone','Caeleb Dressel','Jordan Chiles','Suni Lee','Alex Morgan','Megan Rapinoe','Lisa Leslie']
def multi_cat(cid, label, q, hint, ok, tf):
    c = Cat(cid, label, q, hint)
    for d in pg.values():
        if ok(d): c.add(d['n'], min(d['t'], tf(d)), oalts(d['n']))
    for n in OWARM:
        if key(n) in c.e: c.e[key(n)][1] = 0
    return c
CATS.append(multi_cat('oly_multi', 'Olympic longevity', 'Name an athlete who won medals at two or more different Olympic Games.', 'Summer or Winter. Any sport, different Games.',
    lambda d: len(d['games']) >= 2, lambda d: 1 if len(d['games']) >= 4 else 2 if len(d['games']) == 3 else 3 if d['medals'] >= 3 else 4))
CATS.append(multi_cat('oly_3med', 'Olympic medal haul', 'Name an athlete with three or more career Olympic medals.', 'Any color, any sport, any Games.',
    lambda d: d['medals'] >= 3, lambda d: 1 if d['medals'] >= 8 else 2 if d['medals'] >= 5 else 3 if d['medals'] >= 4 else 4))
CATS.append(multi_cat('oly_2gold', 'Repeat champions', 'Name an athlete who won gold at two or more different Olympics.', 'Back-to-back or years apart. Team golds count.',
    lambda d: len(d['golds']) >= 2, lambda d: 1 if len(d['golds']) >= 3 else 3 if d['medals'] >= 4 else 4))
# MLB All-Stars, World Series champs, Hall of Famers
asg = Cat('mlb_asg', 'MLB All-Stars', 'Name a player who has made an MLB All-Star team.', 'Any year since 1933.')
for pid, a in AS.items():
    if pid in P: asg.add(mname(pid), min(mtier(pid), 1 if a >= 10 else 2 if a >= 5 else 3 if a >= 2 else 4))
for n, t in [('Aaron Judge',0),('Shohei Ohtani',0),('Mike Trout',0),('Juan Soto',1),('Bobby Witt Jr',1),('Gunnar Henderson',2),('Elly De La Cruz',2),('Paul Skenes',1),('Tarik Skubal',2),('Cal Raleigh',2),('Corbin Carroll',2),('Julio Rodriguez',1),('Adley Rutschman',2),('Yoshinobu Yamamoto',2),('Pete Crow-Armstrong',3),('Jackson Chourio',3),('James Wood',3)]:
    asg.add(n, t)
for n in ['Babe Ruth','Derek Jeter','Ken Griffey Jr','Mike Trout','Aaron Judge','Shohei Ohtani','Willie Mays','Hank Aaron','Mickey Mantle','David Ortiz','Albert Pujols','Barry Bonds']:
    if key(n) in asg.e: asg.e[key(n)][1] = 0
CATS.append(asg)
# Lahman stops in 2019 and skips some named All-Stars: MLB's own award lists (1933 to now) + 2021+ Wikipedia rosters
add_mlb_as_api('mlb_asg')
if os.path.exists(D + 'mlb_as_wiki.json'):
    add_source('mlb_asg', [(n, ()) for v in json.load(open(D + 'mlb_as_wiki.json')).values() for n in v], 3)
wsw = {(r['yearID'], r['teamIDwinner']) for r in csv.DictReader(open(L + 'SeriesPost.csv')) if r['round'] == 'WS'}
ws = Cat('mlb_ws', 'World Series', 'Name a player who won a World Series.', 'Anyone on a title team. 1903 to now.')
for r in csv.DictReader(open(L + 'Appearances.csv')):
    if (r['yearID'], r['teamID']) in wsw and r['playerID'] in P and int(r['G_all'] or 0) > 0:
        ws.add(mname(r['playerID']), mtier(r['playerID']))
for n, t in [('Freddie Freeman',1),('Mookie Betts',0),('Shohei Ohtani',0),('Yoshinobu Yamamoto',2),('Will Smith',3),('Max Muncy',3),('Teoscar Hernandez',2),('Walker Buehler',2),('Clayton Kershaw',0),('Blake Snell',2),('Tommy Edman',3),('Kike Hernandez',2),('Andy Pages',3),('Corey Seager',1),('Marcus Semien',2),('Adolis Garcia',2),('Nathan Eovaldi',2),('Josh Jung',3),('Evan Carter',3),('Jose Altuve',0),('Alex Bregman',1),('Justin Verlander',0),('Yordan Alvarez',1),('Jeremy Pena',2),('Kyle Tucker',2),('Framber Valdez',2),('Freddie Freeman',1)]:
    ws.add(n, t)
# Sarah, Dec 18: Lahman stops at 2020, so every champion since came only from the hand list above (no 2021 Braves,
# 2026 Brewers). MLB Stats API champions' rosters, every year 1903 to now (build/mlb_ws_api.py), Lahman name first.
if os.path.exists(D + 'mlb_ws_api.json'):
    _bb = {r['bbrefID']: pid for pid, r in P.items()}; _m2 = {}
    for f in sorted(glob.glob(D + 'reg/p*.csv')):
        for r in csv.DictReader(open(f, encoding='utf-8')):
            if r['key_mlbam'] and r['key_bbref'] in _bb: _m2[r['key_mlbam']] = _bb[r['key_bbref']]
    for _y, (_team, _rows) in json.load(open(D + 'mlb_ws_api.json')).items():
        for n, i in _rows:
            pid = _m2.get(str(i))
            if pid in P and P[pid]['nameFirst'].strip(): ws.add(mname(pid), mtier(pid), [n])
            else: ws.add(n, mfame.get(key(n), 4))
for n in ['Derek Jeter','Babe Ruth','David Ortiz','Mariano Rivera','Buster Posey','Jose Altuve','Mookie Betts','Yogi Berra','Mickey Mantle','Joe DiMaggio']:
    if key(n) in ws.e: ws.e[key(n)][1] = 0
CATS.append(ws)
# NFL first-round picks
r1 = Cat('nfl_r1', 'NFL Draft', 'Name a player who was a first-round pick in the NFL Draft.', 'Any team, any year in the database (1970s to now).')
for r in nfl:
    if r['draft_round'] == '1': r1.add(r['display_name'], min(nfl_tier(r), 3))
for n in ['Peyton Manning','Tom Brady','Patrick Mahomes','Joe Burrow','Caleb Williams','Travis Hunter','Cam Ward','Trevor Lawrence','Josh Allen','Aaron Rodgers','Calvin Johnson','Andrew Luck','Bo Jackson','Deion Sanders']:
    if key(n) in r1.e: r1.e[key(n)][1] = 0
r1.e.pop(key('Tom Brady'), None)
CATS.append(r1)
# World Cup knockout scorers
ko = Cat('wc_ko', 'World Cup knockouts', "Name a player who scored in a World Cup knockout match.", "Round of 16 or later, men's or women's. Shootout kicks don't count.")
for r in csv.DictReader(open(D + 'wc_goals.csv')):
    if r['own_goal'] == '0' and r['stage_name'] not in ('group stage', 'first group stage', 'second group stage', 'final round') and r['player_id'] in wpl:
        ko.add(wname(wpl[r['player_id']]), wtier(r['player_id']))
for n in ['Lionel Messi','Kylian Mbappe','Pele','Diego Maradona','Zinedine Zidane','Ronaldo','Miroslav Klose','Megan Rapinoe','Alex Morgan','Carli Lloyd','Mario Gotze','Andres Iniesta','Geoff Hurst']:
    if key(n) in ko.e: ko.e[key(n)][1] = 0
CATS.append(ko)

# NFL by drafting team (nflverse draft data)
NFLT = {'LA':'Rams','CIN':'Bengals','NE':'Patriots','PIT':'Steelers','GB':'Packers','DAL':'Cowboys','BUF':'Bills','SF':'49ers','MIA':'Dolphins','NYJ':'Jets','MIN':'Vikings','LAC':'Chargers','ATL':'Falcons','KC':'Chiefs','NYG':'Giants','DET':'Lions','PHI':'Eagles','HOU':'Texans','CHI':'Bears','SEA':'Seahawks','LV':'Raiders','DEN':'Broncos','CLE':'Browns','TB':'Buccaneers','NO':'Saints','WAS':'Commanders (or Redskins)','BAL':'Ravens','IND':'Colts','ARI':'Cardinals','JAX':'Jaguars','TEN':'Titans (or Oilers)','CAR':'Panthers'}
bydraft = collections.defaultdict(set)
for r in nfl:
    if r['draft_team'] in NFLT: bydraft[NFLT[r['draft_team']]].add(r['display_name'])
FAMS.append(dict(fam='nfl_draftteam', label='NFL Draft', q='Name a player the {v} drafted (1974 draft onwards).', hint='Any round, 1974 draft through 2026. Where they went after doesn\'t matter.',
                 people=people, variants=dict(bydraft), known=5))
FAMS = [f for f in FAMS if f['fam'] != 'oly_sc']
OKSP = {'swimming','gymnastics','athletics','basketball','soccer','ice hockey','alpine skiing','figure skating','snowboarding','speed skating','tennis','boxing','wrestling','diving','volleyball','cycling','freestyle skiing','beach volleyball','softball','baseball','golf'}
OKC = {'the USA','USA','United States','Great Britain','UK','China','Canada','Australia','Japan','Germany','France','Italy','Russia','the Netherlands','Norway','Sweden','Brazil','Jamaica','Kenya','South Korea','Spain','Hungary','Cuba','Mexico'}
for f in FAMS:
    if f['fam'] == 'oly_sport': f['variants'] = {k: v for k, v in f['variants'].items() if k in OKSP}
    if f['fam'] == 'oly_country': f['variants'] = {k: v for k, v in f['variants'].items() if k in OKC}


# Mexico & Caribbean clubs (prompt now says outside Europe, the U.S. and Canada)
MXC = [("Santos Laguna",2,[]),("Leon",2,["Club Leon"]),("Pachuca",2,[]),("Atlas",2,[]),("Necaxa",2,[]),("Puebla",3,["Club Puebla"]),("Queretaro",3,["Gallos Blancos"]),
 ("Mazatlan FC",3,["Mazatlan"]),("FC Juarez",3,["Bravos de Juarez"]),("Club Tijuana",2,["Xolos","Tijuana Xolos"]),("Atletico San Luis",3,["San Luis"]),
 ("Tomateros de Culiacan",3,["Tomateros"]),("Naranjeros de Hermosillo",3,["Naranjeros"]),("Charros de Jalisco",3,["Charros"]),("Algodoneros de Guasave",4,["Algodoneros"]),
 ("Leones de Yucatan",3,["Leones"]),("Toros de Tijuana",3,[]),("Acereros de Monclova",4,["Acereros"]),("Pericos de Puebla",4,["Pericos"]),("Rieleros de Aguascalientes",4,["Rieleros"]),
 ("Saraperos de Saltillo",4,["Saraperos"]),("Tecolotes de los Dos Laredos",4,["Tecolotes"]),("Guerreros de Oaxaca",4,[]),("Olmecas de Tabasco",4,["Olmecas"]),("Piratas de Campeche",4,[]),
 ("Dorados de Chihuahua",3,["Chihuahua Dorados","Dorados"]),("Caliente de Durango",4,[]),("Conspiradores de Queretaro",4,[]),("El Aguila de Veracruz",4,["Aguila de Veracruz"]),
 ("Bravos de Leon",4,[]),("Mariachis de Guadalajara",4,["Mariachis"]),("Fuerza Regia",3,["Fuerza Regia de Monterrey"]),("Soles de Mexicali",4,[]),("Astros de Jalisco",4,[]),
 ("Venados de Mazatlan",3,["Venados"]),("Yaquis de Obregon",3,["Yaquis"]),("Aguilas de Mexicali",4,[]),("Cangrejeros de Santurce",3,["Cangrejeros"]),("Leones del Escogido",3,["Escogido"]),
 ("Aguilas Cibaenas",3,[]),("Navegantes del Magallanes",3,["Magallanes"]),("Leones del Caracas",3,[]),("Alacranes de Durango",4,[])]
for c in CATS:
    if c.id == 'worldclubs':
        for n, t, al in MXC: c.add(n, t, al)

# ---------- NBA.com official data: NBA + WNBA together ----------
NB = json.load(open(D + 'nba.json')) if os.path.exists(D + 'nba.json') else None
# NBA single-game feats: nba.json 'stat' (NBA.com, 1983-84 on) was off by one on several feats (Dec 12: Shaq "6 steals",
# career high 5). The NBA lists now come from real box scores, 1983-84 on: data/nba_feats_espn.json (build/espn_nba_feats.py:
# ESPN from 1993-94, NBA.com before). NBA_PRE94 (off): also keep old nba.json names from careers that began before 1993-94.
NBA_PRE94 = False
ESPN_NBA_NAME = {'Armon Gilliam': 'Armen Gilliam', 'Charles Daniel Smith': 'Charles Smith', 'Danny Schayes': 'Dan Schayes',
                 'Eddie A. Johnson': 'Eddie Johnson', 'Enes Freedom': 'Enes Kanter Freedom', 'Fat Lever': 'Lafayette Lever',
                 'Isaac Austin': 'Ike Austin', 'John Hotrod Williams': 'John Williams', 'Larry D. Johnson': 'Larry Johnson',
                 'Mark G. Davis': 'Mark Davis', 'Ronald Murray': 'Flip Murray', 'Steve Smith': 'Steven Smith', 'Tyrone Bogues': 'Muggsy Bogues'}
if NB and os.path.exists(D + 'nba_feats_espn.json'):
    _EF = json.load(open(D + 'nba_feats_espn.json', encoding='utf-8'))
    _frm, _nm = {}, {}
    for _l in NB['pi'].split('\n'):
        _f = _l.split('|')
        if len(_f) > 10:
            _n = (_f[0] + ' ' + _f[1]).strip(); _nm.setdefault(key(_n), set()).add(_n)
            _frm[key(_n)] = min(_frm.get(key(_n), 9999), int(_f[9]) if _f[9].isdigit() else 0)
    for _sid, _names in _EF.items():
        if _sid.startswith('_') or _sid + '_00' not in NB['stat']: continue
        _new = []
        for _n in _names:
            _n = ESPN_NBA_NAME.get(_n, _n)
            if len(_nm.get(key(_n), ())) == 1: _n = next(iter(_nm[key(_n)]))   # NBA.com spelling (Dončić), only when unambiguous (not Gary Payton / II)
            if _n not in _new: _new.append(_n)
        _nk = {key(x) for x in _new}
        _old = [x for x in NB['stat'][_sid + '_00'].split(';') if x]
        _pre = [x for x in _old if key(x) not in _nk and _frm.get(key(x), 0) < 1993] if NBA_PRE94 else []
        NB['stat'][_sid + '_00'] = ';'.join(_new + _pre)
if NB:
    hfame = {}
    for c in CATS:
        if c.id in ('nba_all', 'nba', 'wnba'):
            for e in c.e.values():
                for n in [e[0]] + e[2:]: hfame[key(n)] = min(hfame.get(key(n), 9), e[1])
    class MultiRows(dict):
        """name -> row, but namesakes (Patrick Ewing / Ewing Jr., Glen Rice / Jr.) keep every row: items() walks ALL rows, so
        college, years and ppg prompts see each player; get()/[] give the longest career (tiers). Dec 14: was last-row-wins."""
        def __init__(self): super().__init__(); self.all = []
        def __setitem__(self, n, r):
            self.all.append((n, r))
            if n not in self or r['yrs'] > dict.__getitem__(self, n)['yrs']: dict.__setitem__(self, n, r)
        def items(self): return list(self.all)
        def values(self): return [r for _, r in self.all]
    hrows = MultiRows()
    # NBA.com's index shows active players' CURRENT-season ppg; ESPN career averages replace it (build/espn_nba_career.py, Dec 14)
    CPPG = json.load(open(D + 'nba_career_ppg.json', encoding='utf-8')) if os.path.exists(D + 'nba_career_ppg.json') else {}
    CPPG = {key(k_): v_ for k_, v_ in CPPG.items()}
    # Basketball Reference career totals for EVERY NBA/BAA player (Sarah, Dec 17: Kevin Love's 15.8 was missed because NBA.com
    # shows a recently retired or unsigned player's LAST season, not his career). data/bbref_nba_career.json {bbref id: [name,
    # games, points, first season end year, last]}, pulled by build/bbref_nba_career.js. Matched by name + overlapping years
    # (namesakes: Patrick Ewing / Jr., Gary Payton / II). ESPN (above) still wins for current-roster players: it refreshes weekly.
    BBR = collections.defaultdict(list)
    if os.path.exists(D + 'bbref_nba_career.json'):
        for v_ in json.load(open(D + 'bbref_nba_career.json', encoding='utf-8')).values():
            if v_[1]: BBR[key(v_[0])].append(v_)
    def bbref_ppg(n, frm, to):
        c_ = BBR.get(key(n), [])
        try: a_, z_ = int(frm), int(to)
        except (TypeError, ValueError): a_ = z_ = None
        if a_ is not None: c_ = [v_ for v_ in c_ if v_[3] - 1 <= z_ + 1 and v_[4] - 1 >= a_ - 1]
        return round(c_[0][2] / c_[0][1], 1) if len(c_) == 1 else None
    hspans = collections.defaultdict(list)  # name -> every (lg, frm, to) row: namesakes (Patrick Ewing / Jr.) must not overwrite each other's years
    for lg, blob in (('nba', NB['pi']), ('wnba', NB['w'])):
        for line in blob.split('\n'):
            f = line.split('|')
            if len(f) < 11: continue
            n = (f[0] + ' ' + f[1]).strip(); col = f[3].strip(); ctry = f[4].strip()
            try: ppg = float(f[8] or 0)
            except: ppg = 0
            try: yrs = int(f[10] or 0) - int(f[9] or 0) + 1
            except: yrs = 1
            if lg == 'nba':
                b_ = bbref_ppg(n, f[9], f[10])
                if b_ is not None: ppg = b_
                if key(n) in CPPG and str(f[10]).isdigit() and int(f[10]) >= 2024: ppg = CPPG[key(n)]
            hrows[n] = dict(lg=lg, col=col, ppg=ppg, yrs=yrs, frm=f[9], to=f[10])
            hspans[n].append((lg, f[9], f[10]))
    def htier(n):
        k = key(n); t = min(hfame.get(k, 9), hfame.get(fl_key(n), 9))
        r = hrows.get(n)
        if r:
            pt = 1 if r['ppg'] >= 22 else 2 if r['ppg'] >= 15 or (r['ppg'] >= 11 and r['yrs'] >= 12) else 3 if r['ppg'] >= 8 or r['yrs'] >= 8 else 4
            t = min(t, pt)
        return t if t < 9 else 4
    # Sarah, Dec 9: no hand-only lists. The WNBA prompt takes every player in WNBA.com's all-time index.
    for c in CATS:
        if c.id == 'wnba':
            for n, r in hrows.items():
                if r['lg'] == 'wnba': c.add(n, htier(n))
    hpeople = {}
    def hp(n):
        if n not in hpeople: hpeople[n] = htier(n)
        return n
    # by franchise (team history includes relocations)
    NICK = lambda full: full.split()[-1] if not full.endswith('Blazers') else 'Trail Blazers'
    nbat = {}
    for team, names in NB['fp'].items():
        nm = NICK(team)
        nm = {'76ers': '76ers', 'Thunder': 'Thunder (or SuperSonics)', 'Grizzlies': 'Grizzlies', 'Nets': 'Nets', 'Clippers': 'Clippers', 'Kings': 'Kings', 'Hornets': 'Hornets', 'Pelicans': 'Pelicans'}.get(nm, nm)
        nbat[nm] = {hp(x) for x in names.split(';') if x}
    FAMS.append(dict(fam='nba_team', label='NBA by team', q='Name anyone who has played for the {v}.', hint='Franchise history counts.', people=hpeople, variants=nbat))
    wt = {}
    for team, names in NB['wfp'].items():
        tn = team.split('#')[0]
        if not tn: continue
        wt.setdefault(tn, set()).update(hp(x) for x in names.split(';') if x)
    FAMS.append(dict(fam='wnba_team', label='WNBA by team', q='Name anyone who has played for the {v}.', hint='Franchise history counts.', people=hpeople, variants={k: v for k, v in wt.items() if len(v) >= 60}))
    # college: NBA and WNBA together
    bycol = collections.defaultdict(set)
    for n, r in hrows.items():
        if r['col'] and r['col'] not in ('None', '-', ''): bycol[r['col']].add(hp(n))
    COLN = {'Connecticut': 'UConn', 'North Carolina': 'North Carolina', 'UCLA': 'UCLA', 'Southern California': 'USC', 'Louisiana State': 'LSU', 'Nevada-Las Vegas': 'UNLV'}
    FAMS.append(dict(fam='hoops_college', label='Hoops by college', q='Name an NBA or WNBA player who played college ball at {v}.', hint='Pros from that school, any era.', people=hpeople,
                     variants={COLN.get(c, c): v for c, v in bycol.items() if len(v) >= 45}))
    # NBA draft by team
    bydr = collections.defaultdict(set)
    for line in NB['draft'].split('\n'):
        f = line.split('|')
        if len(f) >= 5 and f[4].strip(): bydr[NICK(f[4].strip())].add(hp(f[0]))
    FAMS.append(dict(fam='nba_draftteam', label='NBA Draft', q='Name a player the {v} drafted.', hint='Any round, any year. Where they went after doesn\'t matter.', people=hpeople,
                     variants={k: v for k, v in bydr.items() if len(v) >= 80}))
    R20_OLD = [('Wilt Chamberlain', ['Wilt']), ('Bill Russell', []), ('Kareem Abdul-Jabbar', ['Kareem', 'Lew Alcindor']), ('Nate Thurmond', []),
               ('Jerry Lucas', []), ('Maurice Stokes', []), ('Neil Johnston', []), ('Swen Nater', []), ('Bob Pettit', []), ('Wes Unseld', []),
               ('Walt Bellamy', []), ('Dave Cowens', []), ('Elgin Baylor', []), ('Willis Reed', []), ('Elvin Hayes', []), ('Dolph Schayes', [])]
    P40_OLD = [('Joe Fulks', []), ('George Mikan', []), ('Elgin Baylor', []), ('Wilt Chamberlain', ['Wilt']), ('Jerry West', []),
               ('Rick Barry', []), ('Pete Maravich', ['Pistol Pete', 'Pistol Pete Maravich']), ('David Thompson', []), ('George Gervin', []),
               ('Oscar Robertson', []), ('Bob Pettit', []), ('Elvin Hayes', []), ('Earl Monroe', []), ('Nate Archibald', ['Tiny Archibald'])]
    # game-log feats, NBA (since 1983) + WNBA (since 1997)
    ST = NB['stat']
    HX = collections.defaultdict(set)
    if os.path.exists(D + 'hoops_extra.json'):
        for k, v in json.load(open(D + 'hoops_extra.json')).items():
            for f, ns in v.items():
                if f != 'games': HX[f].update(ns)
    HXN = {key(n): n for n in list(hrows) + [x for v in ST.values() for x in v.split(';') if x]}
    for sid, label, q in [('p40', 'Big nights', 'Name an NBA or WNBA player who has scored 40 in a game.'),
                          ('td', 'Triple-doubles', 'Name an NBA or WNBA player with a triple-double.'),
                          ('r20', 'Glass cleaners', 'Name an NBA or WNBA player with a 20-rebound game.'),
                          ('a15', 'Dimes', 'Name an NBA or WNBA player with a 15-assist game.'),
                          ('t8', 'From deep', 'Name an NBA or WNBA player who made 8 threes in a game.'),
                          ('b7', 'Rim protectors', 'Name an NBA or WNBA player with 7 blocks in a game.'),
                          ('pr2020', 'Double-doubles', 'Name an NBA or WNBA player with a 20-point, 20-rebound game.')]:
        c = Cat('h_' + sid, label, q, 'Regular season or playoffs. NBA since 1983-84, WNBA since 1997.')
        for lg in ('00', '10'):
            for n in ST.get(sid + '_' + lg, '').split(';'):
                if n: c.add(n, htier(n))
        # playoffs since 2002 and the last two seasons, from ESPN box scores (Sarah, Dec 8: Ayo Dosunmu's 43 was a playoff game)
        for n in HX.get(sid, ()):
            n = HXN.get(key(n), n)
            if key(n) not in c.e: c.add(n, htier(n))
        if sid == 'r20':
            # before 1983-84 (no game logs): every player on Wikipedia's single-game list (38+ any era, 30+ since 1976)
            # plus everyone with a 12+ career rebounding average from Wikipedia's career list. Sarah (Dec 7): Wilt and Russell were missing.
            for n, al in R20_OLD: c.add(n, htier(n), al)
        if sid == 'p40':
            c.hint = 'Regular season or playoffs. NBA from 1983-84 on, WNBA from 1997.'   # Sarah, Dec 8: no pre-1984 legends, state the window
        CATS.append(c)

# ---------- NFL single-game feats (nflverse weekly stats, regular season 1999-2024) ----------
if os.path.exists(D + 'player_stats.csv'):
    feats = collections.defaultdict(set)
    for r in csv.DictReader(open(D + 'player_stats.csv')):
        n = r['player_display_name']; f = lambda k: float(r[k] or 0)
        if f('rushing_yards') >= 150: feats['rush150'].add(n)
        if f('receiving_yards') >= 150: feats['rec150'].add(n)
        if f('rushing_tds') + f('receiving_tds') >= 3: feats['td3'].add(n)
        if f('passing_tds') >= 3: feats['ptd3'].add(n)
        if f('rushing_yards') + f('receiving_yards') >= 200: feats['scrim200'].add(n)
        if f('receptions') >= 12: feats['rec12'].add(n)
    if os.path.exists(D + 'nfl_feats_recent.txt'):
        pk = {key(n): n for n in people}
        def pkn(n):
            k = key(n)
            if k in pk: return pk[k]
            k2 = key(re.sub(r'\s+(Jr\.?|Sr\.?|II|III|IV|V)$', '', n))
            for cand in (k2,):
                if cand in pk: return pk[cand]
            return n
        for line in open(D + 'nfl_feats_recent.txt').read().split('\n'):
            f = line.split('|')
            if len(f) == 4:
                for sid in f[3].split(','): feats[sid].add(pkn(f[0]))
    for sid, label, q in [('rush150', 'Ground game', 'Name an NFL player who ran for 150 yards in a game.'),
                          ('rec150', 'Big plays', 'Name an NFL player with a 150-yard receiving game.'),
                          ('td3', 'Hat tricks', 'Name an NFL player who scored 3 touchdowns in a game.'),
                          ('ptd3', 'Air raid', 'Name an NFL quarterback who threw 3 TD passes in a game.'),
                          ('scrim200', 'Big plays', 'Name an NFL player with 200 scrimmage yards in a game.'),
                          ('rec12', 'Volume', 'Name an NFL player who caught 12 passes in a game.')]:
        c = Cat('f_' + sid, label, q, 'Regular season or playoffs, 1999 to this week.')
        for n in feats[sid]: c.add(n, people.get(n, 3))
        CATS.append(c)

# ---------- MLB single-season feats (Lahman through 2021, plus recent by hand) ----------
bat = collections.defaultdict(lambda: collections.Counter()); pit = collections.defaultdict(lambda: collections.Counter())
for r in csv.DictReader(open(L + 'Batting.csv')):
    k = (r['playerID'], r['yearID'])
    for c_ in ('HR', 'SB', 'H', 'AB', 'RBI', '2B'): bat[k][c_] += int(r[c_] or 0)
for r in csv.DictReader(open(L + 'Pitching.csv')):
    k = (r['playerID'], r['yearID'])
    for c_ in ('SO', 'W', 'SV'): pit[k][c_] += int(r[c_] or 0)
REC = json.load(open(D + 'mlb_recent.json')) if os.path.exists(D + 'mlb_recent.json') else {}
rbat = collections.defaultdict(list); rpit = collections.defaultdict(list)
for k, rows_ in REC.items():
    for line in rows_:
        f = line.split('|')
        if k.startswith('hitting'): rbat[f[0]].append(dict(HR=int(f[1]), SB=int(f[2]), H=int(f[3]), RBI=int(f[4]), AB=int(f[5]), **{'2B': int(f[7])}))
        else: rpit[f[0]].append(dict(SO=int(f[1]), W=int(f[2]), SV=int(f[3])))
MLBF = [('hr40', 'Name an MLB player who hit 40 homers in a season.', lambda b: b['HR'] >= 40, 'b'),
        ('sb40', 'Name an MLB player who stole 40 bases in a season.', lambda b: b['SB'] >= 40, 'b'),
        ('h190', 'Name an MLB player with 190 hits in a season.', lambda b: b['H'] >= 190, 'b'),
        ('rbi110', 'Name an MLB player who drove in 110 runs in a season.', lambda b: b['RBI'] >= 110, 'b'),
        ('avg320', 'Name an MLB player who hit .320 or better in a season.', lambda b: b['AB'] >= 400 and b['H'] / b['AB'] >= .320, 'b'),
        ('d40', 'Name an MLB player who hit 40 doubles in a season.', lambda b: b['2B'] >= 40, 'b'),
        ('k200', 'Name an MLB pitcher who struck out 200 in a season.', lambda b: b['SO'] >= 200, 'p'),
        ('w15', 'Name an MLB pitcher who won 15 games in a season.', lambda b: b['W'] >= 15, 'p'),
        ('sv30', 'Name an MLB closer who saved 30 games in a season.', lambda b: b['SV'] >= 30, 'p'),
        ('hr30', 'Name an MLB player who hit 30 homers in a season.', lambda b: b['HR'] >= 30, 'b'),
        ('rbi100', 'Name an MLB player with a 100-RBI season.', lambda b: b['RBI'] >= 100, 'b'),
        ('h200', 'Name an MLB player with a 200-hit season.', lambda b: b['H'] >= 200, 'b'),
        ('sb50', 'Name an MLB player who stole 50 bases in a season.', lambda b: b['SB'] >= 50, 'b'),
        ('w20', 'Name an MLB pitcher who won 20 games in a season.', lambda b: b['W'] >= 20, 'p')]
MLBSIB = {'hr30': 'hr40', 'rbi100': 'rbi110', 'h200': 'h190', 'sb50': 'sb40', 'w20': 'w15'}
MLBW = {'k200': 'Nolan Ryan;Randy Johnson;Pedro Martinez;Sandy Koufax;Roger Clemens;Justin Verlander;Clayton Kershaw;Gerrit Cole;Max Scherzer;Bob Gibson;Tom Seaver',
        'sv30': 'Mariano Rivera;Trevor Hoffman;Dennis Eckersley;Eric Gagne;Francisco Rodriguez;Craig Kimbrel;Edwin Diaz;Jonathan Papelbon;Billy Wagner;Lee Smith',
        'sb40': 'Rickey Henderson;Lou Brock;Ty Cobb;Tim Raines;Vince Coleman;Ichiro Suzuki;Jose Reyes;Shohei Ohtani;Ronald Acuna Jr.;Maury Wills',
        'avg320': 'Ted Williams;Tony Gwynn;Ty Cobb;Rogers Hornsby;Ichiro Suzuki;George Brett;Wade Boggs;Larry Walker;Rod Carew;Babe Ruth',
        'd40': 'Albert Pujols;Todd Helton;Freddie Freeman;Nomar Garciaparra;Craig Biggio;David Ortiz;Miguel Cabrera;Mookie Betts;Stan Musial',
        'w15': 'Cy Young;Walter Johnson;Christy Mathewson;Sandy Koufax;Bob Gibson;Justin Verlander;Clayton Kershaw;Roger Clemens;Randy Johnson;Greg Maddux;Tom Seaver;Denny McLain',
        'hr40': 'Babe Ruth;Barry Bonds;Hank Aaron;Mark McGwire;Sammy Sosa;Ken Griffey Jr.;Alex Rodriguez;Aaron Judge;Shohei Ohtani;Albert Pujols;David Ortiz',
        'h190': 'Ichiro Suzuki;Pete Rose;Ty Cobb;Derek Jeter;Wade Boggs;Tony Gwynn;Rod Carew;George Brett',
        'rbi110': 'Babe Ruth;Lou Gehrig;Hank Greenberg;Manny Ramirez;Sammy Sosa;Alex Rodriguez;Albert Pujols;David Ortiz;Aaron Judge'}
for sid, q, ok, src in MLBF:
    c = Cat('b_' + sid, 'Big seasons', q, 'Any season, any era.', fam='b_' + MLBSIB.get(sid, sid))
    srcd = bat if src == 'b' else pit
    for (pid, y), st in srcd.items():
        if ok(st) and pid in P: c.add(mname(pid), mtier(pid))
    for n, seasons in (rbat if src == 'b' else rpit).items():
        if any(ok(x) for x in seasons): c.add(n, mpeople.get(n, mfame.get(key(n), 2)))
    for n in MLBW.get(sid, MLBW.get(MLBSIB.get(sid), '')).split(';'):
        if n and key(n) in c.e: c.e[key(n)][1] = 0
    CATS.append(c)

# ---------- World Cup multi-goal games ----------
gm = collections.Counter()
for r in csv.DictReader(open(D + 'wc_goals.csv')):
    if r['own_goal'] == '0': gm[(r['match_id'], r['player_id'])] += 1
br = Cat('wc_brace', 'World Cup', 'Name a player who scored twice in a World Cup game.', "Men's or women's, any tournament.")
for (m, pid), cnt_ in gm.items():
    if cnt_ >= 2 and pid in wpl: br.add(wname(wpl[pid]), wtier(pid))
for n in ['Kylian Mbappe', 'Lionel Messi', 'Miroslav Klose', 'Pele', 'Ronaldo', 'Alex Morgan', 'Carli Lloyd', 'Harry Kane', 'Cristiano Ronaldo']:
    if key(n) in br.e: br.e[key(n)][1] = 0
CATS.append(br)

# women's pro teams, any league or era: current rosters checked Dec 2026 (league sites, ESPN, Daily Faceoff, Wikipedia)
wt = Cat('wteams', "Women's pro teams", "Name a women's pro sports team, any league or era.", 'WNBA, NWSL, PWHL, pro volleyball, Unrivaled, softball, women\'s tackle football (pro and semi-pro), top European clubs and the leagues before them.')
for c in CATS:
    if c.id == 'whoops':
        for e in c.e.values(): wt.add(e[0], max(e[1], 2), e[2:])
WNBA_NOW = ['Atlanta Dream','Chicago Sky','Connecticut Sun','Dallas Wings','Golden State Valkyries','Indiana Fever','Las Vegas Aces','Los Angeles Sparks','Minnesota Lynx','New York Liberty','Phoenix Mercury','Portland Fire','Seattle Storm','Toronto Tempo','Washington Mystics']
NWSL = ['Kansas City Current','Washington Spirit','Portland Thorns FC','Gotham FC','Orlando Pride','San Diego Wave FC','North Carolina Courage','Racing Louisville FC','Seattle Reign FC','Bay FC','Angel City FC','Denver Summit FC','Boston Legacy FC','Houston Dash','Chicago Stars FC','Utah Royals']
PWHL = ['Boston Fleet','Detroit Clutch','Hamilton Havoc','Minnesota Frost','Montreal Victoire','New York Sirens','Ottawa Charge','San Jose Sea Lions','Seattle Torrent','Toronto Sceptres','Vancouver Goldeneyes','Vegas Vanguards']
MLV = ['Atlanta Vibe','Columbus Fury','Dallas Pulse','DC Flight','Grand Rapids Rise','Indy Ignite','Los Angeles Thunder','Minnesota Forge','NorCal Rumble','Omaha Supernovas','Orlando Valkyries','Vegas Thrill']
LOVB = ['LOVB Atlanta','LOVB Austin','LOVB Houston','LA Orbit','LOVB Madison','LOVB Miami','LOVB Minnesota','LOVB Nebraska','LOVB Salt Lake','San Francisco Signal']
UNR = ['Phantom BC','Hive BC','Laces BC','Breeze BC','Vinyl BC','Rose BC','Lunar Owls BC','Mist BC']
AUSL = ['Chicago Bandits','Carolina Blaze','Utah Talons','Texas Volts','Portland Cascade','Oklahoma City Spark']
def nick(n):
    w = n.replace(' FC','').replace(' BC','').split()
    return ' '.join(w[1:]) if len(w) > 1 and not n.startswith('LOVB') else None
for grp, tier in ((WNBA_NOW, 1), (NWSL, 1), (PWHL, 2), (MLV, 3), (LOVB, 3), (UNR, 3), (AUSL, 3)):
    for n in grp:
        al = [x for x in [nick(n), n.replace(' FC',''), n.replace(' BC','')] if x and x != n]
        if n == 'San Francisco Signal': al += ['SF Signal', 'Signal']
        if n.startswith('LOVB '): al += [n[5:] + ' LOVB']
        wt.add(n, tier, al)
# more leagues and eras (Wikipedia league pages, checked Dec 2026): tackle football (WFA, IWFL, LFL/X League,
# pro and semi-pro), earlier hockey and soccer leagues, AAGPBL baseball, NPF softball, top European clubs
WMORE = {
 2: ['Rockford Peaches','Chelsea FC Women','Arsenal Women','FC Barcelona Femeni','Olympique Lyonnais Feminin','Boston Pride','Chicago Red Stars','Sky Blue FC'],
 3: ['Manchester City Women','Manchester United Women','Liverpool Women','Tottenham Hotspur Women','VfL Wolfsburg Women','Paris Saint-Germain Feminine','Real Madrid Femenino','Bayern Munich Women',
     'Buffalo Beauts','Connecticut Whale','Metropolitan Riveters','Minnesota Whitecaps','Toronto Six','Calgary Inferno','Les Canadiennes de Montreal','Boston Breakers','Washington Freedom',
     'Atlanta Beat','Philadelphia Charge','New York Power','Carolina Courage','San Diego Spirit','San Jose CyberRays','FC Kansas City','Western New York Flash','OL Reign','FC Gold Pride','Los Angeles Sol',
     'Saint Louis Athletica','Philadelphia Independence','magicJack','USSSA Pride','Akron Racers','Kalamazoo Lassies','Fort Wayne Daisies','South Bend Blue Sox','Racine Belles',
     'Chicago Bliss','Los Angeles Temptation','Seattle Mist','Las Vegas Sin','Philadelphia Passion','Seattle Majestics','Boston Renegades','D.C. Divas','Pittsburgh Passion','Minnesota Vixen'],
 4: ['Everton Women','Aston Villa Women','Brighton and Hove Albion Women','West Ham United Women','Leicester City Women','Crystal Palace Women','London City Lionesses','Reading Women',
     'Birmingham City Women','Bristol City Women','Notts County Ladies','Doncaster Rovers Belles','Yeovil Town Ladies','Montreal Force','Montreal Stars','Brampton Thunder','Markham Thunder',
     'Boston Blades','Worcester Blades','Toronto Furies','Shenzhen KRS Vanke Rays','Kunlun Red Star','Burlington Barracudas','Chicago Colleens','Peoria Redwings','Kenosha Comets','Milwaukee Chicks',
     'Minneapolis Millerettes','Grand Rapids Chicks','Muskegon Lassies','Battle Creek Belles','Muskegon Belles','Springfield Sallies','Pennsylvania Rebellion','Scrap Yard Dawgs','Philadelphia Force',
     'NY/NJ Comets','Washington Glory','New England Riptide','Arizona Heat','Rockford Thunder','Michigan Ice','Carolina Diamonds','Cleveland Comets','Canadian Wild','Aussie Peppers','NY/NJ Juggernaut',
     'Boston Militia','Chicago Force','San Diego Surge','Austin Outlaws','Indy Crash','Dallas Elite','Central Cal War Angels','Cali War','Atlanta Phoenix','Detroit Dark Angels','St. Louis Slam',
     'New York Sharks','Kansas City Tribe','Tampa Bay Inferno','Baltimore Nighthawks','Houston Energy','Sacramento Sirens','Utah Falconz','Keystone Assault','Columbus Comets','Philadelphia Phantomz',
     'Arlington Impact','Kansas City Storm','New York Knockout','Oregon Hawks','West Michigan Mayhem','Orlando Anarchy','Acadiana Zydeco','Las Vegas Showgirlz','Carolina Phoenix',
     'Jacksonville Dixie Blues','Miami Fury','Portland Shockwave','Mile High Blaze','Nevada Storm','Derby City Dynamite','Arizona Outkast','Oklahoma City Lady Force','Alabama Fire',
     'Richmond Black Widows','Pacific Warriors','Nebraska Pride','New York Wolves','Houston Power','Cincinnati Cougars','Baltimore Charm','Atlanta Steam','Omaha Heart','Minnesota Valkyrie',
     'Green Bay Chill','Orlando Fantasy','Tampa Breeze','Jacksonville Breeze','San Diego Seduction','Toledo Crush','Cleveland Crush','Dallas Desire','Denver Dream','Austin Acoustic',
     'Nashville Knights','Atlanta Empire','Kansas City Force','Toronto Triumph','Denver Rush','Austin Sound','Los Angeles Black Storm','Miami Tequestas','New England Defenders','Seattle Thunder',
     'Arizona Red Devils','Omaha Red Devils','Miami Caliente','New York Majesty','New England Liberty','Pittsburgh Rebellion','BC Angels','Regina Rage','Saskatoon Sirens','Calgary Fillies']}
WALT = {'Chelsea FC Women':['Chelsea Women','Chelsea FC Women'],'FC Barcelona Femeni':['Barcelona Femeni','Barca Femeni','Barcelona Women'],'Olympique Lyonnais Feminin':['OL Lyonnes','Lyon Feminin','Lyon Women'],
 'Les Canadiennes de Montreal':['Les Canadiennes','Montreal Canadiennes'],'San Jose CyberRays':['Bay Area CyberRays','CyberRays'],'Sky Blue FC':['NJ/NY Gotham FC'],'Shenzhen KRS Vanke Rays':['Vanke Rays','KRS Vanke Rays'],
 'Scrap Yard Dawgs':['Houston Scrap Yard Dawgs'],'Paris Saint-Germain Feminine':['PSG Feminine','PSG Women'],'Brighton and Hove Albion Women':['Brighton Women'],'D.C. Divas':['DC Divas'],
 'NY/NJ Comets':['New York/New Jersey Comets'],'NY/NJ Juggernaut':['New York/New Jersey Juggernaut'],'VfL Wolfsburg Women':['Wolfsburg Women'],'Bayern Munich Women':['FC Bayern Women']}
for tier, names in WMORE.items():
    for n in names: wt.add(n, tier, WALT.get(n, []))
for n in ['New York Liberty','Las Vegas Aces','Indiana Fever','Chicago Sky','Angel City FC','Kansas City Current','Portland Thorns FC']:
    if key(n) in wt.e: wt.e[key(n)][1] = 0
CATS.append(wt)
# ---------- NHL: official NHL stats API (api.nhle.com), every regular-season player 1917-18 to today ----------
if os.path.exists(D + 'nhl_all.txt'):
    nfame = fame_from('nhl')
    NR = [l.split('|') for l in open(D + 'nhl_all.txt').read().split('\n') if l]
    def ntier(f):
        n = f[1]; t = nfame.get(key(n), nfame.get(fl_key(n)))
        if t is not None: return t
        gp = int(f[3] or 0)
        if f[2] == 'G':
            w = int(f[4] or 0); return 1 if w >= 250 else 2 if w >= 120 else 3 if gp >= 150 else 4
        pts = int(f[6] or 0); recent = int(f[8] or 0) >= 2010
        return 1 if pts >= 800 or (recent and pts >= 450) else 2 if pts >= 400 or (recent and pts >= 200) else 3 if gp >= 400 or pts >= 200 else 4
    npeople = {}
    for f in NR: npeople[f[1]] = min(npeople.get(f[1], 9), ntier(f))
    na = Cat('nhl_all', 'NHL', 'Name anyone who has played in the NHL.', 'Every era since 1917. Grinders and backup goalies count.')
    for e in hand_entries('nhl'): na.add(e[0], e[1], e[2:])
    for n, t in npeople.items(): na.add(n, t)
    CATS.append(na)
    FR = {'ANA':'Anaheim Ducks','BOS':'Boston Bruins','BUF':'Buffalo Sabres','CGY':'Calgary Flames','AFM':'Calgary Flames','CAR':'Carolina Hurricanes','HFD':'Carolina Hurricanes',
          'CHI':'Chicago Blackhawks','COL':'Colorado Avalanche','QUE':'Colorado Avalanche','CBJ':'Columbus Blue Jackets','DAL':'Dallas Stars','MNS':'Dallas Stars',
          'DET':'Detroit Red Wings','DCG':'Detroit Red Wings','DFL':'Detroit Red Wings','EDM':'Edmonton Oilers','FLA':'Florida Panthers','LAK':'Los Angeles Kings',
          'MIN':'Minnesota Wild','MTL':'Montreal Canadiens','NSH':'Nashville Predators','NJD':'New Jersey Devils','KCS':'New Jersey Devils','CLR':'New Jersey Devils',
          'NYI':'New York Islanders','NYR':'New York Rangers','OTT':'Ottawa Senators','PHI':'Philadelphia Flyers','PIT':'Pittsburgh Penguins','SJS':'San Jose Sharks',
          'SEA':'Seattle Kraken','STL':'St. Louis Blues','TBL':'Tampa Bay Lightning','TOR':'Toronto Maple Leafs','TAN':'Toronto Maple Leafs','TSP':'Toronto Maple Leafs',
          'VAN':'Vancouver Canucks','VGK':'Vegas Golden Knights','WSH':'Washington Capitals','WPG':'Winnipeg Jets','ATL':'Winnipeg Jets','UTA':'Utah Mammoth',
          'ARI':'Arizona Coyotes','PHX':'Arizona Coyotes','WIN':'Arizona Coyotes'}
    FRV = {'Calgary Flames':'Calgary Flames (Atlanta Flames count)','Carolina Hurricanes':'Carolina Hurricanes (Hartford Whalers count)','Colorado Avalanche':'Colorado Avalanche (Quebec Nordiques count)',
           'Dallas Stars':'Dallas Stars (Minnesota North Stars count)','Winnipeg Jets':'Winnipeg Jets (Atlanta Thrashers count)','Arizona Coyotes':'Arizona Coyotes (original Winnipeg Jets count)',
           'New Jersey Devils':'New Jersey Devils (Colorado Rockies count)'}
    nteam = collections.defaultdict(set)
    for f in NR:
        for ab in f[8 if f[2] == 'G' else 9].split(','):  # goalie lines have one less stat field
            if ab in FR: nteam[FRV.get(FR[ab], FR[ab])].add(f[1])
    FAMS.append(dict(fam='nhl_team', label='NHL by team', q='Name anyone who has played for the {v}.', hint='Regular season, any era. Franchise history counts.', people=npeople, variants=nteam))
    k1 = Cat('k_ht', 'Hat tricks', 'Name an NHL player who scored a hat trick.', 'Regular season or playoffs, 1917 to this week.')
    k2 = Cat('k_big', 'Big seasons', 'Name an NHL player with a 50-goal or 100-point season.', 'Regular season, any era.')
    for f in NR:
        if int(f[9 if f[2] == 'G' else 10] or 0) > 0: k1.add(f[1], npeople[f[1]])
        if f[2] != 'G' and (f[11] == '1' or f[12] == '1'): k2.add(f[1], npeople[f[1]])  # goalie field 13 is a 40-win flag, not 50 goals/100 points
    if os.path.exists(D + 'nhl_playoff_ht.json'):   # playoff hat tricks count too (Sarah, Dec 8)
        nid = {f[0]: f[1] for f in NR}
        for pid, n, _ in json.load(open(D + 'nhl_playoff_ht.json')):
            n = nid.get(str(pid), n)
            k1.add(n, npeople.get(n, 4))
    for n in ['Wayne Gretzky','Mario Lemieux','Alex Ovechkin','Sidney Crosby','Connor McDavid','Brett Hull','Mike Bossy','Auston Matthews','Leon Draisaitl','Jaromir Jagr','Steven Stamkos','Patrick Kane']:
        for c in (k1, k2):
            if key(n) in c.e: c.e[key(n)][1] = 0
    CATS += [k1, k2]

# ---------- Premier League: official PL data API, every season 1992-93 to today ----------
if os.path.exists(D + 'epl_all.txt'):
    pfame = fame_from('epl')
    PR = [l.split('|') for l in open(D + 'epl_all.txt').read().split('\n') if l]
    def ptier(f):
        n = f[1]; t = pfame.get(key(n), pfame.get(fl_key(n), wfame.get(key(n))))
        if t is not None: return t
        ap, g = int(f[2] or 0), int(f[3] or 0)
        return 1 if g >= 60 or ap >= 330 or (int(f[5] or 0) >= 2018 and (g >= 35 or ap >= 200)) else 2 if ap >= 180 or g >= 30 else 3 if ap >= 60 else 4
    ppeople = {f[1]: ptier(f) for f in PR if f[1] and int(f[2] or 0) > 0}
    for c in CATS:
        if c.id == 'epl':
            for n, t in ppeople.items(): c.add(n, max(t, 1))
    CLUBN = {'Brighton and Hove Albion': 'Brighton', 'Wolverhampton Wanderers': 'Wolves', 'AFC Bournemouth': 'Bournemouth'}
    pteam = collections.defaultdict(set)
    for f in PR:
        if f[1] in ppeople:
            for cl in f[6].split(';'):
                if cl: pteam[CLUBN.get(cl, cl)].add(f[1])
    FAMS.append(dict(fam='epl_team', label='Premier League clubs', q='Name a player who has played for {v} in the Premier League.', hint='1992-93 to today. One appearance counts.', people=ppeople, variants=pteam))
    s1 = Cat('s_brace', 'Premier League', 'Name a player who scored twice in a Premier League game.', 'Hat tricks count too. 1992 to this week.')
    s2 = Cat('s_ht', 'Premier League', 'Name a player who scored a Premier League hat trick.', '1992 to this week.')
    for f in PR:
        if int(f[7] or 0) > 0: s1.add(f[1], ppeople.get(f[1], 3))
        if int(f[8] or 0) > 0: s2.add(f[1], ppeople.get(f[1], 3))
    for n in ['Alan Shearer','Thierry Henry','Wayne Rooney','Harry Kane','Mohamed Salah','Sergio Aguero','Erling Haaland','Cristiano Ronaldo','Frank Lampard','Didier Drogba','Robin van Persie','Michael Owen']:
        for c in (s1, s2):
            if key(n) in c.e: c.e[key(n)][1] = 0
    CATS += [s1, s2]

# ---------- longevity: 10+ seasons in a league (easy, huge pools) ----------
LONG = []
if 'hrows' in globals():
    c = Cat('l_hoops', 'Lifers', 'Name an NBA or WNBA player who played 10+ seasons.', 'Seasons in the league, any teams, any era.')
    for n, r in hrows.items():
        if r['yrs'] >= 10: c.add(n, hpeople.get(n, htier(n)))
    LONG.append(c)
c = Cat('l_nfl', 'Lifers', 'Name an NFL player who played 10+ seasons.', 'Any position, any team, since 1970-ish.')
for r in nfl:
    try: yrs = int(r['last_season']) - int(r['rookie_season']) + 1
    except: continue
    if yrs >= 10: c.add(r['display_name'], people.get(r['display_name'], 3))
LONG.append(c)
mys = collections.defaultdict(set)
for r in csv.DictReader(open(L + 'Appearances.csv')): mys[r['playerID']].add(r['yearID'])
c = Cat('l_mlb', 'Lifers', 'Name an MLB player who played 10+ seasons.', 'Any team, any era. Seasons with at least one game.')
RTY = json.load(open(D + 'mlb_teams_recent.json')) if os.path.exists(D + 'mlb_teams_recent.json') else {}
recent_years = collections.defaultdict(set)
MY = json.load(open(D + 'mlb_years_recent.json')) if os.path.exists(D + 'mlb_years_recent.json') else {}
for yr, names in MY.items():
    for n in names: recent_years[n].add(yr)
for pid, ys in mys.items():
    if pid not in P: continue
    n = mname(pid); tot = len(ys) + len(recent_years.get(n, ()))
    if tot >= 10: c.add(n, mtier(pid))
LONG.append(c)
if os.path.exists(D + 'nhl_all.txt'):
    c = Cat('l_nhl', 'Lifers', 'Name an NHL player who played 10+ seasons.', 'Any team, any era. Skaters and goalies.')
    for f in NR:
        try: span = int(f[7]) - int(f[6]) + 1 if f[2] == 'G' else int(f[8]) - int(f[7]) + 1
        except: continue
        if span >= 10 and int(f[3] or 0) >= (300 if f[2] == 'G' else 450): c.add(f[1], npeople[f[1]])
    LONG.append(c)
if os.path.exists(D + 'epl_all.txt'):
    c = Cat('l_epl', 'Lifers', 'Name a player who spent 10+ seasons in the Premier League (1992-93 onwards).', '1992 to today, any clubs.')
    for f in PR:
        try: span = int(f[5]) - int(f[4]) + 1
        except: continue
        if span >= 10 and int(f[2] or 0) >= 200: c.add(f[1], ppeople.get(f[1], 3))
    LONG.append(c)
CATS += LONG

# ---------- awards & coaches (Wikipedia award and champions lists, checked Dec 2026) ----------
if os.path.exists(D + 'awards.json'):
    AW = json.load(open(D + 'awards.json'))
    junk = re.compile(r"(season|strike|cancel|lockout|Award|Trophy|Not awarded|^NHL$|^—$)", re.I)
    known_t, known_c = {}, {}   # known_c: by first-name variant, a fallback for prompts not yet played
    for c in CATS:
        if c.id in ('athletes', 'coach', 'nhl_all', 'epl', 'wnba', 'qb', 'mlb_all', 'nba_all'):
            for e in c.e.values():
                known_t[key(e[0])] = min(known_t.get(key(e[0]), 9), e[1])
                known_c[canon_key(e[0])] = min(known_c.get(canon_key(e[0]), 9), e[1])
    AW_SLATES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'slates.json')))
    def awcat(cid, label, q, hint, keys, top):
        c = Cat(cid, label, q, hint, fam='coach' if 'coach' in cid else 'awards')
        aw_new = min((d_ for d_, ps_ in enumerate(AW_SLATES) if cid in ps_), default=10 ** 6) >= 8   # played days keep their tiers
        for k in keys:
            for n in AW.get(k, []):
                if n and not junk.search(n) and len(n) > 3:
                    kt_ = known_t.get(key(n), known_c.get(canon_key(n), 9) if aw_new else 9)
                    c.add(n, min(kt_, 3) if kt_ < 9 else 3)
        for n in top:
            if key(n) in c.e: c.e[key(n)][1] = 0
        CATS.append(c)
    awcat('a_champcoach', 'Title coaches', 'Name a coach or manager who won a championship.', "Super Bowl, NBA title, World Series, Stanley Cup or NCAA men's hoops. Any era.",
          ['sb', 'nba_win', 'ws_win', 'sc_win', 'ncaa_m'], ['Bill Belichick', 'Phil Jackson', 'Gregg Popovich', 'Andy Reid', 'Vince Lombardi', 'Pat Riley', 'Red Auerbach', 'Joe Torre', 'Scotty Bowman', 'Mike Krzyzewski', 'Steve Kerr', 'John Wooden'])
    awcat('a_finalcoach', 'Coaches', 'Name a coach or manager who reached the Super Bowl, NBA Finals, World Series or Stanley Cup Final.', 'Won or lost the final, any era. That means winning their conference or league.',
          ['sbl', 'nba_fin', 'ws_all', 'sc_all'], ['Bill Belichick', 'Phil Jackson', 'Gregg Popovich', 'Andy Reid', 'Pat Riley', 'Joe Torre', 'Steve Kerr', 'Don Shula', 'Tom Landry', 'Sean McVay', 'Kyle Shanahan', 'Erik Spoelstra'])
    awcat('a_fmvp', 'Big-game MVPs', 'Name a Super Bowl, NBA Finals, World Series or Stanley Cup playoff MVP.', 'Super Bowl MVP, NBA or WNBA Finals MVP, World Series MVP, Conn Smythe.',
          ['sb_mvp', 'fmvp', 'wsmvp', 'smythe', 'wfmvp'], ['Tom Brady', 'Patrick Mahomes', 'Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Joe Montana', 'Peyton Manning', 'Eli Manning', 'Shaquille O\'Neal', 'Tim Duncan', 'Kevin Durant'])
    awcat('a_mvp', 'MVPs', 'Name a regular-season MVP from the NFL, NBA, WNBA, MLB or NHL.', 'Any era. One MVP award is enough.',
          ['nflmvp', 'nbamvp', 'mlbmvp', 'hart', 'wmvp'], ['Tom Brady', 'Patrick Mahomes', 'Michael Jordan', 'LeBron James', 'Wayne Gretzky', 'Shohei Ohtani', 'Aaron Judge', 'Barry Bonds', 'Peyton Manning', 'Connor McDavid', 'Stephen Curry', 'Nikola Jokic'])
    awcat('a_roy', 'Rookies of the Year', 'Name a Rookie of the Year from the NFL, NBA, WNBA, MLB or NHL.', 'NFL offensive or defensive, NBA, WNBA, MLB (either league), NHL Calder Trophy.',
          ['nbaroy', 'mlbroy', 'calder', 'oroy', 'wroy'], ['LeBron James', 'Michael Jordan', 'Caitlin Clark', 'Victor Wembanyama', 'Aaron Judge', 'Mike Trout', 'Sidney Crosby', 'Connor Bedard', 'Ja\'Marr Chase', 'Justin Jefferson', 'Derek Jeter', 'Ichiro Suzuki'])

# one huge warm-up-friendly prompt across the big leagues
ath = Cat('athletes', 'Pro athletes', 'Name a player from the NFL, NBA, MLB, NHL or WNBA.', 'Any era. Stars and benchwarmers both count.')
for c in CATS:
    if c.id in ('nba_all','qb','nfl_wr','nfl_rb','nfl_def','nfl_st','nfl_ol','mlb_all','nhl','nhl_all','wnba'):
        for e in c.e.values(): ath.add(e[0], e[1], e[2:])
CATS.append(ath)
# ---------- team prompts: last 10 seasons only (2016 to today), easier than all-time ----------
WIN = 2016
def winfam(fam, q, hint, people, variants, mn=100):
    global FAMS
    # The all-time franchise version stays as its own family (<league>_alltime) and also gets
    # every since-2016 name, so the two never disagree. Prompts are only ever added, never replaced.
    for f in FAMS:
        if f['fam'] == fam:
            f['fam'] = fam.replace('_team', '_alltime')
            f['known'] = ALLTIME_KNOWN.get(fam, 8)
            for v, names in variants.items():
                tgt = next((k for k in f['variants'] if k == v or k.startswith(v + ' ') or v.endswith(' ' + k.split(' (')[0])), None)
                if tgt: f['variants'][tgt] = set(f['variants'][tgt]) | set(names)
            for k in ALLTIME_SKIP.get(fam, ()): f['variants'].pop(k, None)
    FAMS.append(dict(fam=fam, label='Recent rosters', q=q, hint=hint, people=people, variants=variants, min=mn, known=RECENT_KNOWN.get(fam, 5)))
# fame tiers for NBA/NBA-era rosters lean on scoring averages, so they undercount well-known role players
ALLTIME_KNOWN = {'nba_team': 3}
RECENT_KNOWN = {'nba_team': 1, 'epl_team': 4}  # epl 4: Southampton sits right at the line
# Hornets: the NBA splits 1988-2002 (Charlotte) and 2002-13 (New Orleans) history, so a fan's "Hornets" answer is ambiguous
ALLTIME_SKIP = {'nba_team': ('Hornets',)}
if os.path.exists(D + 'nhl_teams_2016.json'):
    NT = json.load(open(D + 'nhl_teams_2016.json')); v = collections.defaultdict(set)
    for ab, names in NT.items():
        if ab in FR and FR[ab] not in ('Arizona Coyotes', 'Utah Mammoth'):
            for n in names: v[FR[ab]].add(n); npeople.setdefault(n, 3)
    if os.path.exists(D + 'nhl_teams_2010.json'):   # Sarah (Dec 7-8): since 2016 is too few for every sport, go back to 2010
        for ab, names in json.load(open(D + 'nhl_teams_2010.json')).items():
            if ab in FR and FR[ab] in v:
                for n in names: v[FR[ab]].add(n); npeople.setdefault(n, 3)
    winfam('nhl_team', 'Name anyone who has played for the {v} since the 2010-11 season.', 'Regular season, 2010-11 to today.', npeople, v)
if os.path.exists(D + 'epl_teams_2016.json'):
    ET = json.load(open(D + 'epl_teams_2016.json')); v = collections.defaultdict(set)
    for cl, names in ET.items():
        for n in names: v[CLUBN.get(cl, cl)].add(n); ppeople.setdefault(n, 3)
    if os.path.exists(D + 'epl_teams_2010.json'):
        for cl, names in json.load(open(D + 'epl_teams_2010.json')).items():
            if CLUBN.get(cl, cl) in v:
                for n in names: v[CLUBN.get(cl, cl)].add(n); ppeople.setdefault(n, 3)
    winfam('epl_team', 'Name a player who has played for {v} in the Premier League since the 2010-11 season.', '2010-11 season to today. One appearance counts.', ppeople, v, 80)
mv = collections.defaultdict(set)
for r in csv.DictReader(open(L + 'Appearances.csv')):
    if int(r['yearID']) >= 2010:   # Sarah (Dec 7-8): since 2016 is too few, go back to 2010
        f = franch.get((r['yearID'], r['teamID']))
        if f in active and r['playerID'] in P: mv[active[f]].add(mname(r['playerID']))
for nick_, names in RT.items():
    tgt = next((x for x in active.values() if x == nick_ or x.startswith(nick_ + ' ')), None)
    if tgt:
        for n in names: mv[tgt].add(n); mpeople.setdefault(n, mfame.get(key(n), 3))
recstar = collections.Counter(line.split('|')[0] for rows_ in REC.values() for line in rows_)
for n, c_ in recstar.items():
    if c_ >= 2: mpeople[n] = min(mpeople.get(n, 9), 1)
winfam('mlb_team', 'Name a player who has played for the {v} since 2010.', '2010 to today, any role. One game counts.', mpeople, {k.replace(' (or Expos)', ''): x for k, x in mv.items()})
if os.path.exists(D + 'nba_teams_2016.json') and 'hpeople' in globals():
    BT = json.load(open(D + 'nba_teams_2016.json'))
    for lg, fam in (('nba', 'nba_team'), ('wnba', 'wnba_team')):
        v = collections.defaultdict(set)
        for tm, names in BT[lg].items():
            for n in names: v[tm].add(hp(n))
        if lg == 'nba' and os.path.exists(D + 'nba_teams_2010.json'):   # Sarah (Dec 7-8): "the heat question seems so few. can we say since 2010?"
            for tm, names in json.load(open(D + 'nba_teams_2010.json')).items():
                if tm in v:
                    for n in names: v[tm].add(hp(HXN.get(key(n), n)))
            winfam(fam, 'Name anyone who has played for the {v} since the 2010-11 season.', 'Regular season or playoffs, 2010-11 to today.', hpeople, v, 90)
            continue
        if lg == 'wnba' and os.path.exists(D + 'wnba_teams_2010.json'):
            for tm, names in json.load(open(D + 'wnba_teams_2010.json')).items():
                if tm in v:
                    for n in names: v[tm].add(hp(HXN.get(key(n), n)))
            winfam(fam, 'Name anyone who has played for the {v} since 2010.', 'Regular season or playoffs, 2010 to today.', hpeople, v, 60)
            continue
        winfam(fam, 'Name anyone who has played for the {v} since the 2016-17 season.' if lg == 'nba' else 'Name anyone who has played for the {v} since 2016.', 'Regular season, 2016-17 to today.' if lg == 'nba' else 'Regular season, 2016 to today.', hpeople, v, 90 if lg == 'nba' else 60)

FAMS = [f for f in FAMS if f['fam'] != 'mlb_state']
# fewer location-specific prompts: only the biggest countries, recent Games, no birthplace/nationality templates
KEEPC = {'oly_country': {'the USA','Australia','Great Britain','Japan','Norway','Hungary','Canada','Germany','France','Italy','China','Sweden','the Netherlands','South Korea','Finland'},
         'wc_team': {'Brazil','Argentina','Germany','England','France','Italy','Spain','United States','Mexico','Netherlands','Australia','Canada','Norway','Sweden',
                     'Portugal','Belgium','Uruguay','Croatia','Japan','South Korea','Denmark','Colombia','Switzerland','Nigeria','Cameroon','Chile'}}
for f in FAMS:
    if f['fam'] in KEEPC: f['variants'] = {k: v for k, v in f['variants'].items() if k in KEEPC[f['fam']]}
    if f['fam'] == 'oly_games': f['variants'] = {k: v for k, v in f['variants'].items() if any(y in k for y in ('2000','2002','2004','2006','2008','2010','2012','2014','2016','2018','2020','2022','2024','2026'))}
FAMS = [f for f in FAMS if f['fam'] not in ('mlb_born', 'f1_nat')]
# ---------- traded players, other leagues (Sarah, Dec 17: "do the same for other sports") ----------
# data/trades_<lg>.json from build/trades_other.py (Wikipedia season transaction pages; MLB Stats API). The question
# states the years the trade log covers without gaps. Only names on the league's own played-in-a-game list count.
SRC_T = {'nba': 'Wikipedia NBA season transaction lists', 'wnba': 'Wikipedia WNBA season transaction lists',
         'nhl': 'Wikipedia NHL transaction lists', 'mlb': 'MLB Stats API transactions'}
def traded_cat(cid, lg, q_league, people, tier, first, q=None, hint=None, label='Traded'):
    if not os.path.exists(D + f'trades_{lg}.json'): return
    T = json.load(open(D + f'trades_{lg}.json'))
    pk = {}
    for n in people: pk.setdefault(key(n), n)
    last = T['seasons'][1]
    c = Cat(cid, label, (q or 'Name {lg} player who has been traded ({first}-{last} trades).').format(lg=q_league, first=first, last=last),
            hint or f'Traded by one team to another, {first} to now ({SRC_T.get(lg)}).')
    for n, ys in T['players'].items():
        if max(ys) < first: continue
        m = n if n in people else pk.get(key(n))   # exact name first
        if m and re.search(r'\b(Jr|Sr|II|III|IV)\.?$', n) and not re.search(r'\b(Jr|Sr|II|III|IV)\.?$', m): continue   # Tony Gwynn Jr. is not Tony Gwynn
        if m: c.add(m, tier(m))
    if len(c.e) >= 80: CATS.append(c)
if 'hrows' in globals():
    traded_cat('h_trade', 'nba', 'an NBA', [n for n, r in hrows.items() if r['lg'] == 'nba'], htier, 2004)
    traded_cat('wn_trade', 'wnba', 'a WNBA', [n for n, r in hrows.items() if r['lg'] == 'wnba'], htier, 2018)
if 'npeople' in globals(): traded_cat('k_trade', 'nhl', 'an NHL', npeople, lambda n: npeople[n], 2004)
traded_cat('b_trade', 'mlb', 'an MLB', mpeople, lambda n: mpeople[n], 2009)
if 'ppeople' in globals():   # Sarah, Dec 17: soccer has transfers, not trades
    traded_cat('s_transfer', 'epl', 'a Premier League', ppeople, lambda n: ppeople[n], 2007, label='Transferred',
               q='Name {lg} player who moved clubs for a transfer fee ({first}-{last}, to or from an English club, no loans or free transfers).',
               hint='Wikipedia "List of English football transfers" (summer and winter windows), any move with a fee, reported or undisclosed.')
# ---------- more prompts (build/more.py), added after launch ----------
import more
more.add(globals())
for f in FAMS:
    if f['fam'] == 'nfl_posdec': f['known'] = 3
    if f['fam'] == 'oly_sport':  # individual sports only: 2020-26 team-event rosters aren't in the data
        f['known'] = 1
        f['variants'] = {k: v for k, v in f['variants'].items() if k not in ('soccer', 'ice hockey', 'basketball', 'volleyball', 'baseball', 'softball', 'beach volleyball', 'tennis')}
# ---------- write ----------
def too_old(fam, v):
    m = re.search(r'(1[89]\d\d)', v)
    y = int(m.group(1)) if m else None
    if fam == 'wc_tour': return y is not None and y < 1982
    if fam == 'oly_games': return y is not None and y < 1972
    if fam == 'mlb_decade': return y is not None and y < 1940
    if fam == 'nfl_decade': return y is not None and y < 1970
    if fam == 'nfl_posdec': return y is not None and y < 1980
    return False
# live variants are never dropped by a rebuild either (Dec 14: ESPN career ppg moved a few Pacers stars from tier 1 to 2,
# and nba_alltime:Pacers fell under its warm-up minimum)
try: LIVEV = {f_['fam'] + ':' + v_[0] for f_ in json.load(open(os.path.join(ROOT, 'site', 'data', 'index.json')))['fams'] for v_ in f_['v']}
except Exception: LIVEV = set()
def famout(f):
    names = sorted(f['people'].keys())
    idx = {n: i for i, n in enumerate(names)}
    vs = [{'v': v, 'i': sorted(idx[n] for n in s if n in idx)} for v, s in f['variants'].items()]
    vs = [v for v in vs if len(v['i']) >= 12]
    tiers = {i: f['people'][n] for n, i in idx.items()}
    ok = lambda v, ii: (len(ii) >= max(12, f.get('min', 150)) and sum(1 for i in ii if tiers[i] <= 1) >= f.get('known_v', {}).get(v, f.get('known', 8)) and not too_old(f['fam'], v)) or (f['fam'] + ':' + v in LIVEV and len(ii) >= 12)
    if 'base' in f:   # extra answers never add a variant: keep exactly the ones the base answer sets pass
        vs = [v for v in vs if v['v'] in f['base'] and ok(v['v'], [idx[n] for n in f['base'][v['v']] if n in idx])]
    else:
        vs = [v for v in vs if ok(v['v'], v['i'])]
    for v in vs: v['e'] = sum(1 for i in v['i'] if tiers[i] <= 1)
    # Dec 18: family answers carry other names too (Neymar for "Neymar da Silva Santos Jnior"); the game reads p[i][2:]
    out = dict(fam=f['fam'], label=f['label'], q=f['q'], hint=f['hint'], p=[[n, f['people'][n]] + (OAKA.get(n, []) if f['fam'].startswith('oly_') else []) for n in names], v=vs)
    if f.get('no1'): out['no1'] = {v['v']: f['no1'][v['v']] for v in vs if v['v'] in f['no1']}
    return out
def retier(c):
    es = list(c.e.values()); n = len(es)
    if sum(1 for e in es if e[1] >= 3) >= 0.15 * n: return
    rest = [e for e in es if e[1] > 0]; m = len(rest)
    for i, e in enumerate(rest):
        f = i / max(1, m)
        e[1] = 1 if f < .22 else 2 if f < .50 else 3 if f < .78 else 4
def spread(c):
    es = sorted(c.e.values(), key=lambda e: e[1]); rest = [e for e in es if e[1] > 0]; m = len(rest)
    for i, e in enumerate(rest):
        f = i / max(1, m); e[1] = max(e[1] if e[1] <= 1 else 1, 1 if f < .15 else 2 if f < .40 else 3 if f < .70 else 4)
for c in CATS:
    if c.id[:2] in ('h_', 'f_', 'b_', 'k_', 's_', 'l_', 'a_') or c.id == 'wc_brace': spread(c)
for c in CATS: retier(c)
MIN_ANS, MIN_KNOWN = 150, 8
def known(es): return sum(1 for e in es if e[1] <= 1)
# A prompt that's already in the game (the committed site/data/index.json) is never dropped by a rebuild:
# its answer/warm-up minimums applied when it was added, and dropping it later reshuffles slates (Dec 14: a rebuild of main
# dropped 54 live prompts, the fun-batch letters/heights/March Madness lists, because their tiers came out differently).
try:
    _LIVE_IDX = json.load(open(os.path.join(ROOT, 'site', 'data', 'index.json')))
    LIVE = {c['id'] for c in _LIVE_IDX['cats']}
except Exception: LIVE = set()
keep = lambda c: (len(c.e) >= getattr(c, 'min', MIN_ANS) and known(c.e.values()) >= getattr(c, 'known', MIN_KNOWN)) or (c.id in LIVE and len(c.e) >= 12)
outc = [c.out() for c in CATS if keep(c)]
print('dropped (too few answers or warm-ups):', sorted(c.id for c in CATS if not keep(c)))
RELABEL={'mlb_hr':'MLB sluggers','mlb_wins':'MLB pitching','nfl_def':'NFL defense','nfl_st':'NFL special teams','nfl_ol':'NFL O-line','nfl_wr':'NFL receivers','nfl_rb':'NFL running backs','qb':'NFL QBs'}
for c in outc: c['label']=RELABEL.get(c['id'],c['label'])
outf = [famout(f) for f in FAMS]
QFIX = {'h_p40':'Name an NBA or WNBA player who has scored 40 in a game (1983-84 onwards).','nfl_college':'Name an NFL player who played college football at {v} (1974 onwards).',
 'wc_roster':'Name anyone who has ever been on a World Cup roster.','coach':'Name a head coach or manager who won a league title or World Cup.',
 'mascot':'Name a sports mascot.','sports':'Name a sport.','venue':'Name a pro sports stadium, arena, ballpark or track.','animal':'Name an animal that\'s a team nickname.',
 'whoops':"Name a women's pro basketball team, any league or era.",'worldclubs':'Name a pro sports club outside Europe, the U.S. and Canada.',"wsoccer":"Name a women's soccer player.",
 'clubs':'Name a European soccer club.','nhl':'Name an NHL star, All-Star or Hall of Famer.','qb':'Name an NFL quarterback.','oly_multi':'Name an athlete who medaled at two or more Olympics.',
 'oly_2gold':'Name an athlete who won gold at two or more Olympics.','oly_sports':"Name a sport that's ever been in the Olympics.",'f1':'Name a Formula 1 driver.','f1_tracks':'Name a Formula 1 circuit.',
 'oly_track':'Name an Olympic track and field medalist.','wc':'Name a player who has scored at a World Cup.','wc_nations':'Name a country that has played in a World Cup.',
 'hosts':'Name a city that has hosted the Olympics.','nfl_r1':'Name an NFL first-round draft pick.','wc_ko':'Name a player who scored in a World Cup knockout game.',
 'mlb_ws':'Name a player who has won a World Series (1903 onwards).','mlb':'Name an MLB All-Star or Hall of Famer.','suits':'Name a sports agent, team owner or league commissioner.',
 'nfl_decade':'Name an NFL player who played in the {v}.','wc_tour':'Name anyone on a {v} roster.','wc_team':'Name a player who has represented {v} at a World Cup.',
 'nba_all':'Name anyone who has ever played in the NBA (no preseason).','mlb_all':'Name anyone who has ever played in MLB.','rivalry':'Name a famous sports rivalry.'}
for c in outc: c['q'] = QFIX.get(c['id'], c['q'])
for f in outf: f['q'] = QFIX.get(f['fam'], f['q'])
import os
O = os.environ.get('SCORILLION_OUT', os.path.join(ROOT, 'site', 'data')) + '/'  # output = site/data; os.makedirs(O, exist_ok=True)
for fn in os.listdir(O): os.remove(O + fn)
SPORT = {}
for k, ids in {'athletes': 'athletes a_champcoach a_finalcoach a_fmvp a_mvp a_roy', 'mixed': 'wteams', 'basketball': 'nba_alltime wnba_alltime l_hoops nba nba_all nbateams d1hoops whoops wnba nba_as nba_team wnba_team hoops_college nba_draftteam h_p40 h_p50 h_td h_r20 h_a15 h_t8 h_b7 h_pr2020', 'football': 'l_nfl f_rush150 f_rec150 f_td3 f_ptd3 f_scrim200 f_rec12 nfl_draftteam qb nfl_wr nfl_rb nfl_def nfl_st nfl_ol nfl_r1 cfb halftime bowls nfl_college nfl_decade nfl_posdec',
               'baseball': 'mlb_alltime b_hr30 b_rbi100 b_h200 b_sb50 b_w20 l_mlb b_hr40 b_sb40 b_h190 b_rbi110 b_avg320 b_d40 b_k200 b_w15 b_sv30 mlb mlb_all mlb_wins mlb_hr mlb_asg mlb_ws mlb_team mlb_born mlb_decade mlb_state', 'soccer': 'epl_alltime l_epl s_brace s_ht epl_team wc_brace clubs epl worldclubs wsoccer wc wc_roster wc_nations wc_team wc_tour wc_ko natnick',
               'olympics': 'oly oly_gold oly_track oly_swim oly_gym oly_winter oly_sports oly_multi oly_3med oly_2gold oly_sport oly_country oly_games oly_sc hosts',
               'golf': 'golf', 'tennis': 'tennis', 'hockey': 'nhl_alltime l_nhl nhl nhlteams nhl_all nhl_team k_ht k_big', 'motor': 'f1 f1_teams f1_tracks f1_nat motor',
               'niche': 'cricket rugby cycling horse cue fight action'}.items():
    for i in ids.split(): SPORT[i] = k
for k, ids in more.SPORT.items():
    for i in ids.split(): SPORT[i] = k
SPORT.update(h_trade='basketball', wn_trade='basketball', k_trade='hockey', b_trade='baseball', s_transfer='soccer')
def sp(i): return SPORT.get(i, 'mixed')
idx = dict(cats=[{k: c[k] for k in ('id','fam','label','q','hint')} | {'n': len(c['e']), 'e': known(c['e']), 's': sp(c['id'])} | ({'vr': 1} if c.get('vr') else {}) | ({'x': 1} if c.get('x') else {}) for c in outc],
           fams=[{k: f[k] for k in ('fam','label','q','hint')} | {'s': sp(f['fam']), 'v': [[v['v'], len(v['i']), v['e']] for v in f['v']]} | ({'no1': f['no1']} if f.get('no1') else {}) for f in outf if f['v']])
# Sarah, Dec 18 (card: "Yes, all time from 1920"): NFL player pools now run 1920 to now (build/nfl_pre74.py), so the
# 1974 cutoffs leave the wording. Stat questions (1999 on) and lists from other sources keep their own spans.
NFL_ALLTIME = [(r'\s*\(1974( draft)? onwards\)', ' (all time)'), (r';\s*1974 onwards\)', '; all time)'),
               (r'Any position, any NFL era since 1974\.', 'Any position, any NFL era.'), (r'Any position, any team, since 1970-ish\.', 'Any position, any team, any era.'),(r'Since 1974 in the database, plus the legends\.', 'Any era, 1920 to now.'),
               (r'Anyone who has suited up since 1974\.', 'Anyone who has suited up, any era.'), (r'Anyone who (kicked|punted) in an NFL game since 1974\.', r'Anyone who \1 in an NFL game, any era.'),
               (r'Listed height and weight, anyone since 1974\.', 'Listed height and weight, any era.'), (r'Any NFL draft since 1974\.', 'Any NFL draft (1936 to now).'),
               (r'Anyone who went undrafted and still played, 1974 on\.', 'Anyone who went undrafted and still played, any era.'),
               (r'Seasons from first to last, 1974 on\.', 'Seasons from first to last, any era.'), (r'1974 draft to now\.', 'Any draft, 1936 to now.'),
               (r'Picks 1 through 5, 1974 to now\.', 'Picks 1 through 5, 1936 to now.'), (r'Made an NFL roster without being drafted, 1974 to now\.', 'Made an NFL roster without being drafted, any era.'),
               (r'Any round, 1974 draft through 2026\.', 'Any round, 1936 draft through 2026.'), (r'Rounds 6 to 12, 1974 draft to now\.', 'Round 6 or later, 1936 to now.')]
for c in idx['cats'] + idx['fams']:
    if c['s'] in ('football', 'athletes') and c.get('id') not in ('n_6fr',):   # n_6fr: franchise data starts 1974 (ages.py)
        for k_ in ('q', 'hint'):
            for a_, b_ in NFL_ALLTIME: c[k_] = re.sub(a_, b_, c[k_])
# Prompts added after launch carry the game day they join the daily rotation ('d', game 1 = day 0).
# The game skips a prompt on every day before its 'd', so already-played days never reshuffle.
# build/added.json lists them; check.py refuses any other new prompt.
ADDED = json.load(open(os.path.join(HERE, 'added.json'))) if os.path.exists(os.path.join(HERE, 'added.json')) else {}
for c in idx['cats']:
    if c['id'] in ADDED: c['d'] = ADDED[c['id']]
for f in idx['fams']:
    for v in f['v']:
        if f['fam'] + ':' + v[0] in ADDED: v.append(ADDED[f['fam'] + ':' + v[0]])

# ---------- rarity, the Krillion way ----------
# Krillion scores rarity against "how often a name actually turns up in what people read", and gives each prompt
# exactly one 100-point gem: a deep cut that's satisfying to land and that at least a few players will get.
# Ours: data/fame.json (build/fame.py) holds how often each answer's Wikipedia article is read. Prompts about
# people are re-ranked by it once their lookups are in; answers with no clear article keep the stat-based fame
# guess above. Hand-graded prompts about teams, places and things keep their hand tiers and a hand-picked gem
# (build/gems.json). A prompt whose lookups aren't done yet has no gem until they are. index.json ('e' counts, variant picks) is
# computed above from the fame guess and is left alone, so past daily slates stay exactly as they were.
FAME_F = os.path.join(ROOT, 'data', 'fame.json')
FAME = json.load(open(FAME_F)) if os.path.exists(FAME_F) else {}
GEMS = json.load(open(os.path.join(HERE, 'gems.json'))) if os.path.exists(os.path.join(HERE, 'gems.json')) else {}  # hand-picked gems: {"prompt id": "Name"}
NONPERSON = set('teams clubs mascot leagues sports venue brands d1hoops rivalry trophy horse vgames movies moment worldclubs wteams f1_teams f1_tracks nick animal nbateams nhlteams minors songs_drop songs_nba sp_team sp_indiv sp_ball sp_noball sp_water sp_combat sp_motor sp_animal sp_stick sp_net cfb_bowlwin cfb_bowl10 cfb_champ r_stad75 r_stad50 cfb_d1 cfb_d2 cfb_d3'.split())
FGROUP = {'basketball': 'basketball', 'football': 'football', 'baseball': 'baseball', 'hockey': 'hockey', 'soccer': 'soccer', 'motor': 'motor', 'golf': 'golf', 'tennis': 'tennis'}
def fgroup(pid): pid = pid.split(':')[0]; return 'thing' if pid in NONPERSON else FGROUP.get(sp(pid), 'any')
def cutoffs(n):
    """How many answers sit in each tier, by familiarity rank. Like Krillion's sheets: a handful of first-thought
    answers, a few dozen crowd picks, ~15% buzzer-beaters, and most of the list deep."""
    c0 = min(10, max(3, round(1.2 * n ** .3))); c1 = min(c0 * 2, n)
    c2 = min(n, max(c1 + 6, round(2.2 * n ** .5))); c3 = min(n, max(c2 + 12, round(6 * n ** .5), c2 + round(.15 * n)))   # buzzer-beaters: ~15% of the list, like Krillion's Rare
    return c0, c1, c2, c3
# ---------- guardrails on top of the read counts (2026-12-08) ----------
# Wikipedia reads swing with news (a burst put Jordan Cameron next to Travis Kelce) and namesakes share a page's reads.
# 1) Honors ceiling: a Hall of Famer or MVP is never deeper than glue guy, and a player with a major honor is never a sleeper,
#    as long as people still read about him (100+ reads a day). Old honorees few fans know stay deep.
# 2) build/review.json: the nightly familiarity pass (Krillion's "LLM + a manual pass"), {"prompt id": {"name": tier}}.
#    It is applied last and only to names in that prompt.
def _honors():
    A = json.load(open(os.path.join(ROOT, 'data', 'awards.json')))
    NH = json.load(open(os.path.join(ROOT, 'data', 'nba_honors.json')))
    top, major = collections.defaultdict(set), collections.defaultdict(set)
    def nk(n): return key(n)
    def add2(d, n): d.add(nk(n))
    for g, f in (('football', 'hof_nfl'), ('basketball', 'hof_nba'), ('hockey', 'hof_nhl')):
        for n in json.load(open(os.path.join(ROOT, 'data', f + '.json'))): add2(top[g], n)
    for pid_ in HOF:
        if pid_ in P: add2(top['baseball'], mname(pid_))
    for g, ks in (('football', 'nflmvp sb_mvp'), ('basketball', 'nbamvp fmvp'), ('baseball', 'mlbmvp wsmvp'), ('hockey', 'hart smythe')):
        for k in ks.split():
            for n in A.get(k, []): add2(top[g], n)
    for g, ks in (('football', 'oroy droy'), ('basketball', 'nbaroy'), ('baseball', 'mlbroy'), ('hockey', 'calder')):
        for k in ks.split():
            for n in A.get(k, []): add2(major[g], n)
    for n in NH.get('allnba', []): add2(major['basketball'], n)
    for pid_, a in AS.items():
        if a >= 3 and pid_ in P: add2(major['baseball'], mname(pid_))
    for g in top: major[g] |= top[g]
    # multi-sport prompts (big-game MVPs, Rookies of the Year, pro athletes): every sport's honors count (Sarah, Dec 11)
    top['any+'] = set().union(*top.values()); major['any+'] = set().union(*major.values())   # used from NEW2_FROM only
    return top, major
HON_TOP, HON_MAJOR = _honors()
REVIEW = json.load(open(os.path.join(HERE, 'review.json'))) if os.path.exists(os.path.join(HERE, 'review.json')) else {}
# ---------- steadier signals (Sarah, 2026-12-08: "let's keep evolving this") ----------
# 3) data/langs.json (build/langs.py): how many Wikipedia languages cover each article. Bursts and namesakes don't
#    write foreign-language pages, so it steadies the reads: rank = log(reads) + LANG_W * log(languages).
# 4) data/fame_year.json (build/fame_year.py): 12 months of reads, busiest month dropped. Used instead of the
#    60-day number wherever it's in.
# 5) data/crowd.json (build/crowd.py): what players really picked. A name that 0.3%+ of players ended on in an
#    earlier prompt at least as big as this one (same sport) is no sleeper here; 1%+ no deeper than glue guy;
#    3%+ no deeper than layup. Only plays from days before the prompt's own day count.
# 3-5 apply from game day NEW_FROM on; earlier days keep the tiers they were played with.
# Each signal is used for a prompt only once 85% of its looked-up names have it, so names are judged alike.
def _load(f): return json.load(open(os.path.join(ROOT, 'data', f))) if os.path.exists(os.path.join(ROOT, 'data', f)) else {}
LANGS, YEAR, CROWD, NGRAM, LINKS = _load('langs.json'), _load('fame_year.json'), _load('crowd.json'), _load('ngram.json'), _load('links.json')
LANG_W, LINK_W = .5, .25   # links (Wikipedia "what links here", data/links.json) weigh less: team and draft navboxes pad them
SLATES = json.load(open(os.path.join(HERE, 'slates.json'))) if os.path.exists(os.path.join(HERE, 'slates.json')) else []
DAY_OF = {}
for d_, ps_ in enumerate(SLATES):
    for p_ in ps_: DAY_OF.setdefault(p_, d_)
NEW_FROM = 5   # first game day (Dec 9) using signals 3-5; days before it keep the tiers they were played with
def fresh(pid): return DAY_OF.get(pid, 10 ** 6) >= NEW_FROM
# Sarah, Dec 11 (Ovechkin, Iguodala, Edelman played as sleepers on a prompt whose lookups weren't in): from game day
# NEW2_FROM on, the honors ceiling and the crowd caps also run on prompts without lookups, honors read a name's reads from
# any sport's lookup (or a first-name variant), and multi-sport prompts use every sport's honors and crowd picks.
NEW2_FROM = 8   # Dec 12
def fresh2(pid): return DAY_OF.get(pid, 10 ** 6) >= NEW2_FROM
READS_ANY = {}
for k_, f_ in FAME.items():
    if f_ and f_[0] and f_[1] is not None:
        for ck_ in (key(k_.split('|')[0]), canon_key(k_.split('|')[0])): READS_ANY[ck_] = max(READS_ANY.get(ck_, 0), f_[1])
# 8) data/career.json (build/career.py): how long each player actually played (Sarah, Dec 14: O'Koyea Dickson, 7 MLB games,
#    7 at-bats, "fewest games played, fewest days played"). Career length in full seasons (games / a season's games where we
#    have games, else seasons): rank += CAREER_W * log10(1 + seasons). A cup-of-coffee player sinks below a 10-year
#    journeyman with the same reads, and the 100 (the lowest-ranked sleeper) leans to the shortest careers.
#    From game day CAREER_FROM (Dec 16) on; needs 60%+ of the prompt's looked-up names covered. Active players (last season
#    CAREER_ACTIVE or later) and names with no source get the prompt's median, so they neither rise nor sink.
CAREER = _load('career.json')
CAREER_W, CAREER_FROM, CAREER_ACTIVE = .5, 12, 2025
SEASON_G = {'baseball': lambda y: 154 if y and y < 1961 else 162, 'hockey': lambda y: 82, 'basketball': lambda y: 82,
            'football': lambda y: 14 if y and y < 1978 else 16 if y and y < 2021 else 17}
CAREER_KEY = {}
for g_, d_ in CAREER.items():
    if not isinstance(d_, dict): continue
    for nm_, (gm_, ss_, y0_, y1_) in d_.items():
        # still playing (last season 2025+): a short career so far says nothing about fame (a rookie star), so no number
        se_ = float('inf') if (y1_ or 0) >= CAREER_ACTIVE else min(ss_, gm_ / SEASON_G[g_](y0_)) if gm_ else ss_
        for k_ in {(g_, key(nm_)), ('any', key(nm_))}: CAREER_KEY[k_] = max(CAREER_KEY.get(k_, 0), se_)
# 9) data/team_stints.json (build/team_stints.py): how long each player played FOR THE TEAM a question names (Sarah, Dec 15:
#    Jeremy Lin on a Warriors question, 29 games there, should score rarer than Lin on a Knicks question). From game day
#    TEAM_FROM (Dec 17) on, team questions rank by time with that team instead of whole-career length, and a short stint
#    (1 season or less with the team, and under a third of his career) goes 1 tier deeper, a cup of coffee there (under
#    about a third of a season) 2 tiers deeper. Only for names rated warm-up to glue guy. Never deeper than sleeper, never the 100, and the nightly review still wins.
TEAM_STINTS = _load('team_stints.json')
TEAM_W, TEAM_FROM = 1.0, 13
for old_, new_ in (('Los Angeles Angels of Anaheim', 'Los Angeles Angels'),):   # one franchise saved under two names
    b_ = TEAM_STINTS.get('baseball', {})
    if old_ in b_:
        for nm_, (gm_, ss_) in b_.pop(old_).items():
            g0_, s0_ = b_.setdefault(new_, {}).get(nm_, [0, 0]); b_[new_][nm_] = [(g0_ or 0) + (gm_ or 0), s0_ + ss_]
TEAM_FAMS = {'nba_alltime': 'basketball', 'nba_team': 'basketball', 'nba_tpos_c': 'basketball', 'nba_tpos_f': 'basketball', 'nba_tpos_g': 'basketball',
             'mlb_alltime': 'baseball', 'mlb_team': 'baseball', 'mlb_side_h': 'baseball', 'mlb_side_p': 'baseball',
             'nhl_alltime': 'hockey', 'nhl_team': 'hockey', 'nfl_alltime': 'football', 'nfl_side_o': 'football', 'nfl_side_d': 'football'}
CAREER_RAW = {}
for g_, d_ in CAREER.items():
    if not isinstance(d_, dict): continue
    for nm_, (gm_, ss_, y0_, y1_) in d_.items():
        CAREER_RAW[(g_, key(nm_))] = max(CAREER_RAW.get((g_, key(nm_)), 0), min(ss_, gm_ / SEASON_G[g_](y0_)) if gm_ else ss_)
def team_stints(pid):
    """{name key: full seasons with the team} for a team question, or None"""
    fam, _, v = pid.partition(':')
    g = TEAM_FAMS.get(fam)
    if not g or not v: return None
    lab = norm(re.sub(r'\s*\(.*', '', v)).split()
    teams = TEAM_STINTS.get(g, {})
    def words(t): return norm(re.sub(r'\s*\(.*', '', NFLT.get(t, t) if g == 'football' else t)).split()
    def suffix(a, b): return len(a) <= len(b) and b[len(b) - len(a):] == a      # whole words: "Rays" is not "Grays"
    hit = [t for t in teams if suffix(lab, words(t)) or suffix(words(t), lab)]
    if not hit: return None
    hit = sorted(hit, key=lambda t: -len(teams[t]))      # old namesake franchises (1880s Pittsburgh "Chicago Pirates") are tiny
    out = {}
    for nm_, (gm_, ss_) in teams[hit[0]].items():
        out[key(nm_)] = max(out.get(key(nm_), 0), min(ss_, gm_ / SEASON_G[g](None if g != 'football' else 2000)) if gm_ else ss_)
    return out
def career_seasons(g, name):
    """full seasons played (None if we have no source for this player)"""
    k = key(name); v = CAREER_KEY.get((g if g in SEASON_G else 'any', k))
    if v is None: v = CAREER_KEY.get((g if g in SEASON_G else 'any', canon_key(name)))
    return None if v == float('inf') else v
SIZE = {c['id']: len(c['e']) for c in outc} | {f['fam'] + ':' + v['v']: len(v['i']) for f in outf for v in f['v']}
CROWD_FAM = collections.defaultdict(list)   # (sport group, name key) -> [(share, players, prompt size)]
for d_, day_ in CROWD.items():
    for p_, x_ in day_.items():
        if not x_.get('n') or p_ not in SIZE: continue
        dn_ = (datetime.date.fromisoformat(d_) - datetime.date(2026, 12, 4)).days
        for nm_, k_ in x_['a'].items(): CROWD_FAM[(fgroup(p_), key(nm_))].append((k_ / x_['n'], k_, SIZE[p_], p_, dn_))
# 6) data/popular.json: who fans buy and vote for right now (league jersey-sales lists, All-Star fan vote leaders).
#    On a recent top-selling jersey list: no deeper than glue guy. Leading the fan vote: no deeper than buzzer-beater.
POP = _load('popular.json')
POP_CAP = collections.defaultdict(lambda: 4)
for kind_, cap_ in (('votes', 3), ('jersey', 2)):
    for g_, lists_ in POP.get(kind_, {}).items():
        for names_ in lists_.values():
            for nm_ in names_: POP_CAP[(g_, key(nm_))] = min(POP_CAP[(g_, key(nm_))], cap_)
def same_team(a, b):
    """Two prompts about the same team or school (nba_team:Miami Heat and nba_alltime:Heat): fans who knew a
    name on one know him on the other, whatever the list sizes (Sarah, Dec 8: Tyler Johnson, picked by 366 Heat
    players, was a sleeper)."""
    if ':' not in a or ':' not in b: return False
    va, vb = norm(a.split(':', 1)[1]), norm(b.split(':', 1)[1])
    return min(len(va), len(vb)) >= 4 and (va.endswith(vb) or vb.endswith(va))
CROWD_GROUPS = {g_ for g_, _ in CROWD_FAM}
def crowd_cap(pid, g, name, n, team_only=False):
    # only plays from days before this prompt's day, so a day's tiers never move once it's live
    day = DAY_OF.get(pid, 10 ** 6)
    rows = CROWD_FAM.get((g, key(name)), ())
    if fresh2(pid):   # a sport prompt also learns from multi-sport prompts, and a multi-sport prompt from every sport
        rows = [r for g_ in ({g, 'any'} if g != 'any' else CROWD_GROUPS) for r in CROWD_FAM.get((g_, key(name)), ())]
    best = max((s for s, k, sz, p, dn in rows if dn < day and k >= 5 and (p == pid or same_team(p, pid) or (sz >= n and not team_only))), default=0)
    return 1 if best >= .03 else 2 if best >= .01 else 3 if best >= .003 else 4
NEW3_FROM = 11   # Dec 15: first game day with the namesake rule (7)
NS_STAR = 1000   # reads a day: a namesake this famous keeps the usual tiers, since nearly everyone typing the name means him
ANS_SPORTS = globals().get('ANS_SPORTS', {})
NAMESAKE, NAMESAKE_HIT = {}, {}
for k_, f_ in FAME.items():
    nm_, g_ = k_.rsplit('|', 1)
    if g_ != 'any' and f_ and f_[0] and f_[1] is not None: NAMESAKE.setdefault(nm_, {})[g_] = (f_[0], f_[1])
NAMESAKE = {nm_: d_ for nm_, d_ in NAMESAKE.items() if len({x[0] for x in d_.values()}) > 1}
def rarity(pid, names, old):
    """names, old tiers -> new tiers (0-5), with one 5 (the gem) once the prompt's lookups are in. Deterministic."""
    g = fgroup(pid); n = len(names)
    t = [min(4, o) for o in old]
    want = [i for i in range(n) if n <= 12000 or old[i] <= 3]          # same rule as wanted() in build/fame.py
    fam = [FAME.get(nm + '|' + g) for nm in names]
    v = [f[1] if f and f[0] else None for f in fam]
    matched = [i for i in want if v[i] is not None]
    ready = g != 'thing' and want and sum(1 for i in want if fam[i]) >= .85 * len(want) and len(matched) >= .5 * len(want)
    if ready:
        ttl = {i: fam[i][0] for i in matched}
        if fresh(pid) and sum(1 for i in matched if ttl[i] in YEAR) >= .85 * len(matched):
            for i in matched:
                if ttl[i] in YEAR: v[i] = YEAR[ttl[i]]
        sc = {i: math.log10(v[i] + 1) for i in matched}
        # every looked-up title needs a count: a star still waiting on his lookup would otherwise drop behind journeymen
        if fresh(pid) and all(ttl[i] in LANGS for i in matched):
            for i in matched: sc[i] += LANG_W * math.log10(LANGS.get(ttl[i], 0) + 1)
        if fresh(pid) and all(ttl[i] in LINKS for i in matched):
            for i in matched: sc[i] += LINK_W * math.log10(LINKS.get(ttl[i], 0) + 1)
        tst = team_stints(pid) if DAY_OF.get(pid, 10 ** 6) >= TEAM_FROM else None
        if tst is not None and sum(1 for i in matched if key(names[i]) in tst) >= .6 * len(matched):
            have = sorted(tst[key(names[i])] for i in matched if key(names[i]) in tst); med = have[len(have) // 2]
            for i in matched: sc[i] += TEAM_W * math.log10(1 + tst.get(key(names[i]), med))
        elif DAY_OF.get(pid, 10 ** 6) >= CAREER_FROM:
            cs = {i: career_seasons(g, names[i]) for i in matched}
            have = sorted(x for x in cs.values() if x is not None)
            if len(have) + sum(1 for i in matched if CAREER_KEY.get((g if g in SEASON_G else 'any', key(names[i]))) == float('inf')) >= .6 * len(matched) and have:
                med = have[len(have) // 2]
                for i in matched: sc[i] += CAREER_W * math.log10(1 + (cs[i] if cs[i] is not None else med))
        c = cutoffs(n)
        for r, i in enumerate(sorted(matched, key=lambda i: (-sc[i], old[i], names[i]))):
            t[i] = 0 if r < c[0] else 1 if r < c[1] else 2 if r < c[2] else 3 if r < c[3] else 4
            if old[i] == 0: t[i] = min(t[i], 1)          # hand-picked superstars never read as deep
        # 7) data/ngram.json (build/ngram.py): how often the name is printed in books, 1950-2022. It only lifts, by one
        #    step at most: a sleeper printed 3+ times per billion words of books becomes a buzzer-beater. Books are full of namesakes (every Ben Heller ever), so only names whose Wikipedia page is their own
        #    (no "(running back)" tag) and that have pages in 10+ languages count.
        if fresh(pid) and sum(1 for i in matched if names[i] in NGRAM) >= .85 * len(matched):
            own = [i for i in matched if names[i] in NGRAM and '(' not in fam[i][0] and LANGS.get(ttl[i], 0) >= 10]
            for i in own:
                if NGRAM[names[i]] >= 3 and t[i] == 4: t[i] = 3     # 3+ per billion words: Adam Dunn 6.8, Bob Cousy 13, Pace Mannion 0.1
    new2 = fresh2(pid) and g != 'thing'
    # a prompt that is mostly honorees (Hall of Famers, MVPs) would go flat under the ceiling: the new reach stays off there
    hon2 = new2 and sum(1 for nm in names if key(nm) in HON_MAJOR.get(g + '+' if g == 'any' else g, ())) < .4 * n
    hg = g + '+' if hon2 and g == 'any' else g
    if ready or pid in REVIEW or hon2:
        for i in range(n):
            # only for honored players people still read about (100+ reads a day): an old Hall of Famer or MVP
            # few fans know today stays as deep as his reads say, and the nightly review judges him like anyone else
            vi = v[i] if v[i] is not None or not hon2 else READS_ANY.get(key(names[i]), READS_ANY.get(canon_key(names[i])))
            if vi is None or vi < 100: continue
            k = key(names[i])
            if k in HON_TOP.get(hg, ()): t[i] = min(t[i], 2)
            elif k in HON_MAJOR.get(hg, ()): t[i] = min(t[i], 3)
    tst = team_stints(pid) if DAY_OF.get(pid, 10 ** 6) >= TEAM_FROM else None
    short = set()
    if tst:
        tg = TEAM_FAMS[pid.split(':')[0]]
        for i in range(n):
            ts = tst.get(key(names[i]))
            if ts is None or t[i] >= 3: continue      # known names only (warm-up to glue guy); deep lists keep their split
            whole = CAREER_RAW.get((tg, key(names[i])))
            if ts <= 1 and (whole is None or whole >= 3 * ts): t[i] = min(4, t[i] + (2 if ts < .34 else 1)); short.add(i)
    if (ready and fresh(pid)) or new2:
        for i in range(n):
            # a short stint here: only picks on this team's own questions can lift him back (Lin as a Knick, not as a Warrior)
            if i in short: t[i] = min(t[i], crowd_cap(pid, g, names[i], n, team_only=True))
            else: t[i] = min(t[i], crowd_cap(pid, g, names[i], n), POP_CAP[(g, key(names[i]))])
    # 7) Namesakes on multi-sport prompts (Sarah, Dec 14): "Matt Ryan" on the LA prompt can only be the 12-game Laker, yet
    #    the Falcons QB's fame, MVP and crowd picks made him a layup. When a name belongs to different people in different
    #    sports and the famous one never played the sport(s) that put this answer on the prompt, the answer is judged by
    #    its own sport's reads only: a buzzer-beater if 100+ reads a day, else a sleeper. Unless the famous one is a
    #    superstar (NS_STAR reads a day): then nearly everyone typing the name means him, and the usual tiers stand. It never becomes the 100, and
    #    build/morning.py leaves it alone (data/namesakes.json), since most same-day picks are guesses at the famous one.
    asp = ANS_SPORTS.get(pid) if g == 'any' and DAY_OF.get(pid, 10 ** 6) >= NEW3_FROM else None
    nsk = set()
    for i in range(n if asp else 0):
        ns_, S_ = NAMESAKE.get(names[i]), asp.get(names[i])
        if not ns_ or not S_: continue
        top_ = max(ns_, key=lambda s_: ns_[s_][1])
        if top_ in S_ or ns_[top_][1] >= NS_STAR: continue   # a superstar's name (Tim Duncan on Philadelphia) is a guess at him
        own_ = max((ns_[s_][1] for s_ in S_ if s_ in ns_), default=0)
        t[i] = max(t[i], 3 if own_ >= 100 else 4); nsk.add(i)
    if nsk: NAMESAKE_HIT[pid] = sorted(names[i] for i in nsk)
    rv = REVIEW.get(pid, {})
    for i in range(n):
        if names[i] in rv: t[i] = max(0, min(4, int(rv[names[i]])))
    gem = None
    if pid in GEMS and GEMS[pid] in names: gem = names.index(GEMS[pid])
    elif ready:
        deep = sorted((i for i in matched if t[i] == 4 and names[i] not in rv and i not in nsk), key=lambda i: (-sc[i], names[i]))
        # Sarah, 2026-12-08: the 100 is the least-known name on the prompt, i.e. the sleeper whose Wikipedia page is read least
        # (names with no page we could pin down aren't eligible, so the gem is always a real, checkable player)
        # a name whose page needs a "(running back)"-style tag shares it with someone else (Andrew Jackson), so it's skipped
        own = [i for i in deep if norm(fam[i][0].split(' (')[0]) == norm(names[i]) and '(' not in fam[i][0]] or deep
        if own: gem = own[-1]
    if gem is not None: t[gem] = 5
    return t
for c in outc:
    nt = rarity(c['id'], [e[0] for e in c['e']], [e[1] for e in c['e']])
    for e, t in zip(c['e'], nt): e[1] = t
for f in outf:
    for v in f['v']:
        v['t'] = rarity(f['fam'] + ':' + v['v'], [f['p'][i][0] for i in v['i']], [f['p'][i][1] for i in v['i']])
json.dump(idx, open(O + 'index.json', 'w'), separators=(',', ':'), ensure_ascii=False)
json.dump(NAMESAKE_HIT, open(os.path.join(ROOT, 'data', 'namesakes.json'), 'w'), indent=1, ensure_ascii=False, sort_keys=True)
# old names that players still type (Sarah, Dec 8 edge-case pass)
NAME_ALIAS = {"Metta World Peace": ["Ron Artest"], "Kareem Abdul-Jabbar": ["Lew Alcindor"], "World B. Free": ["Lloyd Free"], "Enes Freedom": ["Enes Kanter"]}
for c in outc:
    for e in c['e']:
        for a_ in NAME_ALIAS.get(e[0], []):
            if a_ not in e[2:]: e.append(a_)
for c in outc: json.dump(c['e'], open(O + 'c_' + c['id'] + '.json', 'w'), separators=(',', ':'), ensure_ascii=False)
for f in outf:
    if not f['v']: continue
    json.dump({'p': f['p'], 'v': [{'v': v['v'], 'i': v['i'], 't': v['t']} for v in f['v']]}, open(O + 'f_' + f['fam'] + '.json', 'w'), separators=(',', ':'), ensure_ascii=False)
tot = sum(len(c['e']) for c in outc); nv = sum(len(f['v']) for f in outf)
print('static prompts', len(outc), 'answers', tot, '| template families', len(outf), 'variants', nv)
for c in outc:
    tc = collections.Counter(e[1] for e in c['e']); print(f"  {c['id']:14} {len(c['e']):6}  " + '/'.join(str(tc[i]) for i in range(6)))
for f in outf: print('  FAM', f['fam'], len(f['v']), [v['v'] for v in f['v']][:6])
