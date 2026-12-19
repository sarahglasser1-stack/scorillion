"""PLAY NBA: teammate-of-a-star and played-for-a-coach questions (Sarah, Dec 18 night). Source: every NBA team-season Wikipedia
article (data/nba_season_rosters.json via build/nba_season_pages.py: roster template + player-statistics table, so mid-season
trades count; coaches from the infobox and roster footer). Only seasons with a full player list (12+) count; a star with any
season missing a full list is skipped, so lists are never partial. Usage: python3 build/nba_mates.py CACHE_DIR"""
import json, os, re, sys, unicodedata, hashlib, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY, MIN = 21, 70
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
STARS = ['LeBron James', 'Kobe Bryant', 'Michael Jordan', "Shaquille O'Neal", 'Tim Duncan', 'Stephen Curry', 'Kevin Durant', 'Giannis Antetokounmpo',
         'Dirk Nowitzki', 'Kevin Garnett', 'Paul Pierce', 'Kareem Abdul-Jabbar', 'Magic Johnson', 'Larry Bird', 'Hakeem Olajuwon', 'Charles Barkley',
         'Karl Malone', 'John Stockton', 'Allen Iverson', 'Dwyane Wade', 'Chris Paul', 'Carmelo Anthony', 'James Harden', 'Russell Westbrook', 'Nikola Jokić',
         'Luka Dončić', 'Jayson Tatum', 'Kawhi Leonard', 'Damian Lillard', 'Vince Carter', 'Tracy McGrady', 'Patrick Ewing', 'Scottie Pippen', 'Dennis Rodman',
         'Steve Nash', 'Jason Kidd', 'Ray Allen', 'Dwight Howard', 'Anthony Davis', 'Kyrie Irving', 'Paul George', 'Jimmy Butler', 'Joel Embiid',
         'Isiah Thomas', 'Clyde Drexler', 'David Robinson', 'Gary Payton', 'Reggie Miller', 'Pau Gasol', 'Tony Parker', 'Manu Ginóbili', 'Draymond Green',
         'Klay Thompson', 'Devin Booker', 'Victor Wembanyama', 'Wilt Chamberlain', 'Bill Russell', 'Jerry West', 'Julius Erving', 'Moses Malone']
R = [o for o in json.load(open(D + 'nba_season_rosters.json')) if o['players']]
seen = set(); R = [o for o in R if not (o['page'] in seen or seen.add(o['page']))]
ALL = {key(e[0]): e for e in json.load(open(S + 'c_nba_all.json'))}
for e in list(ALL.values()):
    for a in e[2:]:
        if isinstance(a, str): ALL.setdefault(key(a), e)
def ent(n):
    e = ALL.get(key(n)); return [e[0], min(e[1], 4)] + [a for a in e[2:] if isinstance(a, str)] if e else None
def coaches(o):
    w = open(os.path.join(sys.argv[1], re.sub(r'[^\w.-]', '_', o['page']) + '.txt')).read()
    out = set()
    m = re.search(r'\|\s*coach\s*=([^\n]*)', w[:6000])   # the season infobox only (later tables name opponents' coaches)
    if m: out |= {re.sub(r'\s*\([^)]*\)$', '', x.split('|')[0]).strip() for x in re.findall(r'\[\[([^\]]+)\]\]', m.group(1))}
    return out
new = {}
for star in STARS:
    k = key(star); ss = [o for o in R if any(key(p) == k for p in o['players'])]
    if not ss: print('  none', star); continue
    if any(len({key(p) for p in o['players']}) < 12 for o in ss): print('  partial', star, [o['page'] for o in ss if len(o['players']) < 12][:3]); continue
    es = {}
    for o in ss:
        for p in o['players']:
            e = ent(p)
            if e and key(e[0]) != k: es[e[0]] = e
    if len(es) >= MIN: new['hx_mate_' + k] = (f'Name an NBA player who was a teammate of {star} (same team, same season, all time).', list(es.values()), 'hx_mate')
CO = collections.defaultdict(list)
for o in R:
    for c in coaches(o): CO[c].append(o)
for c, ss in CO.items():
    if len({o['season'] for o in ss}) < 6: continue
    if any(len({key(p) for p in o['players']}) < 12 for o in ss): continue
    es = {}
    for o in ss:
        for p in o['players']:
            e = ent(p)
            if e: es[e[0]] = e
    if len(es) >= MIN: new['hx_coach_' + key(c)] = (f'Name an NBA player who played for head coach {c} (any of his NBA teams, all time).', list(es.values()), 'hx_coachby')
print(len(new), collections.Counter(v[2] for v in new.values()))
own = re.compile(r'^hx_(mate|coach)_')
idx = json.load(open(S + 'index.json'))
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith('c_') and own.match(fn[2:]): os.remove(S + fn)
for cid, (q, es, fam) in new.items():
    es.sort(key=lambda e: (e[1], e[0])); deep = max(e[1] for e in es)
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == deep)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=fam, label='Teammates' if fam == 'hx_mate' else 'Coached by', q=q, hint='Same NBA team in the same season (regular season or playoffs).' if fam == 'hx_mate' else 'Any season on a team he was head coach of (interim stints count).',
                            n=len(es), e=sum(1 for e in es if e[1] <= 1), s='basketball', d=DAY, sd=DAY, so=1))
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = 'Wikipedia NBA team-season articles (roster + player statistics + coach), data/nba_season_rosters.json, build/nba_mates.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for cid in ['hx_mate_lebronjames', 'hx_coach_philjackson', 'hx_coach_greggpopovich']:
    if cid in new: print(cid, len(new[cid][1]), new[cid][0], sorted(e[0] for e in new[cid][1])[:10])
