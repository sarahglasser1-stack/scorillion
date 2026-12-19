"""Wordplay-name questions (Sarah, Dec 18 night: "do all deeper and nicher"; riddle-style ones sport-specific only).
Players come from each sport's all-time list (NBA/MLB/NHL: site/data c_*_all.json; NFL: nflverse season rosters 1920-2026;
all sports: c_athletes). The word sets are spelled out in each question's hint, so every answer is checkable.
Sport-game questions: 70+ answers (so:1). All-sport questions: main game from day 78 (so earlier days don't reshuffle).
Usage: python3 build/wordplay.py ROSTER_DIR   (idempotent: wp_*)"""
import csv, json, os, re, sys, glob, hashlib, collections, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
DAY, MAIN_DAY, MIN, MAIN = 21, 21, 70, 100   # Sarah, Dec 18 8 PM: wordplay names in the main game too (100+), from Dec 25
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
def parts(n):
    n = re.sub(r',?\s+(Jr\.?|Sr\.?|II|III|IV)$', '', n.strip()); p = n.split()
    return (p[0], p[-1]) if len(p) >= 2 else (None, None)
W = {'color': ('a color', 'Black White Brown Green Gray Grey Blue Red Gold Silver Rose Pink Scarlet'.split()),
     'animal': ('an animal', 'Fox Wolf Wolfe Bird Bull Lamb Crow Hawk Swan Drake Fish Bear Buck Colt Hare Hogg Lion Mule Moose Parrot Peacock Pike Raven Robin Sparrow Steer Crane Finch Starling Bass Salmon Trout Bunting Hawks Mouse Badger Beaver Seal Herring Partridge Pigeon Wren Jay Lark Hogg Fowl Roach Stork Buffalo Bullock Bunny'.split()),
     'job': ('a job', 'Baker Carpenter Mason Cook Fisher Hunter Miller Taylor Smith Butler Carter Porter Turner Cooper Shepherd Farmer Gardner Weaver Sawyer Fowler Barber Archer Chandler Fletcher Thatcher Wright Bishop Knight Sheriff Mayor Judge Abbott Bowman Chapman Collier Draper Glover Hooper Mercer Painter Potter Sargent Slater Tanner Thacker Tucker Webster Wheeler Brewer Butcher Gunner Parson Plumber Sailor Skinner Steward'.split()),
     'body': ('a body part', 'Hand Hands Head Foot Arm Arms Bone Bones Back Chin Lip Lips Heel Shin Knee Toe Nail Nails Palm Brow Cheek Neck Hip Legg Legge Hart Heart Shoulders Bellie'.split())}
W['place'] = ('a U.S. city or state', '''Dallas Austin Houston Phoenix Denver Boston Orlando Charlotte Jackson Madison Lincoln Tyler Mobile Augusta Columbus Cleveland Raleigh Memphis Nashville Tampa Miami Atlanta Detroit Portland Salem Helena Dover Concord Trenton Richmond Frankfort Lansing Albany Springfield Montgomery Carson Reno Savannah Macon Durham Irving Garland Plano Arlington Laredo Abilene Waco Pueblo Aurora Tulsa Wichita Omaha Toledo Akron Dayton Flint Erie Reading Allentown Lowell Worcester Hartford Bristol Camden Newark Paterson Burlington Billings Bismarck Fargo Pierre Topeka Joplin Chandler Glendale Mesa Tempe Gilbert Fresno Sacramento Oakland Pasadena Burbank Anaheim Irvine Ontario Modesto Stockton Hayward Berkeley Clinton Washington Carolina Georgia Virginia Indiana Montana Dakota Nevada Kansas Texas Florida Tennessee Kentucky Alabama Arizona Missouri Oregon Vermont Maine Utah Idaho Wyoming Iowa Ohio Delaware York Houston Lafayette Monroe Jefferson Hamilton Franklin Marion Warren Logan Brooklyn Bronx Queens Hollywood Malibu Aspen Vail Sedona Tucson'''.split())
W['body'] = ('a body part', [w for w in W['body'][1] if w not in ('Hart', 'Heart', 'Legg', 'Legge', 'Bellie')])
import urllib.request
_pw = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?title=List_of_presidents_of_the_United_States&action=raw', headers={'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}), timeout=60).read().decode()
W['pres'] = ('a U.S. president\'s', sorted({b.strip().split()[-1] for a_, b in re.findall(r'\{\{\s*sortname\s*\|([^|}]+)\|([^|}]+)', _pw, re.I)}))   # Sarah, Dec 18: same name as someone famous (source: Wikipedia List of presidents)
def lst(i): return json.load(open(S + f'c_{i}.json'))
SP = {'nba': ('basketball', 'NBA', lst('nba_all')), 'mlb': ('baseball', 'MLB', lst('mlb_all')), 'nhl': ('hockey', 'NHL', lst('nhl_all'))}
nfl = {}
for f in glob.glob(os.path.join(sys.argv[1], 'roster_*.csv')):
    for x in csv.DictReader(open(f)):
        if x['full_name']: nfl.setdefault(key(x['full_name']), [x['full_name'], 4])
idx = json.load(open(S + 'index.json'))
for c in idx['cats']:
    if c['s'] == 'football' and not c['id'].startswith(('nm_', 'nx_', 'wp_', 'aw_')):
        try:
            for e in json.load(open(S + f"c_{c['id']}.json")):
                k = key(e[0])
                if k in nfl and e[1] < nfl[k][1]: nfl[k] = [nfl[k][0], e[1]]
        except Exception: pass
SP['nfl'] = ('football', 'NFL', list(nfl.values()))
SP['all'] = ('mixed', 'pro', lst('athletes'))
EX = {('nba', 'color'): 'Jaylen Brown', ('mlb', 'color'): 'Vida Blue', ('nfl', 'color'): 'Jim Brown', ('all', 'color'): 'Jim Brown', ('nhl', 'color'): 'Ryan Whitney',
      ('mlb', 'animal'): 'Mike Trout', ('nfl', 'animal'): 'CeeDee Lamb', ('all', 'animal'): 'Larry Bird', ('nba', 'animal'): 'Larry Bird',
      ('nba', 'job'): 'Derek Fisher', ('nba', 'place'): 'Reggie Jackson', ('nfl', 'place'): 'DeSean Jackson', ('mlb', 'place'): 'Reggie Jackson',  ('all', 'place'): 'Bo Jackson', ('all', 'body'): '', ('mlb', 'job'): 'Aaron Judge', ('nhl', 'job'): 'Bill Barber', ('nfl', 'job'): 'Emmitt Smith', ('all', 'job'): 'Emmitt Smith'}
EX.update({('nba', 'pres'): 'Magic Johnson', ('nfl', 'pres'): 'Lamar Jackson', ('mlb', 'pres'): 'Reggie Jackson', ('nhl', 'pres'): 'Doug Wilson', ('all', 'pres'): 'Magic Johnson'})
LF = {'nba': 'LeBron James', 'mlb': 'Hank Aaron', 'nhl': 'Duncan Keith', 'nfl': 'Aaron Donald'}
new = {}
def add(cid, s, q, hint, es, main):
    seen = {}
    for e in es: seen.setdefault(e[0], [e[0], min(e[1], 4)] + [a for a in e[2:] if isinstance(a, str)])
    es = sorted(seen.values(), key=lambda e: (e[1], e[0]))
    if len(es) < (MAIN if main else MIN): return
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == es[-1][1])[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    new[cid] = (s, q, hint, es, main)
for sp, (s, lg, L) in SP.items():
    who = 'an athlete from the NFL, NBA, MLB, NHL or WNBA' if sp == 'all' else f'an {lg} player'
    for code, (what, words) in W.items():
        ws = set(words)
        es = [e for e in L if parts(e[0])[1] in ws]
        ex = EX.get((sp, code)); like = f', like {ex}' if ex else ''
        qq = f'Name {who} who shares a last name with a U.S. president{like} (all time).' if code == 'pres' else f'Name {who} whose last name is {what}{like} (all time).'
        add(f'wp_{sp}_{code}', s, qq,
            f'Counts: {", ".join(sorted(ws))}.', es, len({e[0] for e in es}) >= MAIN)
    if sp != 'all':   # riddle-style, sport games only: last name is another player's first name
        firsts = collections.Counter(parts(e[0])[0] for e in L if parts(e[0])[0])
        es = [e for e in L if parts(e[0])[1] and firsts.get(parts(e[0])[1], 0) - (1 if parts(e[0])[0] == parts(e[0])[1] else 0) > 0]
        add(f'wp_{sp}_lastfirst', s, f'Name an {lg} player whose last name is another {lg} player\'s first name, like {LF[sp]} (all time).',
            f'Another {lg} player (any era) has that last name as his first name.', es, False)
print(len(new), {k: len(v[3]) for k, v in new.items()})
own = re.compile(r'^wp_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for fn in os.listdir(S):
    if fn.startswith('c_wp_'): os.remove(S + fn)
for cid, (s, q, hint, es, main) in new.items():
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    c = dict(id=cid, fam='wp_' + cid.split('_')[2], label='Name games', q=q, hint=hint, n=len(es), e=sum(1 for e in es if e[1] <= 1), s=s, d=MAIN_DAY if main else DAY)
    if not main: c.update(so=1, sd=DAY)
    idx['cats'].append(c); GEMS[cid] = es[[e[1] for e in es].index(5)][0]; ADDED[cid] = c['d']
    SJ[cid] = 'All-time player lists (NFL: nflverse rosters 1920-2026; NBA/MLB/NHL: c_*_all; all sports: c_athletes) filtered by the word set in the hint, build/wordplay.py'
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
for k in new: print(k, new[k][1])
