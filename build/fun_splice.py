"""Fun batch questions (Sarah, Dec 18: "build all", "1 fun one per game"), spliced into site/data like build/womens.py.
Source: data/fun_wiki.json from build/fun_wiki.py (Wikipedia lists + Wikidata). League versions only keep people who are on
our own all-time player lists (NFL = data/nfl_everyone.json, NBA = c_nba_all, MLB = c_mlb_all, NHL = c_nhl_all).
Tiers: the best tier a name already has anywhere on the site, else its Wikidata sitelinks rank, split like build.py cutoffs().
The 100 ("1 in a scorillion", picked when the question is made, Sarah Dec 18) = the sleeper with the fewest sitelinks,
skipping names that also sit on another sport's lists (namesakes). Every question needs 100+ answers (MIN_N).
Usage: python3 build/fun_splice.py   (idempotent: drops and rewrites its own ids)"""
import json, os, re, collections, unicodedata, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data') + '/', os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21   # Dec 25: days through 20 (Dec 24) are locked
LETTERS = str.maketrans({'ø': 'o', 'æ': 'ae', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'þ': 'th', 'œ': 'oe', 'ı': 'i'})
def norm(s):
    s = unicodedata.normalize('NFD', (s or '').lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('ß', 'ss').replace('&', ' and ').translate(LETTERS)
    s = re.sub(r"['’`.]", '', s); s = re.sub(r'[^a-z0-9]+', ' ', s); s = re.sub(r'\b(the|jr|sr|iii|ii|iv)\b', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()
def key(s): return norm(s).replace(' ', '')
def clean(t): return re.sub(r'\s*\([^)]*\)\s*$', '', t).strip()

IDS = []   # filled by add(); every id this script owns
idx = json.load(open(S + 'index.json'))
tier, alias, sports = {}, collections.defaultdict(list), collections.defaultdict(set)
def see(e, s):
    k = key(e[0]); tier[k] = min(tier.get(k, 9), min(e[1], 4)); sports[k].add(s)
    for a in e[2:]:
        if isinstance(a, str) and a not in alias[k]: alias[k].append(a)
OWN = re.compile(r'^(fun_|fam_|two_|ret_|dance$|wheaties$|mascots$|leagues_x$|w_leagues$|n_family$|hn_family$|b_family$|k_family$|n_retired$|hn_retired$|b_retired$|k_retired$|n_two$|hn_two$|b_two$|hn_mascot$|hn_coach$|k_coach$|hn_teams$|hn_city$)')
for c in idx['cats']:
    if OWN.match(c['id']): continue
    p = S + f'c_{c["id"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p)): see(e, c.get('s'))
for f in idx['fams']:
    p = S + f'f_{f["fam"]}.json'
    if os.path.exists(p):
        for e in json.load(open(p))['p']: see(e, f.get('s'))
def names_of(cid):
    out = set()
    for e in json.load(open(S + f'c_{cid}.json')):
        out.add(key(e[0])); out.update(key(a) for a in e[2:] if isinstance(a, str))
    return out
LG = {'nfl': {key(n) for n in json.load(open(D + 'nfl_everyone.json'))['players']}, 'nba': names_of('nba_all'), 'mlb': names_of('mlb_all'), 'nhl': names_of('nhl_all')}
F = json.load(open(D + 'fun_wiki.json'))

def cut(n):
    c0 = min(10, max(3, round(1.2 * n ** .3))); c1 = min(c0 * 2, n)
    c2 = min(n, max(c1 + 6, round(2.2 * n ** .5))); c3 = min(n, max(c2 + 12, round(6 * n ** .5), c2 + round(.15 * n)))
    return c0, c1, c2, c3
new = {}
def add(cid, label, q, hint, rows, s, src, fam=None, person=True, gemskip=()):
    """rows: [(display name, sitelinks, title)]"""
    seen, rr = {}, []
    for n, sl, t in rows:
        k = key(n)
        if not k: continue
        if k in seen: seen[k][1] = max(seen[k][1], sl); continue
        seen[k] = [n, sl, t]; rr.append(seen[k])
    if len(rr) < (100 if s == 'mixed' else 70 if cid == 'hn_mascot' else 75): print(f'  skip {cid}: {len(rr)}'); return   # sport-only 75+ (Sarah, Dec 18), main 100; NBA mascots OK'd at 73
    rr.sort(key=lambda r: (tier.get(key(r[0]), 9) if person else 9, -r[1]))
    c = cut(len(rr)); es = []
    for i, (n, sl, t) in enumerate(rr):
        rank = 0 if i < c[0] else 1 if i < c[1] else 2 if i < c[2] else 3 if i < c[3] else 4
        tt = min(rank, tier.get(key(n), 9)) if person else rank
        es.append([n, tt] + [a for a in alias.get(key(n), []) if a != n])
    # the 100: deepest sleeper, fewest sitelinks, not a name another sport also has
    own = {'mixed': None}.get(s, s); deep = max(e[1] for e in es)
    cand = [(r[1], hashlib.md5((cid + r[0]).encode()).hexdigest(), r[0]) for r, e in zip(rr, es)
            if e[1] == deep and r[1] > 0 and (not person or not (sports.get(key(r[0]), set()) - {own, 'mixed', 'athletes', None}) or own is None)
            and r[0] not in gemskip]
    g = min(cand)[2] if cand else None
    if g:
        for e in es:
            if e[0] == g: e[1] = 5
    new[cid] = dict(label=label, q=q, hint=hint, es=es, s=s, src=src, fam=fam or cid, gem=g)
    print(f'{cid:12} {len(es):6}  100: {g}  | {q}')

def ppl(groups_or_rows):
    for x in groups_or_rows:
        if isinstance(x[0], list):
            for t, sl in x: yield clean(t), sl, t
        else: yield clean(x[0]), x[1], x[0]
def in_lg(rows, lg): return [r for r in rows if key(r[0]) in LG[lg]]
def fam_league(groups, lg):
    """people in a family group where 2+ members played in the league"""
    out = []
    for g in groups:
        hit = [(clean(t), sl, t) for t, sl in g if key(clean(t)) in LG[lg]]
        if len(hit) >= 2: out += hit
    return out
FP = [g for g, n in F['fam_pro']]
LGN = {'nfl': 'NFL', 'nba': 'NBA', 'mlb': 'MLB', 'nhl': 'NHL'}
PLAYED = {'nfl': 'Played in an NFL game.', 'nba': 'Played in an NBA game (regular season or playoffs, no preseason).',
          'mlb': 'Played in an MLB game.', 'nhl': 'Played in an NHL game.'}
SP = {'nfl': 'football', 'nba': 'basketball', 'mlb': 'baseball', 'nhl': 'hockey'}
PRE = {'nfl': 'n', 'nba': 'hn', 'mlb': 'b', 'nhl': 'k'}
SRC_FAM = 'Wikipedia: List of second-generation NFL/NBA/MLB players, List of family relations in American football / in the NHL, List of professional sports families (build/fun_wiki.py)'

# ---- family
allfam = list(ppl([g for k in ('fam_nfl', 'fam_nba', 'fam_mlb', 'fam_nhl') for g in F[k]] + FP))
add('fam_pro', 'Sports families', 'Name an athlete whose parent, child or sibling also played pro sports (all time).',
    'Any sport, any country. Dads, sons, daughters, brothers and sisters all count.', allfam, 'mixed', SRC_FAM, fam='family')
add('fam_x', 'Two-sport families', 'Name an athlete whose parent, child or sibling played a DIFFERENT sport (all time).',
    'Like Steven Adams (NBA) and his sister Valerie (shot put).', list(ppl([g for g, n in F['fam_pro'] if n >= 2])), 'mixed', SRC_FAM, fam='family')
for lg, ks in (('nfl', ['fam_nfl']), ('nba', ['fam_nba']), ('mlb', ['fam_mlb']), ('nhl', ['fam_nhl'])):
    add(f'{PRE[lg]}_family', f'{LGN[lg]} families', f'Name an {LGN[lg]} player whose dad, son, brother or other relative also played in {"MLB" if lg == "mlb" else "the " + LGN[lg]} (all time).',
        PLAYED[lg] + ' Both of them did.', fam_league([g for k in ks for g in F[k]] + FP, lg), SP[lg], SRC_FAM, fam='family')
# ---- two sports
# a line of the multi-sport list counts when its text names pro / national-team play in the other sport (fun_wiki.two_sport),
# or when Wikidata puts the person on pro or national teams of two different sports (Danny Ainge: Celtics + Blue Jays)
TS = F.get('two_sport_teams', {})
FOOT = {'American football', 'Canadian football'}
two = (list(ppl(F['two_sport'] + F['two_mlbnfl'])) + [r for r in ppl(F.get('two_sport_all', [])) if len(TS.get(r[2], ())) >= 2]
       + [r for r in ppl(F.get('two_wrestle', [])) if key(r[0]) in LG['nfl'] or FOOT & set(TS.get(r[2], ()))])
LGSPORT = {'nfl': 'American football', 'nba': 'basketball', 'mlb': 'baseball', 'nhl': 'ice hockey'}
MLBNFL = {r[2] for r in ppl(F['two_mlbnfl'])}
def two_lg(rows, lg):   # on the league's roster AND Wikidata teams show that sport: no namesakes (the NFL's Michael Jordan)
    return [r for r in in_lg(rows, lg) if r[2] in MLBNFL or LGSPORT[lg] in TS.get(r[2], ())]
SRC_TWO = 'Wikipedia: Olympians in two sports (Summer, Winter, both, medals), Australian rules/cricket, cricket/rugby, English cricket/football, NZ double internationals, football-code converts, MMA fighters with pro boxing records, gridiron players turned pro wrestlers (on an NFL roster), MLB+NFL players; List of multi-sport athletes only where Wikidata P54 shows pro/national teams in two sports (build/fun_wiki.py)'
add('two_sport', 'Two-sport athletes', 'Name an athlete who played two different sports at the pro or national-team level (all time).',
    'Bo Jackson, Deion Sanders, Michael Jordan (baseball counts).', two, 'mixed', SRC_TWO, fam='two_sport')
for lg in ('nfl', 'nba', 'mlb'):
    add(f'{PRE[lg]}_two', 'Two-sport athletes', f'Name an {LGN[lg]} player who also played another sport at the pro or national-team level (all time).',
        PLAYED[lg], two_lg(two, lg), SP[lg], SRC_TWO, fam='two_sport')
# ---- retired numbers
SRC_RET = 'Wikipedia: List of NFL / NBA / Major League Baseball / National Hockey League retired numbers (build/fun_wiki.py)'
allret = []
for lg in ('nfl', 'nba', 'mlb', 'nhl'):
    rows = in_lg(list(ppl(F['ret_' + lg])), lg); allret += rows
    add(f'{PRE[lg]}_retired', 'Retired numbers', f'Name a player whose jersey number was retired by an {LGN[lg]} team (all time).',
        'Retired by any team he played for. League-wide retirements like 42 (Jackie Robinson) and 99 (Gretzky) count.', rows, SP[lg], SRC_RET, fam='retired')
add('ret_any', 'Retired numbers', 'Name a player whose jersey number was retired by an NFL, NBA, MLB or NHL team (all time).',
    'Any team in the four leagues.', allret, 'mixed', SRC_RET, fam='retired')
# ---- TV + cereal box
add('dance', 'Dancing athletes', "Name an athlete who competed on Dancing with the Stars (US) or Strictly Come Dancing (UK) (all time).",
    'Any season. Olympians, NFL players, boxers, footballers...', list(ppl(F['dwts'] + F['strictly'])), 'mixed',
    'Wikipedia: List of Dancing with the Stars (American TV series) competitors + List of Strictly Come Dancing contestants, athletes only (build/fun_wiki.py)')
add('wheaties', 'Breakfast of Champions', 'Name an athlete who was on a Wheaties box (all time).',
    'Since 1934. Front, back or side of the box.', list(ppl(F['wheaties'])), 'mixed', 'Wikipedia: List of athletes on Wheaties boxes (build/fun_wiki.py)')
# ---- leagues
NFLNBAMLB = r'^(National Football League|National Basketball Association|Major League Baseball|American League|National League \(baseball\)|American Football Conference|National Football Conference)$'
add('leagues_x', 'Pro leagues', "Name a pro sports league that isn't the NFL, NBA or MLB (any sport, any country, all time).",
    'NHL, Premier League, WNBA, F1, PGA Tour all count. Acronyms work.',
    [(clean(t), sl, t) for t, sl in F['leagues'] if not re.match(NFLNBAMLB, t)], 'mixed',
    "Wikipedia: List of professional sports leagues + List of basketball leagues + List of association football competitions (1st/2nd-tier leagues) (build/fun_wiki.py)", person=False)
add('w_leagues', "Women's leagues", "Name a women's pro sports league (any sport, any country, all time).",
    'WNBA, NWSL, PWHL, LPGA, WTA... Acronyms work.', [(clean(t), sl, t) for t, sl in F['wleagues']], 'mixed',
    "Wikipedia: List of professional sports leagues (women's), List of basketball leagues, List of association football competitions (women's 1st tier) (build/fun_wiki.py)", person=False)
# ---- mascots: hand tiers kept for rarity only (answers come from the Wikipedia lists)
mt = {}
for e in json.load(open(S + 'c_mascot.json')):
    for n in [e[0]] + e[2:]: mt[key(n)] = e[1]
mrows = [(n, {'NFL': 30, 'NBA': 30, 'MLB': 30, 'NHL': 30}.get(s, 5) + (60 - 12 * mt[key(n)] if key(n) in mt else 0), n) for n, s in F['mascots']]
add('mascots', 'Mascots', 'Name a pro or college sports mascot (NFL, NBA, MLB, NHL or college, all time).',
    'Gritty counts. So does the Phillie Phanatic.', mrows, 'mixed',
    'Wikipedia: List of NFL / NBA / Major League Baseball / NHL mascots + List of college mascots in the United States (build/fun_wiki.py)', person=False)

# ---- PLAY NBA / MLB / NHL extras (Sarah, Dec 18: "head coaches, assistant coaches, mascots, city where a team or its g league plays,
# name of a g league"); sport-only, so the 75-answer floor applies
add('hn_mascot', 'Mascots', 'Name an NBA team mascot (current or former, all time).', 'Benny the Bull, Rocky, the Gorilla...',
    [r for r in mrows if dict(F['mascots']).get(r[0]) == 'NBA'], 'basketball', 'Wikipedia: List of NBA mascots (build/fun_wiki.py)', person=False)
CW = json.load(open(D + 'coaches_wiki.json')) if os.path.exists(D + 'coaches_wiki.json') else {}
for lg, cid, q, hint in (('nba', 'hn_coach', 'Name an NBA head coach (all time, interim coaches count).', 'Any franchise, any year. Player-coaches count.'),
                         ('nhl', 'k_coach', 'Name an NHL head coach (all time, interim coaches count).', 'Any franchise, any year.')):
    if lg in CW:
        add(cid, 'Coaches', q, hint, [(clean(n), sl, n) for n, sl, _ in CW[lg]], SP[lg],
            f'Wikipedia: List of <team> {"managers" if lg == "mlb" else "head coaches"} for every current {LGN[lg]} franchise, humans checked on Wikidata (build/coaches_wiki.py)', fam='coach_lg')
HP = json.load(open(D + 'hoops_places.json')) if os.path.exists(D + 'hoops_places.json') else {}
if HP:
    HW = {'NBA now': 80, 'NBA': 30, 'G League now': 12, 'G League': 3}   # rarity: today's NBA names are the easy ones
    add('hn_teams', 'Team names', 'Name an NBA or G League team, current or former (all time, old names count).',
        'Seattle SuperSonics, Washington Bullets, Sioux Falls Skyforce, Rochester Royals...',
        [(n, HW.get(lg, 5), n) for n, lg in HP['teams']], 'basketball',
        'Wikipedia: NBA G League (current + defunct teams), List of defunct NBA teams, NBA current teams + each franchise infobox history (build/hoops_places.py)', person=False)
    add('hn_city', 'Team cities', 'Name a city or area that has had an NBA or G League team (all time).',
        'Where the team played, e.g. Sheboygan, Sioux Falls, Seattle. Old cities count.',
        [(n, HW.get(lg, 5), n) for n, lg in HP['cities']], 'basketball',
        'Wikipedia: NBA G League (team cities), List of defunct NBA teams (cities), franchise histories (build/hoops_places.py)', person=False)

# ---- write
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json')))
for k in [k for k in GEMS if OWN.match(k)]: del GEMS[k]
idx['cats'] = [c for c in idx['cats'] if not OWN.match(c['id'])]
for f in os.listdir(S):
    m = re.match(r'c_(.+)\.json$', f)
    if m and OWN.match(m.group(1)) and m.group(1) not in new: os.remove(S + f)
SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
for k in [k for k in SJ if OWN.match(k)]: del SJ[k]
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for cid, x in new.items():
    json.dump(x['es'], open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam=x['fam'], label=x['label'], q=x['q'], hint=x['hint'], n=len(x['es']),
                            e=sum(1 for e in x['es'] if e[1] <= 1), s=x['s'], d=DAY, sd=DAY))
    if x['gem']: GEMS[cid] = x['gem']
    SJ[cid] = x['src']; ADDED[cid] = DAY
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(new), 'questions:', ' '.join(new))
