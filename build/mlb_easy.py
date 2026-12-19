"""Dec 18 (Sarah): two easy MLB questions for the Dec 20 game.
b_pitch  "Name an MLB pitcher (all time)."  = MLB Stats API primary position P/TWP (data/mlb_bios.json, 1876-2026)
          + Lahman Pitching.csv players with 10+ games pitched (two-way players like Babe Ruth).
b_1515   "Name an MLB player with a 15-homer, 15-steal season (all time)." = Lahman Batting.csv (through 2020, stints summed)
          + MLB Stats API season hitting (data/mlb_recent.json, 2021 on).
Tiers and display names come from c_mlb_all (anyone who played in MLB)."""
import json, os, csv, collections, re, unicodedata
R = os.path.join(os.path.dirname(__file__), '..'); D = R + '/data/'; S = R + '/site/data/'
L = D + 'lahman/baseballdatabank-2021.2/core/'
key = lambda n: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower())
ALL = {}
for x in json.load(open(S + 'c_mlb_all.json')): ALL.setdefault(key(x[0]), list(x))
def ent(n): return list(ALL.get(key(n), (n, 4)))
people = {r['playerID']: (r['nameFirst'] + ' ' + r['nameLast']).strip() for r in csv.DictReader(open(L + 'People.csv'))}
# pitchers
out = {}
for v in json.load(open(D + 'mlb_bios.json')).values():
    if v[10] in ('P', 'TWP'): e = ent(v[0]); out.setdefault(e[0], e)
gp = collections.Counter()
for r in csv.DictReader(open(L + 'Pitching.csv')): gp[r['playerID']] += int(r['G'] or 0)
for pid, g in gp.items():
    if g >= 10 and pid in people: e = ent(people[pid]); out.setdefault(e[0], e)
pitch = sorted(out.values(), key=lambda x: (x[1], x[0]))
# 15/15
bat = collections.defaultdict(lambda: [0, 0])
for r in csv.DictReader(open(L + 'Batting.csv')):
    k = (r['playerID'], r['yearID']); bat[k][0] += int(r['HR'] or 0); bat[k][1] += int(r['SB'] or 0)
out = {}
for (pid, y), (hr, sb) in bat.items():
    if hr >= 15 and sb >= 15 and pid in people: e = ent(people[pid]); out.setdefault(e[0], e)
for k, rows in json.load(open(D + 'mlb_recent.json')).items():
    if not k.startswith('hitting'): continue
    for line in rows:
        f = line.split('|')
        if int(f[1]) >= 15 and int(f[2]) >= 15: e = ent(f[0]); out.setdefault(e[0], e)
f15 = sorted(out.values(), key=lambda x: (x[1], x[0]))
for nm, rows in (('b_pitch', pitch), ('b_1515', f15)):
    json.dump(rows, open(S + f'c_{nm}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(nm, len(rows), collections.Counter(r[1] for r in rows))
