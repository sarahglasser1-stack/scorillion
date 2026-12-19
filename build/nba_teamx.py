"""More team questions for PLAY NBA (Sarah, Dec 18 7:12 PM: "played for both teams", team x college/country/draft,
70+ answers OK for sport games). Sources: Wikipedia franchise all-time rosters (data/team_stints.json) for who played
for a team; NBA.com all-time player index (data/nba.json "pi": college, country, draft round) for the second filter;
Wikipedia NBA All-Star lists (data/nba_as_wiki.json). Tiers come from nba_all (career fame), and a short stint
with the team (<82 games) reads deeper (Sarah, Dec 15). Usage: python3 build/nba_teamx.py (idempotent: hx_both_*/hx_tx_*)"""
import json, os, re, unicodedata, hashlib, collections, itertools
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY, MIN = 21, 70
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
TS = json.load(open(D + 'team_stints.json'))['basketball']
ALL = {key(e[0]): e for e in json.load(open(S + 'c_nba_all.json'))}
PI = {}
for l in json.load(open(D + 'nba.json'))['pi'].strip().split('\n'):
    f = l.split('|')
    if len(f) >= 11: PI[key(f[0] + ' ' + f[1])] = dict(college=f[3], country=f[4], dy=f[5], rd=f[6], fr=f[9])
AS = json.load(open(D + 'nba_as_wiki.json'))['allstars']
ASK = {key(x if isinstance(x, str) else x[0]) for x in (AS if isinstance(AS, list) else AS.keys())}
def nick(team): return 'Trail Blazers' if 'Trail' in team else team.split()[-1]
def entry(n, roster):
    e = ALL.get(key(n))
    if not e: return None
    t = min(e[1], 4); g = roster.get(n, [None])[0] if isinstance(roster.get(n), list) else None
    if g is not None and g < 82: t = max(t, 3)
    return [e[0], t] + [a for a in e[2:] if isinstance(a, str)]
new = {}
def add(cid, fam, q, hint, es, src, stint):
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    cand = sorted((stint(e[0]), hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)
    g = cand[0][2]
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = dict(q=q, hint=hint, es=es, gem=g, fam=fam, src=src)
SRC_R = 'Wikipedia franchise all-time rosters (data/team_stints.json)'
# 1) played for both teams
for a, b in itertools.combinations(sorted(TS), 2):
    ka = {key(n): n for n in TS[a]}; both = [ka[k] for k in {key(n) for n in TS[b]} & set(ka)]
    es = []
    for n in both:
        e = entry(n, TS[a])
        if e:
            gb = (TS[b].get(n) or [None])[0] if n in TS[b] else None
            if gb is not None and gb < 82: e[1] = max(e[1], 3)
            es.append(e)
    if len(es) < MIN: continue
    cid = f'hx_both_{key(nick(a))}_{key(nick(b))}'
    add(cid, 'hx_both', f'Name an NBA player who played for both the {a} and the {b} (all time, franchise history counts).',
        f'He played at least one game for each team (old names and cities count), regular season or playoffs.', es, SRC_R,
        lambda n: min((TS[a].get(n) or [9999])[0] or 9999, (TS[b].get(n) or [9999])[0] or 9999))
# 2) team x filter
FIL = [('intl', lambda p: p and p['country'] and p['country'] != 'USA', 'is from outside the USA', 'NBA.com player index country'),
       ('r2', lambda p: p and p['dy'] != '' and p['rd'] not in ('', '1'), 'was drafted in the second round or later', 'NBA.com player index draft round'),
       ('ud', lambda p: p and p['dy'] == '' and p['fr'][:4].isdigit() and int(p['fr'][:4]) >= 1950, 'went undrafted', 'NBA.com player index draft year blank = undrafted'),
       ('as', None, 'was an NBA All-Star at some point in his career', 'Wikipedia NBA All-Star lists')]
COL = collections.Counter(p['college'] for p in PI.values() if p['college'])
for team, roster in TS.items():
    for code, fn, what, s2 in FIL:
        es = []
        for n in roster:
            ok = (key(n) in ASK) if code == 'as' else fn(PI.get(key(n)))
            if ok:
                e = entry(n, roster)
                if e: es.append(e)
        if len(es) < MIN: continue
        cid = f'hx_tx_{code}_{key(nick(team))}'
        add(cid, f'hx_tx_{code}', f'Name an NBA player who played for the {team} at any point and {what} (all time, franchise history counts).',
            f'He played at least one game for the {nick(team)} (old names and cities count).', es, SRC_R + ' x ' + s2,
            lambda n, r=roster: (r.get(n) or [9999])[0] or 9999)
print(len(new), collections.Counter(v['fam'] for v in new.values()))
own = re.compile(r'^hx_(both|tx)_')
idx = json.load(open(S + 'index.json'))
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if own.match(f[2:]) and f.startswith('c_'): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label='Team mix', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='basketball', d=DAY, sd=DAY, so=1))   # sport games only (main game never plays it)
    GEMS[cid] = x['gem']; ADDED[cid] = DAY; SJ[cid] = x['src'] + ', build/nba_teamx.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for cid in list(new)[:2] + [c for c in new if c.startswith('hx_tx')][:4]: print(cid, len(new[cid]['es']), new[cid]['gem'], new[cid]['q'])
