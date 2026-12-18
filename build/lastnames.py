"""Lone rare last names (Sarah, Dec 10): "siakam" may ask "did you mean Pascal Siakam?", "smith" never.
Writes site/data/lastnames.json = {surname key: [people sharing it, full name of the best-known one]} for
surnames that 30 or fewer athletes in all our people data share and whose best-known bearer is read about
50+ times a day on Wikipedia, 5x more than the next one. The game only suggests when that best-known bearer is the one answer on the
question with that surname, so "trout" on pitchers (Dizzy Trout) stays "needs the full name": Mike Trout is the Trout."""
import json, glob, os, re, unicodedata, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NON = set("balls teams clubs mascot leagues sports venue brands d1hoops rivalry trophy horse vgames movies moment worldclubs wteams f1_teams f1_tracks nick animal nbateams nhlteams minors songs_drop songs_nba sp_team sp_indiv sp_partner sp_big sp_small sp_ball sp_noball sp_racket sp_water sp_winter sp_combat sp_motor sp_animal sp_stick sp_net sp_board".split())
SUF = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
def norm(s): return re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('-', ' ').replace('.', ' '))
def key(s): return norm(s).replace(' ', '')
def surname(n):
    t = [w for w in norm(re.sub(r'\(.*?\)', '', n)).split() if w]
    while len(t) > 2 and t[-1] in SUF: t.pop()
    return t[-1] if len(t) >= 2 else None
people = set()
D = os.path.join(ROOT, 'site', 'data')
for f in glob.glob(os.path.join(D, 'c_*.json')):
    if os.path.basename(f)[2:-5] in NON: continue
    d = json.load(open(f, encoding='utf-8'))
    if isinstance(d, list): people.update(x[0] for x in d)
for f in glob.glob(os.path.join(D, 'f_*.json')):
    d = json.load(open(f, encoding='utf-8'))
    if isinstance(d, dict): people.update(p[0] for p in d.get('p', []))
fame = collections.defaultdict(float); sfame = collections.defaultdict(dict)   # reads overall, and per sport ("Kane" in hockey is Patrick, not Harry)
for k, v in json.load(open(os.path.join(ROOT, 'data', 'fame.json'), encoding='utf-8')).items():
    n, _, sp = k.partition('|')
    if isinstance(v, list) and len(v) > 1 and isinstance(v[1], (int, float)):
        fame[key(n)] = max(fame[key(n)], v[1])
        if sp and sp != 'any': sfame[sp][key(n)] = max(sfame[sp].get(key(n), 0), v[1])
by = collections.defaultdict(dict)
for n in people:
    s = surname(n)
    if s and len(s) >= 4: by[s].setdefault(key(n), n)
out = {}
for s, ns in by.items():
    if len(ns) > 30: continue
    r = sorted(ns, key=lambda k: -fame.get(k, 0)); best = r[0]
    # the best-known bearer must clearly be THE one people mean (Sidney vs Maxx Crosby: neither, so no suggestion)
    if fame.get(best, 0) >= 50 and (len(r) == 1 or fame.get(best, 0) >= 5 * fame.get(r[1], 0)): out[s] = [len(ns), ns[best]]
    for sp, fm in sfame.items():   # within one sport the best-known bearer may differ
        r2 = sorted((k for k in ns if k in fm), key=lambda k: -fm[k])
        if r2 and fm[r2[0]] >= 50 and (len(r2) == 1 or fm[r2[0]] >= 5 * fm[r2[1]]) and (s not in out or out[s][1] != ns[r2[0]]):
            out.setdefault(s, [len(ns), None]); out[s].append(sp + ':' + ns[r2[0]])
json.dump(dict(sorted(out.items())), open(os.path.join(D, 'lastnames.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(people), 'people,', len(out), 'rare surnames with a well-known bearer')
