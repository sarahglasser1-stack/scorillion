"""NHL question pool for a sport-only game (Sarah, Dec 17: the same name / size / years / birthplace / position / team x
position questions "for all sports"). Every NHL player 1917-2026: data/nhl_all.txt (NHL stats API, refresh.py) for
position, games, seasons and teams; data/nhl_bios.json (build/nhl_bios.py, api-web.nhle.com player pages) for name parts,
listed height/weight, birthplace, shoots/catches and draft.
Splices into site/data like build/sport_bios.py ("so": 1, never in the main game). Tiers: best tier on any existing hockey
list (sleeper if none); the 100 = least-read sleeper (data/fame.json).
Usage: python3 build/sport_nhl.py"""
import json, os, re, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
SD, DAY, MIN = 16, 21, 50
def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def key(s): return re.sub(r'[^a-z0-9]', '', asc(s).lower())
def letters(s): return re.sub(r'[^A-Za-z]', '', asc(s))
idx = json.load(open(os.path.join(S, 'index.json')))
tier = {}
for c in idx['cats']:
    if c.get('s') == 'hockey' and not c.get('so'):
        for e in json.load(open(os.path.join(S, f'c_{c["id"]}.json'))): k = key(e[0]); tier[k] = min(tier.get(k, 9), min(e[1], 4))
for f in idx['fams']:
    if f.get('s') == 'hockey' and not f.get('so') and os.path.exists(os.path.join(S, f'f_{f["fam"]}.json')):
        for e in json.load(open(os.path.join(S, f'f_{f["fam"]}.json')))['p']: k = key(e[0]); tier[k] = min(tier.get(k, 9), min(e[1], 4))
reads = {}
for k, v in json.load(open(os.path.join(D, 'fame.json'))).items():
    n, _, sp = k.partition('|')
    if sp == 'hockey' and isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)): reads[key(n)] = v[1]
bios = json.load(open(os.path.join(D, 'nhl_bios.json')))
P = []
for l in open(os.path.join(D, 'nhl_all.txt')):
    x = l.rstrip('\n').split('|')
    if len(x) < 9: continue
    g = x[2] == 'G'
    pid, name, pos, gp = x[0], x[1], x[2], int(x[3] or 0)
    y0, y1, teams = (x[6], x[7], x[8]) if g else (x[7], x[8], x[9])
    b = bios.get(pid) or [None] * 13
    P.append(dict(n=name, pos=pos, gp=gp, y0=int(y0), y1=int(y1), teams=set(teams.split(',')), f=b[1] or name.split()[0], l=b[2] or name.split()[-1],
                  ht=b[4], wt=b[5], st=b[7], c=b[8], sh=b[9], dy=b[10]))
new = {}; newf = {}
def add(cid, fam, label, q, hint, names):
    names = sorted(set(names))
    if len(names) >= MIN: new[cid] = dict(fam=fam, label=label, q=q, hint=hint, names=names)
ALL = 'every NHL player since 1917-18, regular season, one game counts'
SUF = {'jr', 'sr', 'ii', 'iii', 'iv'}
def last(p):
    t = asc(p['l']).split()
    while len(t) > 1 and t[-1].lower().strip('.') in SUF: t.pop()
    return ' '.join(t)
# ---- names
add('nh_l5', 'nh_l5', 'Name game', 'Name an NHL player whose last name has exactly 5 letters, like Carey Price (all time).', 'Last name only. ' + ALL + '.',
    [p['n'] for p in P if len(letters(last(p))) == 5])
add('nh_endn', 'nh_end', 'Name game', 'Name an NHL player whose last name ends with N, like Joe Thornton (all time).', 'Jr. and III are ignored. ' + ALL + '.',
    [p['n'] for p in P if letters(last(p)).lower().endswith('n')])
add('nh_endy', 'nh_end', 'Name game', 'Name an NHL player whose last name ends with Y, like Sidney Crosby (all time).', 'Jr. and III are ignored. ' + ALL + '.',
    [p['n'] for p in P if letters(last(p)).lower().endswith('y')])
add('nh_vowel', 'nh_vowel', 'Name game', 'Name an NHL player whose last name starts with a vowel: A, E, I, O or U (all time).', ALL[0].upper() + ALL[1:] + '.',
    [p['n'] for p in P if letters(last(p))[:1].upper() in 'AEIOU'])
add('nh_vowelf', 'nh_vowelf', 'Name game', 'Name an NHL player whose first name starts with a vowel: A, E, I, O or U (all time).', 'The first name he went by. ' + ALL + '.',
    [p['n'] for p in P if letters(p['f'])[:1].upper() in 'AEIOU'])
add('nh_dbl', 'nh_dbl', 'Name game', 'Name an NHL player with a double letter in his name, like Bobby Orr (all time).', 'The same letter twice in a row, first or last name. ' + ALL + '.',
    [p['n'] for p in P if re.search(r'([a-z])\1', asc(p['n']).lower())])
add('nh_allit', 'nh_allit', 'Name game', 'Name an NHL player whose first and last names start with the same letter, like Mike Modano (all time).', ALL[0].upper() + ALL[1:] + '.',
    [p['n'] for p in P if letters(p['f'])[:1].upper() and letters(p['f'])[:1].upper() == letters(last(p))[:1].upper()])
for L_ in 'ABCDEFGHIJKLMNOPRSTVWYZ':
    add(f'ini_nhl_{L_.lower()}', 'ini_nhl', 'Name game', f'Name an NHL player whose last name starts with {L_} (all time).', 'Last name only. ' + ALL + '.',
        [p['n'] for p in P if letters(last(p))[:1].upper() == L_])
    add(f'fin_nhl_{L_.lower()}', 'fin_nhl', 'Name game', f'Name an NHL player whose first name starts with {L_} (all time).', 'The first name he went by. ' + ALL + '.',
        [p['n'] for p in P if letters(p['f'])[:1].upper() == L_])
# ---- size
add('nh_h78', 'nh_size', 'Big league', 'Name an NHL player listed at 6-foot-6 or taller (all time).', 'His NHL.com listed height.', [p['n'] for p in P if (p['ht'] or 0) >= 78])
add('nh_short', 'nh_size', 'Small ball', 'Name an NHL player listed at 5-foot-7 or shorter (all time).', 'His NHL.com listed height.', [p['n'] for p in P if p['ht'] and p['ht'] <= 67])
add('nh_w230', 'nh_size', 'Heavy hitters', 'Name an NHL player listed at 230 pounds or more (all time).', 'His NHL.com listed weight.', [p['n'] for p in P if (p['wt'] or 0) >= 230])
add('nh_w165', 'nh_size', 'Lightweights', 'Name an NHL player listed at 165 pounds or less (all time).', 'His NHL.com listed weight.', [p['n'] for p in P if p['wt'] and p['wt'] <= 165])
add('nh_gh75', 'nh_size', 'Big league', 'Name an NHL goalie listed at 6-foot-3 or taller (all time).', 'His NHL.com listed height.', [p['n'] for p in P if p['pos'] == 'G' and (p['ht'] or 0) >= 75])
# ---- years (seasons from first to last NHL season, as the NHL lists them)
for n_ in (5, 10, 15, 20):
    add(f'nh_y{n_}', 'nh_years', 'Long haul', f'Name an NHL player whose career spanned {n_} or more seasons (all time).', 'From his first NHL season to his last, 1917-18 to 2025-26.',
        [p['n'] for p in P if p['y1'] - p['y0'] + 1 >= n_])
add('nh_y1', 'nh_years', 'Cup of coffee', 'Name an NHL player who played in only one season (all time).', 'Every NHL game he played came in one season, 1917-18 to 2025-26.',
    [p['n'] for p in P if p['y0'] == p['y1']])
add('nh_gp1', 'nh_years', 'Cup of coffee', 'Name an NHL player who played exactly one NHL game (all time).', 'Regular season, 1917-18 to 2025-26.', [p['n'] for p in P if p['gp'] == 1])
# ---- born
CTRY = {'CAN': 'Canada', 'USA': 'the United States', 'SWE': 'Sweden', 'FIN': 'Finland', 'RUS': 'Russia', 'CZE': 'the Czech Republic', 'SVK': 'Slovakia',
        'GBR': 'the United Kingdom', 'CHE': 'Switzerland', 'DEU': 'Germany'}
HINTC = {'RUS': ' Born in the old Soviet Union counts only if the city is in Russia today.', 'CZE': ' Born in Czechoslovakia counts if the city is in the Czech Republic today.',
         'SVK': ' Born in Czechoslovakia counts if the city is in Slovakia today.'}
for c_, nm in CTRY.items():
    if c_ != 'CAN': add(f'nh_ct_{c_.lower()}', 'nh_country', 'Passport', f'Name an NHL player born in {nm} (all time).', 'Birthplace country as NHL.com lists it today.', [p['n'] for p in P if p['c'] == c_])
add('nh_ct_euro', 'nh_country', 'Passport', 'Name an NHL player born in Europe (all time).', 'Birthplace as NHL.com lists it (Russia counts).',
    [p['n'] for p in P if p['c'] in {'SWE', 'FIN', 'RUS', 'CZE', 'SVK', 'GBR', 'CHE', 'DEU', 'LVA', 'DNK', 'BLR', 'UKR', 'FRA', 'AUT', 'NOR', 'POL', 'SVN', 'ITA', 'NLD', 'LTU', 'EST', 'HUN', 'IRL', 'BEL', 'HRV', 'SRB', 'BGR', 'ROU', 'SCO', 'NIR', 'WAL', 'YUG', 'CSK', 'URS'}])
PROV = {'ON': 'Ontario', 'QC': 'Quebec', 'AB': 'Alberta', 'SK': 'Saskatchewan', 'MB': 'Manitoba', 'BC': 'British Columbia', 'NS': 'Nova Scotia', 'NB': 'New Brunswick'}
pv = lambda p: p['c'] == 'CAN' and p['st'] or None
PRN = {v: k for k, v in PROV.items()}
for ab, nm in PROV.items():
    add(f'nh_pv_{ab.lower()}', 'nh_born', 'Hometown', f'Name an NHL player born in {nm} (all time).', 'Birthplace as NHL.com lists it.', [p['n'] for p in P if pv(p) == nm])
ST = {'Minnesota': 'MN', 'Massachusetts': 'MA', 'Michigan': 'MI', 'New York': 'NY', 'Illinois': 'IL', 'Pennsylvania': 'PA', 'California': 'CA', 'Wisconsin': 'WI', 'Connecticut': 'CT', 'New Jersey': 'NJ', 'Ohio': 'OH', 'Rhode Island': 'RI', 'Alaska': 'AK', 'North Dakota': 'ND', 'Missouri': 'MO', 'New Hampshire': 'NH', 'Texas': 'TX', 'Colorado': 'CO', 'Washington': 'WA'}
STC = collections.Counter(p['st'] for p in P if p['c'] == 'USA')
for nm, ab in ST.items():
    add(f'nh_st_{ab.lower()}', 'nh_born', 'Hometown', f'Name an NHL player born in {nm} (all time).', 'Birthplace as NHL.com lists it.', [p['n'] for p in P if p['c'] == 'USA' and p['st'] in (nm, ab)])
# ---- position x birthplace, shoots, draft
PW = {'G': ('goalie', 'goalies'), 'D': ('defenseman', 'defensemen'), 'F': ('forward', 'forwards'), 'C': ('center', 'centers')}
isp = lambda p, ps: p['pos'] in ('C', 'L', 'R') if ps == 'F' else p['pos'] == ps
for c_ in ('USA', 'SWE', 'FIN', 'RUS', 'CZE'):
    for ps in ('G', 'D', 'F'):
        w = PW[ps][0]
        add(f'nh_cp_{c_.lower()}_{ps.lower()}', 'nh_ctpos', 'Passport', f'Name an NHL {w} born in {CTRY[c_]} (all time).', 'Birthplace country as NHL.com lists it today.',
            [p['n'] for p in P if p['c'] == c_ and isp(p, ps)])
for ab, nm in PROV.items():
    for ps in ('G', 'D'):
        add(f'nh_pp_{ab.lower()}_{ps.lower()}', 'nh_stpos', 'Hometown', f'Name an NHL {PW[ps][0]} born in {nm} (all time).', 'Birthplace as NHL.com lists it.', [p['n'] for p in P if pv(p) == nm and isp(p, ps)])
add('nh_gr', 'nh_hand', 'Hands', 'Name an NHL goalie who catches with his right hand (all time).', 'As NHL.com lists it ("catches R"), 1917-18 to 2025-26.', [p['n'] for p in P if p['pos'] == 'G' and p['sh'] == 'R'])
add('nh_dr', 'nh_hand', 'Hands', 'Name an NHL defenseman who shoots right (all time).', 'As NHL.com lists it, 1917-18 to 2025-26.', [p['n'] for p in P if p['pos'] == 'D' and p['sh'] == 'R'])
add('nh_cl', 'nh_hand', 'Hands', 'Name an NHL center who shoots left (all time).', 'As NHL.com lists it, 1917-18 to 2025-26.', [p['n'] for p in P if p['pos'] == 'C' and p['sh'] == 'L'])
add('nh_undr', 'nh_undr', 'Undrafted', 'Name an NHL player who was never drafted (first season 1979-80 onwards).', 'Played in the NHL without being picked in the NHL draft, first NHL season 1979-80 to today.',
    [p['n'] for p in P if p['y0'] >= 1979 and not p['dy']])
add('nh_undr_g', 'nh_undr', 'Undrafted', 'Name an NHL goalie who was never drafted (first season 1979-80 onwards).', 'First NHL season 1979-80 to today.',
    [p['n'] for p in P if p['y0'] >= 1979 and not p['dy'] and p['pos'] == 'G'])
# ---- team x position (franchise history counts, like "NHL by team")
FR = {'Boston Bruins': 'BOS', 'Toronto Maple Leafs': 'TOR TSP TAN', 'Detroit Red Wings': 'DET DCG DFL', 'Chicago Blackhawks': 'CHI', 'Montreal Canadiens': 'MTL',
      'New York Rangers': 'NYR', 'Dallas Stars (Minnesota North Stars count)': 'DAL MNS', 'Vancouver Canucks': 'VAN', 'Los Angeles Kings': 'LAK',
      'Carolina Hurricanes (Hartford Whalers count)': 'CAR HFD', 'New Jersey Devils (Colorado Rockies count)': 'NJD CLR KCS', 'Florida Panthers': 'FLA', 'Edmonton Oilers': 'EDM',
      'Philadelphia Flyers': 'PHI', 'Washington Capitals': 'WSH', 'New York Islanders': 'NYI', 'Colorado Avalanche (Quebec Nordiques count)': 'COL QUE',
      'Calgary Flames (Atlanta Flames count)': 'CGY AFM', 'St. Louis Blues': 'STL', 'Pittsburgh Penguins': 'PIT', 'Buffalo Sabres': 'BUF', 'San Jose Sharks': 'SJS',
      'Tampa Bay Lightning': 'TBL', 'Anaheim Ducks': 'ANA', 'Ottawa Senators': 'OTT', 'Winnipeg Jets (Atlanta Thrashers count)': 'WPG ATL', 'Nashville Predators': 'NSH',
      'Columbus Blue Jackets': 'CBJ', 'Minnesota Wild': 'MIN', 'Arizona Coyotes (original Winnipeg Jets count)': 'ARI PHX WIN', 'Vegas Golden Knights': 'VGK', 'Seattle Kraken': 'SEA'}
for ps in ('G', 'D', 'C'):
    w, ws = PW[ps]; vals = {}
    for lab, abs_ in FR.items():
        ab = set(abs_.split()); ns = sorted({p['n'] for p in P if p['teams'] & ab and isp(p, ps)})
        if len(ns) >= MIN: vals[lab] = ns
    newf[f'nhl_{ps.lower()}_team'] = dict(label=f'NHL {ws} by team', q=f'Name {"an" if w[0] in "aeiou" else "a"} {w} who has played for the {{v}} (all time).',
        hint='Regular season, any era. Franchise history counts. Position as NHL.com lists it.', vals=vals)
# ---- write
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, x in sorted(new.items()):
    es = [[n_, tier.get(key(n_), 4)] for n_ in x['names']]
    deep = [e for e in es if e[1] == 4 and key(e[0]) in reads]
    if deep: min(deep, key=lambda e: (reads[key(e[0])], e[0]))[1] = 5
    json.dump(es, open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(es), e=sum(1 for e in es if e[1] <= 1), s='hockey', d=DAY, so=1, sd=SD))
    print(f'{cid:16} {len(es):6}  {x["q"]}')
idx['fams'] = [f for f in idx['fams'] if f['fam'] not in newf]
for fam, x in sorted(newf.items()):
    pool = sorted({n_ for ns in x['vals'].values() for n_ in ns}); at = {n_: j for j, n_ in enumerate(pool)}; vs, vrow = [], []
    for v, ns in sorted(x['vals'].items()):
        ts = [tier.get(key(n_), 4) for n_ in ns]
        deep = [j for j, n_ in enumerate(ns) if ts[j] == 4 and key(n_) in reads]
        if deep: ts[min(deep, key=lambda j: (reads[key(ns[j])], ns[j]))] = 5
        vs.append({'v': v, 'i': [at[n_] for n_ in ns], 't': ts}); vrow.append([v, len(ns), sum(1 for t in ts if t <= 1), DAY])
    json.dump({'p': [[n_, tier.get(key(n_), 4)] for n_ in pool], 'v': vs}, open(os.path.join(S, f'f_{fam}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['fams'].append(dict(fam=fam, label=x['label'], q=x['q'], hint=x['hint'], s='hockey', so=1, sd=SD, v=vrow))
    print(f'{fam:16} {len(vrow):3} teams, min {min(r[1] for r in vrow)}  {x["q"]}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'NHL prompts +', sum(len(x['vals']) for x in newf.values()), 'team x position')
