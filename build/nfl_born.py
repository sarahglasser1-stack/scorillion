"""NFL born-in-a-state / born-abroad questions (Sarah, Dec 18 7:12 PM: "born in a state or country for every sport and team").
Source: ESPN athlete bios (displayBirthPlace, data/espn_bios_nfl.json via build/espn_bios.py) for every player on an nflverse
season roster 2000-2026 (ESPN ids are complete from 2000), counted only if he played for a team (data/team_stints.json).
Usage: python3 build/nfl_born.py ROSTER_DIR   (idempotent: n_born_*)"""
import csv, json, os, re, sys, glob, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY, MIN, MAIN = 21, 70, 100
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
ST = dict(AL='Alabama', AK='Alaska', AZ='Arizona', AR='Arkansas', CA='California', CO='Colorado', CT='Connecticut', DE='Delaware', FL='Florida', GA='Georgia',
          HI='Hawaii', ID='Idaho', IL='Illinois', IN='Indiana', IA='Iowa', KS='Kansas', KY='Kentucky', LA='Louisiana', ME='Maine', MD='Maryland', MA='Massachusetts',
          MI='Michigan', MN='Minnesota', MS='Mississippi', MO='Missouri', MT='Montana', NE='Nebraska', NV='Nevada', NH='New Hampshire', NJ='New Jersey', NM='New Mexico',
          NY='New York', NC='North Carolina', ND='North Dakota', OH='Ohio', OK='Oklahoma', OR='Oregon', PA='Pennsylvania', RI='Rhode Island', SC='South Carolina',
          SD='South Dakota', TN='Tennessee', TX='Texas', UT='Utah', VT='Vermont', VA='Virginia', WA='Washington', WV='West Virginia', WI='Wisconsin', WY='Wyoming', DC='Washington, D.C.')
BIO = json.load(open(D + 'espn_bios_nfl.json'))
PLAYED = {key(n) for t in json.load(open(D + 'team_stints.json'))['football'].values() for n in t}
FAME = {}
idx = json.load(open(S + 'index.json'))
for c in idx['cats']:
    if c['s'] != 'football' or c['id'].startswith(('nm_', 'nx_', 'n_born')): continue
    try: es = json.load(open(S + f"c_{c['id']}.json"))
    except Exception: continue
    for e in es:
        k = key(e[0]); FAME[k] = min(FAME.get(k, 9), min(e[1], 4)); FAME.setdefault('n:' + k, e[0])
TERR = {'Puerto Rico', 'PR', 'Virgin Islands', 'U.S. Virgin Islands', 'US Virgin Islands', 'VI', 'American Samoa', 'AS', 'Guam', 'GU', 'Northern Mariana Islands', 'MP'}
seen, by, abroad, miss = set(), collections.defaultdict(dict), {}, 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'roster_*.csv'))):
    if int(re.search(r'(\d{4})', f).group(1)) < 2000: continue
    for x in csv.DictReader(open(f)):
        i = x['espn_id']
        if i in ('', 'NA') or i in seen: continue
        seen.add(i); n = x['full_name']
        if key(n) not in PLAYED: continue
        b = (BIO.get(i) or {}).get('born')
        if not b: miss += 1; continue
        st = b.rsplit(',', 1)[-1].strip()
        if st in ST: by[ST[st]][key(n)] = n
        elif st in TERR: pass   # Sarah, Dec 18 (standing, every sport): US territories count as born in the US
        else: abroad[key(n)] = n
print('players', len(seen), 'no birthplace', miss)
new = {}
def entries(d):
    return [[FAME.get('n:' + k, n), FAME.get(k, 4)] + ([n] if FAME.get('n:' + k, n) != n else []) for k, n in d.items()]
for st, d in sorted(by.items(), key=lambda x: -len(x[1])):
    es = entries(d)
    if len(es) < MIN: continue
    new['n_born_' + key(st)] = (f'Name an NFL player born in {st}{" (the state)" if st == "Washington" else ""} (played 2000-2026).', es, len(es) < MAIN)
new['n_born_abroad'] = ('Name an NFL player born outside the United States (played 2000-2026; U.S. territories like Puerto Rico and American Samoa count as the U.S.).', entries(abroad), len(abroad) < MAIN)
own = re.compile(r'^n_born_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith('c_n_born_'): os.remove(S + fn)
for cid, (q, es, so) in new.items():
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    c = dict(id=cid, fam='n_born', label='Born in', q=q, hint='Birthplace from his ESPN bio. Any NFL regular-season or playoff game, 2000-2026.', n=len(es), e=sum(1 for e in es if e[1] <= 1), s='football', d=DAY, sd=DAY)
    c['so'] = 1   # sport games only for now: as main questions they pulled the main game's first repeat from Feb 23 to Feb 19 (week rule on states)
    idx['cats'].append(c); GEMS[cid] = g; ADDED[cid] = DAY
    SJ[cid] = 'ESPN athlete bios (displayBirthPlace, data/espn_bios_nfl.json) x nflverse rosters 2000-2026 x team_stints, build/nfl_born.py'
    print(cid, len(es), 'sport-only' if so else 'main+sport', g)
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
