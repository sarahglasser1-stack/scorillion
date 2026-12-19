"""Team-specific feat questions for PLAY NBA (Sarah, Dec 18: "repeat that question but team specific, like nba player with
40 points and then laker with 40 points"; card Dec 18: "Loosen all three"). Our game-feat lists don't say which team a player
was on that night, so the question says it plainly: played for the team (any year) AND had the feat in an NBA game (any team).
Sources: franchise all-time rosters (data/team_stints.json, Wikipedia "<team> all-time roster") x our feat lists
(site/data/c_hn_*.json: ESPN box scores 1983-84 onwards, regular season + playoffs). Every list 75+ answers.
Usage: python3 build/nba_teamfeats.py   (idempotent: rewrites hx_tf_* ids)"""
import json, os, re, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
TS = json.load(open(D + 'team_stints.json'))['basketball']
FEATS = [('hn_p35', 'scored 35+ points in a game'), ('hn_p40', 'scored 40+ points in a game'), ('hn_td', 'had a triple-double'),
         ('hn_a12', 'had a 12-assist game'), ('hn_t7', 'made 7+ threes in a game'), ('hn_r20', 'had a 20-rebound game'),
         ('hn_s6', 'had a 6-steal game'), ('hn_b7', 'had a 7-block game'),
         # stat ladders (build/nba_ladders.py, same box scores; Sarah Dec 18 7:12 PM "league and per team")
         ('hl_r15', 'had a 15-rebound game'), ('hl_a10', 'had a 10-assist game'), ('hl_b5', 'had a 5-block game'), ('hl_p30', 'scored 30+ points in a game')]
idx = json.load(open(S + 'index.json')); own = re.compile(r'^hx_tf_')
new = {}
for fid, what in FEATS:
    fl = {key(e[0]): e for e in json.load(open(S + f'c_{fid}.json'))}
    for team, roster in TS.items():
        es = []
        for n, (g, seas) in roster.items():
            e = fl.get(key(n))
            if not e: continue
            t = min(e[1], 4)
            if g is not None and g < 82: t = max(t, 3)   # a short stint with this team reads deeper (Sarah, Dec 15: time played FOR THAT TEAM)
            es.append([e[0], t] + [a for a in e[2:] if isinstance(a, str)])
        if len(es) < 70: continue
        nick = team.split()[-1] if team.split()[-2] not in ('Trail',) else 'Trail Blazers'
        cid = f'hx_tf_{fid[3:]}_{key(nick)}'
        q = f'Name an NBA player who played for the {team} at any point and {what} in his career, for any team (1983-84 onwards, franchise history counts).'
        hint = f'He played for the {nick} (old names and cities count) at some point, and had the game with any team, regular season or playoffs.'
        es.sort(key=lambda e: (e[1], e[0]))
        deep = max(e[1] for e in es)
        cand = sorted(((roster.get(e[0]) or [9999])[0] or 9999, hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)
        g = cand[0][2]
        for e in es:
            if e[0] == g: e[1] = 5
        new[cid] = dict(q=q, hint=hint, es=es, gem=g, fam=f'hx_tf_{fid[3:]}')
print(len(new), collections.Counter(v['fam'] for v in new.values()))
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for f in os.listdir(S):
    if f.startswith('c_hx_tf_'): os.remove(S + f)
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label='Team feats', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s='basketball', d=DAY, sd=DAY, so=1))   # sport games only (main game never plays it)
    GEMS[cid] = x['gem']; ADDED[cid] = DAY
    SJ[cid] = 'Wikipedia franchise all-time rosters (data/team_stints.json) x ESPN box-score feat lists (c_hn_*), build/nba_teamfeats.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for cid in list(new)[:3]: print(cid, len(new[cid]['es']), new[cid]['gem'], new[cid]['q'])
