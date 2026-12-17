"""Salary questions for the sport-only games (Sarah, Dec 11 + Dec 17: "what about salary ... for these niche games").
Sources read in Sarah's personal MacBook Chrome on Dec 17 2026 (Spotrac and Over The Cap block cloud requests):
data/sal_mlb_2026.json (Spotrac 2026 MLB total cash, $5M+), data/sal_nhl_2026.json (Spotrac 2026-27 NHL total cash, $5M+),
data/sal_nfl_otc.json (Over The Cap active contracts averaging $10M+ a year, with OTC position).
Names are matched to the spelling our lists already use (Matt Stafford -> Matthew Stafford) and keep the source
spelling as an alias. Splices into site/data like build/sport_bios.py ("so": 1).
Usage: python3 build/sport_sal.py"""
import json, os, re, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
SD, DAY = 16, 21
def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def key(s): return re.sub(r'[^a-z0-9]', '', re.sub(r',?\s+(jr\.?|sr\.?|ii|iii|iv)$', '', asc(s).lower().replace(',', '')))
idx = json.load(open(os.path.join(S, 'index.json')))
pool = collections.defaultdict(dict)   # sport -> key -> (display, best tier)
for c in idx['cats']:
    s = c.get('s')
    if s not in ('baseball', 'football', 'hockey'): continue
    for e in json.load(open(os.path.join(S, f'c_{c["id"]}.json'))):
        k = key(e[0]); d, t = pool[s].get(k, (e[0], 9)); pool[s][k] = (d, min(t, min(e[1], 4)))
reads = collections.defaultdict(dict)
for k, v in json.load(open(os.path.join(D, 'fame.json'))).items():
    n, _, sp = k.partition('|')
    if isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)): reads[sp][key(n)] = v[1]
def ent(name, sp):
    k = key(name); P = pool[sp]
    if k not in P:   # Matt / Matthew, Dan / Daniel: same last name, one first name starts the other
        f, l = asc(name).lower().split()[0], key(name.split()[-1] if not re.search(r'(Jr\.?|II|III|IV)$', name) else name.split()[-2])
        c = [x for x in P if x.endswith(l) and (lambda fn: fn and (fn.startswith(f[:3])))(re.sub(l + '$', '', x))]
        if len(c) == 1: k = c[0]
    if k in P:
        d, t = P[k]; return [d, t] + ([name] if d != name else [])
    return [name, 4]
new = {}
def add(cid, sp, fam, label, q, hint, es):
    es = sorted({e[0]: e for e in es}.values())
    deep = [e for e in es if e[1] == 4 and key(e[0]) in reads[sp]]
    if deep: min(deep, key=lambda e: (reads[sp][key(e[0])], e[0]))[1] = 5
    new[cid] = dict(s=sp, fam=fam, label=label, q=q, hint=hint, es=es)
mlb = json.load(open(os.path.join(D, 'sal_mlb_2026.json')))['names']
add('sal_mlb', 'baseball', 'sal_mlb', 'Payday', 'Name an MLB player who made $5 million or more in 2026 (salary plus bonuses).', 'Spotrac\'s 2026 total cash, every MLB player at $5M or more.', [ent(n, 'baseball') for n in mlb])
ro = json.load(open(os.path.join(D, 'mlb_rosters.json'))); bios = json.load(open(os.path.join(D, 'mlb_bios.json')))
pit = {key(bios[i][0]) for i, v in ro['pos'].items() if i in bios and 'P' in v and bios[i][9] and max(bios[i][9]) >= 2024}
add('sal_mlb_p', 'baseball', 'sal_mlb', 'Payday', 'Name an MLB pitcher who made $5 million or more in 2026 (salary plus bonuses).', 'Spotrac\'s 2026 total cash, $5M or more. Pitcher on an MLB roster.',
    [ent(n, 'baseball') for n in mlb if key(n) in pit])
nhl = json.load(open(os.path.join(D, 'sal_nhl_2026.json')))['names']
add('sal_nhl', 'hockey', 'sal_nhl', 'Payday', 'Name an NHL player making $5 million or more this season (2026-27, salary plus bonuses).', 'Spotrac\'s 2026-27 total cash, every NHL player at $5M or more.', [ent(n, 'hockey') for n in nhl])
nfl = json.load(open(os.path.join(D, 'sal_nfl_otc.json')))['players']
add('sal_nfl', 'football', 'sal_nfl', 'Payday', 'Name an NFL player whose current contract averages $10 million or more a year.', 'Over The Cap\'s active contracts, average per year (APY) $10M or more, as of Dec 2026.', [ent(n, 'football') for n, p in nfl])
GRP = {'ol': ('offensive lineman', {'LT', 'RT', 'LG', 'RG', 'C'}), 'dl': ('defensive lineman or edge rusher', {'EDGE', 'IDL'}), 'db': ('cornerback or safety', {'CB', 'S'})}
for g, (w, ps) in GRP.items():
    add(f'sal_nfl_{g}', 'football', 'sal_nfl', 'Payday', f'Name an NFL {w} whose current contract averages $10 million or more a year.', 'Over The Cap\'s active contracts and positions, APY $10M or more, as of Dec 2026.',
        [ent(n, 'football') for n, p in nfl if p in ps])
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, x in sorted(new.items()):
    json.dump(x['es'], open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s=x['s'], d=DAY, so=1, sd=SD))
    print(f'{cid:12} {len(x["es"]):4} new-names {sum(1 for e in x["es"] if e[1]>=4)}  {x["q"]}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
