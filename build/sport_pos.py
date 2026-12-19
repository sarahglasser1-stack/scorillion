"""Position questions for PLAY NFL and PLAY NBA (Sarah, Dec 17: "do position specific for these niche games ... position
for xyz team, position in college ... do the same for NFL and NBA. more niche").

NFL: each current-conference list (c_n_conf_*: SEC / Big Ten / ACC / Big 12 school, all time, transfers count) split by
the position nflverse lists (data/nfl_players.csv), and the biggest college programs by position (nflverse college).
NBA: each current-conference list (c_hn_conf_*) and the born-outside-the-US list (Wikipedia) split into guards / forwards /
centers by Wikipedia's position categories (data/hoops_pos_wiki.json), the same source as the NBA team x position questions.

Splices into site/data like build/sport_bios.py: c_<id>.json + an index entry with "so": 1 (sport game only) and "sd" (first
main-game day the sport game may use it). Tiers come from the parent list / existing lists; the 100 = least-read sleeper.
Usage: python3 build/sport_pos.py"""
import json, os, re, csv, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
SD, DAY, MIN = 16, 21, 50     # sd 16 = Dec 20 (Dec 18-19 NFL/NBA lineups stay as previewed)
def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def key(s): return re.sub(r'[^a-z0-9]', '', asc(s).lower())
idx = json.load(open(os.path.join(S, 'index.json')))
reads = collections.defaultdict(dict)
for k, v in json.load(open(os.path.join(D, 'fame.json'))).items():
    n, _, sp = k.partition('|')
    if isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)): reads[sp][key(n)] = v[1]
def load(cid): return json.load(open(os.path.join(S, f'c_{cid}.json')))
tier = collections.defaultdict(dict)   # sport -> key -> best tier on any existing list of that sport
for c in idx['cats']:
    if c.get('so') or c.get('s') not in ('football', 'basketball'): continue
    for e in load(c['id']): k = key(e[0]); tier[c['s']][k] = min(tier[c['s']].get(k, 9), min(e[1], 4))
new = {}
def add(cid, sport, fam, label, q, hint, entries):
    es = {}
    for e in entries: es.setdefault(e[0], [e[0], min(e[1], 4)] + list(e[2:]))
    es = sorted(es.values())
    if len(es) >= MIN: new[cid] = dict(s=sport, fam=fam, label=label, q=q, hint=hint, es=es)
def an(w): return 'an' if w[0] in 'aeiou' else 'a'
# ---- NFL
G = {'QB': 'QB', 'RB': 'RB', 'FB': 'RB', 'WR': 'WR', 'TE': 'TE', 'OT': 'OL', 'G': 'OL', 'C': 'OL', 'OL': 'OL', 'DE': 'DL', 'DT': 'DL', 'NT': 'DL', 'DL': 'DL',
     'LB': 'LB', 'OLB': 'LB', 'ILB': 'LB', 'MLB': 'LB', 'DB': 'DB', 'CB': 'DB', 'S': 'DB', 'SAF': 'DB', 'FS': 'DB', 'K': 'K', 'P': 'P'}
W = {'QB': 'quarterback', 'RB': 'running back', 'WR': 'wide receiver', 'TE': 'tight end', 'OL': 'offensive lineman', 'DL': 'defensive lineman',
     'LB': 'linebacker', 'DB': 'defensive back', 'K': 'kicker', 'P': 'punter'}
EXTRA = {'RB': ' Fullbacks count.', 'OL': ' Tackles, guards and centers.', 'DL': ' Ends, tackles and nose tackles.', 'DB': ' Cornerbacks and safeties.'}
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nfl_rows import nfl_rows   # 1920 on (Sarah, Dec 18: all time)
rows = [r for r in nfl_rows() if r['position'] in G]
npos = collections.defaultdict(set)
for r in rows: npos[r['display_name']].add(G[r['position']])
CONF = {'sec': 'SEC', 'b10': 'Big Ten', 'acc': 'ACC', 'b12': 'Big 12'}
for sid, cf in CONF.items():
    base = load('n_conf_' + sid)
    for ps, w in W.items():
        add(f'nf_cp_{sid}_{ps.lower()}', 'football', 'nf_cpos', 'Conference call', f'Name an NFL {w} who played college football at a current {cf} school (all time).',
            f'{cf} football members for the 2026 season, whatever conference the school was in back then. Transfers count. Position as nflverse lists it.' + EXTRA.get(ps, ''),
            [e for e in base if ps in npos.get(e[0], ())])
fc = json.load(open(os.path.join(S, 'f_nfl_college.json')))   # the "NFL by college" lists (nflverse + Wikipedia school lists: transfers count)
for v in fc['v']:
    c = v['v']
    ns = [[fc['p'][i][0], (v['t'][j] if v.get('t') else min(4, fc['p'][i][1]))] for j, i in enumerate(v['i'])]
    for ps in ('QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB'):
        sub = [e for e in ns if ps in npos.get(e[0], ())]
        if len(sub) < 60: continue
        add(f'nf_sp_{key(c)[:12]}_{ps.lower()}', 'football', 'nf_spos', 'NFL by college', f'Name an NFL {W[ps]} who played college football at {c} (all time).',
            'Position as nflverse lists it.' + EXTRA.get(ps, '') + ' Transfers count.', sub)
# ---- NBA
hp = collections.defaultdict(set)
for p, ns in json.load(open(os.path.join(D, 'hoops_pos_wiki.json'))).items():
    for n in ns: hp[re.sub(r'\s*\(.*\)$', '', n)].add(p)
HW = {'G': ('guard', ' Point and shooting guards.'), 'F': ('forward', ' Small and power forwards.'), 'C': ('center', '')}
HCONF = {'sec': 'SEC', 'b10': 'Big Ten', 'acc': 'ACC', 'b12': 'Big 12', 'be': 'Big East'}
for sid, cf in HCONF.items():
    base = load('hn_conf_' + sid)
    for ps, (w, ex) in HW.items():
        add(f'hb_cp_{sid}_{ps.lower()}', 'basketball', 'hb_cpos', 'Conference call', f'Name an NBA {w} who played college ball at a current {cf} school (1946-47 to now, no preseason).',
            f'{cf} members for 2026-27, whatever conference the school was in back then. The college NBA.com lists. Position from Wikipedia\'s player categories.' + ex,
            [e for e in base if ps in hp.get(e[0], ())])
abroad = json.load(open(os.path.join(D, 'nba_born_abroad.json')))
for ps, (w, ex) in HW.items():
    add(f'hb_ab_{ps.lower()}', 'basketball', 'hb_abpos', 'Passport', f'Name an NBA {w} born outside the United States (all time).',
        'Wikipedia\'s list of NBA players born outside the U.S. (born in Puerto Rico or another territory counts). Position from Wikipedia\'s player categories.' + ex,
        [[n, tier['basketball'].get(key(n), 4)] for n in abroad['names'] if ps in hp.get(n, ())])
# ---- write
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, x in sorted(new.items()):
    es = [e[:] for e in x['es']]
    for e in es:
        if e[1] == 5: e[1] = 4
    rd = reads['football' if x['s'] == 'football' else 'basketball']
    deep = [e for e in es if e[1] == 4 and key(e[0]) in rd]
    if deep: min(deep, key=lambda e: (rd[key(e[0])], e[0]))[1] = 5
    json.dump(es, open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(es), e=sum(1 for e in es if e[1] <= 1), s=x['s'], d=DAY, so=1, sd=SD))
    print(f'{cid:20} {len(es):5}  {x["q"]}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'NFL/NBA position prompts')
