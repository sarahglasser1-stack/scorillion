# PLAY WOMEN'S, second batch (Sarah, Dec 18 4:36 PM: "did we do letter a-z, first, last, per sport, position, per team, vowels,
# 2 vowels, 2 letters, 5-letter name, sibling/family member in another sport, state, conference, region, college, trade, transfer,
# mascot, coaches, awards, tournaments, trophies, rivalries... women's shouldn't include weight, only height", and
# "name a professional women's sports league" with answers allowed down to 50).
# Run from build/womens.py (exec, shares its names) right before the 100s are picked.
#   data/womens_wiki2.json     build/wiki_womens2.py: coaches + All-American categories, basketball/soccer position categories, leagues
#   data/womens_wikidata.json  build/wikidata_womens.py: position, US birth state, schools, relatives for every name on the women's lists
W2 = json.load(open(D + 'womens_wiki2.json'))
_wd = json.load(open(D + 'womens_wikidata.json')) if os.path.exists(D + 'womens_wikidata.json') else {}
WDP = _wd.get('people', {}) if _wd.get('done') else {}   # partial pulls (rate limits) are ignored
for k, v in W2['cats'].items():
    if not k.startswith('pos_'):
        CATS['x_' + k] = v
        for t in v: TITLE.setdefault(clean(t), t)
XT, XA, XOVR, XONLY = {}, {}, set(), set()   # tiers and aliases for names no other list on the site has (leagues, coaches): by Wikipedia views below

def wname(t): n = clean(t); return disp.get(key(n), n)
def tiers_by_views(names, force=()):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex: list(ex.map(pv, [n for n in names if views.get(TITLE.get(n, n)) is None and not os.environ.get('CACHED_VIEWS')]))
    for n in names:
        if key(n) in tier and n not in force: continue
        v = pv(n) or 0
        if n in force: XOVR.add(n)
        XT[n] = 0 if v >= 1_000_000 else 1 if v >= 200_000 else 2 if v >= 50_000 else 3 if v >= 10_000 else 4

# ---------- 1. "Name a professional women's sports league" (50 floor, Sarah)
lg = {}
def lname(t):   # keep "(women's football)" etc: "Serie A" alone is the men's league
    m = re.search(r'\(([^)]*)\)\s*$', t)
    return t if m and re.search(r'wom|fem|female|dames|frauen|ladies|girls', m.group(1), re.I) else clean(t)
for t, al in W2['leagues'].items():
    n = lname(t)
    if n in lg: lg[n] = sorted(set(lg[n]) | set(al) | {t}); continue
    lg[n] = sorted(set(al) | ({t} if t != n else set()))
for n, al in lg.items():
    TITLE.setdefault(n, next((t for t in W2['leagues'] if lname(t) == n), n))
    WM = re.compile(r'wom|fem|female|dames|frauen|ladies|girls|lpga|wnba|nwsl|wta|w\b', re.I)
    XA[n] = [a for a in al if a and a != n and len(a) >= 2 and not re.search(r'\(', a)
             and (n == clean(n) or WM.search(a))]   # "(women's ...)" leagues: aliases must say women's too (no bare "Serie A")
    XONLY.add(n)
_min = MIN; MIN = 50
if False:   # Dec 18: the main game's w_leagues (PR 329 thread) covers this question, and PLAY WOMEN'S plays it via the 14-day gap; data kept for w_leagues
  add('wo_league', 'wo_league', "Women's leagues", "Name a professional women's sports league (any sport, any country, all time).",
    "Top women's leagues and pro tours, current or defunct, per Wikidata and Wikipedia's list of professional sports leagues.",
    list(lg), 'mixed', "Wikidata (women's competition class, top level) + Wikipedia: List of professional sports leagues")
MIN = _min

# ---------- 2. coaches and All-Americans
add('wo_coach', 'wo_coach', "Women's hoops coaches", "Name a women's basketball coach (college, WNBA or Team USA, all time).",
    "Anyone Wikipedia lists as an American women's basketball coach, any level.", [wname(t) for t in CATS['x_coach']], 'basketball',
    "Wikipedia: American women's basketball coaches")
add('wo_wbbaa', 'wo_wbbaa', 'College All-Americans', "Name a women's college basketball All-American (all time).",
    'Any All-American team, any year, per Wikipedia.', [wname(t) for t in CATS['x_wbb_aa']], 'basketball',
    "Wikipedia: All-American college women's basketball players")

# ---------- 3. names: letters, vowels, 5 letters, same initials (WNBA + tennis + golf + soccer)
SUF = {'jr', 'sr', 'ii', 'iii', 'iv'}
def toks(n): return [re.sub(r'[^A-Za-z]', '', x) for x in asc(re.sub(r'\s*\(.*?\)', '', n)).split() if re.sub(r'[^A-Za-z]', '', x).lower() not in SUF and re.sub(r'[^A-Za-z]', '', x)]
EA = set(un('ten_China', 'ten_Japan', 'golf_Japan', 'golf_South Korea', 'nt_Japan'))   # family name may come first: count both readings
def readings(n):
    t = toks(n)
    if len(t) < 2: return []
    r = [(t[0], t[-1])]
    if n in EA: r.append((t[-1], t[0]))
    return r
def nv(s): return sum(c in 'aeiou' for c in s.lower())
GAMES = [('whose last name has only one vowel', lambda f, l: nv(l) == 1),
         ('whose last name has exactly two vowels', lambda f, l: nv(l) == 2),
         ('whose first name has exactly five letters', lambda f, l: len(f) == 5),
         ('whose first and last names start with the same letter', lambda f, l: f[0].lower() == l[0].lower()),
         ('whose first name starts with a vowel', lambda f, l: f[0].lower() in 'aeiou'),
         ('whose first name ends in A', lambda f, l: f[-1].lower() == 'a'),
         ('with a double letter in her first or last name', lambda f, l: bool(re.search(r'(.)\1', (f + ' ' + l).lower())))]
YVOW = "A, E, I, O or U (Y doesn't count)."
wnba_fl = {r['n']: [(firstname(r), lastname(r))] for r in WR if firstname(r) and lastname(r)}
for cid, i, label in (('wo_v2', 1, 'last name, two vowels'), ('wo_f5', 2, 'five-letter first name'), ('wo_same', 3, 'same initials')):
    v, fn = GAMES[i]
    add(cid, 'wo_name', 'WNBA name game', f'Name a WNBA player {v} ({SPAN}).', (YVOW + ' ' if 'vowel' in v else '') + WH,
        [n for n, rs in wnba_fl.items() if any(fn(f, l) for f, l in rs)], 'basketball', 'WNBA.com')
POOLS = {'ten': ('tennis', 'Name a female tennis player {v} (all time).', "Anyone on our women's tennis lists (every country + Slam champions).",
                 un(*[k for k in CATS if k.startswith('ten_')], 'slam_dbl') + list(TW), 'Wikipedia: <nationality> female tennis players + Slam champions'),
         'golf': ('golf', 'Name a female pro golfer {v} (all time).', "Anyone on our women's golf lists (LPGA, every country, major winners).",
                  un(*[k for k in CATS if k.startswith('golf_')], 'lpga') + list(GW), 'Wikipedia: LPGA Tour golfers + <nationality> female golfers + majors'),
         'soc': ('soccer', 'Name a women\'s soccer player {v} (all time).', "NWSL, the 12 big national teams, or any Women's World Cup squad.",
                 un('nwsl', *[k for k in CATS if k.startswith('nt_') and not k.startswith('nt_hockey')], 'wwc'),
                 "Wikipedia: NWSL + women's national team + Women's World Cup squads")}
EAH = ' Names written family-name first count both ways.'
for pk, (s, q, hint, names, src) in POOLS.items():
    names = sorted(set(names)); rd = {n: readings(n) for n in names}
    addf(f'wo_{pk}name', f'{s.title()} name game', q, hint + (' ' + YVOW if True else '') + EAH,
         {v: [n for n in names if any(fn(f, l) for f, l in rd[n])] for v, fn in GAMES}, s, src)
    for which, j in (('last', 1), ('first', 0)):
        inis = collections.defaultdict(set)
        for n in names:
            for r in rd[n]: inis[r[j][0].upper()].add(n)
        addf(f'wo_{pk}{which[0]}ini', f'{s.title()} {which} names', q.replace('{v}', f'whose {which} name starts with {{v}}'), hint + EAH,
             {k: list(v) for k, v in inis.items()}, s, src)
inis = collections.defaultdict(list)
for n, rs in wnba_fl.items(): inis[rs[0][0][0].upper()].append(n)
addf('wo_fini', 'WNBA first names', f'Name a WNBA player whose first name starts with {{v}} ({SPAN}).', WH, dict(inis), 'basketball', 'WNBA.com')

# ---------- 4. positions (Wikipedia position categories + Wikidata position played)
PC = {k[4:]: set(v) for k, v in W2['cats'].items() if k.startswith('pos_')}
def wdpos(t): return ' '.join(WDP.get(t, {}).get('pos', [])).lower()
wt = {r['n']: (BIOS.get(r['raw']) or {}).get('t') for r in WR}
BPOS = {'center': lambda t, p: t in PC['center'] or 'center' in p or 'centre' in p,
        'guard': lambda t, p: t in PC['guard'] or 'guard' in p,
        'forward': lambda t, p: t in PC['forward'] or 'forward' in p}
addf('wo_wpos', 'WNBA by position', f'Name a WNBA {{v}} ({SPAN}).', f'Listed at that position on Wikipedia or Wikidata; guard-forwards count for both. {WH}',
     {v: [n for n, t in wt.items() if t and fn(t, wdpos(t))] for v, fn in BPOS.items()}, 'basketball', 'WNBA.com + Wikipedia position categories + Wikidata')
SPOS = {'goalkeeper': lambda t, p: t in PC['goalkeeper'] or 'goalkeeper' in p,
        'defender': lambda t, p: t in PC['defender'] or re.search(r'defender|back\b|full-back|centre-back|sweeper', p),
        'midfielder': lambda t, p: t in PC['midfielder'] or 'midfield' in p,
        'forward': lambda t, p: t in PC['sforward'] or re.search(r'forward|striker|winger', p)}
nw = [(clean(t), t) for t in CATS.get('nwsl', [])]
addf('wo_npos', 'NWSL by position', 'Name an NWSL {v} (2013-2026).', 'Listed at that position on Wikipedia or Wikidata; anyone who played in the NWSL.',
     {v: [wname(t) for n, t in nw if fn(t, wdpos(t))] for v, fn in SPOS.items()}, 'soccer', "Wikipedia: NWSL players + women's football position categories + Wikidata")

# ---------- 5. family, state, college (Wikidata, only for names already on our women's lists)
if not WDP: print('  no full Wikidata pull yet: family/state/college skipped')
SPORTK = [('basketball', 'basketball'), ('american football', 'football'), ('association football', 'soccer'), ('soccer', 'soccer'), ('footballer', 'soccer'),
          ('baseball', 'baseball'), ('ice hockey', 'hockey'), ('tennis', 'tennis'), ('golf', 'golf'), ('athlet', 'track'), ('sprinter', 'track'),
          ('runner', 'track'), ('swim', 'swimming'), ('volleyball', 'volleyball'), ('gymnast', 'gymnastics'), ('skat', 'skating'), ('ski', 'skiing'),
          ('softball', 'softball'), ('box', 'boxing'), ('racing driver', 'racing'), ('cricket', 'cricket'), ('rugby', 'rugby'), ('cycl', 'cycling'),
          ('wrestl', 'wrestling'), ('rower', 'rowing'), ('rowing', 'rowing'), ('lacrosse', 'lacrosse'), ('diver', 'diving'), ('handball', 'handball'),
          ('mixed martial', 'mma'), ('jockey', 'racing'), ('fencer', 'fencing'), ('water polo', 'water polo'), ('field hockey', 'field hockey')]
def sk(labels):
    out = set()
    for l in labels:
        l = l.lower()
        for a, b in SPORTK:
            if a in l and not (a == 'ski' and 'skier' not in l and 'skiing' not in l):
                out.add(b)
    return out - ({'hockey'} if any('field hockey' in l.lower() for l in labels) and not any('ice hockey' in l.lower() for l in labels) else set())
HER = {}
for k, ts in CATS.items():
    s = ('soccer' if k.startswith(('nwsl', 'nt_', 'wwc')) and not k.startswith('nt_hockey') else 'tennis' if k.startswith(('ten_', 'slam')) else
         'golf' if k.startswith(('golf_', 'lpga')) else 'basketball' if k.startswith(('x_coach', 'x_wbb', 'ncaa_wbb')) else
         'hockey' if k.startswith(('pwhl', 'nt_hockey')) else {'vb_usa': 'volleyball', 'gym_usa': 'gymnastics', 'swim_usa': 'swimming',
         'sprint_usa': 'track', 'fig_usa': 'skating', 'ski_usa': 'skiing', 'soft_usa': 'softball'}.get(k))
    for t in ts:
        if s: HER.setdefault(t, set()).add(s)
for r in WR:
    t = wt.get(r['n'])
    if t: HER.setdefault(t, set()).add('basketball')
for g, rows in W.get('oly', {}).items():
    for n, sp, c, m, t in rows: HER.setdefault(t, set()).update(sk([sp]))
fam_other, fam_any = [], []
for t, p in WDP.items():
    mine = HER.get(t) or sk([])
    if not mine: continue
    rel = [(r, n, sk(sp)) for r, n, sp in p['fam']]
    if any(s for r, n, s in rel): fam_any.append(wname(t))
    if any(s and not (s & mine) for r, n, s in rel): fam_other.append(wname(t))
add('wo_famx', 'wo_fam', 'Sports families', "Name a female athlete whose parent, sibling, spouse or child played a different sport (all time).",
    'Her relative has their own Wikipedia page as an athlete in another sport, per Wikidata. Any sport on our women\'s lists.',
    fam_other, 'mixed', 'Wikidata relatives (P22/P25/P3373/P26/P40/P1038) + sport (P641/P106)')
add('wo_fam', 'wo_fam', 'Sports families', "Name a female athlete with a parent, sibling, spouse or child who also played pro or Olympic sports (all time).",
    'Her relative has their own Wikipedia page as an athlete, any sport, per Wikidata.',
    fam_any, 'mixed', 'Wikidata relatives (P22/P25/P3373/P26/P40/P1038) + sport (P641/P106)')
mine_ok = {t for t in WDP if HER.get(t)}
stv = collections.defaultdict(list)
for t in mine_ok:
    for s in WDP[t]['st']: stv[s].append(wname(t))
addf('wo_state', 'Born in the USA', 'Name a female athlete born in {v} (any sport, all time).', "Birthplace per Wikidata; anyone on our women's lists.",
     dict(stv), 'mixed', 'Wikidata place of birth (P19) -> US state')
SCH = {'University of California, Los Angeles': 'UCLA', 'Stanford University': 'Stanford', 'University of Southern California': 'USC',
       'University of North Carolina at Chapel Hill': 'North Carolina', 'University of Connecticut': 'UConn', 'University of Texas at Austin': 'Texas',
       'University of Florida': 'Florida', 'University of Tennessee': 'Tennessee', 'University of California, Berkeley': 'Cal',
       'Pennsylvania State University': 'Penn State', 'University of Notre Dame': 'Notre Dame', 'Duke University': 'Duke',
       'University of Virginia': 'Virginia', 'University of Georgia': 'Georgia', 'Louisiana State University': 'LSU',
       'University of Michigan': 'Michigan', 'Ohio State University': 'Ohio State', 'The Ohio State University': 'Ohio State',
       'University of Washington': 'Washington', 'University of Arizona': 'Arizona', 'Arizona State University': 'Arizona State',
       'University of Oregon': 'Oregon', 'University of Minnesota': 'Minnesota', 'University of Wisconsin–Madison': 'Wisconsin',
       'University of Alabama': 'Alabama', 'Florida State University': 'Florida State', 'University of Miami': 'Miami (FL)',
       'Texas A&M University': 'Texas A&M', 'University of Oklahoma': 'Oklahoma', 'University of Nebraska–Lincoln': 'Nebraska',
       'University of Kentucky': 'Kentucky', 'University of South Carolina': 'South Carolina', 'Baylor University': 'Baylor',
       'University of Maryland, College Park': 'Maryland', 'Rutgers University': 'Rutgers', 'Harvard University': 'Harvard',
       'Princeton University': 'Princeton', 'Yale University': 'Yale', 'University of Iowa': 'Iowa', 'Purdue University': 'Purdue',
       'Indiana University Bloomington': 'Indiana', 'Michigan State University': 'Michigan State', 'Clemson University': 'Clemson',
       'University of Pittsburgh': 'Pittsburgh', 'Brigham Young University': 'BYU', 'University of Utah': 'Utah', 'Auburn University': 'Auburn',
       'University of Colorado Boulder': 'Colorado', 'Santa Clara University': 'Santa Clara', 'University of Portland': 'Portland',
       'Oregon State University': 'Oregon State', 'Washington State University': 'Washington State', 'Vanderbilt University': 'Vanderbilt',
       'Northwestern University': 'Northwestern', 'Boston College': 'Boston College', 'Wake Forest University': 'Wake Forest',
       'University of Kansas': 'Kansas', 'University of Missouri': 'Missouri', 'University of Arkansas': 'Arkansas'}
scv = collections.defaultdict(set)
for t in mine_ok:
    for e in WDP[t]['edu']:
        if e in SCH: scv[SCH[e]].add(wname(t))
addf('wo_school', 'Women by college', 'Name a female athlete who went to {v} (any sport, all time).',
     "School per Wikidata (every school she attended, so transfers count); anyone on our women's lists.",
     {k: list(v) for k, v in scv.items()}, 'mixed', 'Wikidata educated at (P69)')

# tiers for the new names no other list on the site knows (leagues, coaches)
coaches = new.get('wo_coach', {}).get('names', [])
tiers_by_views(list(lg) + coaches, force=set(lg) | {x for x in coaches if 'basketball' not in sports.get(key(x), set())})   # namesakes from other sports don't lend their fame

# ---------- 6. postseason (Sarah, Dec 18 6:05 PM "has made a postseason", 6:14 PM "name a WNBA team in playoff. do this for NWSL too",
#               multiplied: playoffs, Finals, by decade, per team) from ESPN box scores (build/wnba_playoffs.py)
wk = {key(r['n']): r['n'] for r in WR} | {key(r['raw']): r['n'] for r in WR}
for k, al in alias.items():
    if k in wk:
        for a in al: wk.setdefault(key(a), wk[k])
miss = set()
def wn(n):   # ESPN spelling -> WNBA.com spelling (married / hyphenated names: same first name + one shared last-name word)
    m = wk.get(key(n)) or wk.get(key(re.sub(r'\s+(Jr\.?|Sr\.?|II|III)$', '', n)))
    if not m:
        t = norm(n).replace('-', ' ').split()
        c = {r['n'] for r in WR if norm(r['first']).split()[:1] == t[:1] and set(norm(r['last']).replace('-', ' ').split()) & set(t[1:])}
        m = next(iter(c)) if len(c) == 1 else None
        if m: XA.setdefault(m, []).append(n)
    if not m: miss.add(n)
    return m or n
def sname(n): return disp.get(key(n), n)
FR = {'Utah Starzz': 'Las Vegas Aces', 'San Antonio Silver Stars': 'Las Vegas Aces', 'San Antonio Stars': 'Las Vegas Aces',
      'Detroit Shock': 'Dallas Wings', 'Tulsa Shock': 'Dallas Wings', 'Orlando Miracle': 'Connecticut Sun',
      'Chicago Red Stars': 'Chicago Stars FC', 'Seattle Reign FC': 'Seattle Reign', 'Reign FC': 'Seattle Reign', 'OL Reign': 'Seattle Reign',
      'NJ/NY Gotham FC': 'Gotham FC', 'Sky Blue FC': 'Gotham FC', 'Portland Thorns FC': 'Portland Thorns'}
def load(f, fix):
    out = collections.defaultdict(lambda: collections.defaultdict(set))   # year -> franchise -> names
    for y, ts in json.load(open(D + f)).items():
        for t, ns in ts.items():
            for n in ns: out[int(y)][FR.get(t, t)].add(fix(n))
    return out
WPO, WFI = load('wnba_playoffs.json', wn), load('wnba_finals.json', wn)
NPO, NFI = load('nwsl_playoffs.json', sname), load('nwsl_finals.json', sname)
def flat(d, a=0, b=9999, team=None): return sorted({n for y, ts in d.items() if a <= y <= b for t, ns in ts.items() if team in (None, t) for n in ns})
WPH = 'Anyone in a WNBA playoff box score, any round, per ESPN (ESPN box scores start in 2002).'
add('wo_playoff', 'wo_playoff', 'WNBA playoffs', 'Name a WNBA player who played in a playoff game (2002-2026).', WPH, flat(WPO), 'basketball', 'ESPN WNBA playoff box scores')
add('wo_finals', 'wo_playoff', 'WNBA Finals', 'Name a WNBA player who played in the WNBA Finals (2002-2026).', 'Played in a Finals game, won or lost, per ESPN box scores.',
    flat(WFI), 'basketball', 'ESPN WNBA Finals box scores')
addf('wo_po_era', 'WNBA playoffs by decade', 'Name a WNBA player who played in a playoff game in the {v}.', WPH,
     {'2000s (2002-2009)': flat(WPO, 2002, 2009), '2010s (2010-2019)': flat(WPO, 2010, 2019), '2020s (2020-2026)': flat(WPO, 2020, 2026)},
     'basketball', 'ESPN WNBA playoff box scores')
NPH = 'Started or came on in an NWSL playoff game, per ESPN (ESPN line-ups start in 2019).'
add('wo_npo', 'wo_npo', 'NWSL playoffs', 'Name an NWSL player who played in a playoff game (2019-2026).', NPH, flat(NPO), 'soccer', 'ESPN NWSL playoff line-ups')
add('wo_nfin', 'wo_npo', 'NWSL final', 'Name an NWSL player who played in an NWSL Championship game (2019-2026).', NPH, flat(NFI), 'soccer', 'ESPN NWSL Championship line-ups')
# per team (franchise history counts). Under 100 each: Sarah OK'd 80+ for WNBA (card, Dec 18). NWSL teams top out at 52, so none.
PO_TEAM_MIN = 75   # sport-game floor (Sarah, Dec 18); her card OK'd these WNBA team playoff questions at 80+ too
_min = MIN; MIN = PO_TEAM_MIN
addf('wo_po_team', 'WNBA playoffs by team', 'Name a WNBA player who played in a playoff game for the {v} (2002-2026).', WPH + ' Franchise history counts (Shock = Wings, Stars = Aces).',
     {t: flat(WPO, team=t) for t in {t for ts in WPO.values() for t in ts}}, 'basketball', 'ESPN WNBA playoff box scores')
addf('wo_npo_team', 'NWSL playoffs by team', 'Name an NWSL player who played in a playoff game for {v} (2019-2026).', NPH,
     {t: flat(NPO, team=t) for t in {t for ts in NPO.values() for t in ts}}, 'soccer', 'ESPN NWSL playoff line-ups')
MIN = _min
print(f'  playoffs: {len(miss)} ESPN names kept as ESPN writes them: {sorted(miss)[:12]}')
