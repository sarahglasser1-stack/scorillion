"""Name-pattern questions (Sarah, Dec 18 "build all": 4-letter names like Alex and Eric, 5-letter, 1 or 2 vowels, 2 A's, 2 O's,
double letters, each for the first name, the last name, or both). NFL, NBA, MLB, NHL, all time, from our own all-time player
lists (NFL = data/nfl_everyone.json 1920-now, NBA = c_nba_all, MLB = c_mlb_all, NHL = c_nhl_all).
Rules: letters only (A.J. = 2 letters, O'Neal = 5), vowels are A E I O U (Y isn't), Jr./Sr./II/III don't count, the last name is
everything after the first name (Van Gundy = 8). Tiers come from each league's own list; the 100 = the sleeper on the fewest of that
league's other lists (no namesakes). 100+ answers each (MIN_N). Splices like build/womens.py.
Usage: python3 build/name_splice.py   (idempotent: drops and rewrites nm_* ids)"""
import json, os, re, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21   # Dec 25: days through 20 (Dec 24) are locked
def letters(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
def split(n):
    w = [x for x in n.replace(',', ' ').split() if not re.match(r'^(jr|sr|ii|iii|iv|v)\.?$', x, re.I)]
    return (letters(w[0]), letters(''.join(w[1:]))) if len(w) >= 2 else None
def key(s): return letters(s)
V = set('aeiou'); nv = lambda s: sum(c in V for c in s); dbl = lambda s: bool(re.search(r'(.)\1', s))
idx = json.load(open(S + 'index.json'))
own = re.compile(r'^nm_')
sports, seen_n, best = collections.defaultdict(set), collections.Counter(), {}
SPN = {'football': 'nfl', 'basketball': 'nba', 'baseball': 'mlb', 'hockey': 'nhl'}
for c in idx['cats']:
    if own.match(c['id']) or c.get('s') not in SPN: continue
    p = S + f'c_{c["id"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p)):
            k = key(e[0]); sports[k].add(c['s']); seen_n[(SPN[c['s']], k)] += 1
            best[(SPN[c['s']], k)] = min(best.get((SPN[c['s']], k), 9), min(e[1], 4))
def lg_rows(cid): return [e for e in json.load(open(S + f'c_{cid}.json'))]
nfl_t = {}
for cid in ('athletes', 'n_vowel', 'n_vowelf', 'n_allit'):
    if os.path.exists(S + f'c_{cid}.json'):
        for e in json.load(open(S + f'c_{cid}.json')): nfl_t[key(e[0])] = min(nfl_t.get(key(e[0]), 9), e[1])
LG = {'nfl': [[n, min(best.get(('nfl', key(n)), 4), 4)] for n in json.load(open(D + 'nfl_everyone.json'))['players']],
      'nba': lg_rows('nba_all'), 'mlb': lg_rows('mlb_all'), 'nhl': lg_rows('nhl_all')}
NAME = {'nfl': 'NFL', 'nba': 'NBA', 'mlb': 'MLB', 'nhl': 'NHL'}
SP = {'nfl': 'football', 'nba': 'basketball', 'mlb': 'baseball', 'nhl': 'hockey'}
SPAN = {'nfl': '(all time)', 'nba': '(all time)', 'mlb': '(all time)', 'nhl': '(all time)'}
HINT = 'Letters only: A.J. is 2, O\'Neal is 5. Jr. and III don\'t count. Last name = everything after the first name.'
VH = 'Vowels are A, E, I, O and U (Y doesn\'t count). Jr. and III don\'t count.'
T = [  # code, test, question text (after "whose"), hint, skip leagues (already have it)
 ('f4', lambda f, l: len(f) == 4, 'first name has exactly 4 letters', HINT, ()),
 ('l4', lambda f, l: len(l) == 4, 'last name has exactly 4 letters', HINT, ()),
 ('b4', lambda f, l: len(f) == 4 and len(l) == 4, 'first AND last names both have exactly 4 letters', HINT, ()),
 ('f5', lambda f, l: len(f) == 5, 'first name has exactly 5 letters', HINT, ()),
 ('l5', lambda f, l: len(l) == 5, 'last name has exactly 5 letters', HINT, ('mlb', 'nhl')),
 ('b5', lambda f, l: len(f) == 5 and len(l) == 5, 'first AND last names both have exactly 5 letters', HINT, ()),
 ('f1v', lambda f, l: nv(f) == 1, 'first name has only one vowel', VH, ()),
 ('l1v', lambda f, l: nv(l) == 1, 'last name has only one vowel', VH, ()),
 ('b1v', lambda f, l: nv(f) == 1 and nv(l) == 1, 'first AND last names each have only one vowel', VH, ()),
 ('f2v', lambda f, l: nv(f) == 2, 'first name has exactly 2 vowels', VH, ()),
 ('l2v', lambda f, l: nv(l) == 2, 'last name has exactly 2 vowels', VH, ()),
 ('f2a', lambda f, l: f.count('a') >= 2, 'first name has two or more A\'s', 'Jr. and III don\'t count.', ()),
 ('l2a', lambda f, l: l.count('a') >= 2, 'last name has two or more A\'s', 'Jr. and III don\'t count.', ()),
 ('f2o', lambda f, l: f.count('o') >= 2, 'first name has two or more O\'s', 'Jr. and III don\'t count.', ()),
 ('l2o', lambda f, l: l.count('o') >= 2, 'last name has two or more O\'s', 'Jr. and III don\'t count.', ()),
 ('fdbl', lambda f, l: dbl(f), 'first name has a double letter', 'Two of the same letter in a row: Matt, Jimmy. Jr. and III don\'t count.', ()),
 ('ldbl', lambda f, l: dbl(l), 'last name has a double letter', 'Two of the same letter in a row: Russell, Moss. Jr. and III don\'t count.', ()),
 ('bdbl', lambda f, l: dbl(f) and dbl(l), 'first AND last names both have a double letter', 'Two of the same letter in a row in each: Matt Bonner.', ()),
]
new = {}
for lg, rows in LG.items():
    sp = [(e, split(e[0])) for e in rows]; sp = [(e, x) for e, x in sp if x]
    for code, test, what, hint, skip in T:
        if lg in skip: continue
        es = [[e[0], min(e[1], 4)] + [a for a in e[2:] if isinstance(a, str)] for e, (f, l) in sp if test(f, l)]
        if len(es) < 75: print('  skip', lg, code, len(es)); continue   # Sarah, Dec 18: sport-only games take 75+ (the main game still needs 100, MIN_N)
        es.sort(key=lambda e: e[1])
        ex = max((e for e in es if e[1] == 0 and re.fullmatch(r"[A-Z][a-z]+ [A-Z][a-z]+", e[0]) and sports.get(key(e[0]), {SP[lg]}) <= {SP[lg]}), key=lambda e: (seen_n[(lg, key(e[0]))], e[0]), default=[None])[0]   # the best-known plain name
        cid = f'nm_{lg}_{code}'
        # the 100: a sleeper who shows up on the fewest of this league's other lists (the least-known), no namesakes
        cand = sorted((seen_n[(lg, key(e[0]))], hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == 4 and sports.get(key(e[0]), {SP[lg]}) <= {SP[lg]})
        g = cand[0][2] if cand else None
        for e in es:
            if e[0] == g: e[1] = 5
        q = f'Name an {NAME[lg]} player whose {what}' + (f', like {ex}' if ex else '') + f' {SPAN[lg]}.'
        new[cid] = dict(q=q, hint=hint, es=es, s=SP[lg], gem=g, fam=f'nm_{code}')
        print(f'{cid:14} {len(es):6}  100: {g} | {q}')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json')))
for k in [k for k in GEMS if own.match(k)]: del GEMS[k]
SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
for k in [k for k in SJ if own.match(k)]: del SJ[k]
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if re.match(r'c_nm_', f): os.remove(S + f)
SRCN = {'nfl': 'data/nfl_everyone.json (nflverse rosters 1920-2012 + snap counts 2013+, every team)', 'nba': 'NBA.com all-time player index (c_nba_all)',
        'mlb': 'Lahman + MLB Stats API all-time players (c_mlb_all)', 'nhl': 'NHL.com all-time players (c_nhl_all)'}
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label='Name game', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s=x['s'], d=DAY, sd=DAY))
    if x['gem']: GEMS[cid] = x['gem']
    SJ[cid] = SRCN[cid.split('_')[1]] + ', name rule in build/name_splice.py'; ADDED[cid] = DAY
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'name questions')
