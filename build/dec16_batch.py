"""Dec 16 prompt batch (Sarah): US Census region x NFL/NBA, last name ENDS with N (NFL/NBA), FBS bowl losers, sports
movies/docs (true story, football, basketball). Writes site/data/c_<id>.json + index.json entries, build/added.json
(d=101: swap-in only, so no day reshuffles) and build/sources.json.
Inputs: data/regions.json (build/regions.py), data/nfl_everyone.json, data/nba.json, data/cfb_wiki.json (build/wiki_cfb.py),
data/films_wiki.json (build/wiki_films.py). Tiers: the best tier the name already has on any prompt of the same sport,
else 4 (deep cut); NFL region tiers drop one step for a single season in that region (time spent there, Sarah Dec 15).
Run: python3 build/dec16_batch.py"""
import json, os, re, unicodedata, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S, B = (os.path.join(ROOT, p) + '/' for p in ('data', 'site/data', 'build'))
ix = json.load(open(S + 'index.json', encoding='utf-8'))
SP = {c['id']: c['s'] for c in ix['cats']}

def load(cid): return json.load(open(S + f'c_{cid}.json', encoding='utf-8'))
best = collections.defaultdict(dict)      # sport -> name -> [tier, aliases]
for c in ix['cats']:
    for e in load(c['id']):
        b = best[c['s']].setdefault(e[0], [9, []]); b[0] = min(b[0], e[1] if e[1] < 5 else 4)
        for a in e[2:]:
            if a not in b[1]: b[1].append(a)
def person(sport, n, bump=0):
    b = best[sport].get(n)
    t = b[0] if b and b[0] < 9 else 4
    return [n, min(4, t + bump)] + (b[1] if b else [])

SUFX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
def asc(s): return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
def last_letter(n):
    t = [w for w in re.sub(r'\(.*?\)', '', asc(n)).replace(',', ' ').split() if w]
    while len(t) > 1 and t[-1].lower().strip('.') in SUFX: t.pop()
    w = re.sub(r'[^A-Za-z]', '', t[-1]) if t else ''
    return w[-1].upper() if w else None

out = {}   # id -> (index entry, entries, source)
def put(cid, fam, label, q, hint, s, entries, src):
    seen, es = set(), []
    for e in entries:
        if e[0] in seen: continue
        seen.add(e[0]); es.append(e)
    es.sort(key=lambda e: (e[1], e[0]))
    out[cid] = (dict(id=cid, fam=fam, label=label, q=q, hint=hint, n=len(es), e=sum(1 for e in es if e[1] <= 1), s=s, d=101), es, src)

# 1) US Census regions
R = json.load(open(D + 'regions.json', encoding='utf-8'))
REG = [('ne', 'Northeast', 'a Northeast'), ('mw', 'Midwest', 'a Midwest'), ('s', 'South', 'a South'), ('w', 'West', 'a West')]
NFL_NOW = {'Northeast': 'Bills, Eagles, Giants, Jets, Patriots, Steelers', 'Midwest': 'Bears, Bengals, Browns, Chiefs, Colts, Lions, Packers, Vikings',
           'South': 'Buccaneers, Commanders, Cowboys, Dolphins, Falcons, Jaguars, Panthers, Ravens, Saints, Texans, Titans',
           'West': '49ers, Broncos, Cardinals, Chargers, Raiders, Rams, Seahawks'}
NBA_NOW = {'Northeast': '76ers, Celtics, Knicks, Nets', 'Midwest': 'Bucks, Bulls, Cavaliers, Pacers, Pistons, Timberwolves',
           'South': 'Grizzlies, Hawks, Heat, Hornets, Magic, Mavericks, Pelicans, Rockets, Spurs, Thunder, Wizards',
           'West': 'Clippers, Jazz, Kings, Lakers, Nuggets, Suns, Trail Blazers, Warriors'}
OLD = {'nfl': {'Northeast': 'Boston Patriots, Frankford Yellow Jackets', 'Midwest': 'St. Louis Rams and Cardinals, Canton Bulldogs',
               'South': 'Baltimore Colts, Houston Oilers', 'West': 'Oakland Raiders, San Diego Chargers, Phoenix Cardinals'},
       'nba': {'Northeast': 'Buffalo Braves, Philadelphia Warriors, Rochester Royals', 'Midwest': 'Minneapolis Lakers, St. Louis Hawks, Cincinnati Royals',
               'South': 'Baltimore Bullets, New Orleans Jazz, Washington Capitols', 'West': 'Seattle SuperSonics, San Diego Clippers, San Diego Rockets'}}
for sid, reg, art in REG:
    put(f'nfl_reg_{sid}', 'nfl_region', 'Region', f'Name an NFL player who played for {art} team (US Census regions, all time).',
        f'Census {reg}: {NFL_NOW[reg]}. Old teams count where they played back then ({OLD["nfl"][reg]}).', 'athletes',
        [person('football', n, 1 if k == 1 else 0) for n, k in R['nfl'][reg].items()],
        'nflverse rosters 1920-2012 + snap counts 2013 on, team code + season -> US Census region of the city it played in that season (build/regions.py -> data/regions.json; Sarah, Dec 16)')
    put(f'nba_reg_{sid}', 'nba_region', 'Region', f'Name an NBA player who played for {art} team (US Census regions, all time, no preseason).',
        f'Census {reg}: {NBA_NOW[reg]}. Old teams count where they played back then ({OLD["nba"][reg]}).', 'athletes',
        [person('basketball', n) for n in R['nba'][reg]],
        "NBA.com franchise player lists (data/nba.json fp) + Wikipedia era player categories for relocated franchises (Minneapolis Lakers players, Seattle SuperSonics players...) and defunct BAA/NBA teams, by US Census region (build/regions.py -> data/regions.json; Sarah, Dec 16)")

# 2) last name ends with N
nfl_all = json.load(open(D + 'nfl_everyone.json', encoding='utf-8'))['players']
NB = json.load(open(D + 'nba.json', encoding='utf-8'))
nba_all = [(f[0] + ' ' + f[1]).strip() for f in (l.split('|') for l in NB['pi'].split('\n')) if len(f) >= 11]
put('lin_nfl_n', 'lin_nfl', 'Name game', 'Name an NFL player whose last name ends with N (1920 to now).',
    'Last name only (Manning, Allen, Jackson). Jr. and III are ignored. Any NFL game since 1920 counts, playoffs too.', 'athletes',
    [person('football', n) for n in nfl_all if last_letter(n) == 'N'],
    'data/nfl_everyone.json (nflverse rosters 1920-2012 + snap counts 2013 on, every team; build/nfl_everyone.py), last word of the name, Jr./III dropped (Sarah, Dec 16)')
put('lin_nba_n', 'lin_nba', 'Name game', 'Name an NBA player whose last name ends with N (1946-47 to now, no preseason).',
    'Last name only (Jordan, Johnson, Brunson). Jr. and III are ignored.', 'athletes',
    [person('basketball', n) for n in nba_all if last_letter(n) == 'N'],
    'NBA.com player index (data/nba.json pi, every NBA player 1946-47 on), last word of the name, Jr./III dropped (Sarah, Dec 16)')

# 3) FBS programs that lost a bowl game
CW = json.load(open(D + 'cfb_wiki.json', encoding='utf-8'))
bw = {e[0]: e for e in load('cfb_bowlwin')}
lost = [k for k, v in CW['bowls'].items() if v[1] > 0] + [k for k, v in CW.get('bowls_former', {}).items() if v[1] > 0 and k not in CW['bowls']]
put('cfb_bowlloss', 'cfb_bowlloss', 'Bowl season', 'Name an FBS college football program that has lost an FBS bowl game (through the 2025-26 bowls).',
    "Any school with a major-college bowl loss while it was FBS. Lower-division bowls don't count.", 'mixed',
    [((bw[k][:1] + [min(bw[k][1], 4)] + bw[k][2:]) if k in bw else [k, 4]) + ([k.replace('–', '-')] if '–' in k else []) for k in lost],
    "Wikipedia 'List of NCAA Division I FBS football bowl records' losses column (build/wiki_cfb.py -> data/cfb_wiki.json; Sarah, Dec 16)")

# 4) movies and documentaries
F = json.load(open(D + 'films_wiki.json', encoding='utf-8'))
mv = {e[0].lower(): e for e in load('movies')}
def title(t):
    t = re.sub(r'\s*\((?:\d{4} )?(?:[A-Za-z ]+ )?(?:film|movie|documentary)\)$', '', t)
    return t
def films(group):
    es = []
    for cat, ts in F[group].items():
        for t in ts:
            if t.startswith(('List of', 'Lists of')): continue
            n = title(t)
            e = mv.get(n.lower())
            al = ([t] if t != n else []) + ([n[4:]] if n.startswith('The ') else []) + ([n.split(': ')[0]] if ': ' in n else [])
            es.append([n, e[1] if e else 4] + (e[2:] if e else []) + al)
    return es
put('film_true', 'film_true', 'Movie night', 'Name a sports movie or documentary based on a true story.',
    'Biopics, true-story movies and sports docs, any sport, any country (Rudy, Moneyball, 42, Hoop Dreams).', 'mixed',
    films('true'), "Wikipedia categories 'Sports films based on actual events', 'Biographical films about sportspeople', 'Documentary films about sports' + subcategories (build/wiki_films.py -> data/films_wiki.json; Sarah, Dec 16)")
put('film_fb', 'film_fb', 'Movie night', 'Name a football movie or documentary.',
    'American football, any level: NFL, college, high school (Remember the Titans, The Blind Side, Any Given Sunday).', 'mixed',
    films('football'), "Wikipedia categories 'American football films', 'Documentary films about American football', 'NFL Films' + subcategories (build/wiki_films.py; Sarah, Dec 16)")
put('film_bb', 'film_bb', 'Movie night', 'Name a basketball movie or documentary.',
    'Any level: NBA, college, high school, streetball (Space Jam, Hoosiers, Hoop Dreams, Uncut Gems).', 'mixed',
    films('basketball'), "Wikipedia categories 'Basketball films', 'Documentary films about basketball', 'Films about the NBA' + subcategories (build/wiki_films.py; Sarah, Dec 16)")

# 5) mascots: Wikipedia lists replace the hand list (same code as build/more.py); keeps the live prompt's id, question and gem
import sys; sys.path.insert(0, B); import mascots
HAND_M = mascots.old_hand(B + 'old_cats.json')
MASC = mascots.build(json.load(open(D + 'mascots_wiki.json', encoding='utf-8')), HAND_M)
for e in MASC:
    if e[0] == 'Willie' or 'World Cup Willie' in e[2:]: e[1] = 5   # the prompt's gem (build/gems.json: World Cup Willie)

# 6) NFL or NBA mascot (Sarah, Dec 16: "yes do NFL or NBA"), current and former, from the same Wikipedia lists
MW = json.load(open(D + 'mascots_wiki.json', encoding='utf-8'))
put('masc_nflnba', 'masc_nflnba', 'Mascots', 'Name an NFL or NBA mascot (current or former).',
    'Team mascots, costumed or live (Benny the Bull, Swoop, Thunder). Mini and sidekick mascots count.', 'mixed',
    mascots.build({'nfl': MW['nfl'], 'nba': MW['nba']}, HAND_M),
    "Wikipedia 'List of NFL mascots' + 'List of NBA mascots' (current and former tables; build/wiki_mascots.py -> data/mascots_wiki.json; Sarah, Dec 16)")

# 7) current U.S./Canada pro team that doesn't play basketball or football (Sarah, Dec 16), every league and level
PT = json.load(open(D + 'proteams_wiki.json', encoding='utf-8'))
known_t = {}
for cid in ('teams', 'minors', 'wteams'):
    for e in load(cid): known_t.setdefault(e[0], e)
def team_entry(n):
    e = known_t.get(n)
    w = n.split()
    STOP = {'City', 'City FC', 'United', 'United FC', 'Club', 'Golf Club', 'Racing', 'Motorsports', 'Curling Club', 'Lacrosse Club', 'Soccer Club', 'FC'}
    al = [x for x in (' '.join(w[1:]), ' '.join(w[2:]), w[-1]) if len(w) > 1 and len(x) >= 4 and x != n and x not in STOP and not x.endswith((' GC', ' SC'))]
    out = [n, min(e[1], 4) if e else 4] + [a for a in (e[2:] if e else []) if a not in STOP]
    for a in al:
        if a not in out[2:]: out.append(a)
    return out
put('team_other', 'team_other', 'Pro teams', "Name a current pro sports team in the U.S. or Canada that doesn't play basketball or football.",
    'Any level: MLB, minor league and independent baseball, NHL, AHL, ECHL, PWHL, MLS, NWSL, USL, lacrosse, rugby, cricket, softball, volleyball, ultimate, golf (TGL), racing teams...', 'mixed',
    [team_entry(n) for k, v in PT.items() if k.split('|')[0] not in ('Basketball', 'Football') for n in v],
    "Wikipedia 'List of professional sports teams in the United States and Canada', every sport except basketball and football, current teams only (build/wiki_proteams.py -> data/proteams_wiki.json; Sarah, Dec 16)")

# one gem (tier 5, "one in a krillion") per prompt: a one-season player on a long-gone team, or the deepest list entry
GEMS = {'nfl_reg_ne': 'Duke Osborn', 'nfl_reg_mw': 'Oke Carlson', 'nfl_reg_s': 'Austin Brunklacher', 'nfl_reg_w': 'Juddy Ash',
        'nba_reg_ne': 'Armand Cure', 'nba_reg_mw': 'Ben Schadler', 'nba_reg_s': 'Al Negratti', 'nba_reg_w': 'Bob Royer',
        'lin_nfl_n': 'Jimmy Manion', 'lin_nba_n': 'Chet Aubuchon', 'cfb_bowlloss': 'Charlotte', 'film_true': '0-41*',
        'film_fb': '$1,000 a Touchdown', 'film_bb': '250 Steps', 'masc_nflnba': 'Major Tuddy', 'team_other': 'Alpine Cowboys'}
for cid, g in GEMS.items():
    es = out[cid][1]
    for e in es:
        if e[1] == 5 and e[0] != g: e[1] = 4
        if e[0] == g: e[1] = 5
    assert any(e[0] == g for e in es), (cid, g)

if __name__ == '__main__':
    ids = set(out)
    ix['cats'] = [c for c in ix['cats'] if c['id'] not in ids] + [v[0] for v in out.values()]
    json.dump(ix, open(S + 'index.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    json.dump(MASC, open(S + 'c_mascot.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    for c in ix['cats']:
        if c['id'] == 'mascot': c['n'], c['e'] = len(MASC), sum(1 for e in MASC if e[1] <= 1)
    json.dump(ix, open(S + 'index.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    for cid, (_, es, _) in out.items():
        json.dump(es, open(S + f'c_{cid}.json', 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    for fn, upd in (('added.json', {k: 101 for k in out}), ('sources.json', {k: v[2] for k, v in out.items()} | {'mascot': "Wikipedia: List of NFL / NBA / NHL / Major League Baseball / WNBA / Nippon Professional Baseball / association football / college (US) mascots, List of Olympic mascots, List of FIFA World Cup official mascots + mascot categories (build/wiki_mascots.py -> data/mascots_wiki.json, build/mascots.py; Sarah, Dec 9/16)"}), ('gems.json', GEMS)):
        d = json.load(open(B + fn, encoding='utf-8')); d.update(upd)
        txt = json.dumps(d, ensure_ascii=(fn != 'sources.json'), indent={'added.json': 0, 'sources.json': 1}.get(fn, 2))
        open(B + fn, 'w', encoding='utf-8').write(txt + '\n')
    for k, v in out.items(): print(k, v[0]['n'], 'known', v[0]['e'])
