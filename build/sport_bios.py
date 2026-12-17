"""Bio and name questions for the sport-only games (Sarah, Dec 17: "names with 5 letters, names that end in an N, name
that starts with a vowel, 2 of the same letters next to each other like keenan allen ... college by school, conference,
state, north/south/midwest ... height, weight, years played pro 5+/10+/15+/20+ ... do that for all sports").

MLB first. Source: data/mlb_bios.json (MLB Stats API, build/mlb_bios.py: every player with an MLB debut, 1876-2026),
college from Lahman CollegePlaying + Schools (state) and Wikipedia school player categories (data/college_wiki_mlb.json),
conferences from data/conf_2026.json (Wikipedia's list of NCAA Division I institutions).

Splices into site/data without a full rebuild: writes c_<id>.json for each new prompt and adds/replaces its entry in
index.json. Every prompt is sport-game-only ("so": 1, the main game never plays it) and joins the sport game on main-game
day "sd". Tiers: the best tier the name already has on any baseball prompt (sleeper if none); the 100 is the sleeper
whose Wikipedia page is read least (data/fame.json), like build.py.
Usage: python3 build/sport_bios.py"""
import json, os, re, csv, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
L = os.path.join(D, 'lahman', 'baseballdatabank-2021.2', 'core')
SD = 15          # first main-game day the sport games may use these (Dec 19)
DAY = 21         # main-game start day for check.py (never used: "so" keeps them out of the main game)
MIN = 50

def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def key(s): return re.sub(r'[^a-z0-9]', '', asc(s).lower())

# ---- tiers and aliases already on file for baseball names
tier, alias, disp = {}, collections.defaultdict(list), {}   # disp: key -> the spelling our baseball lists already use
idx = json.load(open(os.path.join(S, 'index.json')))
base_ids = [c['id'] for c in idx['cats'] if c.get('s') == 'baseball' and not c.get('so')]
for cid in base_ids:
    for e in json.load(open(os.path.join(S, f'c_{cid}.json'))):
        k = key(e[0]); t = min(e[1], 4)
        tier[k] = min(tier.get(k, 9), t); disp.setdefault(k, e[0])
        for a in e[2:]:
            if a not in alias[k]: alias[k].append(a)
for f in idx['fams']:
    if f.get('s') != 'baseball' or f.get('so'): continue
    p = os.path.join(S, f'f_{f["fam"]}.json')
    if os.path.exists(p):
        for e in json.load(open(p))['p']:
            k = key(e[0]); tier[k] = min(tier.get(k, 9), min(e[1], 4))
reads = {}
for k, v in json.load(open(os.path.join(D, 'fame.json'))).items():
    n, _, sp = k.partition('|')
    if sp == 'baseball' and isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)): reads[key(n)] = v[1]

bios = json.load(open(os.path.join(D, 'mlb_bios.json')))
base_n = collections.Counter(key(re.sub(r',?\s+(Jr\.?|Sr\.?|II|III|IV)$', '', v[0] or '')) for v in bios.values())
P = []   # (display name, first, last, height, weight, state, country, seasons)
seen = set()
for pid, (name, first, last, ht, wt, st, ctry, deb, lastp, seasons, pos) in bios.items():
    if not name: continue
    orig = name
    # MLB.com lists some stars by legal suffix ("Nolan Ryan Jr."): when no other MLB player shares the name without it,
    # use the spelling our lists already use for him (MLB.com's stays an alias). Ken Griffey Jr. keeps his Jr.
    nm0 = re.sub(r',?\s+(Jr\.?|Sr\.?|II|III|IV)$', '', name)
    k0 = key(name) if key(name) in disp else None
    if nm0 != name and base_n[key(nm0)] == 1 and key(nm0) in disp: k0 = key(nm0)
    if k0:
        if disp[k0] != name and name not in alias[k0]: alias[k0].append(name)
        name = disp[k0]
    P.append(dict(id=pid, o=orig, n=name, f=first or '', l=last or '', ht=ht, wt=wt, st=st, c=ctry, ys=len(seasons)))

def entry(name):
    k = key(name); return [name, tier.get(k, 4)] + alias.get(k, [])

new = {}   # id -> dict(fam, label, q, hint, names)
def add(cid, fam, label, q, hint, names):
    names = sorted(set(names))
    if len(names) >= MIN: new[cid] = dict(fam=fam, label=label, q=q, hint=hint, names=names)

def letters(s): return re.sub(r'[^A-Za-z]', '', asc(s))
SUF = {'jr', 'sr', 'ii', 'iii', 'iv'}
def lastname(p):
    t = asc(p['l']).replace(',', ' ').split()
    while len(t) > 1 and t[-1].lower().strip('.') in SUF: t.pop()
    return ' '.join(t)

ALL = 'every MLB player since 1876, one game counts'
# ---- names
add('bb_l5', 'bb_l5', 'Name game', 'Name an MLB player whose last name has exactly 5 letters (all time).', 'Last name only, like Trout or Judge. ' + ALL + '.',
    [p['n'] for p in P if len(letters(lastname(p))) == 5])
add('bb_endn', 'bb_end', 'Name game', 'Name an MLB player whose last name ends with N (all time).', 'Like Hank Aaron. Jr. and III are ignored. ' + ALL + '.',
    [p['n'] for p in P if letters(lastname(p)).lower().endswith('n')])
add('bb_endz', 'bb_end', 'Name game', 'Name an MLB player whose last name ends with Z (all time).', 'Like Carlos Martinez. Jr. and III are ignored. ' + ALL + '.',
    [p['n'] for p in P if letters(lastname(p)).lower().endswith('z')])
add('bb_endo', 'bb_end', 'Name game', 'Name an MLB player whose last name ends with O (all time).', 'Like Joe DiMaggio. Jr. and III are ignored. ' + ALL + '.',
    [p['n'] for p in P if letters(lastname(p)).lower().endswith('o')])
add('bb_vowel', 'bb_vowel', 'Name game', 'Name an MLB player whose last name starts with a vowel: A, E, I, O or U (all time).', ALL[0].upper() + ALL[1:] + '.',
    [p['n'] for p in P if letters(lastname(p))[:1].upper() in 'AEIOU'])
add('bb_vowelf', 'bb_vowelf', 'Name game', 'Name an MLB player whose first name starts with a vowel: A, E, I, O or U (all time).', 'The first name he went by. ' + ALL + '.',
    [p['n'] for p in P if letters(p['f'])[:1].upper() in 'AEIOU'])
add('bb_dbl', 'bb_dbl', 'Name game', 'Name an MLB player with a double letter in his name, like Mookie Betts (all time).', 'The same letter twice in a row, first or last name. ' + ALL + '.',
    [p['n'] for p in P if re.search(r'([a-z])\1', asc(p['n']).lower())])
add('bb_allit', 'bb_allit', 'Name game', 'Name an MLB player whose first and last names start with the same letter, like Mickey Mantle (all time).', ALL[0].upper() + ALL[1:] + '.',
    [p['n'] for p in P if letters(p['f'])[:1].upper() and letters(p['f'])[:1].upper() == letters(lastname(p))[:1].upper()])
add('bb_jr', 'bb_jr', 'Name game', 'Name an MLB player listed with Jr., II or III, like Ken Griffey Jr. (all time).', 'As MLB.com lists his name. ' + ALL + '.',
    [p['n'] for p in P if re.search(r'\b(Jr\.?|II|III|IV)$', p['o'])])
for L_ in 'ABCDEFGHIJKLMNOPRSTVWYZ':
    add(f'ini_mlb_{L_.lower()}', 'ini_mlb', 'Name game', f'Name an MLB player whose last name starts with {L_} (all time).', 'Last name only. Jr. and III are ignored. ' + ALL + '.',
        [p['n'] for p in P if letters(lastname(p))[:1].upper() == L_])
    add(f'fin_mlb_{L_.lower()}', 'fin_mlb', 'Name game', f'Name an MLB player whose first name starts with {L_} (all time).', 'The first name he went by. ' + ALL + '.',
        [p['n'] for p in P if letters(p['f'])[:1].upper() == L_])
# ---- size
HT = lambda i: f"{i // 12}-foot-{i % 12}" if i % 12 else f"{i // 12}-foot"
add('bb_h78', 'bb_size', 'Big league', 'Name an MLB player listed at 6-foot-6 or taller (all time).', 'His MLB.com listed height.', [p['n'] for p in P if (p['ht'] or 0) >= 78])
add('bb_h80', 'bb_size', 'Big league', 'Name an MLB player listed at 6-foot-8 or taller (all time).', 'His MLB.com listed height.', [p['n'] for p in P if (p['ht'] or 0) >= 80])
add('bb_short', 'bb_size', 'Small ball', 'Name an MLB player listed at 5-foot-7 or shorter (all time).', 'His MLB.com listed height.', [p['n'] for p in P if p['ht'] and p['ht'] <= 67])
add('bb_w250', 'bb_size', 'Heavy hitters', 'Name an MLB player listed at 250 pounds or more (all time).', 'His MLB.com listed weight.', [p['n'] for p in P if (p['wt'] or 0) >= 250])
add('bb_w150', 'bb_size', 'Lightweights', 'Name an MLB player listed at 150 pounds or less (all time).', 'His MLB.com listed weight.', [p['n'] for p in P if p['wt'] and p['wt'] <= 150])
# ---- career length (seasons with at least one MLB game)
for n_ in (5, 15, 20):
    add(f'bb_y{n_}', 'bb_years', 'Long haul', f'Name an MLB player who played {n_} or more seasons (all time).', 'Seasons with at least one MLB game, 1876-2026.',
        [p['n'] for p in P if p['ys'] >= n_])
add('bb_y1', 'bb_years', 'Cup of coffee', 'Name an MLB player who played only one season (all time).', 'Every MLB game he played came in one season, 1876-2026.',
    [p['n'] for p in P if p['ys'] == 1])
# ---- born
STN = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DE': 'Delaware', 'DC': 'Washington, D.C.', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland', 'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming'}
REG = {'Northeast': 'CT ME MA NH RI VT NJ NY PA', 'Midwest': 'IL IN MI OH WI IA KS MN MO NE ND SD', 'South': 'DE FL GA MD NC SC VA DC WV AL KY MS TN AR LA OK TX', 'West': 'AZ CO ID MT NV NM UT WY AK CA HI OR WA'}
REGOF = {s: r for r, ss in REG.items() for s in ss.split()}
for ab, nm in STN.items():
    if ab == 'DC': continue
    add(f'bb_st_{ab.lower()}', 'bb_born', 'Hometown', f'Name an MLB player born in {nm} (all time).', 'Birthplace as MLB.com lists it.',
        [p['n'] for p in P if p['c'] == 'USA' and (p['st'] or '').upper() == ab])
for r in REG:
    add(f'bb_reg_{r.lower()}', 'bb_region', 'Hometown', f'Name an MLB player born in the {r} (U.S. Census region, all time).', 'States: ' + ', '.join(sorted(STN[s] for s in REG[r].split())) + '.',
        [p['n'] for p in P if p['c'] == 'USA' and REGOF.get((p['st'] or '').upper()) == r])
CT = {'Dominican Republic': ['Dominican Republic'], 'Venezuela': ['Venezuela'], 'Cuba': ['Cuba'], 'Puerto Rico': ['Puerto Rico'], 'Canada': ['Canada'],
      'Mexico': ['Mexico'], 'Japan': ['Japan'], 'Panama': ['Panama'], 'South Korea': ['South Korea', 'Republic of Korea'], 'Colombia': ['Colombia'], 'Australia': ['Australia']}
for nm, alts in CT.items():
    add('bb_ct_' + key(nm)[:12], 'bb_country', 'Passport', f'Name an MLB player born in {"the " if nm == "Dominican Republic" else ""}{nm} (all time).', 'Birthplace as MLB.com lists it.', [p['n'] for p in P if p['c'] in alts])
add('bb_ct_intl', 'bb_country', 'Passport', 'Name an MLB player born outside the 50 states (all time).', 'Puerto Rico and other territories count. Birthplace as MLB.com lists it.',
    [p['n'] for p in P if p['c'] and (p['c'] != 'USA' or (p['st'] or '').upper() not in STN)])

# ---- college: Lahman CollegePlaying + Schools (every level, through 2014) and Wikipedia's "<Team> baseball players"
#      categories for every Division I program (build/wiki_college_mlb_all.py: state + current conference), matched by name
byname = collections.defaultdict(list)
for p in P: byname[key(p['n'])].append(p['n'])
lp = {r['playerID']: (r['nameFirst'] + ' ' + r['nameLast']) for r in csv.DictReader(open(os.path.join(L, 'People.csv'), encoding='latin-1'))}
school = {r['schoolID']: r for r in csv.DictReader(open(os.path.join(L, 'Schools.csv'), encoding='latin-1'))}
D1 = json.load(open(os.path.join(D, 'college_wiki_mlb_all.json')))
ST2 = {v: k for k, v in STN.items()}
fullkey = {key(x['school']): short for short, x in D1.items()}
CWM = json.load(open(os.path.join(D, 'college_wiki_mlb.json')))
lah2d1 = {}
for sid, r in school.items():
    if key(r['name_full']) in fullkey: lah2d1[sid] = fullkey[key(r['name_full'])]
for short, x in CWM.items():
    if x.get('lahman'):
        hit = short if short in D1 else next((k for k, v in D1.items() if key(v['team']).startswith(key(short))), None)
        if hit: lah2d1[x['lahman']] = hit
went_st = collections.defaultdict(set); went_d1 = collections.defaultdict(set)
for r in csv.DictReader(open(os.path.join(L, 'CollegePlaying.csv'))):
    n_ = lp.get(r['playerID'])
    if not n_ or key(n_) not in byname: continue
    nm = byname[key(n_)][0]; s_ = school.get(r['schoolID'])
    if s_ and s_['country'] == 'USA' and s_['state'] in STN: went_st[nm].add(s_['state'])
    if r['schoolID'] in lah2d1: went_d1[nm].add(lah2d1[r['schoolID']])
for short, x in D1.items():
    st = ST2.get(x['state'])
    for t in x['titles']:
        t = re.sub(r'\s*\([^)]*\)$', '', t)
        if key(t) in byname:
            nm = byname[key(t)][0]; went_d1[nm].add(short)
            if st: went_st[nm].add(st)
for short, x in CWM.items():   # the older 46-school pull (same categories, kept for names the new pull lacks)
    hit = short if short in D1 else next((k for k, v in D1.items() if key(v['team']).startswith(key(short))), None)
    for t in x['titles']:
        t = re.sub(r'\s*\([^)]*\)$', '', t)
        if hit and key(t) in byname:
            nm = byname[key(t)][0]; went_d1[nm].add(hit)
            if ST2.get(D1[hit]['state']): went_st[nm].add(ST2[D1[hit]['state']])
cstate = collections.defaultdict(set); creg = collections.defaultdict(set); cconf = collections.defaultdict(set); cschool = collections.defaultdict(set)
for nm, sts in went_st.items():
    for st in sts: cstate[st].add(nm); creg[REGOF[st]].add(nm)
for nm, ss in went_d1.items():
    for sh in ss: cconf[D1[sh]['conf']].add(nm); cschool[sh].add(nm)
SRC = ' (Lahman college records plus Wikipedia school player lists)'
for ab, ns in cstate.items():
    if ab != 'DC': add(f'bb_cst_{ab.lower()}', 'bb_cstate', 'Campus', f'Name an MLB player who played college baseball in {STN[ab]} (all time).', 'Any college in the state, any level, even for a year' + SRC + '.', ns)
for r, ns in creg.items():
    add(f'bb_creg_{r.lower()}', 'bb_cregion', 'Campus', f'Name an MLB player who played college baseball in the {r} (U.S. Census region, all time).', 'Any college in: ' + ', '.join(sorted(STN[s] for s in REG[r].split())) + '.', ns)
CONF_SHORT = {'Southeastern': 'SEC', 'Atlantic Coast': 'ACC', 'Big Ten': 'Big Ten', 'Big 12': 'Big 12', 'Pac-12': 'Pac-12', 'Big East': 'Big East', 'Ivy League': 'Ivy League',
              'West Coast': 'West Coast Conference', 'Big West': 'Big West', 'Sun Belt': 'Sun Belt', 'American': 'American Athletic Conference', 'Mid-American': 'MAC'}
for c0, ns in cconf.items():
    if c0 not in CONF_SHORT or len(ns) < 150: continue
    c_ = CONF_SHORT[c0]
    add('bb_cconf_' + key(c_)[:12], 'bb_cconf', 'Campus', f'Name an MLB player who played college baseball at a current {c_} school (all time).', f'Schools in the {c_} today (2026-27), any era at that school' + SRC + '.', ns)
have = set(v[0] for f in idx['fams'] if f['fam'] == 'mlb_college' for v in f['v'])
for sh, ns in cschool.items():
    if sh in have or any(key(h) == key(sh) for h in have): continue
    add('bb_col_' + key(sh)[:14], 'bb_col', 'MLB by college', f'Name an MLB player who played college baseball at {sh} (all time).', 'Played college baseball there, even for a year' + SRC + '.', ns)

# ---- position (Sarah, Dec 17: "position for xyz team, position in college, player from the DR who played MLB ... more niche").
#      Positions from every team's full-season roster, 1876-2026 (build/mlb_rosters.py, MLB Stats API): a player counts at
#      every position a roster listed him at (LF/CF/RF = outfielder).
RO = json.load(open(os.path.join(D, 'mlb_rosters.json')))
byid = {p['id']: p for p in P}
POS = {'P': ('pitcher', 'pitchers'), 'C': ('catcher', 'catchers'), '1B': ('first baseman', 'first basemen'), '2B': ('second baseman', 'second basemen'),
       '3B': ('third baseman', 'third basemen'), 'SS': ('shortstop', 'shortstops'), 'OF': ('outfielder', 'outfielders')}
IF = {'1B', '2B', '3B', 'SS'}
ppos = {pid: set(v) for pid, v in RO['pos'].items() if pid in byid}
def an(w): return 'an' if w[0] in 'aeiou' else 'a'
PH = "At any position a team's season roster listed him (MLB Stats API, 1876-2026)."
# country x position
CPOS = {'Dominican Republic': ['SS', 'P', 'C', '2B', '3B', 'OF', 'IF'], 'Venezuela': ['SS', 'P', 'C', 'OF', 'IF'], 'Cuba': ['P', 'OF', 'IF', 'C'],
        'Puerto Rico': ['C', 'P', 'OF', 'IF'], 'Mexico': ['P', 'IF', 'OF'], 'Canada': ['P', 'IF', 'OF', 'C'], 'Japan': ['P']}
for nm, ps in CPOS.items():
    alts = CT[nm]; the = 'the ' if nm == 'Dominican Republic' else ''
    for ps_ in ps:
        w = 'infielder' if ps_ == 'IF' else POS[ps_][0]
        has = (lambda v: bool(v & IF)) if ps_ == 'IF' else (lambda v, ps_=ps_: ps_ in v)
        add(f'bb_cp_{key(nm)[:8]}_{ps_.lower()}', 'bb_ctpos', 'Passport', f'Name {an(w)} {w} born in {the}{nm} who played in MLB (all time).',
            ('First, second, third or short. ' if ps_ == 'IF' else '') + 'Birthplace as MLB.com lists it. ' + PH,
            [byid[i]['n'] for i, v in ppos.items() if byid[i]['c'] in alts and has(v)])

# college conference x position
npos = collections.defaultdict(set)
for i, v in ppos.items(): npos[byid[i]['n']] |= v
for c0, ns in cconf.items():
    if c0 not in CONF_SHORT: continue
    c_ = CONF_SHORT[c0]
    for ps_ in ('P', 'C', 'IF', 'OF'):
        w = 'infielder' if ps_ == 'IF' else POS[ps_][0]
        add(f'bb_cfp_{key(c_)[:8]}_{ps_.lower()}', 'bb_cpos', 'Campus', f'Name an MLB {w} who played college baseball at a current {c_} school (all time).',
            f'Schools in the {c_} today (2026-27), any era at that school' + SRC + '. ' + PH,
            [n_ for n_ in ns if (npos[n_] & IF if ps_ == 'IF' else ps_ in npos[n_])])
# state born x position (biggest baseball states)
for ab in ('CA', 'TX', 'FL', 'NY', 'PA', 'IL', 'OH'):
    for ps_ in ('P', 'C', 'SS', 'OF'):
        w = POS[ps_][0]
        add(f'bb_sp_{ab.lower()}_{ps_.lower()}', 'bb_stpos', 'Hometown', f'Name an MLB {w} born in {STN[ab]} (all time).', 'Birthplace as MLB.com lists it. ' + PH,
            [byid[i]['n'] for i, v in ppos.items() if byid[i]['c'] == 'USA' and (byid[i]['st'] or '').upper() == ab and ps_ in v])
# team x position: one family per position, a value per franchise (franchise history counts, like "MLB by team")
LBL = {'D-backs': 'Diamondbacks', 'Nationals': 'Nationals (or Expos)'}
newf = {}
for ps_, (w, ws) in POS.items():
    vals = {}
    for tid, t in RO['teams'].items():
        ns = sorted({byid[i]['n'] for i in map(str, t['pos'].get(ps_, [])) if i in byid})
        if len(ns) >= MIN: vals[LBL.get(t['name'], t['name'])] = ns
    newf[f'mlb_{ps_.lower()}_team'] = dict(label=f'MLB {ws} by team', q=f'Name {an(w)} {w} who has played for the {{v}} (all time).',
        hint='Franchise history counts (Brooklyn Dodgers, Montreal Expos...). ' + PH, vals=vals)

# ---- write
keep = {c['id'] for c in idx['cats']} - set(new)
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, x in sorted(new.items()):
    es = [entry(n_) for n_ in x['names']]
    deep = [e for e in es if e[1] == 4 and key(e[0]) in reads]
    if deep: min(deep, key=lambda e: (reads[key(e[0])], e[0]))[1] = 5   # the 100: least-read sleeper
    json.dump(es, open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(es), e=sum(1 for e in es if e[1] <= 1), s='baseball', d=DAY, so=1, sd=SD))
    print(f'{cid:14} {len(es):6}  {x["q"]}')
idx['fams'] = [f for f in idx['fams'] if f['fam'] not in newf]
for fam, x in sorted(newf.items()):
    pool = sorted({n_ for ns in x['vals'].values() for n_ in ns}); at = {n_: j for j, n_ in enumerate(pool)}
    vs, vrow = [], []
    for v, ns in sorted(x['vals'].items()):
        ts = [tier.get(key(n_), 4) for n_ in ns]
        deep = [j for j, n_ in enumerate(ns) if ts[j] == 4 and key(n_) in reads]
        if deep: ts[min(deep, key=lambda j: (reads[key(ns[j])], ns[j]))] = 5
        vs.append({'v': v, 'i': [at[n_] for n_ in ns], 't': ts}); vrow.append([v, len(ns), sum(1 for t in ts if t <= 1), DAY])
    json.dump({'p': [[n_, tier.get(key(n_), 4)] for n_ in pool], 'v': vs}, open(os.path.join(S, f'f_{fam}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['fams'].append(dict(fam=fam, label=x['label'], q=x['q'], hint=x['hint'], s='baseball', so=1, sd=SD, v=vrow))
    print(f'{fam:14} {len(vrow):3} teams  min {min(r[1] for r in vrow)}  {x["q"]}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'MLB prompts')
