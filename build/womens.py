"""PLAY WOMEN'S questions (Sarah, Dec 18, card "PLAY WOMEN'S, WNBA-led": WNBA, NWSL, tennis, golf, Olympics, other pro leagues).

Sources (every list is from a database or a published list, never hand-typed):
  data/nba.json 'w'          WNBA.com all-time player index: name, college, country, career ppg, first/last season
  data/womens_wiki.json      build/wiki_womens.py: Wikipedia category members (NWSL, national teams, World Cup squads,
                             tennis/golf by country, LPGA, Slam doubles, PWHL...), women's Olympic medal tables 2018-2026,
                             and each WNBA player's Wikipedia infobox (height, birthplace, every college incl. transfers)
  data/oly.csv               Olympic results 1896-2016 (Sex = F, medalists)
  data/tennis_wiki.json      women's Grand Slam singles champions;  data/golf_wiki.json  women's major winners
  data/conf_2026.json        current conference of every power-conference school

Splices into site/data like build/sport_bios.py: writes c_wo_*.json / f_wo_*.json and their index.json entries, every
one sport-game-only ("so": 1, the main game never plays them). MIN 100 answers (Sarah, Dec 18).
Tiers: the best tier the name already has on any list on the site; else sleeper. The 100 ("1 in a scorillion", Sarah Dec 18:
picked when the question is made) = the sleeper with the fewest Wikipedia page views (wikimedia.org pageviews, last 12 months)
among up to 15 sleepers, skipping names that are also on another sport's lists (namesakes). Cached in data/womens_views.json.
Usage: python3 build/womens.py"""
import csv, json, os, re, collections, unicodedata, urllib.parse, urllib.request, time, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
SD, DAY, MIN = 15, 21, 75   # Sarah, Dec 18 7:27 PM (standing): sport-specific games need 75+ answers (these are all PLAY WOMEN'S only)

LETTERS = str.maketrans({'ø': 'o', 'æ': 'ae', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'þ': 'th', 'œ': 'oe', 'ı': 'i'})
def norm(s):
    s = unicodedata.normalize('NFD', (s or '').lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('ß', 'ss').replace('&', ' and ').translate(LETTERS)
    s = re.sub(r"['’`.]", '', s); s = re.sub(r'[^a-z0-9]+', ' ', s); s = re.sub(r'\b(the|jr|sr|iii|ii|iv)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()
def key(s): return norm(s).replace(' ', '')
def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def clean(title): return re.sub(r'\s*\([^)]*\)\s*$', '', title).strip()

# ---- what the site already knows about each name: best tier, aliases, spelling, which sports
idx = json.load(open(S + 'index.json'))
tier, alias, disp, sports = {}, collections.defaultdict(list), {}, collections.defaultdict(set)
def see(e, s):
    k = key(e[0]); t = min(e[1], 4)
    tier[k] = min(tier.get(k, 9), t); disp.setdefault(k, e[0]); sports[k].add(s)
    for a in e[2:]:
        if isinstance(a, str) and a not in alias[k]: alias[k].append(a)
for c in idx['cats']:
    if c['id'].startswith('wo_'): continue
    p = S + f'c_{c["id"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p)): see(e, c.get('s'))
for f in idx['fams']:
    if f['fam'].startswith('wo_'): continue
    p = S + f'f_{f["fam"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p))['p']: see(e, f.get('s'))

W = json.load(open(D + 'womens_wiki.json'))
CATS, BIOS = W.get('cats', {}), W.get('wnba', {})
def wl(k): return [clean(t) for t in CATS.get(k, [])]

new, newf = {}, {}   # id -> dict ; fam -> dict(vals)
def add(cid, fam, label, q, hint, names, s, src):
    names = sorted(set(n for n in names if n))
    if len(names) >= MIN: new[cid] = dict(fam=fam, label=label, q=q, hint=hint, names=names, s=s, src=src)
    else: print(f'  skip {cid}: {len(names)}')
def addf(fam, label, q, hint, vals, s, src):
    vals = {v: sorted(set(ns)) for v, ns in vals.items() if len(set(ns)) >= MIN}
    for v, ns in vals.items(): pass
    if len(vals) >= 2: newf[fam] = dict(label=label, q=q, hint=hint, vals=vals, s=s, src=src)
    else: print(f'  skip fam {fam}: {len(vals)} variants')

# ================= WNBA (WNBA.com index + Wikipedia infoboxes) =================
NB = json.load(open(D + 'nba.json'))
WR = []
for f in (l.split('|') for l in NB['w'].strip().split('\n')):
    if len(f) < 11: continue
    n = ' '.join(x.strip() for x in f[:2] if x.strip())
    k = key(n); n = disp.get(k, n)
    try: ppg = float(f[8]) if f[8].strip() else None
    except ValueError: ppg = None
    WR.append(dict(n=n, raw=' '.join(f[:2]).strip(), first=f[0].strip(), last=f[1].strip(), col=f[3].strip(), ctry=f[4].strip(),
                   ppg=ppg, fr=int(f[9]) if f[9].strip().isdigit() else None, to=int(f[10]) if f[10].strip().isdigit() else None))
SPAN = '1997-2026'
WH = f'Anyone who played a WNBA regular-season or playoff game ({SPAN}), per WNBA.com.'
# career scoring ladders: one family, spaced apart by the sport game's own rules
for t in (5, 8, 10):
    add(f'wo_ppg{t}', 'wo_ppg', 'WNBA scorers', f'Name a WNBA player who averaged {t}+ points a game for her career ({SPAN}).',
        'Career regular-season scoring average, per WNBA.com.', [r['n'] for r in WR if r['ppg'] is not None and r['ppg'] >= t], 'basketball', 'WNBA.com')
for t in (5, 8):
    add(f'wo_span{t}', 'wo_span', 'WNBA lifers', f'Name a WNBA player whose career spanned {t}+ seasons ({SPAN}).',
        'First WNBA season to last, counting both, per WNBA.com.', [r['n'] for r in WR if r['fr'] and r['to'] and r['to'] - r['fr'] + 1 >= t], 'basketball', 'WNBA.com')
add('wo_now', 'wo_now', 'WNBA right now', 'Name a WNBA player who played in the 2026 season.', 'Regular season or playoffs, per WNBA.com.',
    [r['n'] for r in WR if r['to'] == 2026], 'basketball', 'WNBA.com')
# eras: played in that decade (first season to last overlaps it)
ERAS = {'1990s (1997-1999)': (1997, 1999), '2000s (2000-2009)': (2000, 2009), '2010s (2010-2019)': (2010, 2019), '2020s (2020-2026)': (2020, 2026)}
addf('wo_era', 'WNBA by decade', 'Name a WNBA player who played in the {v}.', 'Any team, any role, per WNBA.com.',
     {v: [r['n'] for r in WR if r['fr'] and r['to'] and r['fr'] <= b and r['to'] >= a] for v, (a, b) in ERAS.items()}, 'basketball', 'WNBA.com')
# colleges -> current conference (WNBA.com's school + every school in her Wikipedia infobox, so transfers count for each)
CONF = json.load(open(D + 'conf_2026.json'))['members']
CMAP = {'Connecticut': 'UConn', 'Louisiana State': 'LSU', 'North Carolina State': 'NC State', 'Texas-Austin': 'Texas',
        'University of Texas at Austin': 'Texas', 'Mississippi': 'Ole Miss', 'Southern California': 'USC', 'Brigham Young': 'BYU',
        'Texas Christian': 'TCU', 'Southern Methodist': 'SMU', 'Central Florida': 'UCF', 'California-Los Angeles': 'UCLA',
        'Miami (FL)': 'Miami (Florida)', 'Pitt': 'Pittsburgh', 'Ohio St.': 'Ohio State'}
CN = sorted(CONF, key=len, reverse=True)
def school(x):
    x = re.sub(r"\s+(women's basketball|basketball|women's)\b.*$", '', x or '').strip()
    if x in CONF: return x
    if x in CMAP: return CMAP[x]
    x2 = re.sub(r'^(University of|The University of)\s+', '', x)
    for c in CN:
        if x2 == c or x2.startswith(c + ' ') and not any(x2.startswith(d) and len(d) > len(c) for d in CN): return c
    for a, b in CMAP.items():
        if x2.startswith(a + ' '): return b
    return None
schools = collections.defaultdict(set)
for r in WR:
    s = school(r['col'])
    if s: schools[r['n']].add(s)
    for c in (BIOS.get(r['raw']) or {}).get('col', []):
        s = school(c)
        if s: schools[r['n']].add(s)
CONFV = {'SEC': 'SEC', 'Big Ten': 'Big Ten', 'ACC': 'ACC', 'Big 12': 'Big 12', 'Big East': 'Big East'}
addf('wo_conf', 'WNBA by conference', 'Name a WNBA player who played college ball at a current {v} school.',
     f'Schools in that conference today; transfers count for every school. {SPAN}, WNBA.com + Wikipedia.',
     {v: [n for n, ss in schools.items() if any(CONF[s] == c for s in ss)] for v, c in CONFV.items()}, 'basketball', 'WNBA.com + Wikipedia + conf_2026')
# height (Wikipedia infobox)
hts = {r['n']: (BIOS.get(r['raw']) or {}).get('ht') for r in WR}
add('wo_h76', 'wo_size', 'WNBA bigs', f"Name a WNBA player listed at 6'4\" or taller ({SPAN}).", "Listed height on her Wikipedia page.",
    [n for n, h in hts.items() if h and h >= 76], 'basketball', 'Wikipedia infobox')
add('wo_h69', 'wo_size', 'WNBA guards', f"Name a WNBA player listed at 5'9\" or shorter ({SPAN}).", "Listed height on her Wikipedia page.",
    [n for n, h in hts.items() if h and h <= 69], 'basketball', 'Wikipedia infobox')
# birthplace (Wikipedia infobox) -> US Census region
ST = {'Alabama': 'S', 'Alaska': 'W', 'Arizona': 'W', 'Arkansas': 'S', 'California': 'W', 'Colorado': 'W', 'Connecticut': 'NE', 'Delaware': 'S',
      'Florida': 'S', 'Georgia': 'S', 'Hawaii': 'W', 'Idaho': 'W', 'Illinois': 'MW', 'Indiana': 'MW', 'Iowa': 'MW', 'Kansas': 'MW', 'Kentucky': 'S',
      'Louisiana': 'S', 'Maine': 'NE', 'Maryland': 'S', 'Massachusetts': 'NE', 'Michigan': 'MW', 'Minnesota': 'MW', 'Mississippi': 'S',
      'Missouri': 'MW', 'Montana': 'W', 'Nebraska': 'MW', 'Nevada': 'W', 'New Hampshire': 'NE', 'New Jersey': 'NE', 'New Mexico': 'W',
      'New York': 'NE', 'North Carolina': 'S', 'North Dakota': 'MW', 'Ohio': 'MW', 'Oklahoma': 'S', 'Oregon': 'W', 'Pennsylvania': 'NE',
      'Rhode Island': 'NE', 'South Carolina': 'S', 'South Dakota': 'MW', 'Tennessee': 'S', 'Texas': 'S', 'Utah': 'W', 'Vermont': 'NE',
      'Virginia': 'S', 'Washington': 'W', 'West Virginia': 'S', 'Wisconsin': 'MW', 'Wyoming': 'W', 'Washington, D.C.': 'S', 'D.C.': 'S'}
def state(bp):
    bp = re.sub(r'\{\{.*?\}\}|<.*?>', '', bp or '')
    parts = [p.strip() for p in bp.split(',')]
    for p in reversed(parts):
        p = re.sub(r'\s*\(.*\)', '', p).replace('U.S.', '').strip()
        if p in ST: return p
    if 'D.C.' in bp or 'Washington, D.C' in bp: return 'D.C.'
    return None
born = {r['n']: state((BIOS.get(r['raw']) or {}).get('bp')) for r in WR}
def abroad(r):
    bp = (BIOS.get(r['raw']) or {}).get('bp') or ''
    return bool(bp) and not born.get(r['n']) and not re.search(r'U\.S\.|United States|USA|Puerto Rico|Virgin Islands', bp)
add('wo_intl', 'wo_intl', 'WNBA worldwide', f'Name a WNBA player from outside the USA ({SPAN}).',
    'Country as WNBA.com lists it, or born outside the US per her Wikipedia page.',
    [r['n'] for r in WR if (r['ctry'] and r['ctry'] not in ('USA', 'United States')) or abroad(r)], 'basketball', 'WNBA.com + Wikipedia infobox')
REG = {'the South': 'S', 'the Midwest': 'MW', 'the West': 'W', 'the Northeast': 'NE'}
addf('wo_region', 'WNBA hometowns', 'Name a WNBA player born in {v} (1997-2026).', 'US Census regions; birthplace on her Wikipedia page.',
     {v: [n for n, s in born.items() if s and ST.get(s) == g] for v, g in REG.items()}, 'basketball', 'Wikipedia infobox')
# names (Sarah, Dec 17 name games)
VOW = set('aeiou')
def lastname(r): return re.sub(r'[^A-Za-z]', '', asc(r['last']).split()[-1] if r['last'].split() else '')
def firstname(r): return re.sub(r'[^A-Za-z]', '', asc(r['first']))
add('wo_v1', 'wo_name', 'WNBA name game', f'Name a WNBA player whose last name has only one vowel ({SPAN}).', 'A, E, I, O or U (Y doesn\'t count), like Bird or Stewart... no, Bird! ' + WH,
    [r['n'] for r in WR if lastname(r) and sum(c in VOW for c in lastname(r).lower()) == 1], 'basketball', 'WNBA.com')
new.get('wo_v1', {}).update(hint="A, E, I, O or U (Y doesn't count), like Bird or Plum. " + WH)
add('wo_dbl', 'wo_name', 'WNBA name game', f'Name a WNBA player with a double letter in her first or last name ({SPAN}).', 'Two of the same letter in a row, like Kelsey or Napheesa. ' + WH,
    [r['n'] for r in WR if re.search(r'(.)\1', (firstname(r) + ' ' + lastname(r)).lower())], 'basketball', 'WNBA.com')
add('wo_fvow', 'wo_name', 'WNBA name game', f'Name a WNBA player whose first name starts with a vowel ({SPAN}).', "A, E, I, O or U, like A'ja or Arike. " + WH,
    [r['n'] for r in WR if firstname(r)[:1].lower() in VOW], 'basketball', 'WNBA.com')
add('wo_fa', 'wo_name', 'WNBA name game', f'Name a WNBA player whose first name ends in A ({SPAN}).', 'Like Diana, Maya or Sabrina. ' + WH,
    [r['n'] for r in WR if firstname(r)[-1:].lower() == 'a'], 'basketball', 'WNBA.com')
inis = collections.defaultdict(list)
for r in WR:
    l = lastname(r)
    if l: inis[l[0].upper()].append(r['n'])
addf('wo_ini', 'WNBA last names', 'Name a WNBA player whose last name starts with {v} (1997-2026).', WH, dict(inis), 'basketball', 'WNBA.com')

# ================= soccer =================
add('wo_nwsl', 'wo_nwsl', 'NWSL', 'Name anyone who has played in the NWSL (2013-2026).', "National Women's Soccer League players with a Wikipedia page.",
    wl('nwsl'), 'soccer', 'Wikipedia: National Women\'s Soccer League players')
addf('wo_nwsl_team', 'NWSL by team', 'Name anyone who has played for {v} (all time).', 'Club history counts (Chicago Red Stars = Chicago Stars).',
     {('' if k[5:] == 'Gotham FC' else 'the ') + k[5:]: wl(k) for k in CATS if k.startswith('nwsl_')}, 'soccer', 'Wikipedia: <club> players categories')
addf('wo_nt', "Women's national teams", "Name anyone who has played for {v}'s women's national soccer team (all time).", 'Any senior international cap.',
     {k[3:]: wl(k) for k in CATS if k.startswith('nt_') and not k.startswith('nt_hockey')}, 'soccer', "Wikipedia: <country> women's international footballers")
add('wo_wwc', 'wo_wwc', "Women's World Cup", "Name anyone who played at a FIFA Women's World Cup (1991-2023).", 'On a World Cup squad, any country.',
    [n for k in CATS if k == 'wwc' for n in wl(k)], 'soccer', "Wikipedia: <year> FIFA Women's World Cup players")

# ================= tennis / golf =================
TW = json.load(open(D + 'tennis_wiki.json'))['women']
add('wo_slam', 'wo_slam', 'Grand Slam champs', 'Name a woman who has won a Grand Slam singles title (all time).', 'Australian Open, French Open, Wimbledon or US Open singles, any era.',
    list(TW), 'tennis', 'Wikipedia: List of Grand Slam women\'s singles champions')
add('wo_slamdbl', 'wo_slamdbl', 'Doubles champs', "Name a woman who has won a Grand Slam doubles title (all time).", "Women's doubles at any of the four majors, any era.",
    wl('slam_dbl'), 'tennis', "Wikipedia: Grand Slam (tennis) champions in women's doubles")
addf('wo_ten', 'Tennis by country', 'Name a female pro tennis player from {v} (all time).', 'Anyone Wikipedia lists as a female tennis player from there.',
     {k[4:]: wl(k) for k in CATS if k.startswith('ten_')}, 'tennis', 'Wikipedia: <nationality> female tennis players')
GW = json.load(open(D + 'golf_wiki.json'))['women']
add('wo_major', 'wo_major', 'Golf majors', "Name a woman who has won a golf major (all time).", "Any women's major, any era.",
    GW, 'golf', "Wikipedia: List of LPGA major championship winners")
add('wo_lpga', 'wo_lpga', 'LPGA', 'Name a golfer who has played on the LPGA Tour (all time).', 'LPGA Tour golfers with a Wikipedia page.',
    wl('lpga'), 'golf', 'Wikipedia: LPGA Tour golfers')
addf('wo_golf', 'Golf by country', 'Name a female pro golfer from {v} (all time).', 'Anyone Wikipedia lists as a female golfer from there.',
     {k[5:]: wl(k) for k in CATS if k.startswith('golf_')}, 'golf', 'Wikipedia: <nationality> female golfers')

# ================= hockey and more =================
add('wo_pwhl', 'wo_pwhl', 'PWHL', "Name anyone who has played in the PWHL (2024-2026).", "Professional Women's Hockey League, any team.", wl('pwhl'), 'hockey', 'Wikipedia: PWHL team categories')
addf('wo_hockey_nt', "Women's hockey", "Name anyone who has played for {v}'s women's national hockey team (all time).", 'Ice hockey, any senior event.',
     {k[10:]: wl(k) for k in CATS if k.startswith('nt_hockey_')}, 'hockey', "Wikipedia: <country> women's national ice hockey team players")
MORE = [('wo_vb', 'vb_usa', 'Volleyball', "Name an American women's volleyball player (all time).", 'Indoor or beach, any level with a Wikipedia page.'),
        ('wo_gym', 'gym_usa', 'Gymnastics', 'Name an American female gymnast (all time).', 'Artistic gymnastics, any level with a Wikipedia page.'),
        ('wo_swim', 'swim_usa', 'Swimming', 'Name an American female swimmer (all time).', 'Any swimmer with a Wikipedia page.'),
        ('wo_sprint', 'sprint_usa', 'Track', 'Name an American female sprinter (all time).', '100m, 200m or 400m runners with a Wikipedia page.'),
        ('wo_skate', 'fig_usa', 'Figure skating', 'Name an American female figure skater (all time).', 'Singles skaters with a Wikipedia page.'),
        ('wo_ski', 'ski_usa', 'Skiing', 'Name an American female alpine skier (all time).', 'Any alpine skier with a Wikipedia page.'),
        ('wo_soft', 'soft_usa', 'Softball', 'Name an American softball player (all time).', 'College, pro or Team USA, with a Wikipedia page.')]
for cid, ck, label, q, hint in MORE: add(cid, cid, label, q, hint, wl(ck), 'niche', 'Wikipedia category')

# ================= Olympics (oly.csv 1900-2016 + Wikipedia 2018-2026) =================
OFIX = json.load(open(D + 'oly_names_fix.json'))
def _oclean(n):
    n = re.sub(r'\s*\(.*?\)', '', n); n = re.sub(r',\s*(Jr\.?|Sr\.?|II|III|IV)$', '', n).strip()
    m = re.search(r'"([^"]+)"', n)
    if m: return m.group(1).strip() + ' ' + n.split()[-1]
    n = n.replace('"', ''); t = n.split()
    if len(t) > 2 and not any(w.lower() in ('van', 'de', 'da', 'der', 'von', 'dos', 'del', 'la', 'le', 'di') for w in t[1:-1]): n = t[0] + ' ' + t[-1]
    return n
def fl(n): t = norm(n).split(); return (t[0] + t[-1]) if len(t) >= 2 else ''.join(t)
flmap = {}
for k, n in disp.items():
    if 'olympics' in sports[k]: flmap.setdefault(fl(n), n)
akey = {}
for k, al in alias.items():
    for a in al: akey.setdefault(key(a), disp.get(k))
def _alts(raw):   # the forms build.py tries (oraw_alts): first + last, middle + last, nickname, the whole name, hyphen halves
    r = re.sub(r'\s*\(.*?\)', '', raw); r = re.sub(r',\s*(Jr\.?|Sr\.?|II|III|IV)$', '', r).replace('"', '').strip(); t = r.split()
    out = [r]
    if len(t) >= 3:
        out += [w + ' ' + t[-1] for w in t[1:-1]] + [t[0] + ' ' + t[-2], ' '.join(t[1:])]
    if t and '-' in t[-1]: out += [t[0] + ' ' + x for x in t[-1].split('-')]
    return out
def oname(raw):
    n = OFIX.get(_oclean(raw), _oclean(raw)); k = key(n)
    if k in disp and 'olympics' in sports[k]: return disp[k]
    for a in [n] + _alts(raw):
        ka = key(OFIX.get(a, a))
        if ka in disp and 'olympics' in sports[ka]: return disp[ka]
        if ka in akey and akey[ka]: return akey[ka]
    return flmap.get(fl(n), n)
SPN = {'athletics': 'track and field', 'swimming': 'swimming', 'gymnastics': 'gymnastics', 'artistic gymnastics': 'gymnastics', 'rhythmic gymnastics': 'gymnastics',
       'trampolining': 'gymnastics', 'trampoline': 'gymnastics', 'figure skating': 'figure skating', 'diving': 'diving', 'volleyball': 'volleyball',
       'beach volleyball': 'volleyball', 'basketball': 'basketball', 'football': 'soccer', 'ice hockey': 'ice hockey', 'softball': 'softball',
       'alpine skiing': 'alpine skiing', 'speed skating': 'speed skating', 'short track speed skating': 'speed skating', 'short-track speed skating': 'speed skating'}
CTY = {'USA': 'the USA', 'United States': 'the USA', 'CAN': 'Canada', 'Canada': 'Canada', 'AUS': 'Australia', 'Australia': 'Australia',
       'GBR': 'Great Britain', 'Great Britain': 'Great Britain', 'CHN': 'China', 'China': 'China', 'JPN': 'Japan', 'Japan': 'Japan',
       'NED': 'the Netherlands', 'Netherlands': 'the Netherlands', 'ITA': 'Italy', 'Italy': 'Italy', 'FRA': 'France', 'France': 'France',
       'SWE': 'Sweden', 'Sweden': 'Sweden', 'NOR': 'Norway', 'Norway': 'Norway'}
med = []   # (name, sport, country, medal)
for r in csv.DictReader(open(D + 'oly.csv')):
    if r['Sex'] == 'F' and r['Medal'] != 'NA': med.append((oname(r['Name']), r['Sport'].lower(), r['NOC'], r['Medal'][0]))
for g, rows in W.get('oly', {}).items():
    for n, sp, c, m, _ in rows:
        if len(n.split()) < 2 and not re.match(r'^[A-Z][a-z]{3,}$', n) or re.search(r'[\[\]0-9]|^[A-Z]{1,3}$', n): continue   # footnote links ([a], SB, OR)
        med.append((disp.get(key(n), akey.get(key(n)) or n), sp.lower(), c, m))
addf('wo_oly_sport', "Women's Olympians", "Name a woman who won an Olympic medal in {v} (all time).", 'Summer or Winter Games, 1900-2026.',
     {v: [n for n, sp, c, m in med if SPN.get(sp) == v] for v in sorted(set(SPN.values()))}, 'olympics', 'oly.csv + Wikipedia medal tables')
addf('wo_oly_cty', "Women's Olympians", "Name a woman who won an Olympic medal for {v} (all time).", 'Any sport, Summer or Winter, 1900-2026.',
     {v: [n for n, sp, c, m in med if CTY.get(c) == v] for v in sorted(set(CTY.values()))}, 'olympics', 'oly.csv + Wikipedia medal tables')
add('wo_oly_gold', 'wo_oly_gold', 'Olympic gold', 'Name a woman who won an Olympic gold medal (all time).', 'Any sport, Summer or Winter, 1900-2026.',
    [n for n, sp, c, m in med if m == 'G'], 'olympics', 'oly.csv + Wikipedia medal tables')

# ================= big, easy "any country" versions (Dec 18: one deep cut a game means most picks need 250+ answers)
def un(*keys): return [n for k in keys for n in wl(k)]
add('wo_tenall', 'wo_tenall', 'Tennis', 'Name a female pro tennis player from anywhere (all time).', "Anyone on our women's tennis lists: every country, plus every Grand Slam champion.",
    un(*[k for k in CATS if k.startswith('ten_')], 'slam_dbl') + list(TW), 'tennis', 'Wikipedia: <nationality> female tennis players + Slam champions')
add('wo_golfall', 'wo_golfall', 'Golf', 'Name a female pro golfer from anywhere (all time).', "Anyone on our women's golf lists: LPGA, every country, every major winner.",
    un(*[k for k in CATS if k.startswith('golf_')], 'lpga') + list(GW), 'golf', 'Wikipedia: LPGA Tour golfers + <nationality> female golfers + majors')
usa = un('ten_the USA', 'golf_the USA', 'vb_usa', 'gym_usa', 'fig_usa', 'ski_usa', 'soft_usa', 'nt_the USA') + [n for n, sp, c, m in med if CTY.get(c) == 'the USA'] \
      + [r['n'] for r in WR if r['ctry'] in ('USA', 'United States')]
add('wo_usa', 'wo_usa', 'Team USA', 'Name an American female athlete from any sport (all time).', 'WNBA, USWNT, Olympic medalists, tennis, golf, gymnastics, volleyball, skating, skiing, softball.',
    usa, 'mixed', "union of the women's lists above (US only)")

# ================= everyone else (Sarah's idea) =================
NOT = set(key(n) for n in wl('nwsl')) | set(key(r['n']) for r in WR)
others = set()
for cid, x in new.items():
    if x['s'] not in ('basketball',) and cid not in ('wo_nwsl', 'wo_nt', 'wo_wwc'): others |= set(x['names'])
for fam, x in newf.items():
    if fam in ('wo_ten', 'wo_golf', 'wo_hockey_nt'):
        for ns in x['vals'].values(): others |= set(ns)
add('wo_pro', 'wo_pro', 'Pro athletes', 'Name a pro women\'s athlete who never played in the WNBA or NWSL.', 'Tennis, golf, hockey, volleyball, softball, Olympic sports... anyone on our women\'s lists.',
    [n for n in others if key(n) not in NOT], 'mixed', 'union of the women\'s lists above')

# ---- the 100: fewest Wikipedia views among sleepers (no namesakes from another sport)
VC = D + 'womens_views.json'
views = json.load(open(VC)) if os.path.exists(VC) else {}
TITLE = {}
for k, ts in CATS.items():
    for t in ts: TITLE.setdefault(clean(t), t)
for n, r in BIOS.items(): TITLE.setdefault(disp.get(key(n), n), r.get('t', n))
for g, rows in W.get('oly', {}).items():
    for n, sp, c, m, t in rows: TITLE.setdefault(disp.get(key(n), akey.get(key(n)) or n), t)
for n in json.load(open(D + 'tennis_wiki.json'))['women']: TITLE.setdefault(n, n)
def pv(n):
    t = TITLE.get(n, n)
    if views.get(t) is not None or (t in views and os.environ.get('CACHED_VIEWS')): return views[t]   # CACHED_VIEWS=1: no refetch of failed lookups
    url = ('https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/'
           + urllib.parse.quote(t.replace(' ', '_'), safe='') + '/monthly/2025120100/2026113000')
    v = None
    for i in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scorillion-build/1.0'}), timeout=20))
            v = sum(x['views'] for x in d['items']); break
        except urllib.error.HTTPError as e:
            if e.code == 404: v = -1; break
            if e.code == 429: break   # rate-limited: use the page's own info page below
            time.sleep(2 * (i + 1))
        except Exception: time.sleep(2 * (i + 1))
    if v is None: v = pv_info(t)
    views[t] = v; return v
def pv_info(t):   # fallback: "Page views in the past 30 days" on Wikipedia's action=info page, x12 for a year
    try:
        h = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?action=info&title=' + urllib.parse.quote(t.replace(' ', '_')),
                                                          headers={'User-Agent': 'scorillion-build/1.0 (data build)'}), timeout=20).read().decode()
    except urllib.error.HTTPError as e: return -1 if e.code == 404 else None
    except Exception: return None
    m = re.search(r'mw-pvi-month">.*?>([\d,]+)</a>', h)
    return int(m.group(1).replace(',', '')) * 12 if m else (0 if 'mw-pvi-month' in h else None)
def gem(ns, ts, s, cid):
    own = {'basketball': {'basketball'}, 'soccer': {'soccer'}, 'olympics': {'olympics'}}.get(s, {s})
    deepest = max((t for t in ts if t <= 4), default=4)
    cand = [n for n, t in zip(ns, ts) if t == deepest and not (sports.get(key(n), set()) - own - {'mixed', 'athletes', None, 'olympics'})]
    cand.sort(key=lambda n: hashlib.md5((cid + n).encode()).hexdigest())
    cand = [n for n in cand if n in OK_NAME][:15]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex: list(ex.map(pv, [n for n in cand if TITLE.get(n, n) not in views]))
    best = None
    for n in cand:
        if n not in OK_NAME: continue
        v = pv(n)
        if v is None or v < 0: continue
        if best is None or v < best[1]: best = (n, v)
    return best and best[0]

exec(open(os.path.join(ROOT, 'build', 'womens_more.py')).read())   # Dec 18 4:36 PM batch (leagues, names, positions, families...)
OK_NAME = set(TITLE)   # gems only from names whose real Wikipedia title we know (a bare name can hit a tiny redirect)
def entry(n):
    k = key(n); t = XT[n] if n in XOVR else tier.get(k, XT.get(n, 4))
    if n in XONLY: return [n, t] + XA.get(n, [])   # leagues: only their own aliases (not a namesake's from another list)
    return [n, t] + alias.get(k, []) + [a for a in XA.get(n, []) if a not in alias.get(k, [])]
GEMS = {k: v for k, v in json.load(open(os.path.join(ROOT, 'build', 'gems.json'))).items() if not k.startswith('wo_')}
idx['cats'] = [c for c in idx['cats'] if not c['id'].startswith('wo_')]
idx['fams'] = [f for f in idx['fams'] if not f['fam'].startswith('wo_')]
for f in os.listdir(S):
    if re.match(r'[cf]_wo_', f): os.remove(S + f)
SRC = {}
for cid, x in sorted(new.items()):
    es = [entry(n) for n in x['names']]
    g = gem([e[0] for e in es], [e[1] for e in es], x['s'], cid)
    if g:
        for e in es:
            if e[0] == g: e[1] = 5
        GEMS[cid] = g
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(es), e=sum(1 for e in es if e[1] <= 1), s=x['s'], d=DAY, so=1, sd=SD))
    SRC[cid] = x['src']; print(f'{cid:14} {len(es):6}  100: {g}  | {x["q"]}')
for fam, x in sorted(newf.items()):
    pool = sorted({n for ns in x['vals'].values() for n in ns}); at = {n: j for j, n in enumerate(pool)}
    vs, vrow = [], []
    for v, ns in sorted(x['vals'].items()):
        ts = [tier.get(key(n), XT.get(n, 4)) for n in ns]
        g = gem(ns, ts, x['s'], fam + ':' + v)
        if g: ts[ns.index(g)] = 5; GEMS[fam + ':' + v] = g
        vs.append({'v': v, 'i': [at[n] for n in ns], 't': ts}); vrow.append([v, len(ns), sum(1 for t in ts if t <= 1), DAY])
        print(f'{fam + ":" + v:34} {len(ns):6}  100: {g}')
    json.dump({'p': [entry(n) for n in pool], 'v': vs}, open(S + f'f_{fam}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['fams'].append(dict(fam=fam, label=x['label'], q=x['q'], hint=x['hint'], s=x['s'], so=1, sd=SD, v=vrow))
    SRC[fam] = x['src']; print(f'{fam:14} {len(vrow):3} variants  | {x["q"]}')
json.dump(views, open(VC, 'w'), ensure_ascii=False)
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
SJ.update({k: v + ' (build/wiki_womens.py, build/womens.py)' for k, v in SRC.items()})
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump(SRC, open(D + 'womens_sources.json', 'w'), ensure_ascii=False, indent=2)
print(len(new), 'questions +', sum(len(x['vals']) for x in newf.values()), 'family variants')
