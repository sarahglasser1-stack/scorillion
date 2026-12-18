"""Coaching staff questions, one per league (Sarah, Dec 17: "any NFL coach this season ... for all nba nfl ... every sport
this season that we have and then also do for future questions").

Reads data/coach_staffs.json (build/wiki_staffs.py: every team's staff page, append-only, ESPN head-coach check) and
splices into site/data like build/sport_sal.py, without a full build.py. Each prompt plays in the main game from day DAY
and in its sport game (PLAY NFL / NBA / MLB) from main-game day SD.

Tiers: the best tier the name already has on any prompt of that sport, only when it is the same person (the staff page
links the same Wikipedia article as data/fame.json, or an undisambiguated one; head coaches always), so ex-players and
famous head coaches come out common but an assistant who shares a star's name doesn't; otherwise head coach / manager = 1, coordinator / associate or assistant head coach / bench coach = 3,
everyone else = 4. The 100 is the tier-4 assistant whose Wikipedia page is read least (data/fame.json), else left to
the nightly review.
New season: re-run build/wiki_staffs.py (bump SEASON there), then this script with the new season keys below.
Usage: python3 build/coach_staffs.py"""
import json, os, re, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
SD, DAY, MIN = 17, 21, 150   # sport games from Dec 21 (Dec 20's lineup locks 9 PM ET Dec 19), main game from Dec 25
def asc(s): return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
def key(s): return re.sub(r'[^a-z0-9]', '', re.sub(r',?\s+(jr\.?|sr\.?|ii|iii|iv)$', '', asc(s).lower()))

PROMPTS = [   # id, league, season key, sport, fam, question, hint
    ('nfl_staff', 'nfl', '2026', 'football', 'n_coach', 'Name an NFL coach this season (2026, head coach or any assistant).',
     "Anyone on a team's 2026 coaching staff: head coaches, coordinators, position, quality control and strength coaches. Coaches fired this season count."),
    ('nba_staff', 'nba', '2026-27', 'basketball', 'nba_coach', 'Name an NBA coach this season (2026-27, head coach or any assistant).',
     "Anyone on a team's 2026-27 coaching staff: head coaches and assistant coaches. Head coaches fired this season count."),
    ('mlb_staff', 'mlb', '2027', 'baseball', 'b_mgr', 'Name a current MLB manager or coach (as of December 2026).',
     "Anyone on a team's current coaching staff: managers, bench, hitting, pitching, base and bullpen coaches. Not bullpen catchers."),
    ('wnba_staff', 'wnba', '2027', 'basketball', 'wnba_coach', 'Name a current WNBA coach (as of December 2026, head coach or any assistant).',
     "Anyone on a team's current coaching staff."),
]
idx = json.load(open(os.path.join(S, 'index.json')))
pool = collections.defaultdict(dict)   # sport -> key -> (display, best tier)
for c in idx['cats']:
    s = c.get('s')
    if s not in ('baseball', 'football', 'basketball') or c['id'] in [p[0] for p in PROMPTS]: continue
    for e in json.load(open(os.path.join(S, f'c_{c["id"]}.json'))):
        k = key(e[0]); d, t = pool[s].get(k, (e[0], 9)); pool[s][k] = (d, min(t, min(e[1], 4)))
reads, ftitle = collections.defaultdict(dict), collections.defaultdict(dict)
for k, v in json.load(open(os.path.join(D, 'fame.json'))).items():
    n, _, sp = k.partition('|')
    if isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)) and v[1] >= 0: reads[sp][key(n)] = v[1]; ftitle[sp][key(n)] = v[0]
TOP = re.compile(r'^(head coach|manager)', re.I)
MID = re.compile(r'coordinator|associate head|assistant head|bench|lead assistant|head strength', re.I)
staffs = json.load(open(os.path.join(D, 'coach_staffs.json')))['leagues']
new = {}
for cid, lg, season, sp, fam, q, hint in PROMPTS:
    L = staffs.get(lg, {}).get(season, {})
    es = []
    for n, p in sorted(L.items()):
        roles = list(p['teams'].values())
        t = 1 if any(TOP.search(r) for r in roles) else 3 if any(MID.search(r) for r in roles) else 4
        k, ln = key(n), p.get('linked') or ''
        same = t == 1 or (isinstance(ln, str) and ln and (ln == n or ftitle[sp].get(k) == ln))   # namesakes: only borrow a tier when it's the same person
        if k in pool[sp] and same:
            d, pt = pool[sp][k]; t = min(t, pt)
            es.append([d, t] + ([n] if d != n else []))
        else: es.append([n, t])
    if len(es) < MIN: print(f'{cid:11} {len(es):4} too few, skipped'); continue
    lk = {key(n): p.get('linked') for n, p in L.items()}
    deep = [e for e in es if e[1] == 4 and key(e[0]) in reads[sp] and ftitle[sp].get(key(e[0])) == lk.get(key(e[0]))]   # an ex-player, same article: gettable
    if deep: min(deep, key=lambda e: (reads[sp][key(e[0])], e[0]))[1] = 5
    new[cid] = dict(s=sp, fam=fam, q=q, hint=hint, es=es)
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, x in sorted(new.items()):
    json.dump(x['es'], open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label='Coaching staffs', q=x['q'], hint=x['hint'], n=len(x['es']), e=sum(1 for e in x['es'] if e[1] <= 1), s=x['s'], d=DAY, sd=SD))
    tiers = collections.Counter(e[1] for e in x['es'])
    print(f'{cid:11} {len(x["es"]):4} tiers {dict(sorted(tiers.items()))} gem {[e[0] for e in x["es"] if e[1] == 5]}  {x["q"]}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
