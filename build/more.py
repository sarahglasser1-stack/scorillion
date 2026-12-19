"""Batch prompts added after launch (Dec 2026): more non-team prompts so daily games don't repeat.

Everything here is built from the same official data build.py already reads, so answers
stay as current and fact-checked as the rest of the game. Called from build.py with its globals.
New prompt ids must also be listed in build/added.json with a future start day.
"""
import collections, csv, datetime, json, os, re, unicodedata


def add(g):
    Cat, CATS, FAMS, D, key = g['Cat'], g['CATS'], g['FAMS'], g['D'], g['key']
    new = []

    def cat(cid, label, q, hint, items, fam=None, warm=()):
        c = Cat(cid, label, q, hint, fam=fam)
        for n, t in items:
            c.add(n, t)
        for n in warm:
            if key(n) in c.e: c.e[key(n)][1] = 0
            elif os.environ.get('WARN_WARM'): print('  warm-up not an answer:', cid, n)
        new.append(c)
        return c

    # ---------- NBA / WNBA (NBA.com) ----------
    NB, htier, hrows = g.get('NB'), g.get('htier'), g.get('hrows', {})
    if NB:
        ST = NB['stat']
        def feat(sid):
            base = [n for lg in ('00', '10') for n in ST.get(sid + '_' + lg, '').split(';') if n]
            have = {key(n) for n in base}; HXN = g.get('HXN', {})   # + playoffs since 2002 and recent seasons (ESPN, hoops_extra.json)
            extra = [HXN.get(key(n), n) for n in sorted(g.get('HX', {}).get(sid, ()))]
            return [(n, htier(n)) for n in base + [n for n in extra if key(n) not in have]]
        hh = 'Regular season or playoffs. NBA since 1983-84, WNBA since 1997.'
        cat('h_p50', 'Big nights', 'Name an NBA or WNBA player who scored 50 in a game.', hh, feat('p50'), fam='h_p40',
            warm=['Kobe Bryant', 'Michael Jordan', 'LeBron James', 'Stephen Curry', 'James Harden', 'Damian Lillard', 'Devin Booker', 'Luka Doncic'])
        cat('h_s6', 'Pickpockets', 'Name an NBA or WNBA player with 6 steals in a game.', hh, feat('s6'))
        cat('h_p30r15', 'Bigs', 'Name an NBA or WNBA player with 30 points and 15 rebounds in a game.', hh, feat('p30r15'))
        cat('h_a12', 'Dimes', 'Name an NBA or WNBA player with a 12-assist game.', hh, feat('a12'), fam='h_a15')
        cat('h_t7', 'From deep', 'Name an NBA or WNBA player who made 7 threes in a game.', hh, feat('t7'), fam='h_t8')
        picks = []
        for line in NB['draft'].split('\n'):
            f = line.split('|')
            if len(f) >= 5 and f[2].isdigit() and f[3].isdigit(): picks.append((f[0], int(f[1]), int(f[2]), int(f[3])))
        # territorial picks (1949-65) were a team's first-round choice; Wikipedia "NBA territorial pick" (Sarah, Dec 13 preview: Wilt, Lucas, Bradley bricked)
        TERR = ['Ed Macauley', 'Vern Mikkelsen', 'Paul Arizin', 'Whitey Skoog', 'Bill Mlkvy', 'Ernie Beck', 'Walter Dukes', 'Larry Hennessy', 'Dick Garmaker',
                'Tom Gola', 'Tom Heinsohn', 'Guy Rodgers', 'Wilt Chamberlain', 'Bob Ferry', 'Oscar Robertson', 'Dave DeBusschere', 'Jerry Lucas', 'Tom Thacker',
                'Walt Hazzard', 'George Wilson', 'Bill Bradley', 'Bill Buntin', 'Gail Goodrich']
        cat('h_r1', 'NBA Draft', 'Name an NBA first-round draft pick.', 'Any year since 1947, whether or not they panned out.',
            [(n, htier(n)) for n, y, r, p in picks if r == 1] + [(n, htier(n)) for n in TERR], warm=['LeBron James', 'Kobe Bryant', 'Michael Jordan', 'Shaquille O\'Neal', 'Victor Wembanyama'])
        cat('h_top5', 'NBA Draft', 'Name a top-5 pick in the NBA draft.', 'Picks 1 through 5, any year since 1947.',
            [(n, htier(n)) for n, y, r, p in picks if r == 1 and p <= 5], fam='h_r1', warm=['LeBron James', 'Michael Jordan', 'Shaquille O\'Neal', 'Victor Wembanyama'])
        intl = []
        for line in NB['pi'].split('\n'):
            f = line.split('|')
            if len(f) >= 11 and f[4].strip() not in ('USA', '', 'None'):
                intl.append(((f[0] + ' ' + f[1]).strip(), htier((f[0] + ' ' + f[1]).strip())))
        # Sarah, Dec 9: every country. NBA.com lists one nationality, so foreign-born players it calls USA come from Wikipedia
        if os.path.exists(D + 'nba_born_abroad.json'):
            hk_ = {key(n): n for n in hrows if hrows[n]['lg'] == 'nba'}; have_ = {key(n) for n, _ in intl}
            for n in json.load(open(D + 'nba_born_abroad.json', encoding='utf-8'))['names']:
                if key(n) in hk_ and key(n) not in have_: intl.append((hk_[key(n)], htier(hk_[key(n)]))); have_.add(key(n))
        cat('h_intl', 'Global game', 'Name an NBA player from outside the U.S.', 'Country as NBA.com lists it.', intl,
            warm=['Dirk Nowitzki', 'Giannis Antetokounmpo', 'Nikola Jokic', 'Luka Doncic', 'Victor Wembanyama', 'Hakeem Olajuwon', 'Yao Ming', 'Steve Nash'])
        cat('h_15yr', 'Lifers', 'Name an NBA or WNBA player who played 15+ seasons.', 'Seasons in the league, any teams, any era.',
            [(n, htier(n)) for n, r in hrows.items() if r['yrs'] >= 15], fam='l_hoops')
        dec = collections.defaultdict(set)
        hsp = g.get('hspans') or {n: [(r['lg'], r['frm'], r.get('to', r['frm']))] for n, r in hrows.items()}
        for n, rs in hsp.items():
            for lg_, a, _b in rs:
                if lg_ == 'nba' and str(a).isdigit() and int(a) >= 1970: dec[str(a)[:3] + '0s'].add(n)
        # Sarah, Dec 9: say "played", not "debuted": anyone with a season (by start year) in the decade; the prompt set stays as it was
        # every row of a shared name counts (Patrick Ewing 1985-2001 and Patrick Ewing Jr. 2010)
        for n, rs in hsp.items():
            for lg_, a, b in rs:
                a, b = str(a), str(b)
                if lg_ == 'nba' and a.isdigit() and b.isdigit():
                    for y in range(int(a), int(b) + 1):
                        if str(y)[:3] + '0s' in dec: dec[str(y)[:3] + '0s'].add(n)
        FAMS.append(dict(fam='nba_decade', label='NBA by decade', q='Name an NBA player who played in the {v} (no preseason).', hint='Any season that started in that decade.',
                         people=g['hpeople'] | {n: htier(n) for s in dec.values() for n in s}, variants=dec, known=5))

    # ---------- NHL (NHL.com) ----------
    NR, npeople = g.get('NR'), g.get('npeople', {})
    if NR:
        sk = [f for f in NR if f[2] != 'G']; gl = [f for f in NR if f[2] == 'G']
        nt = lambda f: npeople.get(f[1], 4)
        hk = 'Regular season, 1917 to this week.'
        cat('k_d', 'Blue line', 'Name an NHL defenseman.', 'Anyone who played a game on defense, any era.', [(f[1], nt(f)) for f in sk if f[2] == 'D'],
            warm=['Bobby Orr', 'Nicklas Lidstrom', 'Cale Makar', 'Ray Bourque', 'Paul Coffey', 'Chris Pronger', 'Zdeno Chara', 'Quinn Hughes'])
        cat('k_g', 'Goalies', 'Name an NHL goalie.', 'Anyone who played a game in net, any era.', [(f[1], nt(f)) for f in gl],
            warm=['Patrick Roy', 'Martin Brodeur', 'Dominik Hasek', 'Henrik Lundqvist', 'Marc-Andre Fleury', 'Carey Price', 'Andrei Vasilevskiy'])
        cat('k_gp1000', 'Iron men', 'Name an NHL player who played 1,000 games.', hk, [(f[1], nt(f)) for f in NR if int(f[3] or 0) >= 1000],
            warm=['Wayne Gretzky', 'Gordie Howe', 'Jaromir Jagr', 'Sidney Crosby', 'Alex Ovechkin', 'Patrick Marleau', 'Joe Thornton'])
        cat('k_p500', 'Point getters', 'Name an NHL player with 500 career points.', hk, [(f[1], nt(f)) for f in sk if int(f[6] or 0) >= 500],
            warm=['Wayne Gretzky', 'Mario Lemieux', 'Sidney Crosby', 'Alex Ovechkin', 'Connor McDavid', 'Jaromir Jagr'])
        # Sarah, Dec 9: career prompts state their time span in the question
        cat('k_p300', 'Point getters', 'Name an NHL player with 300+ career points (regular season, 1917-18 to now).', hk,
            [(f[1], nt(f)) for f in sk if int(f[6] or 0) >= 300], fam='k_p500',
            warm=['Wayne Gretzky', 'Mario Lemieux', 'Sidney Crosby', 'Alex Ovechkin', 'Connor McDavid', 'Jaromir Jagr'])
        cat('k_gw200', 'Goalies', 'Name an NHL goalie with 200 career wins.', hk, [(f[1], nt(f)) for f in gl if int(f[4] or 0) >= 200], fam='k_g',
            warm=['Patrick Roy', 'Martin Brodeur', 'Marc-Andre Fleury', 'Henrik Lundqvist', 'Dominik Hasek'])
        dec = collections.defaultdict(set)
        for f in NR:
            y = f[7] if f[2] != 'G' else f[6]
            if y.isdigit() and int(y) >= 1970: dec[y[:3] + '0s'].add(f[1])
        for f in NR:   # played in the decade (first..last season), same prompt set
            a, b = (f[7], f[8]) if f[2] != 'G' else (f[6], f[7])
            if a.isdigit() and b.isdigit():
                for y in range(int(a), int(b) + 1):
                    if str(y)[:3] + '0s' in dec: dec[str(y)[:3] + '0s'].add(f[1])
        FAMS.append(dict(fam='nhl_decade', label='NHL by decade', q='Name an NHL player who played in the {v}.', hint='Any season that started in that decade.',
                         people=npeople, variants=dec, known=5))

    # ---------- Premier League (premierleague.com) ----------
    PR, ppeople = g.get('PR'), g.get('ppeople', {})
    if PR:
        pt = lambda f: ppeople.get(f[1], 3)
        rows = [f for f in PR if f[1] in ppeople]
        cat('s_g50', 'Premier League', 'Name a player with 50 Premier League goals.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[3] or 0) >= 50])
        cat('s_a300', 'Premier League', 'Name a player with 300 Premier League appearances.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[2] or 0) >= 300])
        cat('s_clubs4', 'Journeymen', 'Name a player who played for 4 or more Premier League clubs (1992-93 onwards).', 'Premier League appearances only, 1992-93 to today.',
            [(f[1], pt(f)) for f in rows if len([c for c in f[6].split(';') if c]) >= 4])
        dec = collections.defaultdict(set)
        for f in rows:
            if f[4].isdigit(): dec[f[4][:3] + '0s'].add(f[1])
        for f in rows:   # played in the decade (first..last season), same prompt set
            if f[4].isdigit() and f[5].isdigit():
                for y in range(int(f[4]), int(f[5]) + 1):
                    if str(y)[:3] + '0s' in dec: dec[str(y)[:3] + '0s'].add(f[1])
        FAMS.append(dict(fam='epl_decade', label='Premier League by decade', q='Name a player who played in the Premier League in the {v}.',
                         hint='Any Premier League season that started in that decade.', people=ppeople, variants=dec, known=5))

    # ---------- MLB (Lahman through 2021 + MLB Stats API 2022 to now) ----------
    bat, pit, P, mname, mtier, mpeople, REC = g['bat'], g['pit'], g['P'], g['mname'], g['mtier'], g['mpeople'], g.get('REC', {})
    # career totals per player (Lahman playerID), not per name: two pitchers named Jim Bagby (127 + 97 wins) are not one
    # 150-game winner (Sarah, Dec 9: no false answers). 2021+ rows only carry a name, so they join the one Lahman player of
    # that name who was active 2015-2020; any other name starts its own total.
    car = collections.defaultdict(collections.Counter); tier = {}; nm = {}; late = {}; recent = {}; pitchers = set()
    def rec_key(n, pitching):
        if not recent:
            for k in late:
                if late[k] >= 2015: recent.setdefault(key(nm[k]), []).append(k)
            recent[None] = []
        ids = recent.get(key(n), [])
        if len(ids) > 1: ids = [k for k in ids if (k in pitchers) == pitching]   # Will Smith the closer vs Will Smith the catcher
        return ids[0] if len(ids) == 1 else 'rec:' + key(n)
    for (pid, y), st in bat.items():
        if pid in P: k = pid; car[k].update({'H': st['H'], 'HR': st['HR'], 'RBI': st['RBI'], 'SB': st['SB'], '2B': st['2B']}); tier[k] = mtier(pid); nm[k] = mname(pid); late[k] = max(late.get(k, 0), int(y))
    for (pid, y), st in pit.items():
        if pid in P: k = pid; pitchers.add(pid); car[k].update({'W': st['W'], 'SO': st['SO'], 'SV': st['SV']}); tier[k] = mtier(pid); nm[k] = mname(pid); late[k] = max(late.get(k, 0), int(y))
    for yk, rows_ in REC.items():
        if int(yk[-4:]) < 2021: continue  # Lahman stops at 2020
        for line in rows_:
            f = line.split('|'); k = rec_key(f[0], not yk.startswith('hitting')); nm.setdefault(k, f[0]); tier.setdefault(k, mpeople.get(f[0], 3))
            if yk.startswith('hitting'): car[k].update({'HR': int(f[1]), 'SB': int(f[2]), 'H': int(f[3]), 'RBI': int(f[4]), '2B': int(f[7])})
            else: car[k].update({'SO': int(f[1]), 'W': int(f[2]), 'SV': int(f[3])})
    def career(stat, n):
        out = {}
        for k, c in car.items():
            if c[stat] >= n: out.setdefault(nm[k], tier[k])
        return list(out.items())
    # Sarah, Dec 18: build.py's 200-homer and 100-win lists only had Lahman (through 2020) plus a few hand-picked current
    # names, so George Springer, Francisco Lindor, Kevin Gausman... were missing. Same Lahman + MLB Stats API careers here.
    for _c in CATS:
        if _c.id in ('mlb_hr', 'mlb_wins'):
            for n, t in career('HR' if _c.id == 'mlb_hr' else 'W', 200 if _c.id == 'mlb_hr' else 100): _c.add(n, t)
    cat('b_csb50', 'Career milestones', 'Name an MLB player with 50 career stolen bases (all time).', 'Regular season, any era.', career('SB', 50),
        warm=['Rickey Henderson', 'Lou Brock', 'Ty Cobb', 'Ichiro Suzuki', 'Shohei Ohtani', 'Derek Jeter'])   # Sarah, Dec 16: career, not a single season
    cat('b_c2000h', 'Career milestones', 'Name an MLB player with 1,500 career hits.', 'Regular season, any era.', career('H', 1500),
        warm=['Pete Rose', 'Ty Cobb', 'Derek Jeter', 'Hank Aaron', 'Ichiro Suzuki', 'Albert Pujols', 'Miguel Cabrera'])
    cat('b_c300hr', 'Career milestones', 'Name an MLB player with 250 career home runs.', 'Regular season, any era.', career('HR', 250), fam='mlb_hr',
        warm=['Barry Bonds', 'Hank Aaron', 'Babe Ruth', 'Albert Pujols', 'Alex Rodriguez', 'Ken Griffey Jr.', 'David Ortiz'])
    cat('b_c1000rbi', 'Career milestones', 'Name an MLB player with 1,000 career RBIs.', 'Regular season, any era.', career('RBI', 1000),
        warm=['Hank Aaron', 'Babe Ruth', 'Albert Pujols', 'Alex Rodriguez', 'Lou Gehrig', 'David Ortiz'])
    cat('b_c2000k', 'Career milestones', 'Name an MLB pitcher with 2,000 career strikeouts.', 'Regular season, any era.', career('SO', 2000),
        warm=['Nolan Ryan', 'Randy Johnson', 'Roger Clemens', 'Clayton Kershaw', 'Justin Verlander', 'Max Scherzer'])
    cat('b_c150w', 'Career milestones', 'Name an MLB pitcher with 150 career wins.', 'Regular season, any era.', career('W', 150), fam='mlb_wins',
        warm=['Cy Young', 'Greg Maddux', 'Roger Clemens', 'Clayton Kershaw', 'Justin Verlander', 'Randy Johnson'])
    # season feats from the same season tables build.py uses
    rbat = g.get('rbat', {})
    def season(ok):
        out = [(mname(pid), mtier(pid)) for (pid, y), st in bat.items() if pid in P and ok(st)]
        out += [(n, mpeople.get(n, 3)) for n, ss in rbat.items() if any(ok(x) for x in ss)]
        return out
    cat('b_2020', 'Power and speed', 'Name an MLB player with a 20-homer, 20-steal season.', 'Same season, any era.', season(lambda b: b['HR'] >= 20 and b['SB'] >= 20),
        warm=['Barry Bonds', 'Shohei Ohtani', 'Ronald Acuna Jr.', 'Mike Trout', 'Alex Rodriguez', 'Bobby Witt Jr.'])
    cat('b_avg300', 'Big seasons', 'Name an MLB player who hit .300 in a season.', 'At least 400 at-bats. Any season, any era.',
        season(lambda b: b['AB'] >= 400 and b['H'] / b['AB'] >= .300), fam='b_avg320')

    # ---------- NFL (nflverse) ----------
    nfl, nfl_tier = g['nfl'], g['nfl_tier']
    NPOS = [('n_te', 'Tight ends', 'Name an NFL tight end.', {'TE'}, ['Travis Kelce', 'Rob Gronkowski', 'Tony Gonzalez', 'George Kittle', 'Shannon Sharpe']),
            ('n_lb', 'Linebackers', 'Name an NFL linebacker.', {'LB', 'OLB', 'ILB', 'MLB'}, ['Ray Lewis', 'Lawrence Taylor', 'Brian Urlacher', 'Micah Parsons', 'T.J. Watt']),
            ('n_db', 'Secondary', 'Name an NFL cornerback or safety.', {'CB', 'DB', 'S', 'SAF', 'FS', 'SS'}, ['Deion Sanders', 'Ed Reed', 'Troy Polamalu', 'Charles Woodson', 'Darrelle Revis']),
            ('n_dl', 'Trenches', 'Name an NFL defensive lineman.', {'DE', 'DT', 'NT', 'DL'}, ['Reggie White', 'J.J. Watt', 'Aaron Donald', 'Michael Strahan', 'Myles Garrett'])]
    NPOS_ALL = json.load(open(D + 'nfl_pos.json')) if os.path.exists(D + 'nfl_pos.json') else {}
    # Wikipedia position categories (build/wiki_nfl_pos.py, Dec 14): nflverse files most pre-2000 players under a coarse 'DB'/'DL',
    # so Kenny Easley never showed up as a safety. A player counts at a position when Wikipedia's category for it has his name
    # AND his nflverse position group fits (keeps namesakes from other positions out).
    NWP = json.load(open(D + 'nfl_wiki_pos.json', encoding='utf-8')) if os.path.exists(D + 'nfl_wiki_pos.json') else {}
    NWK = {p_: {key(re.sub(r'\s*\(.*?\)$', '', n_)) for n_ in v_} for p_, v_ in NWP.items() if p_ != 'no1'}
    _nc = collections.Counter(key(r['display_name']) for r in nfl)   # namesakes (two players or two articles, one name): skip
    _wc = collections.Counter(key(re.sub(r'\s*\(.*?\)$', '', n_)) for n_ in {t_ for p_, v_ in NWP.items() if p_ != 'no1' for t_ in v_})
    NWK = {p_: {k_ for k_ in v_ if _nc[k_] == 1 and _wc[k_] == 1} for p_, v_ in NWK.items()}
    WGRP = {'S': {'DB'}, 'CB': {'DB'}, 'LB': {'LB', 'DL'}, 'DE': {'DL', 'LB'}, 'DT': {'DL'}, 'TE': {'TE'}}
    def wpos(r, *ps_):
        return any(key(r['display_name']) in NWK.get(p_, ()) and r['position_group'] in WGRP[p_] for p_ in ps_)
    WPOS = {'n_te': ('TE',), 'n_lb': ('LB',), 'n_db': ('S', 'CB'), 'n_dl': ('DE', 'DT')}
    for cid, lab, q, ps, warm in NPOS:
        cat(cid, lab, q, 'Anyone who has suited up since 1974.', [(r['display_name'], nfl_tier(r)) for r in nfl if ps & ({r['position']} | set(NPOS_ALL.get(r['gsis_id'], []))) or wpos(r, *WPOS[cid])], fam='nfl_def', warm=warm)
    cat('n_undrafted', 'Undrafted', 'Name an NFL player who went undrafted (1974 onwards).', 'Made an NFL roster without being drafted, 1974 to now.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if not r['draft_round'] and r['rookie_season']],
        warm=['Kurt Warner', 'Tony Romo', 'Warren Moon', 'Wes Welker', 'Antonio Gates', 'Adam Vinatieri', 'James Harrison', 'Austin Ekeler'])
    cat('n_top5', 'NFL Draft', 'Name a top-5 pick in the NFL draft (1974 draft onwards).', 'Picks 1 through 5, 1974 to now.',
        # round 1 only: supplemental-draft picks carry a small draft_pick too (Cris Carter 1987 supp. rd 4, Ahmad Brooks).
        # + Wikipedia's first overall picks (Bo Jackson 1986: nflverse only has his 1987 round-7 pick)
        [(r['display_name'], nfl_tier(r)) for r in nfl if r['draft_round'] == '1' and r['draft_pick'].isdigit() and int(r['draft_pick']) <= 5]
        + [(n_, g['people'].get(n_, 1)) for y_, n_ in NWP.get('no1', []) if y_ >= 1974
           and not any(r['draft_year'] == str(y_) and r['draft_round'] == '1' and r['draft_pick'] == '1' for r in nfl)], fam='nfl_r1',   # only years nflverse lacks
        warm=['Peyton Manning', 'Andrew Luck', 'Joe Burrow', 'Myles Garrett', 'Calvin Johnson', 'Caleb Williams', 'Cam Ward'])
    # NFL first-round picks by position (family, so only one a game)
    r1 = collections.defaultdict(set); GRP = {'QB': 'quarterback', 'RB': 'running back', 'WR': 'wide receiver', 'TE': 'tight end', 'OT': 'offensive lineman', 'G': 'offensive lineman',
                                              'C': 'offensive lineman', 'OL': 'offensive lineman', 'DE': 'defensive lineman', 'DT': 'defensive lineman', 'NT': 'defensive lineman', 'DL': 'defensive lineman',
                                              'LB': 'linebacker', 'OLB': 'linebacker', 'ILB': 'linebacker', 'MLB': 'linebacker', 'CB': 'defensive back', 'DB': 'defensive back', 'S': 'defensive back',
                                              'SAF': 'defensive back', 'FS': 'defensive back'}
    for r in nfl:   # every position seasonal rosters list too: Myles Garrett, Brian Burns, Rashan Gary are LB in players.csv
        if r['draft_round'] == '1':
            for gp in {GRP.get(p) for p in [r['position']] + NPOS_ALL.get(r['gsis_id'], [])} - {None}: r1[gp].add(r['display_name'])
    FAMS.append(dict(fam='nfl_r1pos', label='NFL Draft', q='Name a {v} taken in the first round of the NFL draft.', hint='1974 draft to now.',
                     people=g['people'], variants=r1, min=150, known=5))

    # ---------- awards (Wikipedia lists) ----------
    AW = json.load(open(D + 'awards.json'))
    cat('mlb_roy', 'Rookies', 'Name an MLB Rookie of the Year (1947 onwards).', 'AL or NL, 1947 to now.', [(n, mpeople.get(n, 2)) for n in AW.get('mlbroy', [])],
        warm=['Jackie Robinson', 'Mike Trout', 'Aaron Judge', 'Derek Jeter', 'Ichiro Suzuki', 'Shohei Ohtani'])
    cat('nfl_roy', 'Rookies', 'Name an NFL Offensive or Defensive Rookie of the Year.', 'AP award, either side of the ball.',
        [(n, g['people'].get(n, 2)) for n in AW.get('oroy', []) + AW.get('droy', [])], warm=['Barry Sanders', 'Lawrence Taylor', 'Justin Herbert', 'Randy Moss'])

    # ---------- F1 (f1db) ----------
    fpath = D + 'f1/f1db-races-race-results.csv'
    if os.path.exists(fpath):
        dn = {r['id']: r['name'] for r in csv.DictReader(open(D + 'f1/f1db-drivers.csv'))}
        pod = collections.Counter(r['driverId'] for r in csv.DictReader(open(fpath)) if r['positionNumber'].isdigit() and int(r['positionNumber']) <= 3)
        cat('f1_pod', 'Formula 1', 'Name an F1 driver who finished on the podium (1950 onwards).', 'Top three in a World Championship Grand Prix, 1950 to now.',
            [(dn[d], 1 if c >= 50 else 2 if c >= 10 else 3 if c >= 3 else 4) for d, c in pod.items() if d in dn],
            warm=['Lewis Hamilton', 'Michael Schumacher', 'Max Verstappen', 'Ayrton Senna', 'Fernando Alonso'])

    # ================= batch 2 =================
    if NB: cat('h_ppg15', 'Scorers', 'Name an NBA player who averaged 12 points a game for his career.', 'Career regular-season scoring average, per Basketball Reference.',
        [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and r['ppg'] >= 12],
        warm=['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Kevin Durant', 'Stephen Curry', 'Allen Iverson'])
    if NR:
        cat('k_g300', 'Snipers', 'Name an NHL player with 300 career goals.', hk, [(f[1], nt(f)) for f in sk if int(f[4] or 0) >= 300],
            warm=['Wayne Gretzky', 'Alex Ovechkin', 'Gordie Howe', 'Mario Lemieux', 'Sidney Crosby', 'Brett Hull'])
        cat('k_a400', 'Playmakers', 'Name an NHL player with 400 career assists.', hk, [(f[1], nt(f)) for f in sk if int(f[5] or 0) >= 400], fam='k_p500',
            warm=['Wayne Gretzky', 'Sidney Crosby', 'Connor McDavid', 'Ron Francis', 'Joe Thornton'])
        cat('k_gw100', 'Goalies', 'Name an NHL goalie with 100 career wins.', hk, [(f[1], nt(f)) for f in gl if int(f[4] or 0) >= 100], fam='k_g',
            warm=['Patrick Roy', 'Martin Brodeur', 'Marc-Andre Fleury', 'Henrik Lundqvist', 'Dominik Hasek', 'Carey Price'])
        HH = json.load(open(D + 'hof_nhl.json'))
        cat('k_hof', 'Hall of Fame', 'Name a player in the Hockey Hall of Fame.', 'Inducted as a player, men or women.', [(n, min(npeople.get(n, 2), 2)) for n in HH],
            warm=['Wayne Gretzky', 'Mario Lemieux', 'Bobby Orr', 'Gordie Howe', 'Patrick Roy', 'Jaromir Jagr'])
    if PR:
        cat('s_g30', 'Premier League', 'Name a player with 30 Premier League goals.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[3] or 0) >= 30],
            warm=['Alan Shearer', 'Harry Kane', 'Wayne Rooney', 'Mohamed Salah', 'Thierry Henry', 'Erling Haaland'])
        cat('s_a200', 'Premier League', 'Name a player with 200 Premier League appearances.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[2] or 0) >= 200], fam='s_a300')
    cat('n_late', 'NFL Draft', 'Name an NFL player drafted in the sixth round or later (1974 draft onwards).', 'Rounds 6 to 12, 1974 draft to now.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if r['draft_round'].isdigit() and int(r['draft_round']) >= 6],
        warm=['Tom Brady', 'Brock Purdy', 'Richard Sherman', 'Antonio Brown', 'Terrell Davis', 'Julian Edelman', 'Shannon Sharpe'])
    cat('n_k', 'Special teams', 'Name an NFL kicker.', 'Anyone who kicked in an NFL game since 1974.', [(r['display_name'], nfl_tier(r)) for r in nfl if r['position'] == 'K'], fam='nfl_st',
        warm=['Justin Tucker', 'Adam Vinatieri', 'Harrison Butker', 'Brandon Aubrey', 'Sebastian Janikowski'])
    cat('n_p', 'Special teams', 'Name an NFL punter.', 'Anyone who punted in an NFL game since 1974.', [(r['display_name'], nfl_tier(r)) for r in nfl if r['position'] == 'P'], fam='nfl_st',
        warm=['Ray Guy', 'Pat McAfee', 'Shane Lechler', 'Johnny Hekker', 'Michael Dickson'])
    FH = json.load(open(D + 'hof_nfl.json'))
    cat('n_hof', 'Hall of Fame', 'Name a member of the Pro Football Hall of Fame.', 'Players, coaches and contributors, through the class of 2026.',
        [(n, min(g['people'].get(n, 2), 2)) for n in FH], warm=['Jerry Rice', 'Walter Payton', 'Peyton Manning', 'Lawrence Taylor', 'Jim Brown', 'Joe Montana'])
    # Baseball Hall of Fame: Lahman (through 2018) plus every class since (baseballhall.org)
    people_csv = {r['playerID']: (r['nameFirst'] + ' ' + r['nameLast']).strip() for r in csv.DictReader(open(g['L'] + 'People.csv'))}
    hof = [people_csv.get(r['playerID'], '') for r in csv.DictReader(open(g['L'] + 'HallOfFame.csv')) if r['inducted'] == 'Y']
    hof += ['Mariano Rivera', 'Roy Halladay', 'Edgar Martinez', 'Mike Mussina', 'Harold Baines', 'Lee Smith', 'Derek Jeter', 'Larry Walker', 'Ted Simmons', 'Marvin Miller',
            'David Ortiz', 'Gil Hodges', 'Jim Kaat', 'Minnie Minoso', 'Tony Oliva', "Buck O'Neil", 'Bud Fowler', 'Scott Rolen', 'Fred McGriff', 'Adrian Beltre', 'Todd Helton',
            'Joe Mauer', 'Jim Leyland', 'Ichiro Suzuki', 'CC Sabathia', 'Billy Wagner', 'Dick Allen', 'Dave Parker', 'Carlos Beltran', 'Andruw Jones', 'Jeff Kent']
    cat('b_hof', 'Hall of Fame', 'Name a member of the Baseball Hall of Fame.', 'Players, managers, executives and umpires, through the class of 2026.',
        [(n, min(mpeople.get(n, 2), 2)) for n in hof if n], warm=['Babe Ruth', 'Hank Aaron', 'Jackie Robinson', 'Derek Jeter', 'Willie Mays', 'Ken Griffey Jr.'])

    # families: draft classes, MLB seasons, NBA draft decades, more Olympic sports
    cls = collections.defaultdict(set)
    for r in nfl:
        # 1992 on: earlier classes have almost no one who played past 2000
        if r['draft_year'].isdigit() and int(r['draft_year']) >= 1992: cls[r['draft_year']].add(r['display_name'])
    # Sarah, Dec 8: name each class by its No. 1 pick ("the 2015 NFL draft (the Jameis Winston draft)"), and that pick doesn't count.
    # The game adds the name and drops the pick from game NO1_FROM on (site/index.html), so earlier days replay as played.
    # (value "Shown Name|answer name" where nflverse's display name differs)
    no1 = {r['draft_year']: {'Mike Vick': 'Michael Vick|Mike Vick'}.get(r['display_name'], r['display_name'])
           for r in nfl if r['draft_pick'] == '1' and r['draft_round'] == '1'}
    FAMS.append(dict(fam='nfl_class', label='NFL Draft', q='Name a player from the {v} NFL draft.', hint='Any round, any team.', people=g['people'], variants=cls, known=5, no1=no1))
    yrs = collections.defaultdict(set)
    for r in csv.DictReader(open(g['L'] + 'Appearances.csv')):
        # 1988 on: earlier seasons have almost no one who played past 2000
        if int(r['yearID']) >= 1988 and r['playerID'] in P: yrs[r['yearID']].add(mname(r['playerID']))
    yr_recent = json.load(open(D + 'mlb_years_recent.json')) if os.path.exists(D + 'mlb_years_recent.json') else {}
    yp = dict(mpeople)  # own copy, so other MLB families' files don't change
    for y, names in yr_recent.items():
        for n in names: yrs[y].add(n); yp.setdefault(n, 3)
    FAMS.append(dict(fam='mlbyr_season', label='MLB seasons', q='Name an MLB player who played in {v}.', hint='Any team, any role. One game counts.', people=yp, variants=yrs, known=5))
    if NB:
        dd = collections.defaultdict(set)
        for n, y, r, p in picks:
            if y >= 1980: dd[str(y)[:3] + '0s'].add(n)
        FAMS.append(dict(fam='nba_drdec', label='NBA Draft', q='Name a player drafted into the NBA in the {v}.', hint='Any round, any team.',
                         people=g['hpeople'] | {n: htier(n) for s in dd.values() for n in s}, variants=dd, known=5))
    bysport = g.get('bysport', {})
    for f in FAMS:
        if f['fam'] == 'oly_sport':
            for sp in ('Fencing', 'Judo', 'Weightlifting', 'Shooting', 'Archery', 'Taekwondo', 'Cross Country Skiing', 'Biathlon', 'Ski Jumping',
                       'Short Track Speed Skating', 'Snowboarding', 'Freestyle Skiing', 'Luge',
                       'Rowing', 'Canoeing', 'Sailing', 'Table Tennis', 'Badminton', 'Bobsleigh', 'Nordic Combined', 'Modern Pentathlon'):
                if sp in bysport: f['variants'][sp.lower()] = bysport[sp]

    # ================= batch 3 =================
    fl_key = g['fl_key']
    if NB:
        BH = json.load(open(D + 'hof_nba.json'))
        cat('h_hof', 'Hall of Fame', 'Name a player in the Basketball Hall of Fame (inducted as a player).', 'Inducted as a player at Springfield, men or women, through the class of 2026.',
            [(n, min(htier(n), 2)) for n in BH], warm=['Michael Jordan', 'Kobe Bryant', 'Magic Johnson', 'Larry Bird', 'Shaquille O\'Neal', 'Tim Duncan', 'Dirk Nowitzki'])
        nfr = collections.Counter()
        for team, names in NB['fp'].items():
            for x in {x for x in names.split(';') if x}: nfr[x] += 1
        # Sarah, Dec 16: easier step (5+), same franchise counting
        cat('h_fr5', 'Journeymen', 'Name an NBA player who played for 5 or more franchises (all time).', 'Relocated franchises count once (Sonics and Thunder are one).',
            [(n, htier(n)) for n, c in nfr.items() if c >= 5], warm=['Vince Carter', 'Dwight Howard', 'Chris Paul', 'Carmelo Anthony', 'Jeremy Lin', 'Kevin Durant'])
        cat('h_fr7', 'Journeymen', 'Name an NBA player who played for 7 or more franchises.', 'Relocated franchises count once (Sonics and Thunder are one).',
            [(n, htier(n)) for n, c in nfr.items() if c >= 7], warm=['Chucky Brown', 'Ish Smith', 'Joe Smith', 'Tony Massenburg', 'Jim Jackson', 'Kevin Ollie'])
        cat('h_p35', 'Big nights', 'Name an NBA or WNBA player who scored 35 in a game.', hh, feat('p35'), fam='h_p40',
            warm=['Kobe Bryant', 'Michael Jordan', 'LeBron James', 'Stephen Curry', 'Caitlin Clark', 'A\'ja Wilson'])
    if NR:
        FR = g['FR']
        cat('k_t6', 'Journeymen', 'Name an NHL player who played for 6 or more franchises.', 'Relocated franchises count once (Nordiques and Avalanche are one).',
            [(f[1], nt(f)) for f in NR if len({FR.get(t, t) for t in f[9].split(',') if t}) >= 6], warm=['Mike Sillinger', 'Jaromir Jagr', 'Mark Recchi', 'Mike Cammalleri'])
    def ht(r):
        try: return int(float(r['height']))
        except: return 0
    def wt(r):
        try: return int(float(r['weight']))
        except: return 0
    nh = 'Listed height and weight, anyone since 1974.'
    cat('n_w340', 'Big boys', 'Name an NFL player listed at 340 pounds or more.', nh, [(r['display_name'], nfl_tier(r)) for r in nfl if wt(r) >= 340],
        warm=['Vita Vea', 'Dexter Lawrence', 'Jordan Mailata', 'Trent Brown', 'Albert Haynesworth', 'Haloti Ngata', 'Jonathan Ogden', 'Ted Washington', 'Tony Siragusa', 'Mekhi Becton', 'Gilbert Brown', 'Orlando Brown'])
    cat('n_h78', 'Giants', 'Name an NFL player listed at 6-foot-6 or taller (1974 onwards).', nh, [(r['display_name'], nfl_tier(r)) for r in nfl if ht(r) >= 78],
        warm=['Calais Campbell', 'Rob Gronkowski', 'Josh Allen', 'Justin Herbert', 'J.J. Watt', 'Trent Brown', 'Jonathan Ogden', 'Joe Flacco'])   # Sarah, Dec 16: 6-6 instead of 6-8
    cat('n_h80', 'Giants', 'Name an NFL player listed at 6-foot-8 or taller.', nh, [(r['display_name'], nfl_tier(r)) for r in nfl if ht(r) >= 80],
        warm=['Calais Campbell', 'Jordan Mailata', 'Jonathan Ogden', 'Too Tall Jones', 'Harold Carmichael', 'Nate Solder', 'Alejandro Villanueva', 'Joe Alt', 'Trent Brown', 'Bryant McKinnie', 'Sebastian Vollmer'])
    cat('n_short', 'Small but mighty', 'Name an NFL player listed at 5-foot-8 or shorter.', nh, [(r['display_name'], nfl_tier(r)) for r in nfl if 0 < ht(r) <= 68],
        warm=['Darren Sproles', 'Maurice Jones-Drew', 'Barry Sanders', 'Doug Flutie', 'Tyreek Hill', 'Tarik Cohen', 'Dexter McCluster'])
    # Sarah, Dec 10: easier, fun NFL prompts (day 21+). Answers = nflverse players (1974 on); the extra lists are sourced too.
    cat('n_w180', 'Lightweights', 'Name an NFL player listed at 180 pounds or less (1974 onwards).', nh, [(r['display_name'], nfl_tier(r)) for r in nfl if 0 < wt(r) <= 180],
        warm=['DeSean Jackson', 'Antonio Brown', 'Marquise Brown', 'Xavier Worthy', 'Doug Flutie', 'T.Y. Hilton', 'Tyler Lockett', 'Tutu Atwell', 'Asante Samuel Jr.'])
    lastn = lambda r: re.sub(r'[^a-z]', '', (r['last_name'] or '').lower())
    PRES = {re.sub(r'[^a-z]', '', last.lower()) for first, last in json.load(open(os.path.join(D, 'us_presidents.json')))}   # Wikipedia list of presidents (build/wiki_presidents.py)
    cat('n_pres', 'Name game', 'Name an NFL player who shares a last name with a U.S. president (1974 onwards).', 'Last name only: Jackson, Johnson, Adams, Washington...',
        [(r['display_name'], nfl_tier(r)) for r in nfl if lastn(r) in PRES],
        warm=['Lamar Jackson', 'Justin Jefferson', 'Davante Adams', 'Bo Jackson', 'Chad Johnson', 'DeSean Jackson', 'Calvin Johnson'])
    # the 11 basic color terms of English (Berlin and Kay), both spellings of gray
    COLORS = {'black', 'white', 'red', 'green', 'yellow', 'blue', 'brown', 'orange', 'pink', 'purple', 'gray', 'grey'}
    cat('n_color', 'Name game', 'Name an NFL player whose last name is a color (black, white, red, green, yellow, blue, brown, orange, pink, purple or gray; 1974 onwards).',
        'Last name only, Grey or Gray both count.', [(r['display_name'], nfl_tier(r)) for r in nfl if lastn(r) in COLORS],
        warm=['Reggie White', 'A.J. Green', 'Antonio Brown', 'Jim Brown', 'Tim Brown', 'Marquise Brown', 'A.J. Brown', 'Roddy White'])
    def age_at(r, season, md):
        try: b = datetime.date.fromisoformat(r['birth_date'][:10]); s = datetime.date(int(season), *md)
        except Exception: return None
        return (s - b).days / 365.25
    # "played at 35": on a roster in a season that ended (Dec 31) with him 35 or older; "21 or younger": under 22 when his first season began (Sept 1)
    cat('n_age35', 'Old school', 'Name an NFL player who played at age 35 or older (1974 onwards).', 'Age by the end of his last season.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if r['last_season'] and (age_at(r, r['last_season'], (12, 31)) or 0) >= 35],
        warm=['Tom Brady', 'Drew Brees', 'Brett Favre', 'Peyton Manning', 'Aaron Rodgers', 'Travis Kelce', 'Jerry Rice', 'Adam Vinatieri', 'Larry Fitzgerald'])
    cat('n_age21', 'Young guns', 'Name an NFL player who played at age 21 or younger (1974 onwards).', 'Age when his first season began.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if r['rookie_season'] and 0 < (age_at(r, r['rookie_season'], (9, 1)) or 99) < 22],
        warm=[])

    # three or more World Cups: men 1930-2026, women 1991-2023
    wpl, wname, wtier, squads, wc_extra = g['wpl'], g['wname'], g['wtier'], g['squads'], g['wc_extra']
    pteams = collections.defaultdict(set)
    for r in squads: pteams[r['player_id']].add(r['team_name'])
    last = lambda pid: max(int(y) for y in wpl[pid]['list_tournaments'].replace(' ', '').split(',') if y.isdigit())
    idx = collections.defaultdict(set)
    for pid, r in wpl.items():
        for t in pteams[pid]: idx[(key(wname(r)), t)].add(pid); idx[(fl_key(wname(r)), t)].add(pid)
    WCSAME = {'roozbehcheshmi': 'Rouzbeh Cheshmi', 'shojakhalilzadeh': 'Shojae Khalilzadeh', 'willianpacho': 'William Pacho', 'kouitakura': 'Ko Itakura',
              'amirmurillo': 'Michael Amir Murillo', 'ericdavis': 'Erick Davis', 'lebohangramalepe': 'Lebogang Ramalepe'}
    tc = {pid: int(r['count_tournaments'] or 1) for pid, r in wpl.items()}
    for path in [D + 'wwc2023.tsv', D + 'wc2026.tsv']:
        for n, team, _ in wc_extra(path):
            n2 = WCSAME.get(key(n), n)
            cand = set()
            for tt in {team} | {t for t in g['TEAMFIX'] if g['TEAMFIX'][t] == team}:
                cand |= idx.get((key(n2), tt), set()) | idx.get((fl_key(n2), tt), set())
            if cand: tc[max(cand, key=last)] += 1
    cat('wc_3', 'World Cup', 'Name a player who went to 3 or more World Cups.', "Men's through 2026, women's through 2023. On the squad counts.",
        [(wname(wpl[p]), wtier(p)) for p, c in tc.items() if c >= 3], warm=['Lionel Messi', 'Cristiano Ronaldo', 'Marta', 'Christine Sinclair', 'Lothar Matthaus', 'Miroslav Klose', 'Megan Rapinoe'])

    # Olympics: deeper medal hauls (same athlete records as oly_3med / oly_2gold)
    for c in (g['multi_cat']('oly_5med', 'Olympic medal haul', 'Name an athlete with five or more career Olympic medals.', 'Any color, any sport, any Games. Team medals count.',
                             lambda d: d['medals'] >= 5, lambda d: 1 if d['medals'] >= 8 else 2 if d['medals'] >= 6 else 3),
              g['multi_cat']('oly_3gold', 'Repeat champions', 'Name an athlete who won gold at three or more Olympics.', 'Three different Games. Team golds count.',
                             lambda d: len(d['golds']) >= 3, lambda d: 1 if len(d['golds']) >= 4 else 2)):
        c.fam = {'oly_5med': 'oly_3med', 'oly_3gold': 'oly_2gold'}[c.id]; new.append(c)

    # F1: anyone who scored a championship point
    if os.path.exists(fpath):
        pts = collections.Counter()
        for r in csv.DictReader(open(fpath)):
            try: pts[r['driverId']] += float(r['points'] or 0)
            except ValueError: pass
        cat('f1_pts', 'Formula 1', 'Name an F1 driver who scored a championship point (1950 onwards).', 'Any points finish in a World Championship Grand Prix, 1950 to now.',
            [(dn[d], 1 if p >= 300 else 2 if p >= 50 else 3 if p >= 10 else 4) for d, p in pts.items() if p > 0 and d in dn], fam='f1_pod',
            warm=['Lewis Hamilton', 'Michael Schumacher', 'Max Verstappen', 'Ayrton Senna', 'Fernando Alonso', 'Charles Leclerc', 'Lando Norris'])

    # MLB: 30-steal seasons, 6+ franchises
    cat('b_sb30', 'Speed', 'Name an MLB player who stole 30 bases in a season.', 'Any season, any era.', season(lambda b: b['SB'] >= 30), fam='b_sb40',
        warm=['Rickey Henderson', 'Lou Brock', 'Ty Cobb', 'Ichiro Suzuki', 'Shohei Ohtani', 'Ronald Acuna Jr.', 'Elly De La Cruz'])
    franch, TEAMS = g['franch'], g['TEAMS']
    pfr = collections.defaultdict(set)
    for f, pids in TEAMS.items():
        for pid in pids: pfr[pid].add(f)
    strip = lambda n: re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', n, flags=re.I).strip()
    NICKN = {'matthew': 'matt', 'michael': 'mike', 'philip': 'phil', 'phillip': 'phil', 'thomas': 'tom', 'nathaniel': 'nate', 'daniel': 'dan', 'danny': 'dan',
             'zachary': 'zach', 'zack': 'zach', 'joshua': 'josh', 'christopher': 'chris', 'nicholas': 'nick', 'william': 'will', 'robert': 'rob', 'jonathan': 'jon',
             'joseph': 'joe', 'anthony': 'tony', 'benjamin': 'ben', 'samuel': 'sam', 'jacob': 'jake', 'alexander': 'alex', 'andrew': 'andy', 'jeffrey': 'jeff',
             'gregory': 'greg', 'timothy': 'tim', 'kenneth': 'ken', 'edward': 'ed', 'richard': 'rick', 'steven': 'steve', 'stephen': 'steve', 'patrick': 'pat', 'cameron': 'cam'}
    def canon(n):
        t = [w for w in g['norm'](strip(n)).split() if len(w) > 1]
        if not t: return ''
        return NICKN.get(t[0], t[0]) + t[-1]
    byname = collections.defaultdict(set); bycanon = collections.defaultdict(set)
    for pid in pfr:
        if pid in P: byname[key(strip(mname(pid)))].add(pid); bycanon[canon(mname(pid))].add(pid)
    NICKF = {'Angels': 'ANA', 'Diamondbacks': 'ARI', 'D-backs': 'ARI', 'Braves': 'ATL', 'Orioles': 'BAL', 'Red Sox': 'BOS', 'Cubs': 'CHC', 'White Sox': 'CHW', 'Reds': 'CIN', 'Guardians': 'CLE',
             'Rockies': 'COL', 'Tigers': 'DET', 'Marlins': 'FLA', 'Astros': 'HOU', 'Royals': 'KCR', 'Dodgers': 'LAD', 'Brewers': 'MIL', 'Twins': 'MIN', 'Mets': 'NYM',
             'Yankees': 'NYY', 'Athletics': 'OAK', 'Phillies': 'PHI', 'Pirates': 'PIT', 'Padres': 'SDP', 'Mariners': 'SEA', 'Giants': 'SFG', 'Cardinals': 'STL',
             'Rays': 'TBD', 'Rangers': 'TEX', 'Blue Jays': 'TOR', 'Nationals': 'WSN'}
    rfr = collections.defaultdict(set)
    for team, names in g['RT'].items():
        fr = next((v for k, v in NICKF.items() if team == k or team.endswith(' ' + k)), None)
        if not fr: raise SystemExit('MLB team not mapped: ' + team)
        for n in names: rfr[n].add(fr)
    lasty = collections.Counter()
    for (pid, y) in list(bat) + list(pit): lasty[pid] = max(lasty[pid], int(y))
    mj = {}  # name -> franchises
    ralt = {}  # Lahman id -> name MLB uses now (Matthew Joyce -> Matt Joyce)
    for n, frs in rfr.items():
        ids = byname.get(key(strip(n))) or bycanon.get(canon(n), set())
        if len(ids) > 1: ids = {pid for pid in ids if lasty.get(pid, 0) >= 2018}  # namesakes: credit whoever was active at the 2020/2021 seam
        if ids:
            for pid in ids:
                pfr[pid] |= frs
                if key(n) != key(mname(pid)): ralt.setdefault(pid, set()).add(n)
        else: mj[n] = frs
    out = [(mname(pid), mtier(pid)) for pid, s in pfr.items() if pid in P and len(s) >= 6] + [(n, mpeople.get(n, 3)) for n, s in mj.items() if len(s) >= 6]
    c6 = cat('b_fr6', 'Journeymen', 'Name an MLB player who played for 6 or more franchises.', 'Relocated franchises count once (Expos and Nationals are one).', out,
        warm=['Edwin Jackson', 'Octavio Dotel', 'Rich Hill', 'Rickey Henderson', 'Bartolo Colon', 'Mike Morgan', 'Matt Stairs'])
    for pid, alts in ralt.items():
        e = c6.e.get(key(mname(pid)))
        if e: e.extend(a for a in alts if a not in e)

    # 'motor' (hand list) holds NASCAR, IndyCar, sports cars, rally, Dakar, drag racing, touring cars, Formula E,
    # MotoGP, superbikes and motocross, so the prompt says that instead of "NASCAR, IndyCar or sports-car".
    # F1 drivers who also raced (and mostly won) elsewhere count too.
    for c in CATS:
        if c.id == 'motor':
            c.label = 'Racing'
            c.q = 'Name a racer from any series except Formula 1.'
            c.hint = 'NASCAR, IndyCar, Le Mans, rally, drag racing, MotoGP and more. Cars or bikes. F1 drivers count for their other series.'
            for n, t in [('Mario Andretti', 0), ('Juan Pablo Montoya', 1), ('Michael Andretti', 1), ('Takuma Sato', 2), ('Marcus Ericsson', 2), ('Alex Zanardi', 1),
                         ('Jacques Villeneuve', 2), ('Emerson Fittipaldi', 1), ('Danny Sullivan', 2), ('Jim Clark', 2), ('Eddie Cheever', 3), ('Sebastien Bourdais', 2),
                         ('Jacky Ickx', 2), ('Brendon Hartley', 3), ('Sebastien Buemi', 3), ('Fernando Alonso', 1), ('Justin Wilson', 3), ('Romain Grosjean', 2),
                         ('Alexander Rossi', 2), ('Felipe Nasr', 3), ('Jean-Eric Vergne', 3), ('Nelson Piquet Jr', 3), ('Mika Hakkinen', 2), ('Paul di Resta', 3),
                         ('Kamui Kobayashi', 3), ('Nigel Mansell', 1), ('Graham Hill', 2), ('Kimi Raikkonen', 1), ('Robert Kubica', 2), ('Stoffel Vandoorne', 3),
                         ('Pascal Wehrlein', 3), ('Jenson Button', 1), ('Kevin Magnussen', 2), ('Nico Hulkenberg', 2), ('Mark Webber', 2), ('Rubens Barrichello', 2),
                         ('Dan Gurney', 2), ('Bruce McLaren', 2), ('Phil Hill', 3), ('Travis Pastrana', 1)]:
                if key(n) not in c.e: c.add(n, t)

    # batch 4: every Olympics since 2014 (winter rosters are deep but have fewer household names)
    for f in FAMS:
        if f['fam'] == 'oly_games': f['known'] = 5
    # ================= batch 5 (from Dec 25) =================
    if NB:
        cat('h_r2', 'NBA Draft', 'Name an NBA second-round draft pick.', 'Any year, whether or not they made it.',
            [(n, htier(n)) for n, y, r, p in picks if r == 2], fam='h_r1',
            warm=['Nikola Jokic', 'Manu Ginobili', 'Draymond Green', 'Dennis Rodman', 'Marc Gasol', 'Isaiah Thomas', 'Khris Middleton', 'Jalen Brunson'])
    if NR:
        for cid, pos, lab, q, warm in [
                ('k_c', 'C', 'Centers', 'Name an NHL center.', ['Wayne Gretzky', 'Sidney Crosby', 'Connor McDavid', 'Mario Lemieux', 'Steve Yzerman', 'Auston Matthews', 'Nathan MacKinnon']),
                ('k_lw', 'L', 'Left wingers', 'Name an NHL left winger.', ['Alex Ovechkin', 'Bobby Hull', 'Luc Robitaille', 'Brad Marchand', 'Artemi Panarin', 'Kirill Kaprizov', 'Matthew Tkachuk']),
                ('k_rw', 'R', 'Right wingers', 'Name an NHL right winger.', ['Gordie Howe', 'Jaromir Jagr', 'Brett Hull', 'Mike Bossy', 'Patrick Kane', 'Nikita Kucherov', 'Mitch Marner'])]:
            cat(cid, lab, q, 'Position as NHL.com lists it, any era.', [(f[1], nt(f)) for f in NR if f[2] == pos], fam='nhl_fwd', warm=warm)
        cat('k_g200', 'Snipers', 'Name an NHL player with 200 career goals.', hk, [(f[1], nt(f)) for f in sk if int(f[4] or 0) >= 200], fam='k_g300',
            warm=['Wayne Gretzky', 'Alex Ovechkin', 'Sidney Crosby', 'Connor McDavid', 'Auston Matthews', 'Brett Hull', 'Teemu Selanne'])
        cat('k_d300', 'Blue line', 'Name an NHL defenseman with 300 career points.', hk, [(f[1], nt(f)) for f in sk if f[2] == 'D' and int(f[6] or 0) >= 300],
            warm=['Bobby Orr', 'Ray Bourque', 'Paul Coffey', 'Nicklas Lidstrom', 'Erik Karlsson', 'Cale Makar', 'Victor Hedman', 'Chris Chelios'])
        if os.path.exists(D + 'nhl_seasons.json'):
            ns = {k: set(v) for k, v in json.load(open(D + 'nhl_seasons.json')).items()}
            FAMS.append(dict(fam='nhl_season', label='NHL seasons', q='Name an NHL player who played in the {v} season.', hint='Regular season, any team. One game counts.',
                             people=npeople, variants=ns, known=5))
    # MLB by position: 100 games there through 2020 (Lahman), or MLB's listed position since 2021
    POSN = {'C': 'catcher', '1B': 'first baseman', '2B': 'second baseman', '3B': 'third baseman', 'SS': 'shortstop',
            'OF': 'outfielder', 'LF': 'outfielder', 'CF': 'outfielder', 'RF': 'outfielder'}
    pg = collections.Counter()
    for r in csv.DictReader(open(g['L'] + 'Fielding.csv')):
        if r['POS'] in POSN and r['playerID'] in P: pg[(r['playerID'], POSN[r['POS']])] += int(r['G'] or 0)
    mpos = collections.defaultdict(set); pp = dict(mpeople)
    for (pid, ps), n in pg.items():
        if n >= 100: mpos[ps].add(mname(pid)); pp.setdefault(mname(pid), mtier(pid))
    if os.path.exists(D + 'mlb_pos_recent.json'):
        for n, ps in json.load(open(D + 'mlb_pos_recent.json')).items():
            for x in ps:
                if x in POSN: mpos[POSN[x]].add(n); pp.setdefault(n, 3)
    # Negro leagues (MLB counts 1920-48 as major league since 2020; Lahman has none): Wikipedia team-player categories x
    # Wikipedia position categories (build/wiki_negro_pos.py, Dec 14). Josh Gibson, Biz Mackey, Louis Santop...
    if os.path.exists(D + 'negro_pos_wiki.json'):
        for ps, names in json.load(open(D + 'negro_pos_wiki.json', encoding='utf-8')).items():
            if ps not in mpos: continue
            for t_ in names:
                n = re.sub(r'\s*\([^)]*\)$', '', t_); mpos[ps].add(n); pp.setdefault(n, mpeople.get(n, 3))
    FAMS.append(dict(fam='mlb_pos', label='MLB positions', q='Name an MLB {v}.', hint='Played there regularly, any era.', people=pp, variants=mpos, known=5))
    # NFL draft by round
    rnd = collections.defaultdict(set); RN = {'2': 'second', '3': 'third', '4': 'fourth', '5': 'fifth'}
    for r in nfl:
        if r['draft_round'] in RN: rnd[RN[r['draft_round']]].add(r['display_name'])
    FAMS.append(dict(fam='nfl_round', label='NFL Draft', q='Name an NFL player drafted in the {v} round.', hint='1974 draft to now.', people=g['people'], variants=rnd, known=5))
    # MLB careers
    cat('b_c400d', 'Career milestones', 'Name an MLB player with 300 career doubles.', 'Regular season, any era.', career('2B', 300),
        warm=['Tris Speaker', 'Pete Rose', 'Stan Musial', 'Albert Pujols', 'Miguel Cabrera', 'David Ortiz', 'Freddie Freeman'])
    cat('b_c300sb', 'Career milestones', 'Name an MLB player with 200 career stolen bases.', 'Regular season, any era.', career('SB', 200),
        warm=['Rickey Henderson', 'Lou Brock', 'Ty Cobb', 'Tim Raines', 'Ichiro Suzuki', 'Jose Reyes', 'Barry Bonds'])
    cat('b_c100sv', 'Career milestones', 'Name an MLB pitcher with 75 career saves.', 'Regular season, any era.', career('SV', 75),
        warm=['Mariano Rivera', 'Trevor Hoffman', 'Lee Smith', 'Dennis Eckersley', 'Craig Kimbrel', 'Kenley Jansen', 'Billy Wagner'])
    cat('b_c1500k', 'Career milestones', 'Name an MLB pitcher with 1,000 career strikeouts.', 'Regular season, any era.', career('SO', 1000), fam='b_c2000k',
        warm=['Nolan Ryan', 'Randy Johnson', 'Clayton Kershaw', 'Justin Verlander', 'Max Scherzer', 'Gerrit Cole', 'Chris Sale'])
    # ================= batch 6 (from Dec 25): ejections, penalties, fines =================
    if os.path.exists(D + 'epl_red.json'):
        cat('s_red', 'Sent off', 'Name a player who was sent off in a Premier League match.', 'Any red card, 1992-93 to this week.',
            [(n, ppeople.get(n, 3)) for n, c in json.load(open(D + 'epl_red.json')).items() if c >= 1],
            warm=['Patrick Vieira', 'Roy Keane', 'Duncan Ferguson', 'Richard Dunne', 'Joey Barton', 'Wayne Rooney', 'Vinnie Jones', 'Lee Cattermole'])
    if NR and os.path.exists(D + 'nhl_pim.json'):
        pc = cat('k_pim1000', 'Sin bin', 'Name an NHL player with 1,000 career penalty minutes.', hk,
                 [(n, npeople.get(n, 3)) for n, m in json.load(open(D + 'nhl_pim.json')).items() if m >= 1000],
                 warm=['Dave Williams', 'Dale Hunter', 'Tie Domi', 'Marty McSorley', 'Bob Probert', 'Chris Chelios', 'Chris Pronger', 'Brendan Shanahan'])
        e = pc.e.get(key('Dave Williams'))
        if e and 'Tiger Williams' not in e: e.append('Tiger Williams')
    nk = {key(n): t for n, t in npeople.items()}
    if os.path.exists(D + 'susp_nhl.json'):
        cat('k_susp', 'Supplemental discipline', 'Name an NHL player who was suspended or fined.', 'Any league suspension or fine since the 2009-10 season.',
            [(n, nk[key(n)]) for n in json.load(open(D + 'susp_nhl.json'))['players'] if key(n) in nk], fam='k_pim1000',
            warm=['Tom Wilson', 'Brad Marchand', 'Raffi Torres', 'Matthew Tkachuk', 'Nazem Kadri', 'Evander Kane', 'Alex Ovechkin', 'Sidney Crosby'])
    mk = {key(n): t for n, t in mpeople.items()}
    if os.path.exists(D + 'susp_mlb_ped.json'):
        cat('b_ped', 'Suspended', 'Name an MLB player who was suspended for PEDs (2005 onwards).', "Under MLB's drug policy, 2005 to now. Big leaguers only.",
            [(n, mk.get(key(n), 3)) for n in json.load(open(D + 'susp_mlb_ped.json'))['players']],
            warm=['Alex Rodriguez', 'Ryan Braun', 'Manny Ramirez', 'Robinson Cano', 'Fernando Tatis Jr.', 'Rafael Palmeiro', 'Melky Cabrera', 'Nelson Cruz'])
    # ================= batch 7 (from Dec 25): NFL ladders, NFL penalties, coaches, NBA ladders =================
    people = g['people']; pkey = {key(n): n for n in people}
    def nflname(n):
        k = key(re.sub(r'\s+(Jr\.?|Sr\.?|II|III|IV|V)$', '', n))
        return pkey.get(key(n)) or pkey.get(k) or n
    nt7 = lambda n: people.get(n, 3)
    if os.path.exists(D + 'player_stats.csv'):
        gf = collections.defaultdict(set); seas = collections.defaultdict(lambda: [0, 0, 0, 0])
        for r in csv.DictReader(open(D + 'player_stats.csv')):
            n = r['player_display_name']; f = lambda k: float(r[k] or 0)
            ry, cy, py, ptd = f('rushing_yards'), f('receiving_yards'), f('passing_yards'), f('passing_tds')
            for sid, ok in (('rush100', ry >= 100), ('rush200', ry >= 200), ('rec100', cy >= 100), ('rec200', cy >= 200),
                            ('pass300', py >= 300), ('pass400', py >= 400), ('ptd4', ptd >= 4), ('ptd5', ptd >= 5)):
                if ok: gf[sid].add(n)   # playoff games count too (Sarah, Dec 8); season totals below stay regular season
            if r.get('season_type', 'REG') != 'REG': continue
            t = seas[(n, r['season'])]; t[0] += ry; t[1] += cy; t[2] += py; t[3] += f('receiving_tds')
        if os.path.exists(D + 'nfl_feats_recent.txt'):
            for line in open(D + 'nfl_feats_recent.txt').read().split('\n'):
                x = line.split('|')
                if len(x) == 4:
                    for sid in x[3].split(','): gf[sid].add(nflname(x[0]))
        if os.path.exists(D + 'nfl_season_recent.json'):
            for y, rows_ in json.load(open(D + 'nfl_season_recent.json')).items():
                for n, t in rows_.items(): seas[(nflname(n), y)] = t
        hg = 'Regular season or playoffs, 1999 to this week.'
        for sid, fam, lab, q, warm in [
                ('rush100', 'f_rush150', 'Ground game', 'Name an NFL player who ran for 100 yards in a game.', ['Derrick Henry', 'Adrian Peterson', 'Saquon Barkley', 'LaDainian Tomlinson', 'Christian McCaffrey']),
                ('rush200', 'f_rush150', 'Ground game', 'Name an NFL player who ran for 200 yards in a game.', ['Adrian Peterson', 'Derrick Henry', 'Jamal Lewis', 'Chris Johnson', 'Saquon Barkley']),
                ('rec100', 'f_rec150', 'Big plays', 'Name an NFL player with a 100-yard receiving game.', ['Jerry Rice', 'Randy Moss', 'Calvin Johnson', 'Justin Jefferson', "Ja'Marr Chase", 'Travis Kelce']),
                ('rec200', 'f_rec150', 'Big plays', 'Name an NFL player with a 200-yard receiving game.', ['Calvin Johnson', 'Julio Jones', 'Tyreek Hill', 'Justin Jefferson']),
                ('pass300', 'f_pass300', 'Air raid', 'Name an NFL quarterback who threw for 300 yards in a game.', ['Tom Brady', 'Peyton Manning', 'Drew Brees', 'Patrick Mahomes', 'Aaron Rodgers', 'Josh Allen']),
                ('pass400', 'f_pass300', 'Air raid', 'Name an NFL quarterback who threw for 400 yards in a game.', ['Drew Brees', 'Tom Brady', 'Peyton Manning', 'Patrick Mahomes', 'Matthew Stafford']),
                ('ptd4', 'f_ptd3', 'Air raid', 'Name an NFL quarterback who threw 4 TD passes in a game.', ['Tom Brady', 'Peyton Manning', 'Drew Brees', 'Patrick Mahomes', 'Aaron Rodgers', 'Lamar Jackson']),
                ('ptd5', 'f_ptd3', 'Air raid', 'Name an NFL quarterback who threw 5 TD passes in a game.', ['Tom Brady', 'Peyton Manning', 'Drew Brees', 'Patrick Mahomes', 'Aaron Rodgers'])]:
            cat('f_' + sid, lab, q, hg, [(n, nt7(n)) for n in gf[sid]], fam=fam, warm=warm)
        hs = 'Regular season, 1999 to now.'
        for cid, i, n0, lab, q, warm in [
                ('f_s1000r', 0, 1000, 'Workhorses', 'Name an NFL player with a 1,000-yard rushing season (1999 onwards).', ['Derrick Henry', 'Adrian Peterson', 'LaDainian Tomlinson', 'Saquon Barkley', 'Frank Gore']),
                ('f_s1000c', 1, 1000, 'Go-to guys', 'Name an NFL player with a 1,000-yard receiving season (1999 onwards).', ['Randy Moss', 'Calvin Johnson', 'Justin Jefferson', 'Travis Kelce', 'Tyreek Hill', 'Davante Adams']),
                ('f_s4000p', 2, 4000, 'Gunslingers', 'Name an NFL quarterback with a 4,000-yard passing season.', ['Tom Brady', 'Peyton Manning', 'Drew Brees', 'Patrick Mahomes', 'Joe Burrow', 'Josh Allen'])]:
            cat(cid, lab, q, hs, [(n, nt7(n)) for (n, y), t in seas.items() if t[i] >= n0], warm=warm)
    # NFL penalties (nflverse play-by-play: the flagged player on every accepted or declined flag)
    if os.path.exists(D + 'nfl_pen.json'):
        gs = {r['gsis_id']: r['display_name'] for r in nfl if r.get('gsis_id')}
        tot = collections.defaultdict(set)
        for y, v in json.load(open(D + 'nfl_pen.json')).items():
            for t, c in v.items():
                for pid in c:
                    if pid in gs: tot[t].add(gs[pid])
        hp_ = 'Flagged in a game, 1999 to this week.'
        for cid, types, lab, q, warm in [
                ('f_pen_rtp', ['Roughing the Passer'], 'Flags', 'Name an NFL player flagged for roughing the passer.', ['Joey Bosa', 'J.J. Watt', 'Von Miller', 'Myles Garrett', 'Aaron Donald', 'Ndamukong Suh']),
                ('f_pen_ur', ['Unnecessary Roughness'], 'Flags', 'Name an NFL player flagged for unnecessary roughness.', ['Vontaze Burfict', 'Ndamukong Suh', 'Richard Sherman', 'James Harrison', 'Jalen Ramsey']),
                ('f_pen_pi', ['Defensive Pass Interference'], 'Flags', 'Name an NFL player flagged for pass interference on defense.', ['Darrelle Revis', 'Richard Sherman', 'Stephon Gilmore', 'Jalen Ramsey', 'Charles Woodson']),
                ('f_pen_taunt', ['Taunting'], 'Flags', 'Name an NFL player flagged for taunting.', ['DK Metcalf', 'Jarvis Landry', 'Odell Beckham Jr.', 'Terrell Owens', 'Chad Johnson']),
                ('f_pen_fm', ['Face Mask', 'Face Mask (15 Yards)'], 'Flags', 'Name an NFL player flagged for a face mask.', ['Aaron Donald', 'J.J. Watt', 'Ray Lewis', 'Derrick Henry'])]:
            cat(cid, lab, q, hp_, [(n, nt7(n)) for t in types for n in tot.get(t, ())], fam='f_pen', warm=warm)
    # leadership: NFL head coaches (Wikipedia list), MLB managers (Lahman through 2020 + current list)
    if os.path.exists(D + 'nfl_coaches.json'):
        cat('n_coach', 'Head coaches', 'Name an NFL head coach (all time, interim coaches count).', 'Any era, interim coaches count.',
            [(n, min(people.get(n, 2), 2)) for n in json.load(open(D + 'nfl_coaches.json'))['coaches']],
            warm=['Bill Belichick', 'Andy Reid', 'Vince Lombardi', 'Don Shula', 'Sean McVay', 'Mike Tomlin', 'John Madden', 'Bill Parcells', 'Pete Carroll'])
    if os.path.exists(D + 'nfl_game_coaches.json'):   # Sarah, Dec 17: NFL head coach this decade (coached a game 2020-2026)
        gc = json.load(open(D + 'nfl_game_coaches.json'))['coaches']
        cat('n_coach20', 'Head coaches', 'Name an NFL head coach who coached a game in the 2020s (2020-2026, interim coaches count).', 'Regular season or playoffs, nflverse game data.',
            [(n, min(people.get(n, 2), 2)) for n, ys in gc.items() if max(ys) >= 2020], warm=['Andy Reid', 'Bill Belichick', 'Sean McVay', 'Mike Tomlin', 'Kyle Shanahan', 'John Harbaugh', 'Dan Campbell'])
    mg = {mname(r['playerID']) for r in csv.DictReader(open(g['L'] + 'Managers.csv')) if r['playerID'] in P}
    if os.path.exists(D + 'mlb_managers_recent.json'): mg |= set(json.load(open(D + 'mlb_managers_recent.json'))['managers'])
    cat('b_mgr', 'Managers', 'Name an MLB manager.', 'Any era, interim managers count.', [(n, min(mpeople.get(n, 2), 2)) for n in mg],
        warm=['Joe Torre', 'Tony La Russa', 'Bobby Cox', 'Dave Roberts', 'Terry Francona', 'Aaron Boone', 'Casey Stengel', 'Connie Mack'])
    # NBA career scoring ladder (same NBA.com averages as h_ppg15)
    if NB:
        # Sarah, Dec 16: a real 15 ppg (h_ppg15 was lowered to 12)
        cat('h_ppg15r', 'Scorers', 'Name an NBA player who averaged 15 points a game for his career (all time).', 'Career regular-season scoring average, per Basketball Reference.',
            [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and r['ppg'] >= 15], fam='h_ppg15', warm=['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Allen Iverson'])
        # Sarah, Dec 16: current NBA players at 250+ lbs (ESPN rosters, build/espn_nba_weights.py)
        if os.path.exists(D + 'nba_weights_espn.json'):
            wts = json.load(open(D + 'nba_weights_espn.json'))
            cat('hn_w250', 'Big men', 'Name a current NBA player listed at 250 pounds or more (2026-27 rosters).', 'Listed weight on current NBA rosters (ESPN).',
                [(n, htier(n)) for n, w in wts.items() if w >= 250], warm=['Nikola Jokic', 'Joel Embiid', 'Zion Williamson', 'LeBron James', 'Anthony Davis', 'Bam Adebayo'])
            # Sarah, Dec 18: 250+ had only 65 answers (100 is the floor); 200+ plays Dec 19 at Q6
            cat('hn_w200', 'Big men', 'Name a current NBA player listed at 200 pounds or more (2026-27 rosters).', 'Listed weight on current NBA rosters (ESPN).',
                [(n, htier(n)) for n, w in wts.items() if w >= 200], fam='hn_w250', warm=['Nikola Jokic', 'Joel Embiid', 'Zion Williamson', 'LeBron James', 'Anthony Davis', 'Giannis Antetokounmpo'])
        for cid, x, warm in [('h_ppg10', 10, ['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Tim Duncan']),
                             ('h_ppg20', 20, ['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Kevin Durant', 'Allen Iverson', 'Luka Doncic'])]:
            cat(cid, 'Scorers', f'Name an NBA player who averaged {x} points a game for his career.', 'Career regular-season scoring average, per Basketball Reference.',
                [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and r['ppg'] >= x], fam='h_ppg15', warm=warm)
        # NBA technicals, flagrants, ejections (ESPN play-by-play)
        if os.path.exists(D + 'nba_disc.json'):
            dk = collections.defaultdict(set)
            for y, v in json.load(open(D + 'nba_disc.json')).items():
                for k in ('tech', 'flag', 'eject'):
                    if k == 'eject' and int(y) < 2020: continue  # ESPN logs ejections as plays only from 2020-21 on
                    for n in v.get(k, {}): dk[k].add(n)
            y0 = min(json.load(open(D + 'nba_disc.json')))
            hd = f'NBA games since {y0}-{str(int(y0) + 1)[2:]}, playoffs included.'
            for cid, k, lab, q, warm in [('h_tech', 'tech', 'Technicals', 'Name an NBA player who got a technical foul.', ['Rasheed Wallace', 'Draymond Green', 'Russell Westbrook', 'Dwight Howard', 'Kevin Durant', 'DeMarcus Cousins']),
                                         ('h_flag', 'flag', 'Flagrants', 'Name an NBA player called for a flagrant foul.', ['Draymond Green', 'Metta World Peace', 'Dillon Brooks', 'Marcus Smart', 'Zaza Pachulia']),
                                         ('h_eject', 'eject', 'Tossed', 'Name an NBA player who was ejected from a game since 2020.', ['Draymond Green', 'Dillon Brooks', 'Jayson Tatum', 'Donovan Mitchell', 'Russell Westbrook'])]:
                cat(cid, lab, q, 'NBA games since 2020-21, playoffs included.' if k == 'eject' else hd, [(n, htier(n)) for n in dk[k]], fam='h_disc', warm=warm)
    # basketball by college: only the blue bloods (Sarah: biggest teams only), 80+ answers like team prompts
    BLUE = ['Duke', 'Kentucky', 'North Carolina', 'Kansas', 'UCLA', 'UConn', 'Michigan State', 'Arizona', 'Syracuse', 'Indiana', 'Louisville', 'Villanova']
    for f in FAMS:
        if f['fam'] == 'hoops_college':
            # Dec 8: basketball gets 2 slots a game from Dec 25, so the rest of the big programs (45+ pros) join from day 21
            BLUE2 = BLUE + ['Tennessee', 'Notre Dame', 'Michigan', 'Ohio State', 'Maryland', 'Stanford', 'LSU', 'Georgetown', 'Texas', 'Baylor', 'South Carolina', 'Purdue', 'Illinois', 'Oregon']
            f['variants'] = {k: v for k, v in f['variants'].items() if k in BLUE2}; f['min'] = 45; f['known'] = 1
    if NB:
        for f in FAMS:
            if f['fam'] == 'nba_draftteam':
                f['variants'] = {k: v for k, v in f['variants'].items() if k in ('Lakers', 'Celtics', 'Knicks', 'Bulls', 'Warriors', '76ers', 'Spurs', 'Cavaliers')}; f['known'] = 3
        cat('h_10yr', 'Lifers', 'Name an NBA player who played 10+ seasons.', 'Seasons in the league, any teams, any era.',
            [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and r['yrs'] >= 10], fam='l_hoops',
            warm=['LeBron James', 'Kobe Bryant', 'Tim Duncan', 'Dirk Nowitzki', 'Vince Carter', 'Chris Paul', 'Stephen Curry'])
        cat('h_top10', 'NBA Draft', 'Name a top-10 pick in the NBA draft.', 'Picks 1 through 10, any year since 1947.',
            [(n, htier(n)) for n, y, r, p_ in picks if r == 1 and p_ <= 10], fam='h_r1',
            warm=['LeBron James', 'Kobe Bryant', 'Michael Jordan', 'Stephen Curry', 'Kevin Durant', 'Victor Wembanyama'])
    # ================= batch 8 (from Dec 7 build): NFL defense, NBA honors, College Football Hall of Fame =================
    if os.path.exists(D + 'nfl_def.json'):
        nd = json.load(open(D + 'nfl_def.json'))
        gsn = {r['gsis_id']: r['display_name'] for r in g.get('nfl', []) if r.get('gsis_id')} if g.get('nfl') else {}
        dn = lambda pid: nflname(gsn.get(pid) or nd['names'].get(pid, pid))
        ds = collections.defaultdict(set)
        for y, v in nd['seasons'].items():
            for pid, (sk, it, td, bsk, bit) in v.items():
                n = dn(pid)
                if bsk >= 3: ds['sack3'].add(n)
                if bsk >= 2: ds['sack2'].add(n)
                if bit >= 2: ds['int2'].add(n)
                if td >= 1: ds['dtd'].add(n)
                if sk >= 10: ds['s10sk'].add(n)
        for pid, (bsk, bit, td) in nd.get('post', {}).items():   # playoff games count too (Sarah, Dec 8)
            n = dn(pid)
            if bsk >= 3: ds['sack3'].add(n)
            if bsk >= 2: ds['sack2'].add(n)
            if bit >= 2: ds['int2'].add(n)
            if td >= 1: ds['dtd'].add(n)
        hg8 = 'Regular season or playoffs, 1999 to this week.'; hs8 = 'Regular season, 1999 to now.'
        for cid, k, fam, lab, q, h, warm in [
                ('f_sack3', 'sack3', 'f_sack', 'Sack masters', 'Name an NFL player with a 3-sack game.', hg8, ['T.J. Watt', 'Aaron Donald', 'Myles Garrett', 'J.J. Watt', 'Von Miller', 'Khalil Mack']),
                ('f_sack2', 'sack2', 'f_sack', 'Sack masters', 'Name an NFL player with a 2-sack game.', hg8, ['T.J. Watt', 'Aaron Donald', 'Myles Garrett', 'J.J. Watt', 'Von Miller', 'Micah Parsons']),
                ('f_s10sk', 's10sk', 'f_sack', 'Sack masters', 'Name an NFL player with a 10-sack season (1999 onwards).', hs8, ['T.J. Watt', 'Aaron Donald', 'Myles Garrett', 'J.J. Watt', 'Michael Strahan', 'Jared Allen']),
                ('f_int2', 'int2', 'f_int', 'Ball hawks', 'Name an NFL player with a 2-interception game.', hg8, ['Ed Reed', 'Charles Woodson', 'Darrelle Revis', 'Richard Sherman', 'Troy Polamalu', 'Ty Law']),
                ('f_dtd', 'dtd', 'f_int', 'Defense scores', 'Name an NFL player who scored a touchdown on defense.', hg8 + ' Interception or fumble returns.', ['Ed Reed', 'Charles Woodson', 'Rod Woodson', 'Deion Sanders', 'Champ Bailey', 'Aaron Donald'])]:
            cat(cid, lab, q, h, [(n, nt7(n)) for n in ds[k]], fam=fam, warm=warm)
    if NB and os.path.exists(D + 'nba_honors.json'):
        hn = json.load(open(D + 'nba_honors.json'))
        for cid, k, fam, lab, q, h, warm in [
                ('h_allnba', 'allnba', 'h_honor', 'All-NBA', 'Name a player who made an All-NBA team.', 'First, second or third team, any season since 1946-47.', ['LeBron James', 'Michael Jordan', 'Kobe Bryant', 'Stephen Curry', 'Nikola Jokic', 'Giannis Antetokounmpo']),
                ('h_alldef', 'alldef', 'h_honor', 'Lockdown', 'Name a player who made an NBA All-Defensive team.', 'First or second team, any season since 1968-69.', ['Michael Jordan', 'Kawhi Leonard', 'Draymond Green', 'Rudy Gobert', 'Ben Wallace', 'Dennis Rodman', 'Gary Payton']),
                ('h_rookie', 'rookie', 'h_honor', 'Rookies', 'Name a player who made the NBA All-Rookie team.', 'First or second team, any season since 1962-63.', ['LeBron James', 'Victor Wembanyama', 'Luka Doncic', 'Tim Duncan', 'Shaquille O\'Neal', 'Larry Bird']),
                ('h_three', 'three', 'h_contest', 'From deep', 'Name a player who was in the NBA Three-Point Contest.', 'Any year, 1986 on. Winning not required.', ['Stephen Curry', 'Larry Bird', 'Klay Thompson', 'Damian Lillard', 'Ray Allen', 'Reggie Miller', 'Dirk Nowitzki'])]:
            cat(cid, lab, q, h, [(n, htier(n)) for n in hn[k]], fam=fam, warm=warm)
    if os.path.exists(D + 'cfb_hof.json'):
        cat('c_hof', 'College legends', 'Name a player in the College Football Hall of Fame (inducted as a player).', 'Players only, any era, through the latest class.',
            [(n, nt7(nflname(n))) for n in json.load(open(D + 'cfb_hof.json'))['players']],
            warm=['Tim Tebow', 'Herschel Walker', 'Barry Sanders', 'Bo Jackson', 'Peyton Manning', 'Reggie Bush', 'Archie Griffin', 'Doug Flutie'])
    # ================= batch 9 (Sarah, Dec 7): broad prompts come back as slight variations, 4+ weeks apart =================
    # Each variation sits in its parent's family (qb, nfl_wr, nfl_rb) with vr=1; slateFor keeps parent and variation
    # VAR_GAP (28) days apart and two variations of one parent LADDER_GAP (14) apart.
    def vcat(cid, parent, lab, q, h, items, warm, mn=45):
        c = cat(cid, lab, q, h, items, fam=parent, warm=warm); c.vr = 1; c.min = mn; c.known = 5; return c
    nfl_, ntier = g['nfl'], g['nfl_tier']
    def P(pos, f): return [(r['display_name'], ntier(r)) for r in nfl_ if r['position'] in pos and r['rookie_season'] and f(r)]
    rd = lambda r: int(r['draft_round']) if r['draft_round'].isdigit() else 0
    yrs = lambda r: int(r['last_season'] or 0) - int(r['rookie_season'] or 0) + 1
    hd9 = 'Any NFL draft since 1974.'; hu9 = 'Anyone who went undrafted and still played, 1974 on.'; hy9 = 'Seasons from first to last, 1974 on.'
    RN = {2: 'second', 3: 'third', 4: 'fourth', 5: 'fifth'}
    for x in (2, 3, 4):
        vcat(f'qb_r{x}', 'qb', 'Quarterbacks', f'Name an NFL quarterback drafted in the {RN[x]} round.', hd9, P({'QB'}, lambda r, x=x: rd(r) == x),
             {2: ['Drew Brees', 'Brett Favre', 'Derek Carr', 'Jalen Hurts', 'Colin Kaepernick', 'Andy Dalton', 'Jimmy Garoppolo', 'Geno Smith', 'Randall Cunningham', 'Boomer Esiason'], 3: ['Joe Montana', 'Russell Wilson', 'Matt Schaub', 'Jacoby Brissett', 'Nick Foles', 'Mason Rudolph', 'Jeff Hostetler'],
              4: ['Dak Prescott', 'Kirk Cousins', 'Rich Gannon', 'Kyle Orton', 'David Garrard', 'Aaron Brooks']}[x])
    vcat('qb_late', 'qb', 'Quarterbacks', 'Name an NFL quarterback drafted in the sixth round or later.', hd9, P({'QB'}, lambda r: rd(r) >= 6),
         ['Tom Brady', 'Brock Purdy', 'Matt Hasselbeck', 'Marc Bulger', 'Ryan Fitzpatrick', 'Gardner Minshew', 'Mark Rypien', 'Matt Cassel', 'Trent Green', 'Brad Johnson'])
    vcat('qb_undr', 'qb', 'Quarterbacks', 'Name an NFL quarterback who went undrafted (1974 onwards).', hu9, P({'QB'}, lambda r: not r['draft_round']),
         ['Kurt Warner', 'Tony Romo', 'Warren Moon', 'Jake Delhomme', 'Jeff Garcia', 'Case Keenum'])
    vcat('qb_10yr', 'qb', 'Quarterbacks', 'Name an NFL quarterback who played 10+ seasons.', hy9, P({'QB'}, lambda r: yrs(r) >= 10),
         ['Tom Brady', 'Peyton Manning', 'Drew Brees', 'Aaron Rodgers', 'Brett Favre', 'Ben Roethlisberger'])
    for pos, par, nm, lab in (({'WR'}, 'nfl_wr', 'wide receiver', 'Receivers'), ({'RB', 'FB'}, 'nfl_rb', 'running back', 'Running backs'), ({'TE'}, 'nfl_wr', 'tight end', 'Receivers')):
        tag = {'wide receiver': 'wr', 'running back': 'rb', 'tight end': 'te'}[nm]
        W = {'wr': (['DK Metcalf', 'Chad Johnson', 'Deebo Samuel', 'A.J. Brown', 'Davante Adams', 'DeSean Jackson', 'Michael Thomas', 'Anquan Boldin'], ['Cooper Kupp', 'T.Y. Hilton', 'Terrell Owens', 'Hines Ward', 'Keenan Allen', 'Steve Smith', 'Chris Godwin', 'Terry McLaurin'],
                    ['Wes Welker', 'Victor Cruz', 'Rod Smith', 'Adam Thielen', 'Doug Baldwin']),
             'rb': (['Jonathan Taylor', 'LeSean McCoy', 'Ray Rice', 'Maurice Jones-Drew', 'Matt Forte'], ['Alvin Kamara', 'Kareem Hunt', 'Frank Gore', 'Brian Westbrook', 'David Johnson'],
                    ['Arian Foster', 'Priest Holmes', 'Austin Ekeler', 'Phillip Lindsay', 'Chris Ivory']),
             'te': (['Rob Gronkowski', 'Zach Ertz', 'Sam LaPorta', 'Kyle Rudolph', 'Pat Freiermuth', 'Hunter Henry', 'Dallas Goedert'], ['Travis Kelce', 'Jason Witten', 'Jimmy Graham', 'Mark Andrews', 'Chris Cooley', 'Jordan Reed', 'Austin Hooper'],
                    ['Antonio Gates'])}[tag]
        vcat(f'{tag}_r2', par, lab, f'Name an NFL {nm} drafted in the second round.', hd9, P(pos, lambda r: rd(r) == 2), W[0])
        vcat(f'{tag}_r3', par, lab, f'Name an NFL {nm} drafted in the third round.', hd9, P(pos, lambda r: rd(r) == 3), W[1])
        vcat(f'{tag}_undr', par, lab, f'Name an NFL {nm} who went undrafted (1974 onwards).', hu9, P(pos, lambda r: not r['draft_round']), W[2])
    # stat variations, regular season 1999 on (nflverse player_stats.csv + nfl_off_recent.json)
    if os.path.exists(D + 'player_stats.csv'):
        so = collections.defaultdict(lambda: [None, 0, 0, 0]); gs9 = {r['gsis_id']: r['display_name'] for r in nfl_ if r.get('gsis_id')}
        for r in csv.DictReader(open(D + 'player_stats.csv')):
            if r.get('season_type', 'REG') != 'REG': continue
            v = so[(gs9.get(r['player_id']) or r['player_display_name'], r['season'])]; v[0] = r['position']
            for i, k in enumerate(('passing_tds', 'rushing_tds', 'receiving_tds')): v[i + 1] += int(float(r[k] or 0))
        if os.path.exists(D + 'nfl_off_recent.json'):
            for y, d_ in json.load(open(D + 'nfl_off_recent.json')).items():
                for n, v in d_.items(): so[(n, y)] = list(v)
        def S(f): return [(nflname(n), nt7(nflname(n))) for (n, y), v in so.items() if f(v)]
        hs9 = 'Regular season, 1999 to now.'
        vcat('qb_10td', 'qb', 'Quarterbacks', 'Name an NFL quarterback with a 10-touchdown-pass season (1999 onwards).', hs9, S(lambda v: v[0] == 'QB' and v[1] >= 10),
             ['Tom Brady', 'Peyton Manning', 'Patrick Mahomes', 'Josh Allen', 'Joe Burrow', 'Lamar Jackson'])
        vcat('qb_rtd', 'qb', 'Quarterbacks', 'Name an NFL quarterback who ran for a touchdown (1999 onwards).', hs9, S(lambda v: v[0] == 'QB' and v[2] >= 1),
             ['Jalen Hurts', 'Lamar Jackson', 'Cam Newton', 'Josh Allen', 'Michael Vick', 'Tom Brady'])
        vcat('wr_rtd', 'nfl_wr', 'Receivers', 'Name an NFL wide receiver who ran for a touchdown (1999 onwards).', hs9, S(lambda v: v[0] == 'WR' and v[2] >= 1),
             ['Deebo Samuel', 'Tyreek Hill', 'Percy Harvin', 'Jaylen Waddle', 'Rondale Moore'])
        vcat('rb_ctd', 'nfl_rb', 'Running backs', 'Name an NFL running back who caught a touchdown pass (1999 onwards).', hs9, S(lambda v: v[0] in ('RB', 'FB') and v[3] >= 1),
             ['Christian McCaffrey', 'Alvin Kamara', 'Marshall Faulk', 'LaDainian Tomlinson', 'Austin Ekeler', 'Brian Westbrook'])
        vcat('rb_10td', 'nfl_rb', 'Running backs', 'Name an NFL running back with a 10-rushing-touchdown season (1999 onwards).', hs9, S(lambda v: v[0] in ('RB', 'FB') and v[2] >= 10),
             ['LaDainian Tomlinson', 'Derrick Henry', 'Shaun Alexander', 'Adrian Peterson', 'Priest Holmes', 'Jonathan Taylor'])
        vcat('te_5td', 'nfl_wr', 'Receivers', 'Name an NFL tight end with a 5-touchdown-catch season (1999 onwards).', hs9, S(lambda v: v[0] == 'TE' and v[3] >= 5),
             ['Rob Gronkowski', 'Travis Kelce', 'Antonio Gates', 'Tony Gonzalez', 'Jimmy Graham', 'George Kittle'])
    if NB:
        EU = {'France', 'Serbia', 'Croatia', 'Spain', 'Germany', 'Lithuania', 'Turkey', 'Greece', 'Russia', 'Ukraine', 'Slovenia', 'Italy', 'United Kingdom', 'England',
              'Netherlands', 'Latvia', 'Bosnia and Herzegovina', 'Georgia', 'Montenegro', 'Poland', 'Czech Republic', 'Czechia', 'Belgium', 'Sweden', 'Finland', 'Switzerland',
              'Austria', 'Hungary', 'Bulgaria', 'Romania', 'Denmark', 'Norway', 'Portugal', 'Ireland', 'Scotland', 'Israel', 'North Macedonia', 'Macedonia', 'Slovakia',
              'Estonia', 'Belarus', 'Iceland', 'Yugoslavia', 'Serbia and Montenegro', 'U.S.S.R.', 'Soviet Union', 'Luxembourg'}
        eu = [((f[0] + ' ' + f[1]).strip(), htier((f[0] + ' ' + f[1]).strip())) for f in (l.split('|') for l in NB['pi'].split('\n')) if len(f) >= 11 and f[4].strip() in EU]
        # Sarah, Dec 14: born in Europe, not passport (US-born Sabonis/Sochan/Hartenstein out; Wilkins, Boozer, Ben Gordon in)
        if os.path.exists(D + 'nba_born_europe.json'):
            be = json.load(open(D + 'nba_born_europe.json', encoding='utf-8'))
            eu = [x for x in eu if x[0] not in set(be['drop_not_born_in_europe'])] + [(n_, min(4, htier(n_))) for n_ in be['add_born_in_europe']]
        vcat('h_euro', 'h_intl', 'Global game', 'Name an NBA player who was born in Europe (1946-47 to now).', 'Birthplace, not passport (Wikipedia list of NBA players born outside the U.S.).', eu,
             ['Dirk Nowitzki', 'Nikola Jokic', 'Luka Doncic', 'Giannis Antetokounmpo', 'Tony Parker', 'Pau Gasol', 'Victor Wembanyama'], mn=150)
        cat('h_no1', 'NBA Draft', 'Name a No. 1 overall pick in the NBA draft.', 'Any year since 1947.', [(n, htier(n)) for n, y, r, p_ in picks if r == 1 and p_ == 1], fam='h_r1',
            warm=['LeBron James', 'Shaquille O\'Neal', 'Victor Wembanyama', 'Kareem Abdul-Jabbar', 'Tim Duncan', 'Allen Iverson', 'Anthony Davis']).min = 60
    # D3 (Sarah, Dec 7): NFL players who played NCAA Division III college football, only seasons the school was D3
    if os.path.exists(D + 'd3_football.json'):
        n3 = lambda s_: re.sub(r'[^a-z]', '', s_.lower().replace('&', 'and').replace('st.', 'saint'))
        K3 = {}
        for sc in json.load(open(D + 'd3_football.json'))['schools']:
            for x in sc['names']: K3.setdefault(n3(x), sc)
        d3 = []
        for r in g['nfl']:
            # last college season: draft year - 1, else rookie year - 1 (rookie years stop at 1974 in this data, so older undrafted players can't be dated)
            ly = int(r['draft_year']) - 1 if r['draft_year'].isdigit() else int(r['rookie_season']) - 1 if r['rookie_season'].isdigit() and int(r['rookie_season']) > 1974 else None
            for col in (r['college_name'] or '').split(';'):
                sc = K3.get(n3(col.strip()))
                if sc and ly and any(a <= ly <= b for a, b in sc['stints']): d3.append((r['display_name'], g['nfl_tier'](r)))
        cat('c_d3', 'Small school', 'Name an NFL player who played Division III college football.', 'NCAA D3, from 1973 on. Transfers count.', d3,
            warm=['Pierre Garcon', 'London Fletcher', 'Fred Jackson', 'Ali Marpet', 'Cecil Shorts', 'Quinn Meinerz', 'Ben Bartch', 'Sam Mills', 'Ryan Ramczyk', 'Steven Hauschka', 'Matt Turk', 'Pete Metzelaars'])
    # D3 All-Americans (Sarah, Dec 7): d3hoops.com teams 2001-02 on (men + women, 1st-5th team, no honorable mention),
    # d3football.com first team 2001 on. Read from the sites by hand (data/d3_aa.json); refresh each spring.
    if os.path.exists(D + 'd3_aa.json'):
        aa = json.load(open(D + 'd3_aa.json'))
        c = Cat('c_d3hoops', 'Small school', "Name a D3 basketball All-American from the last 25 years.", "Men's or women's, D3hoops.com All-America teams, 2001-02 on.")
        for row in aa['hoops']: c.add(row[0], 4, row[1:])
        for n in ['Duncan Robinson', 'Aaron Toomey', 'Sydney Moss', 'Kyle Myrick', 'Natalie Bruns', 'Ben Strong', 'Chris Davis', 'Troy Ruths']:
            if key(n) in c.e: c.e[key(n)][1] = 0
        c.min = 150; c.known = 5; c.once = 1; new.append(c)
        c = Cat('c_d3fb', 'Small school', 'Name a D3 football first-team All-American.', 'D3football.com first team, 2001 on.')
        for n in aa['football_first_team']: c.add(n, nt7(nflname(n)) if nflname(n) in people else 4)
        for n in ['Pierre Garcon', 'Ali Marpet', 'Cecil Shorts', 'Jerrell Freeman', 'Ben Bartch', 'Andy Studebaker', 'Jason Trusnik', 'Jake Kumerow', 'Nate Kmic']:
            if key(n) in c.e: c.e[key(n)][1] = 0
        c.min = 150; c.known = 5; c.once = 1; new.append(c)
    # ================= batch 10 (Sarah, Dec 8): easy soccer for the 80/20 mix (one soccer prompt a game from Dec 25) =================
    # Premier League players by country (as premierleague.com lists each player's national team, data/epl_info.json)
    if PR and os.path.exists(D + 'epl_info.json'):
        info = json.load(open(D + 'epl_info.json'))
        AF = {'Nigeria', 'Senegal', 'Cote D’Ivoire', "Cote D'Ivoire", 'Ghana', 'Cameroon', 'Mali', 'Morocco', 'Algeria', 'Egypt', 'South Africa', 'DR Congo',
              'Congo DR', 'Congo', 'Guinea', 'Zimbabwe', 'Zambia', 'Burkina Faso', 'Tunisia', 'Gabon', 'Togo', 'Kenya', 'Angola', 'Benin', 'Gambia', 'The Gambia',
              'Guinea-Bissau', 'Sierra Leone', 'Liberia', 'Cape Verde Islands', 'Cape Verde', 'Equatorial Guinea', 'Mozambique', 'Uganda', 'Libya', 'Madagascar',
              'Burundi', 'Central African Republic', 'Comoros', 'Mauritania', 'Namibia', 'Tanzania', 'Sudan', 'Ethiopia', 'Rwanda', 'Malawi', 'Chad', 'Niger'}
        SA = {'Brazil', 'Argentina', 'Uruguay', 'Colombia', 'Chile', 'Ecuador', 'Paraguay', 'Peru', 'Venezuela', 'Bolivia'}
        SHOW = {'United States': 'the United States', 'Netherlands': 'the Netherlands', 'Cote D’Ivoire': 'Ivory Coast'}
        EASY = ['England', 'France', 'Spain', 'Netherlands', 'Brazil', 'Portugal', 'Italy', 'Argentina', 'Germany', 'United States', 'Scotland', 'Ireland', 'Wales', 'Belgium',
                'Denmark', 'Sweden', 'Norway', 'Nigeria', 'Senegal', 'Cote D’Ivoire', 'Jamaica', 'Australia', 'Northern Ireland']
        nat = collections.defaultdict(set); gk = []
        for f in PR:
            if f[1] not in ppeople or f[0] not in info: continue
            c_, pos = info[f[0]]
            if c_ in EASY: nat[SHOW.get(c_, c_)].add(f[1])
            if c_ in AF: nat['Africa'].add(f[1])
            if c_ in SA: nat['South America'].add(f[1])
            if pos == 'G': gk.append((f[1], ppeople[f[1]]))
        FAMS.append(dict(fam='epl_nat', label='Premier League passports', q='Name a player from {v} who has played in the Premier League.',
                         hint='Country as the Premier League lists it. 1992-93 to today, one appearance counts.', people=ppeople, variants=nat, min=45, known=3))
        cat('s_gk', 'Premier League', 'Name a goalkeeper who has played in the Premier League (1992-93 onwards).', '1992-93 to today. One appearance counts.', gk,
            warm=['Peter Schmeichel', 'David De Gea', 'Petr Cech', 'Alisson Becker', 'Ederson', 'Edwin van der Sar', 'David Seaman', 'Tim Howard', 'Brad Friedel', 'Joe Hart'])
    # World Cup winners: every player on a winning squad, men 1930-2026 (Spain 2026), women 1991-2023 (Spain 2023)
    wint = {r['tournament_id']: r['winner'] for r in csv.DictReader(open(D + 'wc_tournaments.csv'))}
    ww = [(wname(wpl[r['player_id']]), wtier(r['player_id'])) for r in squads if r['player_id'] in wpl and wint.get(r['tournament_id']) == r['team_name']]
    for path in [D + 'wwc2023.tsv', D + 'wc2026.tsv']:
        ww += [(n, g['wpeople'].get(n, 3)) for n, team, _ in wc_extra(path) if team == 'Spain']
    cat('wc_win', 'World champs', 'Name a player who won a World Cup.', "On the winning squad. Men's 1930-2026, women's 1991-2023.", ww,
        warm=['Lionel Messi', 'Zinedine Zidane', 'Pele', 'Kylian Mbappe', 'Megan Rapinoe', 'Alex Morgan', 'Diego Maradona', 'Mia Hamm', 'Andres Iniesta', 'Gianluigi Buffon'])
    # "Name a ball used in any sport" (Sarah, Dec 8): data/balls.json, hand-checked from Wikipedia's List of ball games.
    # Sports that share one ball are aliases of it, so each answer is a different ball; the sport's name counts.
    if os.path.exists(D + 'balls.json'):
        c = Cat('balls', 'Have a ball', 'Name a ball used in any sport.', 'The ball or its sport counts: golf ball, sliotar, bocce...')
        for row in json.load(open(D + 'balls.json')): c.add(row[0], row[1], row[2:])
        c.min = 150; new.append(c)
    # ================= batch 11 (Sarah, Dec 8): basketball takes 2 slots a game from Dec 25, so more fresh basketball =================
    if NB:
        PI = [f for f in (l.split('|') for l in NB['pi'].split('\n')) if len(f) >= 11]
        WI = [f for f in (l.split('|') for l in NB['w'].split('\n')) if len(f) >= 11]
        nm = lambda f: (f[0] + ' ' + f[1]).strip()
        PK = {2: 'No. 2', 3: 'No. 3', 4: 'No. 4', 5: 'No. 5'}
        PW = {2: ['Kevin Durant', 'Isiah Thomas', 'Gary Payton', 'Jason Kidd', 'Ja Morant', 'Brandon Miller'], 3: ['Michael Jordan', 'Carmelo Anthony', 'Pau Gasol', 'Joel Embiid', 'Luka Doncic', 'Jayson Tatum'],
              4: ['Chris Paul', 'Russell Westbrook', 'Chris Bosh', 'Stephon Marbury', 'Rasheed Wallace'], 5: ['Kevin Garnett', 'Dwyane Wade', 'Scottie Pippen', 'Vince Carter', 'Charles Barkley', 'Ray Allen']}
        for x in (2, 3, 4, 5):
            vcat(f'h_pk{x}', 'h_r1', 'NBA Draft', f'Name a {PK[x]} overall pick in the NBA draft.', 'Any year since 1947.',
                 [(n, htier(n)) for n, y, r, p_ in picks if r == 1 and p_ == x], PW[x])
        AFR = {'Nigeria', 'Senegal', 'Cameroon', 'South Sudan', 'Democratic Republic of the Congo', 'DRC', 'Congo', 'Republic of the Congo', 'Egypt', 'Mali', 'Sudan', 'Gabon',
               'Guinea', 'Ghana', 'Tanzania', 'Cape Verde', 'Angola', 'South Africa', 'Morocco', 'Tunisia', 'Ivory Coast', "Cote d'Ivoire", 'Uganda', 'Kenya', 'Burkina Faso', 'Chad', 'Rwanda', 'Benin', 'Liberia'}
        for cid, q, ok, warm in (('h_fra', 'Name an NBA player from France.', lambda c_: c_ == 'France', ['Tony Parker', 'Victor Wembanyama', 'Rudy Gobert', 'Boris Diaw', 'Evan Fournier', 'Nicolas Batum']),
                                 ('h_can', 'Name an NBA player from Canada.', lambda c_: c_ == 'Canada', ['Steve Nash', 'Shai Gilgeous-Alexander', 'Andrew Wiggins', 'Jamal Murray', 'RJ Barrett', 'Tristan Thompson']),
                                 ('h_afr', 'Name an NBA player from Africa.', lambda c_: c_ in AFR, ['Hakeem Olajuwon', 'Joel Embiid', 'Dikembe Mutombo', 'Pascal Siakam', 'Serge Ibaka', 'Bismack Biyombo'])):
            c_ = vcat(cid, 'h_intl', 'Global game', q, 'Country as NBA.com lists it.', [(nm(f), htier(nm(f))) for f in PI if ok(f[4].strip())], warm)
            if cid == 'h_afr':   # born in Sudan, NBA.com lists them elsewhere
                for n in ('Manute Bol', 'Luol Deng'): c_.add(n, 1)
        vcat('h_3dec', 'l_hoops', 'Lifers', 'Name an NBA player who played in three different decades.', 'At least one season in each, like 1998, 2005 and 2012.',
             [(nm(f), htier(nm(f))) for f in PI if f[9].isdigit() and f[10].isdigit() and int(f[10]) // 10 - int(f[9]) // 10 >= 2],
             ['LeBron James', 'Vince Carter', 'Dirk Nowitzki', 'Kevin Garnett', 'Tim Duncan', 'Kareem Abdul-Jabbar', 'Robert Parish'], mn=150)
        cat('h_undr', 'Undrafted', 'Name an NBA player who went undrafted (1980 on).', 'Never drafted, still made it. First NBA season 1980 or later.',
            [(nm(f), htier(nm(f))) for f in PI if f[6] == '' and f[9].isdigit() and int(f[9]) >= 1980],
            warm=['Ben Wallace', 'Fred VanVleet', 'Udonis Haslem', 'Jose Calderon', 'Brad Miller', 'Austin Reaves', 'Alex Caruso'])
        # WNBA (NBA.com WNBA player index): first-round picks, long careers, UConn, single-game feats
        cat('w_r1', 'WNBA', 'Name a WNBA first-round draft pick.', 'Any WNBA draft, 1997 on.', [(nm(f), htier(nm(f))) for f in WI if f[6] == '1'],
            warm=['Caitlin Clark', 'Breanna Stewart', 'Candace Parker', "A'ja Wilson", 'Diana Taurasi', 'Sue Bird', 'Paige Bueckers'])
        cat('w_10yr', 'WNBA', 'Name a WNBA player who played 10+ seasons.', 'Seasons in the league, any teams.',
            [(nm(f), htier(nm(f))) for f in WI if f[9].isdigit() and f[10].isdigit() and int(f[10]) - int(f[9]) >= 9],
            warm=['Diana Taurasi', 'Sue Bird', 'Candace Parker', 'Lisa Leslie', 'Tamika Catchings', 'Tina Charles']).min = 150
        vcat('w_uconn', 'wnba', 'WNBA', 'Name a WNBA player who played at UConn.', 'Pros from Connecticut, any era.', [(nm(f), htier(nm(f))) for f in WI if f[3].strip() == 'Connecticut'],
             ['Diana Taurasi', 'Sue Bird', 'Maya Moore', 'Breanna Stewart', 'Paige Bueckers', 'Rebecca Lobo'])
        wfeat = lambda sid: [(n, htier(n)) for n in ST.get(sid + '_10', '').split(';') if n]
        hw = 'WNBA games since 1997.'
        vcat('w_p35', 'h_p40', 'Big nights', 'Name a WNBA player who scored 35 in a game.', hw, wfeat('p35'), ['Caitlin Clark', "A'ja Wilson", 'Diana Taurasi', 'Breanna Stewart', 'Arike Ogunbowale'])
        vcat('w_t7', 'h_t8', 'From deep', 'Name a WNBA player who made 7 threes in a game.', hw, wfeat('t7'), ['Caitlin Clark', 'Diana Taurasi', 'Sabrina Ionescu', 'Kelsey Plum', 'Jewell Loyd'])
        vcat('w_s6', 'h_s6', 'Pickpockets', 'Name a WNBA player with 6 steals in a game.', hw, wfeat('s6'), ['Tamika Catchings', 'Alyssa Thomas', 'Natasha Cloud', 'Ticha Penicheiro', 'Sheryl Swoopes'], mn=150)
        vcat('w_a12', 'h_a15', 'Dimes', 'Name a WNBA player with a 12-assist game.', hw, wfeat('a12'), ['Caitlin Clark', 'Sue Bird', 'Courtney Vandersloot', 'Ticha Penicheiro', 'Alyssa Thomas'])
    # NBA champions and Finals rosters 1947-2026 (Wikipedia season articles, data/nba_finals.json; Knicks won 2026)
    if NB and os.path.exists(D + 'nba_finals.json'):
        NF = json.load(open(D + 'nba_finals.json'))
        # in-season roster players the season article's final roster leaves out but who got a ring (Wikipedia player articles)
        for y, n in (('2009', 'Sun Yue'),):
            if n not in NF[y]['champ_roster']: NF[y]['champ_roster'].append(n)
        hk = {key(n): n for n in hrows}
        cn = lambda n: hk.get(key(n), n)
        tt = lambda n: htier(cn(n)) if cn(n) in hrows else 3
        FR = {'Nationals': '76ers', 'Royals': 'Kings', 'Bullets': 'Wizards', 'SuperSonics': 'Thunder'}
        rings = collections.Counter(); byteam = collections.defaultdict(set); bydec = collections.defaultdict(set); fin = set(); lost = set()
        for y, v in NF.items():
            tm = v['champ'].split()[-2]; tm = FR.get(tm, tm)
            for n in v['champ_roster']:
                rings[cn(n)] += 1; byteam[tm].add(cn(n)); fin.add(cn(n))
                if int(y) >= 1980: bydec[str(int(y) // 10 * 10) + 's'].add(cn(n))
            for n in v['runner_roster']: fin.add(cn(n)); lost.add(cn(n))
        hc = 'On a champion\'s season roster, 1947 to 2026.'
        cat('h_champ', 'Rings', 'Name a player who won an NBA championship.', hc, [(n, tt(n)) for n in rings],
            warm=['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Magic Johnson', 'Larry Bird', 'Tim Duncan', 'Bill Russell', 'Jalen Brunson'])
        vcat('h_finals', 'h_champ', 'Rings', 'Name a player who played in the NBA Finals.', 'On either Finals team\'s season roster, 1947 to 2026.', [(n, tt(n)) for n in fin],
             ['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Magic Johnson', 'Larry Bird', 'Karl Malone', 'Patrick Ewing'], mn=150)
        vcat('h_lost', 'h_champ', 'Rings', 'Name a player whose team lost in the NBA Finals.', 'On the runner-up\'s season roster, 1947 to 2026.', [(n, tt(n)) for n in lost],
             ['Karl Malone', 'John Stockton', 'Patrick Ewing', 'Charles Barkley', 'Reggie Miller', 'Allen Iverson', 'Jerry West', 'Elgin Baylor'], mn=150)
        vcat('h_ring2', 'h_champ', 'Rings', 'Name a player who won two or more NBA championships.', hc, [(n, tt(n)) for n, c_ in rings.items() if c_ >= 2],
             ['Michael Jordan', 'LeBron James', 'Kobe Bryant', 'Stephen Curry', 'Magic Johnson', 'Tim Duncan', 'Bill Russell', 'Shaquille O\'Neal'], mn=150)
        vcat('h_ring3', 'h_champ', 'Rings', 'Name a player who won three or more NBA championships.', hc, [(n, tt(n)) for n, c_ in rings.items() if c_ >= 3],
             ['Michael Jordan', 'Kobe Bryant', 'Stephen Curry', 'Tim Duncan', 'Bill Russell', 'Shaquille O\'Neal', 'Magic Johnson', 'Scottie Pippen'])
        FAMS.append(dict(fam='nba_ringteam', label='Rings', q='Name a player who won an NBA title with the {v}.', hint='On a champion\'s season roster. Franchise history counts.',
                         people={n: tt(n) for n in fin}, variants={k: v for k, v in byteam.items() if k in ('Lakers', 'Celtics', 'Warriors', 'Spurs', 'Bulls')}, min=40, known=3))
        FAMS.append(dict(fam='nba_ringdec', label='Rings', q='Name a player who won an NBA title in the {v}.', hint='On a champion\'s season roster. The Finals year counts (2000 is the 2000s).',
                         people={n: tt(n) for n in fin}, variants=dict(bydec), min=60, known=3))
    # NBA draft classes 2000-2025 (NBA.com draft history): every pick counts, even ones who never played
    if NB:
        cls = collections.defaultdict(set)
        for n, y, r, p_ in picks:
            if 2000 <= y <= 2025: cls[str(y)].add(n)
        FAMS.append(dict(fam='nba_class', label='NBA Draft', q='Name a player picked in the {v} NBA draft.', hint='Any round. Picks count even if they never played.',
                         people={n: htier(n) for n, y, r, p_ in picks}, variants=cls, min=45, known=1,
                         no1={str(y): n for n, y, r, p_ in picks if r == 1 and p_ == 1}))
    # 50-point games, any era, playoffs included (Sarah, Dec 8). nba.json's game feats start in 1983-84, so this list is
    # read in full: data/p50_all.json (Land of Basketball regular season, Wikipedia playoff list, the four WNBA 50s).
    if NB and os.path.exists(D + 'p50_all.json'):
        P5 = json.load(open(D + 'p50_all.json'))
        hk5 = {key(n): n for n in hrows}
        names5 = list(dict.fromkeys(hk5.get(key(n), n) for n in P5['nba_rs'] + P5['nba_po'] + P5['wnba']))
        new[:] = [c_ for c_ in new if c_.id != 'h_p50']
        cat('h_p50', 'Big nights', 'Name an NBA or WNBA player who scored 50 in a game.', 'Any era, regular season or playoffs.',
            [(n, htier(n) if n in hrows else 2) for n in names5], fam='h_p40',
            warm=['Kobe Bryant', 'Michael Jordan', 'Wilt Chamberlain', 'LeBron James', 'Stephen Curry', 'James Harden', 'Damian Lillard', "A'ja Wilson"])
    # Olympic basketball: oly.csv 1936-2016 plus the 2020 and 2024 medal rosters (data/oly_hoops_recent.json, from Wikipedia)
    if NB and os.path.exists(D + 'oly_hoops_recent.json'):
        om, og = {}, {}
        # oly.csv drops accented letters and keeps both Spanish surnames ("Pau Gasol Sez"): use the NBA/WNBA name when one matches,
        # else first name + paternal surname for Spanish-speaking teams
        import difflib
        sim = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
        bylast = collections.defaultdict(list)
        for n2 in hrows:
            t2 = re.sub(r'[^a-z ]', '', n2.lower().replace('-', ' ')).split()
            if len(t2) >= 2: bylast[t2[-1][:3]].append((n2, t2[0], t2[-1]))
        ESL = {'Spain', 'Argentina', 'Mexico', 'Uruguay', 'Puerto Rico', 'Cuba', 'Chile', 'Peru'}
        def oname(raw, team):
            nick = re.findall(r'"([^"]+)"', raw); base = re.sub(r'"[^"]*"|\(.*?\)', ' ', raw)
            T = re.sub(r'[^a-z ]', '', base.lower().replace('-', ' ')).split(); N = [x.lower() for x in nick]
            best = (0, None)
            for t in T[1:]:
                for n2, f2, l2 in bylast.get(t[:3], []) + bylast.get(t[:2] + t[3:4], []):
                    fs = 1.2 if f2 in N else 1.1 if f2 == T[0] else 1 if f2 in T else sim(T[0], f2)
                    if sim(t, l2) >= 0.85 and fs >= 0.85 and sim(t, l2) + fs > best[0]: best = (sim(t, l2) + fs, n2)
            if best[1]: return best[1], []
            if team in ESL and len(T) >= 3:
                w = base.split(); n3 = (nick[0] if nick else w[0]) + ' ' + w[-2]
                return g['OFIX'].get(n3, n3), [w[0] + ' ' + x for x in w[1:]]
            return g['oclean'](raw), []
        oal = {}
        for r in csv.DictReader(open(D + 'oly.csv')):
            if r['Sport'] == 'Basketball' and r['Medal'] != 'NA':
                n, al = oname(r['Name'], r['Team']); om[n] = 2 if n in om else 3; oal.setdefault(n, al)
                if r['Medal'] == 'Gold': og[n] = om[n]
        for y, rows in json.load(open(D + 'oly_hoops_recent.json')).items():
            for sex, medal, noc, names in rows:
                for n in names:
                    om[n] = min(om.get(n, 9), 3)
                    if medal == 'gold': og[n] = om[n]
        ot = lambda n, t: min(t, htier(n)) if n in hrows else t
        hh_ = "Men's or women's, 1936 to 2024 (not 3x3)."
        cat('h_oly', 'Olympic hoops', 'Name an Olympic basketball medalist.', hh_, [(n, ot(n, t)) for n, t in om.items()],
            warm=['LeBron James', 'Michael Jordan', 'Kevin Durant', 'Stephen Curry', 'Kobe Bryant', 'Diana Taurasi', 'Sue Bird', 'Manu Ginobili', 'Pau Gasol'])
        for c_ in new[-1:]:
            for n, al in oal.items():
                if al and key(n) in c_.e: c_.e[key(n)] += [a for a in al if a not in c_.e[key(n)]]
        vcat('h_olyg', 'h_oly', 'Olympic hoops', 'Name an Olympic gold medalist in basketball.', hh_, [(n, ot(n, t)) for n, t in og.items()],
             ['LeBron James', 'Michael Jordan', 'Kevin Durant', 'Stephen Curry', 'Kobe Bryant', 'Diana Taurasi', 'Lisa Leslie', 'Magic Johnson'], mn=150)
    # stadium former names and nicknames (checked against each venue's naming history)
    VAL = {'Hard Rock Stadium': ['Joe Robbie Stadium', 'Pro Player Stadium', 'Dolphin Stadium', 'Dolphins Stadium', 'Land Shark Stadium', 'Sun Life Stadium'],
           'Highmark Stadium': ['Rich Stadium', 'Ralph Wilson Stadium', 'New Era Field', 'Bills Stadium'],
           'MetLife Stadium': ['New Meadowlands Stadium'], 'Lumen Field': ['Qwest Field', 'Seahawks Stadium'], 'NRG Stadium': ['Reliant Stadium'],
           'State Farm Stadium': ['University of Phoenix Stadium', 'Cardinals Stadium'], 'Bank of America Stadium': ['Ericsson Stadium', 'Carolinas Stadium'],
           'M&T Bank Stadium': ['PSINet Stadium', 'Ravens Stadium'], 'Nissan Stadium': ['Adelphia Coliseum', 'LP Field'],
           'Caesars Superdome': ['Mercedes-Benz Superdome'], 'Empower Field at Mile High': ['Invesco Field at Mile High', 'Broncos Stadium at Mile High'],
           'Northwest Stadium': ['Jack Kent Cooke Stadium'], 'Oracle Park': ['Pacific Bell Park', 'Pac Bell Park', 'SBC Park'], 'Truist Park': ['SunTrust Park'],
           'Rate Field': ['New Comiskey Park', 'U.S. Cellular Field'], 'Angel Stadium': ['Anaheim Stadium', 'Edison International Field', 'Angel Stadium of Anaheim', 'The Big A'],
           'Chase Field': ['Bank One Ballpark', 'BOB'], 'Tropicana Field': ['ThunderDome', 'Florida Suncoast Dome'], 'Daikin Park': ['Enron Field', 'Astros Field'],
           'Kauffman Stadium': ['Royals Stadium'], 'Dodger Stadium': ['Chavez Ravine'], 'TD Garden': ['FleetCenter', 'Fleet Center', 'Shawmut Center', 'TD Banknorth Garden'],
           'Xfinity Mobile Arena': ['CoreStates Center', 'First Union Center', 'Wachovia Center'], 'Rocket Arena': ['Gund Arena'],
           'Gainbridge Fieldhouse': ['Conseco Fieldhouse', 'Bankers Life Fieldhouse'], 'Paycom Center': ['Ford Center', 'Chesapeake Energy Arena', 'Oklahoma City Arena'],
           'Frost Bank Center': ['SBC Center'], 'Smoothie King Center': ['New Orleans Arena'], 'Delta Center': ['EnergySolutions Arena'], 'Moda Center': ['Rose Garden'],
           'State Farm Arena': ['Philips Arena'], 'Capital One Arena': ['MCI Center', 'Verizon Center'], 'Bell Centre': ['Molson Centre'],
           'Enterprise Center': ['Kiel Center', 'Savvis Center', 'Scottrade Center'], 'Bridgestone Arena': ['Nashville Arena', 'Gaylord Entertainment Center', 'Sommet Center'],
           'PPG Paints Arena': ['Consol Energy Center'],
           'Climate Pledge Arena': ['Seattle Center Coliseum'], 'Spectrum Center': ['Charlotte Bobcats Arena', 'Time Warner Cable Arena'],
           'Canada Life Centre': ['MTS Centre', 'Bell MTS Place'], 'Canadian Tire Centre': ['Corel Centre', 'Scotiabank Place', 'The Palladium'],
           'Rogers Arena': ['General Motors Place', 'GM Place'], 'Scotiabank Saddledome': ['Olympic Saddledome', 'Pengrowth Saddledome'],
           'Etihad Stadium': ['City of Manchester Stadium'], 'Metropolitano': ['Civitas Metropolitano', 'Riyadh Air Metropolitano'],
           'Kaseya Center': ['FTX Arena', 'American Airlines Arena', 'AmericanAirlines Arena'], 'Madison Square Garden': ['MSG', 'The Garden'],
           'Wrigley Field': ['Wrigley', 'The Friendly Confines'], 'Fenway Park': ['Fenway'], 'Yankee Stadium': ['The Bronx'], 'Lambeau Field': ['Lambeau', 'The Frozen Tundra'],
           'Arthur Ashe Stadium': ['Ashe'], 'Augusta National': ['Augusta National Golf Club', 'Augusta'], 'Old Trafford': ['Theatre of Dreams'],
           # renamed since the list was written (Wikipedia, Dec 2026)
           'Footprint Center': ['America West Arena', 'US Airways Center', 'Phoenix Suns Arena', 'PHX Arena', 'Mortgage Matchup Center'],
           'Xcel Energy Center': ['Grand Casino Arena'], 'Inter&Co Stadium': ['Inter.co Stadium'], "Children's Mercy Park": ['Sporting Park'],
           'Lower.com Field': ['ScottsMiracle-Gro Field']}
    # minor league and other pro teams + their parks and arenas (data/minors.json via build/wiki_minors.py).
    # Sarah (Dec 7): minor league teams are pro sports too; SeatGeek Stadium (Chicago Fire FC II, Chicago Hounds) was missing.
    MN = json.load(open(D + 'minors.json')) if os.path.exists(D + 'minors.json') else None
    LG = [('MLS Next Pro', 3, ['MLSNP']), ('USL Championship', 3, ['USL']), ('USL League One', 4, []), ('USL Super League', 4, []),
          ('Minor League Baseball', 2, ['MiLB', 'Minor leagues', 'The minors']), ('Triple-A', 3, ['AAA']), ('Double-A', 3, ['AA']), ('High-A', 4, []), ('Single-A', 4, []),
          ('International League', 3, []), ('Pacific Coast League', 3, ['PCL']), ('Eastern League', 4, []), ('Southern League', 4, []), ('Texas League', 4, []),
          ('Midwest League', 4, []), ('Northwest League', 4, []), ('South Atlantic League', 4, ['Sally League']), ('California League', 4, []), ('Carolina League', 4, []),
          ('Florida State League', 4, ['FSL']), ('Arizona Complex League', 4, []), ('Florida Complex League', 4, []), ('Dominican Summer League', 4, ['DSL']),
          ('Atlantic League', 4, ['Atlantic League of Professional Baseball']), ('American Association of Professional Baseball', 4, []),
          ('Pioneer League', 4, ['Pioneer Baseball League']), ('Federal Prospects Hockey League', 4, ['FPHL']), ('SPHL', 4, ['Southern Professional Hockey League']),
          ('Major Arena Soccer League', 4, ['MASL'])]
    if MN:
        mc = Cat('minors', 'Minor league teams', 'Name a current minor league team.', 'MiLB, AHL, ECHL, G League, MLS Next Pro or USL. Current teams; the nickname works.')
        for n, t, lg, *al in MN['teams']: mc.add(n, t, al)
        new.append(mc)
    for c in CATS:
        if c.id == 'venue' and MN:
            for n, t, *al in MN['venues']: c.add(n, t, al)
        if c.id == 'leagues':
            for n, t, al in LG: c.add(n, t, al)
    # Sarah (Dec 7): old and new names both count for every venue; full pass over NFL/MLB/NBA/NHL/MLS/WNBA homes.
    # old and new names of the same building (Wikipedia naming histories)
    VAL2 = {
     'Oakland Coliseum': ['Oakland-Alameda County Coliseum', 'Network Associates Coliseum', 'McAfee Coliseum', 'Overstock.com Coliseum', 'O.co Coliseum', 'RingCentral Coliseum'],
     'Gillette Stadium': ['CMGI Field'],
     'EverBank Stadium': ['Jacksonville Municipal Stadium', 'Alltel Stadium', 'EverBank Field'],
     'Sutter Health Park': ['Raley Field'],
     'Wrigley Field': ['Weeghman Park', 'Cubs Park'],
     'Honda Center': ['Arrowhead Pond of Anaheim', 'Arrowhead Pond', 'The Pond'],
     'SAP Center': ['San Jose Arena', 'Compaq Center at San Jose', 'HP Pavilion at San Jose', 'HP Pavilion'],
     'KeyBank Center': ['Marine Midland Arena', 'HSBC Arena', 'First Niagara Center'],
     'Lenovo Center': ['Raleigh Entertainment and Sports Arena', 'RBC Center'],
     'Amerant Bank Arena': ['National Car Rental Center', 'Office Depot Center', 'BankAtlantic Center', 'BB&T Center', 'FLA Live Arena'],
     'Benchmark International Arena': ['Ice Palace', 'St. Pete Times Forum', 'Tampa Bay Times Forum'],
     'Scotiabank Saddledome': ['Canadian Airlines Saddledome'],
     'Nassau Coliseum': ['Nassau Veterans Memorial Coliseum', 'NYCB Live'],
     'Metrodome': ['Hubert H. Humphrey Metrodome', 'Mall of America Field'],
     'Edward Jones Dome': ['Trans World Dome', "The Dome at America's Center"],
     'Candlestick Park': ['3Com Park', 'Monster Park'],
     'Qualcomm Stadium': ['San Diego Stadium', 'SDCCU Stadium'],
     'Riverfront Stadium': ['Cinergy Field'],
     'Astrodome': ['Reliant Astrodome', 'NRG Astrodome'],
     'Kingdome': ['Seattle Kingdome'],
     'RFK Stadium': ['Robert F. Kennedy Memorial Stadium', 'D.C. Stadium'],
     'Veterans Stadium': ['The Vet'],
     'Providence Park': ['Civic Stadium', 'PGE Park', 'Jeld-Wen Field'],
     'Subaru Park': ['PPL Park'],
     'Dignity Health Sports Park': ['Home Depot Center'],
     'Toyota Stadium': ['Pizza Hut Park', 'FC Dallas Stadium'],
     'Shell Energy Stadium': ['PNC Stadium'],
     'PayPal Park': ['Avaya Stadium', 'Earthquakes Stadium'],
     'Inter&Co Stadium': ['Orlando City Stadium'],
     'Michelob Ultra Arena': ['Mandalay Bay Events Center'],
     'CareFirst Arena': ['Entertainment and Sports Arena'],
    }
    # former pro homes that weren't on the list at all, with every name they had
    VNEW = [
     ('Oracle Arena', 2, ['Oakland Arena', 'Oakland-Alameda County Coliseum Arena', 'The Arena in Oakland']),
     ('ARCO Arena', 3, ['Sleep Train Arena', 'Power Balance Pavilion']),
     ('Globe Life Park in Arlington', 3, ['The Ballpark in Arlington', 'Ameriquest Field in Arlington', 'Ameriquest Field', 'Rangers Ballpark in Arlington', 'Choctaw Stadium']),
     ('Arlington Stadium', 4, []),
     ('The Summit', 3, ['Compaq Center', 'Lakewood Church Central Campus']),
     ('Reunion Arena', 3, []),
     ('Market Square Arena', 4, []),
     ('Brendan Byrne Arena', 3, ['Continental Airlines Arena', 'Izod Center', 'Meadowlands Arena']),
     ('The Omni', 3, ['Omni Coliseum']),
     ('Civic Arena', 3, ['Mellon Arena', 'The Igloo', 'Pittsburgh Civic Arena']),
     ('The Palace of Auburn Hills', 2, ['The Palace']),
     ('Northlands Coliseum', 3, ['Edmonton Coliseum', 'Skyreach Centre', 'Rexall Place']),
     ('Hartford Civic Center', 4, ['XL Center']),
     ('Capital Centre', 4, ['USAir Arena', 'US Airways Arena']),
     ('Miami Arena', 4, []),
     ('Orlando Arena', 4, ['Amway Arena', 'TD Waterhouse Centre']),
     ('Bradley Center', 4, ['BMO Harris Bradley Center']),
     ('Charlotte Coliseum', 4, []),
     ('Kemper Arena', 4, []),
     ('Los Angeles Memorial Sports Arena', 4, ['LA Sports Arena']),
     ('Pacific Coliseum', 4, []),
     ('Mohegan Sun Arena', 3, []),
     ('College Park Center', 4, []),
     ('Metropolitan Stadium', 4, []),
     ('Cleveland Stadium', 3, ['Cleveland Municipal Stadium', 'Municipal Stadium']),
     ('Mile High Stadium', 2, []),
     ('Tampa Stadium', 4, ["Houlihan's Stadium", 'The Big Sombrero']),
     ('Shibe Park', 4, ['Connie Mack Stadium']),
     ('Griffith Stadium', 4, []),
     ('Exhibition Stadium', 4, []),
     ('Olympic Stadium (Montreal)', 3, ['Stade olympique', 'The Big O']),
     ('Jarry Park', 4, ['Jarry Park Stadium']),
     ('Foxboro Stadium', 3, ['Schaefer Stadium', 'Sullivan Stadium']),
    ]
    # well-known stadiums, grounds, tracks and arenas outside North America (Sarah, Dec 7: "missing tons of foreign stadiums")
    VINTL = [
     ('Luzhniki Stadium', 3, ['Luzhniki']), ('Beijing National Stadium', 2, ["Bird's Nest"]),
     ('Gelora Bung Karno Stadium', 4, ['Gelora Bung Karno']), ('Rungrado 1st of May Stadium', 4, ['Rungrado May Day Stadium']),
     ('Volksparkstadion', 4, []), ('Deutsche Bank Park', 4, ['Waldstadion', 'Commerzbank-Arena']), ('MHPArena', 4, ['Neckarstadion', 'Gottlieb-Daimler-Stadion']),
     ('Stade Louis II', 4, []), ('Stade Pierre-Mauroy', 4, []), ('Allianz Riviera', 4, []),
     ('Estadi Olimpic Lluis Companys', 3, ['Montjuic', 'Estadi Olimpic de Montjuic']), ('Stadio San Nicola', 4, []), ("Stadio Renato Dall'Ara", 4, []),
     ('King Baudouin Stadium', 3, ['Heysel Stadium', 'Heysel', 'Stade Roi Baudouin']), ('Ataturk Olympic Stadium', 4, []),
     ('Rams Park', 4, ['Turk Telekom Stadium', 'Turk Telekom Arena']), ('Karaiskakis Stadium', 4, []), ('Parken Stadium', 4, ['Parken']),
     ('Strawberry Arena', 4, ['Friends Arena']), ('Ullevaal Stadion', 4, []), ('Ullevi', 4, ['Nya Ullevi']),
     ('Puskas Arena', 4, ['Ferenc Puskas Stadium', 'Nepstadion']), ('PGE Narodowy', 4, ['Stadion Narodowy', 'National Stadium Warsaw']),
     ('Krestovsky Stadium', 4, ['Gazprom Arena', 'Saint Petersburg Stadium']), ('Lusail Stadium', 3, ['Lusail Iconic Stadium']),
     ('Khalifa International Stadium', 4, []), ('King Fahd International Stadium', 4, []), ('Azadi Stadium', 4, []),
     ('Saitama Stadium 2002', 4, ['Saitama Stadium']), ('International Stadium Yokohama', 4, ['Yokohama International Stadium']), ('Seoul World Cup Stadium', 4, []),
     ('Tokyo Dome', 2, ['Big Egg']), ('Koshien Stadium', 3, ['Hanshin Koshien Stadium', 'Koshien']), ('Jamsil Baseball Stadium', 4, []),
     ('Estadio Latinoamericano', 4, []), ('Hiram Bithorn Stadium', 4, ['Estadio Hiram Bithorn']),
     ('M. Chinnaswamy Stadium', 3, ['Chinnaswamy']), ('Arun Jaitley Stadium', 4, ['Feroz Shah Kotla', 'Kotla']), ('Gaddafi Stadium', 4, []),
     ('Galle International Stadium', 4, []), ('Basin Reserve', 4, []), ('Emirates Old Trafford', 4, ['Old Trafford Cricket Ground']),
     ('Sharjah Cricket Stadium', 4, []), ('Dubai International Cricket Stadium', 4, []), ('Kensington Oval', 4, []), ('Sabina Park', 4, []), ("Queen's Park Oval", 4, []),
     ('Stadium Australia', 3, ['Accor Stadium', 'ANZ Stadium', 'Telstra Stadium']), ('Docklands Stadium', 3, ['Marvel Stadium', 'Telstra Dome', 'Colonial Stadium']),
     ('Suncorp Stadium', 4, ['Lang Park']), ('Sydney Football Stadium', 4, ['Allianz Stadium Sydney']), ('Kings Park Stadium', 4, ['Kings Park']), ('Loftus Versfeld', 4, []),
     ('McMahon Stadium', 4, []), ('TD Place Stadium', 4, ['Lansdowne Park', 'Frank Clair Stadium']),
     ('Imola', 3, ['Autodromo Enzo e Dino Ferrari']), ('Hungaroring', 3, []), ('Circuit Zandvoort', 3, ['Zandvoort']), ('Yas Marina Circuit', 3, ['Yas Marina']),
     ('Marina Bay Street Circuit', 3, ['Marina Bay']), ('Albert Park Circuit', 3, ['Albert Park', 'Melbourne Grand Prix Circuit']), ('Baku City Circuit', 3, ['Baku']),
     ('Jeddah Corniche Circuit', 4, []), ('Lusail International Circuit', 4, ['Losail International Circuit', 'Losail']), ('Bahrain International Circuit', 3, ['Sakhir']),
     ('Red Bull Ring', 3, ['Osterreichring', 'A1-Ring']), ('Circuit Gilles Villeneuve', 3, ['Gilles Villeneuve']), ('Circuit de Barcelona-Catalunya', 3, ['Circuit de Catalunya', 'Catalunya']),
     ('Autodromo Hermanos Rodriguez', 3, ['Hermanos Rodriguez']), ('Las Vegas Strip Circuit', 3, ['Las Vegas Strip']), ('Miami International Autodrome', 3, []),
     ('Shanghai International Circuit', 3, []), ('Hockenheimring', 3, ['Hockenheim']), ('Circuit Paul Ricard', 4, ['Paul Ricard']), ('Sepang International Circuit', 4, ['Sepang']),
     ('Istanbul Park', 4, []), ('Mount Panorama Circuit', 4, ['Mount Panorama', 'Bathurst']), ('Brands Hatch', 4, []),
     ('Louis Armstrong Stadium', 3, []), ('Margaret Court Arena', 4, []), ('Indian Wells Tennis Garden', 3, ['Indian Wells']), ('Court Suzanne Lenglen', 4, ['Suzanne Lenglen']),
     ('Longchamp Racecourse', 4, ['Longchamp', 'ParisLongchamp']), ('Epsom Downs', 3, ['Epsom']), ('Flemington Racecourse', 3, ['Flemington']), ('Meydan Racecourse', 4, ['Meydan']),
     ('The O2 Arena', 3, ['O2 Arena', 'The O2', 'Millennium Dome']), ('OVO Arena Wembley', 4, ['Wembley Arena', 'Empire Pool']),
     ('AO Arena', 4, ['Manchester Arena', 'MEN Arena', 'Manchester Evening News Arena']), ('Accor Arena', 4, ['Bercy', 'Palais Omnisports de Paris-Bercy', 'AccorHotels Arena']),
     ('Saitama Super Arena', 4, []), ('Palau Sant Jordi', 4, []), ('Uber Arena', 4, ['O2 World']), ('Lanxess Arena', 4, ['Kolnarena']),
     ('Royal Liverpool', 4, ['Hoylake']), ("Royal St George's", 4, []), ('Royal Portrush', 4, []), ('Le Golf National', 4, []), ('The Belfry', 4, []),
     ('Crucible Theatre', 3, ['The Crucible']), ('Alexandra Palace', 3, ['Ally Pally']),
    ]
    VAL3 = {'F.N.B. Stadium': ['Soccer City'], 'Emirates Stadium': ['Ashburton Grove'], 'Groupama Stadium': ['Parc Olympique Lyonnais'], 'Stade Velodrome': ['Orange Velodrome']}
    VAL2.update(VAL3)
    # home grounds of pro clubs worldwide (Sarah, Dec 7: "do all professional international"): soccer, rugby, cricket, AFL, NRL, baseball,
    # basketball, hockey, volleyball and table tennis halls; names already on the list are left out
    VWORLD = [
     ('Kenilworth Road', 4, []),
     ("St Mary's Stadium", 4, []),
     ('The Den', 4, []),
     ('Ashton Gate', 4, []),
     ('Loftus Road', 4, []),
     ('The Valley', 4, []),
     ('Pride Park', 4, []),
     ('Bet365 Stadium', 4, ['Britannia Stadium']),
     ('Estadio de la Cartuja', 4, []),
     ('Estadio de Gran Canaria', 4, []),
     ('Estadio Ciutat de Valencia', 4, []),
     ('Estadio Jose Zorrilla', 4, []),
     ('Estadio Riazor', 4, ['Riazor']),
     ('Estadio Nuevo Los Carmenes', 4, []),
     ('Stadio Luigi Ferraris', 4, ['Marassi']),
     ('Stadio Olimpico Grande Torino', 4, ['Stadio Olimpico di Torino']),
     ("Stadio Marc'Antonio Bentegodi", 4, ['Bentegodi']),
     ('Stadio Friuli', 4, ['Bluenergy Stadium']),
     ('Stadio Via del Mare', 4, []),
     ('Stadio Carlo Castellani', 4, []),
     ('Unipol Domus', 4, []),
     ('Stadio Giuseppe Sinigaglia', 4, []),
     ('Stadio Ennio Tardini', 4, ['Tardini']),
     ('Stadio Mapei', 4, ['Mapei Stadium']),
     ('Weserstadion', 4, []),
     ('Borussia-Park', 4, []),
     ('RheinEnergieStadion', 4, []),
     ('Volkswagen Arena', 4, []),
     ('Mewa Arena', 4, ['Opel Arena']),
     ('Europa-Park Stadion', 4, []),
     ('PreZero Arena', 4, ['Rhein-Neckar-Arena']),
     ('WWK Arena', 4, []),
     ('Stadion An der Alten Forsterei', 4, ['Alte Forsterei']),
     ('Millerntor-Stadion', 4, ['Millerntor']),
     ('Voith-Arena', 4, []),
     ('Heinz von Heiden Arena', 4, []),
     ('Merkur Spiel-Arena', 4, ['Esprit Arena']),
     ('Max-Morlock-Stadion', 4, []),
     ('Parc des Sports Marcel Picot', 4, []),
     ('Stade Geoffroy-Guichard', 3, ['Geoffroy-Guichard']),
     ('Stade de la Beaujoire', 4, []),
     ('Stade Bollaert-Delelis', 4, ['Bollaert']),
     ('Roazhon Park', 4, []),
     ('Stade de la Meinau', 4, []),
     ('Matmut Atlantique', 4, []),
     ('Stadium de Toulouse', 4, []),
     ('Stade Francis-Le Ble', 4, []),
     ('Abe Lenstra Stadion', 4, []),
     ('Stadion Galgenwaard', 4, []),
     ('De Grolsch Veste', 4, []),
     ('Estadio Municipal de Braga', 4, []),
     ('Pittodrie Stadium', 4, ['Pittodrie']),
     ('Tynecastle Park', 4, ['Tynecastle']),
     ('Easter Road', 4, []),
     ('Ali Sami Yen Stadium', 4, []),
     ('OAKA', 4, ['Olympic Stadium of Athens', 'Spyros Louis']),
     ('Toumba Stadium', 4, []),
     ('Estadio Libertadores de America', 4, []),
     ('Estadio Presidente Peron', 4, ['El Cilindro']),
     ('Estadio Mario Alberto Kempes', 4, []),
     ('Estadio Gran Parque Central', 4, []),
     ('Estadio Campeon del Siglo', 4, []),
     ('Estadio Monumental David Arellano', 4, []),
     ('Estadio El Campin', 4, ['El Campin']),
     ('Estadio Atanasio Girardot', 4, []),
     ('Estadio Metropolitano Roberto Melendez', 4, []),
     ('Estadio Alejandro Villanueva', 4, ['Matute']),
     ('Estadio Monumental U', 4, []),
     ('Estadio Rodrigo Paz Delgado', 4, ['Casa Blanca']),
     ('Arena da Baixada', 4, ['Ligga Arena']),
     ('Arena do Gremio', 4, []),
     ('Sao Januario', 4, []),
     ('Vila Belmiro', 4, []),
     ('Arena MRV', 4, []),
     ('Estadio Olimpico Universitario', 4, []),
     ('Estadio Cuauhtemoc', 4, []),
     ('Estadio Corona', 4, ['TSM Corona']),
     ('Estadio Nemesio Diez', 4, ['La Bombonera de Toluca']),
     ('Estadio Ciudad de los Deportes', 4, ['Estadio Azul']),
     ('Estadio Hidalgo', 4, []),
     ('Estadio Caliente', 4, []),
     ('Estadio Victoria', 4, []),
     ('Kingdom Arena', 4, []),
     ('King Abdullah Sports City', 4, ['The Jewel']),
     ('Al-Awwal Park', 4, ['Mrsool Park']),
     ('Jalan Besar Stadium', 4, []),
     ('Cairo International Stadium', 4, []),
     ('Stade Mohammed V', 4, []),
     ('Moses Mabhida Stadium', 4, []),
     ('Cape Town Stadium', 4, ['DHL Stadium']),
     ('Thomond Park', 4, []),
     ('Stade Ernest-Wallon', 4, []),
     ('Stade Marcel-Michelin', 4, []),
     ('Stade Mayol', 4, []),
     ('Paris La Defense Arena', 4, ['U Arena']),
     ('Welford Road', 4, ['Mattioli Woods Welford Road']),
     ('Kingsholm', 4, []),
     ('Sandy Park', 4, []),
     ('The Rec', 4, ['Recreation Ground (Bath)']),
     ("Franklin's Gardens", 4, ["cinch Stadium at Franklin's Gardens"]),
     ('Ravenhill', 4, ['Kingspan Stadium', 'Affidea Stadium']),
     ('RDS Arena', 4, []),
     ('Rodney Parade', 4, []),
     ('Scotstoun Stadium', 4, []),
     ('Sky Stadium', 4, ['Westpac Stadium', 'Wellington Regional Stadium']),
     ('Forsyth Barr Stadium', 4, []),
     ('Orangetheory Stadium', 4, []),
     ('DW Stadium', 4, ['Brick Community Stadium', 'JJB Stadium']),
     ('Totally Wicked Stadium', 4, []),
     ('Craven Park', 4, []),
     ('Brookvale Oval', 4, ['4 Pines Park']),
     ('Leichhardt Oval', 4, []),
     ('Shark Park', 4, ['PointsBet Stadium']),
     ('Penrith Stadium', 4, ['BlueBet Stadium']),
     ('Western Sydney Stadium', 4, ['CommBank Stadium', 'Bankwest Stadium', 'Parramatta Stadium']),
     ('AAMI Park', 4, ['Melbourne Rectangular Stadium']),
     ('McDonald Jones Stadium', 4, []),
     ('Queensland Country Bank Stadium', 4, []),
     ('Cbus Super Stadium', 4, []),
     ('GIO Stadium', 4, ['Canberra Stadium']),
     ('GMHBA Stadium', 4, ['Kardinia Park']),
     ('People First Stadium', 4, ['Carrara Stadium', 'Metricon Stadium']),
     ('Sydney Showground Stadium', 4, ['Engie Stadium']),
     ('Bellerive Oval', 4, ['Blundstone Arena']),
     ('Manuka Oval', 4, []),
     ('Hagley Oval', 4, []),
     ('Seddon Park', 4, []),
     ('Sophia Gardens', 4, []),
     ('Riverside Ground', 4, ['Chester-le-Street']),
     ('Grace Road', 4, []),
     ('County Ground', 4, []),
     ('MA Chidambaram Stadium', 4, ['Chepauk']),
     ('Rajiv Gandhi International Cricket Stadium', 4, []),
     ('Sawai Mansingh Stadium', 4, []),
     ('Punjab Cricket Association Stadium', 4, ['Mohali']),
     ('Holkar Stadium', 4, []),
     ('Ekana Stadium', 4, []),
     ('National Stadium Karachi', 4, []),
     ('Rawalpindi Cricket Stadium', 4, []),
     ('Multan Cricket Stadium', 4, []),
     ('R. Premadasa Stadium', 4, []),
     ('Pallekele International Cricket Stadium', 4, []),
     ('Shere Bangla National Stadium', 4, ['Mirpur']),
     ('SuperSport Park', 4, ['Centurion']),
     ('Kingsmead', 4, []),
     ("St George's Park", 4, []),
     ('Bourda', 4, []),
     ('Daren Sammy Cricket Ground', 4, []),
     ('Meiji Jingu Stadium', 4, ['Jingu Stadium']),
     ('Kyocera Dome Osaka', 4, ['Osaka Dome']),
     ('Nagoya Dome', 4, ['Vantelin Dome Nagoya']),
     ('Fukuoka Dome', 4, ['Mizuho PayPay Dome Fukuoka', 'PayPay Dome']),
     ('Es Con Field Hokkaido', 4, []),
     ('Sapporo Dome', 4, []),
     ('Gocheok Sky Dome', 4, []),
     ('Taipei Dome', 4, []),
     ('Estadio Quisqueya', 4, []),
     ('Estadio Alfredo Harp Helu', 4, []),
     ('Estadio Panamericano', 4, []),
     ('Movistar Arena', 4, []),
     ('WiZink Center', 4, ['Palacio de los Deportes de Madrid']),
     ('Unipol Forum', 4, ['Mediolanum Forum', 'Forum di Assago']),
     ('OAKA Indoor Hall', 4, []),
     ('Peace and Friendship Stadium', 4, []),
     ('Sinan Erdem Dome', 4, []),
     ('Zalgirio Arena', 4, []),
     ('Stark Arena', 4, ['Belgrade Arena', 'Kombank Arena']),
     ('Ulker Sports Arena', 4, []),
     ('Menora Mivtachim Arena', 4, []),
     ('Hallenstadion', 4, []),
     ('Avicii Arena', 4, ['Ericsson Globe', 'The Globe']),
     ('Hartwall Arena', 4, ['Helsinki Halli']),
     ('Spodek', 4, []),
     ('Atlas Arena', 4, []),
     ('Ariake Arena', 4, []),
     ('Tokyo Metropolitan Gymnasium', 4, []),
     ('Shanghai Oriental Sports Center', 4, []),
     ('Cadillac Arena', 4, ['LeSports Center', 'MasterCard Center']),
     ('Nippon Budokan', 3, ['Budokan']),
     ('Ryogoku Kokugikan', 3, ['Kokugikan']),
    ]
    # Elite and multi-use venues (Sarah, Dec 8: Hayward Field was a brick): college-owned or
    # multi-use places that host pro or elite events (Diamond League, majors, NASCAR, Triple Crown, Olympics).
    VELITE = [
     ('Hayward Field', 3, ['Historic Hayward Field']),
     ('Franklin Field', 3, []),
     ('Icahn Stadium', 4, []),
     ('Drake Stadium', 4, []),
     ('Bislett Stadium', 3, ['Bislett']),
     ('Letzigrund', 4, ['Stadion Letzigrund']),
     ('Stade Charlety', 4, []),
     ('Alexander Stadium', 4, []),
     ('Silesian Stadium', 4, ['Stadion Slaski']),
     ('Japan National Stadium', 3, ['New National Stadium', 'National Stadium Tokyo']),
     ('Panathenaic Stadium', 4, ['Kallimarmaro']),
     ('Foro Italico', 3, []),
     ('John Cain Arena', 4, ['Melbourne Arena', 'Hisense Arena', 'Vodafone Arena']),
     ('Caja Magica', 4, []),
     ('Lindner Family Tennis Center', 4, []),
     ('IGA Stadium', 4, ['Uniprix Stadium']),
     ('Sobeys Stadium', 4, ['Rexall Centre']),
     ("Queen's Club", 4, ['Queens Club']),
     ('Monte-Carlo Country Club', 4, []),
     ('Ariake Coliseum', 4, []),
     ('Riviera Country Club', 4, ['Riviera']),
     ('Merion Golf Club', 4, ['Merion']),
     ('Winged Foot', 4, ['Winged Foot Golf Club']),
     ('Baltusrol', 4, ['Baltusrol Golf Club']),
     ('Bay Hill', 4, ['Bay Hill Club']),
     ('Quail Hollow', 4, ['Quail Hollow Club']),
     ('Southern Hills', 4, ['Southern Hills Country Club']),
     ('The Olympic Club', 4, ['Olympic Club']),
     ('TPC Scottsdale', 4, []),
     ('Harbour Town Golf Links', 4, ['Harbour Town']),
     ('Oakland Hills', 4, ['Oakland Hills Country Club']),
     ('Medinah', 4, ['Medinah Country Club']),
     ('Chambers Bay', 4, []),
     ('East Lake Golf Club', 4, ['East Lake']),
     ('Turnberry', 4, ['Trump Turnberry']),
     ('Royal Lytham & St Annes', 4, ['Royal Lytham']),
     ('Turner Field', 3, ['Centennial Olympic Stadium', 'Center Parc Stadium', 'Georgia State Stadium']),
     ('Atlanta-Fulton County Stadium', 3, ['Fulton County Stadium']),
     ('Milwaukee County Stadium', 4, ['County Stadium']),
     ('Alamodome', 3, []),
     ('Sun Devil Stadium', 3, ['Mountain America Stadium']),
     ('Cotton Bowl', 3, ['Cotton Bowl Stadium', 'Fair Park Stadium']),
     ('Camping World Stadium', 3, ['Citrus Bowl', 'Florida Citrus Bowl']),
     ('Aloha Stadium', 4, []),
     ('Yale Bowl', 4, []),
     ('Harvard Stadium', 4, []),
     ('Rice-Eccles Stadium', 4, []),
     ('Simmons Bank Liberty Stadium', 4, ['Liberty Bowl Memorial Stadium', 'Liberty Bowl']),
     ('Bobby Dodd Stadium', 4, []),
     ('Sun Bowl', 4, ['Sun Bowl Stadium']),
     ('Tulane Stadium', 4, []),
     ('Kezar Stadium', 4, []),
     ('Cow Palace', 4, []),
     ('Matthew Knight Arena', 4, []),
     ('Herb Brooks Arena', 3, ['Lake Placid Olympic Center']),
     ('Utah Olympic Oval', 4, []),
     ('MGM Grand Garden Arena', 3, []),
     ('Keeneland', 3, []),
     ('Del Mar Racetrack', 4, ['Del Mar']),
     ('Gulfstream Park', 4, []),
     ('Oaklawn Park', 4, []),
     ('Hollywood Park', 4, []),
     ('Charlotte Motor Speedway', 3, ['Lowe\'s Motor Speedway']),
     ('Darlington Raceway', 3, ['Darlington']),
     ('Phoenix Raceway', 4, ['Phoenix International Raceway', 'ISM Raceway']),
     ('Las Vegas Motor Speedway', 4, []),
     ('Pocono Raceway', 4, ['Pocono']),
     ('Michigan International Speedway', 4, ['MIS', 'Michigan Speedway', 'Michigan']),
     ('Texas Motor Speedway', 4, []),
     ('Kansas Speedway', 4, []),
     ('EchoPark Speedway', 4, ['Atlanta Motor Speedway']),
     ('Richmond Raceway', 4, ['Richmond International Raceway']),
     ('Dover Motor Speedway', 4, ['Dover International Speedway', 'Dover Downs']),
     ('Homestead-Miami Speedway', 4, []),
     ('Sonoma Raceway', 4, ['Sears Point', 'Infineon Raceway']),
     ('Road America', 4, []),
     ('Long Beach Street Circuit', 4, ['Long Beach', 'Grand Prix of Long Beach']),
     # NASCAR / IndyCar / sports-car tracks (Sarah, Dec 8: keep every NASCAR venue)
     ('Nashville Superspeedway', 4, []),
     ('Nashville Fairgrounds Speedway', 4, ['Fairgrounds Speedway']),
     ('Chicagoland Speedway', 4, []),
     ('Chicago Street Course', 4, []),
     ('Kentucky Speedway', 4, []),
     ('Iowa Speedway', 4, []),
     ('World Wide Technology Raceway', 4, ['Gateway Motorsports Park', 'Gateway International Raceway', 'WWT Raceway']),
     ('New Hampshire Motor Speedway', 4, ['New Hampshire International Speedway', 'Loudon']),
     ('Auto Club Speedway', 4, ['California Speedway', 'Fontana']),
     ('North Wilkesboro Speedway', 4, ['North Wilkesboro']),
     ('Rockingham Speedway', 4, ['North Carolina Speedway', 'Rockingham']),
     ('Bowman Gray Stadium', 4, ['Bowman Gray']),
     ('Eldora Speedway', 4, ['Eldora']),
     ('Knoxville Raceway', 4, []),
     ('Milwaukee Mile', 4, []),
     ('Nazareth Speedway', 4, []),
     ('Mid-Ohio Sports Car Course', 4, ['Mid-Ohio']),
     ('Barber Motorsports Park', 4, ['Barber']),
     ('Streets of St. Petersburg', 4, ['St. Petersburg street circuit', 'Grand Prix of St. Petersburg']),
     ('Exhibition Place', 4, ['Toronto street circuit']),
     ('Portland International Raceway', 4, []),
     ('Thompson Speedway', 4, []),
     ('Sebring International Raceway', 4, ['Sebring']),
     ('Michelin Raceway Road Atlanta', 4, ['Road Atlanta']),
     ('Lime Rock Park', 4, ['Lime Rock']),
     ('Virginia International Raceway', 4, ['VIR']),
    ]
    VAL4 = {'Arena Corinthians': ['Neo Quimica Arena'], 'Laguna Seca': ['WeatherTech Raceway Laguna Seca', 'Mazda Raceway Laguna Seca'], 'Charlotte Motor Speedway': ['Charlotte Roval']}
    VAL2.update(VAL4)
    VAL2.update({k: VAL2.get(k, []) + v for k, v in {'Empower Field at Mile High': ['Sports Authority Field at Mile High'], 'Arrowhead Stadium': ['GEHA Field at Arrowhead Stadium'],
                 'Delta Center': ['Vivint Smart Home Arena'], 'Angel Stadium': ['Edison Field'], 'The Palace of Auburn Hills': ['Palace of Auburn Hills'],
                 'Giants Stadium': ['Meadowlands', 'Meadowlands Stadium']}.items()})   # Dec 11 old-name gaps
    for vn, al in VAL2.items(): VAL[vn] = VAL.get(vn, []) + [a for a in al if a not in VAL.get(vn, [])]
    for c in CATS:
        if c.id == 'venue':
            for n, t, al in VNEW + VINTL + VWORLD + VELITE: c.add(n, t, al)
            taken = {key(x): k for k, e in c.e.items() for x in [e[0]] + [a for a in e[2:] if isinstance(a, str)]}
            for vn, al in VAL.items():
                e = c.e.get(key(vn))
                if not e: raise SystemExit('venue alias target missing: ' + vn)
                for a in al:
                    if taken.get(key(a), key(vn)) != key(vn): raise SystemExit(f'venue alias {a} already belongs to {taken[key(a)]}')
                    if a not in e: e.append(a); taken[key(a)] = key(vn)
            # every club ground in ~50 pro soccer leagues incl. second divisions (build/wiki_venues.py; Sarah, Dec 8: Åråsen Stadion was a brick)
            if os.path.exists(D + 'venues_world.json'):
                GENERIC = {'stadion', 'stadium', 'arena', 'estadio', 'stade', 'stadio', 'ground', 'park'}
                for lg, (_, rows) in sorted(json.load(open(D + 'venues_world.json')).items()):
                    for tgt, shown in rows:
                        n = re.sub(r'\s*\([^)]*\)$', '', tgt).strip(); sh = re.sub(r'\s*\([^)]*\)$', '', shown).strip()
                        if not n or ':' in n: continue
                        al = [sh] if key(sh) != key(n) and len(sh) >= 5 and sh.lower() not in GENERIC else []
                        k0 = taken.get(key(n), key(n))   # a former name or alias of a listed venue joins that venue
                        al = [x for x in al if taken.get(key(x), k0) == k0]
                        if k0 in c.e:
                            e = c.e[k0]
                            for x in al + ([n] if k0 != key(n) else []):
                                if x not in e and key(x) != key(e[0]): e.append(x)
                        else: c.add(n, 4, al)
                        for x in [n] + al: taken.setdefault(key(x), k0)

    # ---------- Sarah's Dec 8 edits to the Dec 10-15 games (swapped in by SLATE_EDIT in site/index.html) ----------
    best = {}                                   # best known tier for a name across every prompt built so far
    for c_ in CATS + new:
        for k_, e_ in c_.e.items(): best[k_] = min(best.get(k_, 9), e_[1])
    btier = lambda n, d=4: min(best.get(key(n), 9), d)
    def fam_v(fam, name):
        for f in FAMS:
            if f['fam'] == fam:
                for v, names in f['variants'].items():
                    if v == name or v.startswith(name + ' '): return set(names)
        return set()
    def lahman(teams):
        return {g['mname'](r['playerID']) for r in csv.DictReader(open(g['L'] + 'Appearances.csv'))
                if (r['teamID'], int(r['yearID'])) in teams and r['playerID'] in g['P']}
    CITY = json.load(open(D + 'cities.json', encoding='utf-8')) if os.path.exists(D + 'cities.json') else None
    if CITY:
        lv = set().union(*CITY['lv'].values()) | fam_v('nhl_team', 'Vegas Golden Knights')
        cat('city_lv', 'Las Vegas', 'Name anyone who has played for a Las Vegas pro team (Vegas years only).',
            'Raiders 2020 on, Golden Knights, Aces 2018 on, plus the Aviators/51s/Stars, Silver Knights, Wranglers, Thunder, Lights FC and other Vegas pro teams.',
            [(n, btier(n)) for n in sorted(lv)], fam='city',
            warm=['Davante Adams', 'Derek Carr', "A'ja Wilson", 'Marc-Andre Fleury', 'Jack Eichel', 'Josh Jacobs', 'Maxx Crosby', 'Kelsey Plum', 'Mark Stone', 'Brock Bowers'])
        dodgers = {(t, y) for y in range(1958, 2021) for t in ('LAN',)} | {('LAA', y) for y in list(range(1961, 1966)) + list(range(2005, 2021))}
        la = (set().union(*CITY['la'].values()) | lahman(dodgers) | fam_v('mlb_team', 'Dodgers') | fam_v('mlb_team', 'Angels')
              | fam_v('nba_team', 'Los Angeles Lakers') | fam_v('nba_team', 'LA Clippers') | fam_v('nhl_alltime', 'Los Angeles Kings')
              | fam_v('wnba_alltime', 'Los Angeles Sparks'))
        cat('city_la', 'Los Angeles', 'Name anyone who has played for an LA pro team (LA years only).',
            'Lakers, Clippers, Dodgers, Angels (as Los Angeles), Rams and Chargers in LA, Raiders 1982-94, Kings, Sparks, Galaxy, LAFC, Angel City, Chivas USA and other LA pro teams.',
            [(n, btier(n)) for n in sorted(la)], fam='city',
            warm=['Kobe Bryant', 'LeBron James', 'Magic Johnson', 'Shohei Ohtani', 'Clayton Kershaw', 'Mike Trout', 'Wayne Gretzky', 'Matthew Stafford', 'Kawhi Leonard', 'Shaquille O\'Neal', 'Mookie Betts', 'Candace Parker'])
    # More city, conference and division prompts (Sarah, Dec 8: "let's do more of these types of questions"), day 21+
    def people_of(variants):
        return {n: btier(n) for v in variants.values() for n in v}
    if CITY:
        LAH = {'chi': {('CHN', y) for y in range(1876, 2021)} | {('CHA', y) for y in range(1901, 2021)},
               'ny': {(t, y) for t in ('NYA', 'NYN', 'BRO', 'NY1') for y in range(1883, 2021)},
               'bos': {('BOS', y) for y in range(1901, 2021)} | {('BSN', y) for y in range(1876, 1953)},
               'phi': {('PHI', y) for y in range(1883, 2021)} | {('PHA', y) for y in range(1901, 1955)}}
        REC = {'chi': [('mlb_team', 'Cubs'), ('mlb_team', 'White Sox'), ('nba_team', 'Chicago Bulls'), ('nhl_alltime', 'Chicago Blackhawks'), ('wnba_alltime', 'Chicago Sky')],
               'ny': [('mlb_team', 'Yankees'), ('mlb_team', 'Mets'), ('nba_team', 'New York Knicks'), ('nba_team', 'Brooklyn Nets'), ('nhl_alltime', 'New York Rangers'),
                      ('nhl_alltime', 'New York Islanders'), ('wnba_alltime', 'New York Liberty')],
               'bos': [('mlb_team', 'Red Sox'), ('nba_team', 'Boston Celtics'), ('nhl_alltime', 'Boston Bruins')],
               'phi': [('mlb_team', 'Phillies'), ('nba_team', 'Philadelphia 76ers'), ('nhl_alltime', 'Philadelphia Flyers')]}
        LAB = {'chi': 'Chicago', 'ny': 'New York', 'bos': 'Boston', 'phi': 'Philadelphia'}
        cv = {}
        for c, lab in LAB.items():
            if c in CITY: cv[lab] = set().union(*CITY[c].values()) | lahman(LAH[c]) | set().union(*[fam_v(f, t) for f, t in REC[c]])
        if cv:
            FAMS.append(dict(fam='city', label='Cities', q='Name anyone who has played for a {v} pro team (years in that city only).',
                             hint='Every pro team while it played there: majors, women\'s leagues, minor leagues and old leagues. Boston includes the Patriots and Revolution.',
                             people=people_of(cv), variants=cv, known=5))
        # The sport each city answer played there (Sarah, Dec 14: "Matt Ryan" on the LA prompt is the 12-game Laker, but
        # the Falcons QB's fame, MVP and crowd picks made him a layup). A team category's sport is the sport most of its
        # players are looked up under in fame.json; Lahman and the team-prompt lists add theirs. build.py's namesake rule reads it.
        FJ = json.load(open(D + 'fame.json', encoding='utf-8')) if os.path.exists(D + 'fame.json') else {}
        SG = ('basketball', 'football', 'baseball', 'hockey', 'soccer')
        def cat_sport(names):
            cnt = collections.Counter(s_ for n in names for s_ in SG if (FJ.get(n + '|' + s_) or [None])[0])
            return cnt.most_common(1)[0][0] if cnt else None
        FAM_SPORT = {'mlb_team': 'baseball', 'nba_team': 'basketball', 'wnba_alltime': 'basketball', 'nhl_alltime': 'hockey', 'nhl_team': 'hockey'}
        def sports_of(city, extra):
            out = collections.defaultdict(set)
            for names in CITY.get(city, {}).values():
                s_ = cat_sport(names)
                if s_:
                    for n in names: out[n].add(s_)
            for s_, names in extra:
                for n in names: out[n].add(s_)
            return dict(out)
        AS = {'city_lv': sports_of('lv', [('hockey', fam_v('nhl_team', 'Vegas Golden Knights'))]),
              'city_la': sports_of('la', [('baseball', lahman(dodgers) | fam_v('mlb_team', 'Dodgers') | fam_v('mlb_team', 'Angels')),
                                          ('basketball', fam_v('nba_team', 'Los Angeles Lakers') | fam_v('nba_team', 'LA Clippers') | fam_v('wnba_alltime', 'Los Angeles Sparks')),
                                          ('hockey', fam_v('nhl_alltime', 'Los Angeles Kings'))])}
        for c, lab in LAB.items():
            if c in CITY: AS['city:' + lab] = sports_of(c, [('baseball', lahman(LAH[c]))] + [(FAM_SPORT[f], fam_v(f, t)) for f, t in REC[c]])
        g['ANS_SPORTS'] = AS
    NF = json.load(open(D + 'nfl_franchises.json', encoding='utf-8')) if os.path.exists(D + 'nfl_franchises.json') else None
    if NF:
        DIV = {'AFC East': 'BUF MIA NE NYJ', 'AFC North': 'BAL CIN CLE PIT', 'AFC South': 'HOU IND JAX TEN', 'AFC West': 'DEN KC LV LAC',
               'NFC East': 'DAL NYG PHI WAS', 'NFC North': 'CHI DET GB MIN', 'NFC South': 'ATL CAR NO TB', 'NFC West': 'ARI LA SF SEA'}
        dv = {d_: set().union(*[set(NF.get(t, [])) for t in ts.split()]) for d_, ts in DIV.items()}
        FAMS.append(dict(fam='nfl_div', label='NFL divisions', q='Name anyone who has played for an {v} team (any era).',
                         hint='Franchise history counts (Baltimore Colts, Houston Oilers, Oakland Raiders, St. Louis Rams...). Played in a game.',
                         people={**{n: btier(n) for v in dv.values() for n in v}}, variants=dv, known=5))
    NBF = (g.get('NB') or {}).get('fp', {})
    if NBF:
        NBC = {'NBA Eastern Conference': ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls', 'Cleveland Cavaliers', 'Detroit Pistons',
                                          'Indiana Pacers', 'Miami Heat', 'Milwaukee Bucks', 'New York Knicks', 'Orlando Magic', 'Philadelphia 76ers', 'Toronto Raptors', 'Washington Wizards'],
               'NBA Western Conference': ['Dallas Mavericks', 'Denver Nuggets', 'Golden State Warriors', 'Houston Rockets', 'LA Clippers', 'Los Angeles Lakers', 'Memphis Grizzlies',
                                          'Minnesota Timberwolves', 'New Orleans Pelicans', 'Oklahoma City Thunder', 'Phoenix Suns', 'Portland Trail Blazers', 'Sacramento Kings',
                                          'San Antonio Spurs', 'Utah Jazz'],
               'NBA Atlantic Division': ['Boston Celtics', 'Brooklyn Nets', 'New York Knicks', 'Philadelphia 76ers', 'Toronto Raptors'],
               'NBA Central Division': ['Chicago Bulls', 'Cleveland Cavaliers', 'Detroit Pistons', 'Indiana Pacers', 'Milwaukee Bucks'],
               'NBA Southeast Division': ['Atlanta Hawks', 'Charlotte Hornets', 'Miami Heat', 'Orlando Magic', 'Washington Wizards'],
               'NBA Northwest Division': ['Denver Nuggets', 'Minnesota Timberwolves', 'Oklahoma City Thunder', 'Portland Trail Blazers', 'Utah Jazz'],
               'NBA Pacific Division': ['Golden State Warriors', 'LA Clippers', 'Los Angeles Lakers', 'Phoenix Suns', 'Sacramento Kings'],
               'NBA Southwest Division': ['Dallas Mavericks', 'Houston Rockets', 'Memphis Grizzlies', 'New Orleans Pelicans', 'San Antonio Spurs']}
        nv = {c: set().union(*[{x for x in NBF.get(t, '').split(';') if x} | fam_v('nba_team', t) for t in ts]) for c, ts in NBC.items()}
        if all(nv.values()):
            FAMS.append(dict(fam='nba_conf', label='NBA conferences', q='Name anyone who has played for a current {v} team (any era).',
                             hint='Franchise history counts (SuperSonics, Vancouver Grizzlies, New Jersey Nets...).', people=people_of(nv), variants=nv, known=5))
    WEST = ['Chicago Blackhawks', 'Colorado Avalanche', 'Dallas Stars', 'Minnesota Wild', 'Nashville Predators', 'St. Louis Blues', 'Winnipeg Jets',
            'Anaheim Ducks', 'Calgary Flames', 'Edmonton Oilers', 'Los Angeles Kings', 'San Jose Sharks', 'Vancouver Canucks']
    N16 = json.load(open(D + 'nhl_teams_2016.json', encoding='utf-8')) if os.path.exists(D + 'nhl_teams_2016.json') else {}
    if all(fam_v('nhl_alltime', t) for t in WEST) and all(k in N16 for k in ('SEA', 'UTA', 'VGK')):
        west = set().union(*[fam_v('nhl_alltime', t) | fam_v('nhl_team', t) for t in WEST]) | set().union(*[set(N16[k]) for k in ('SEA', 'UTA', 'VGK')])
        if CITY: west |= set(CITY['lv'].get('Vegas Golden Knights players', []))
        cat('conf_nhlw', 'NHL West', 'Name anyone who has played for a current NHL Western Conference team (any era).',
            'Blackhawks, Avalanche, Stars, Wild, Predators, Blues, Mammoth, Jets, Ducks, Flames, Oilers, Kings, Sharks, Kraken, Canucks, Golden Knights. Franchise history counts.',
            [(n, btier(n, npeople.get(n, 4))) for n in sorted(west)], fam='conf',
            warm=['Wayne Gretzky', 'Connor McDavid', 'Nathan MacKinnon', 'Patrick Kane', 'Jonathan Toews', 'Leon Draisaitl', 'Joe Sakic', 'Bobby Hull', 'Teemu Selanne', 'Jarome Iginla'])
    # Dec 8 (coordinator, Sarah's 100-days-no-repeats goal): more easy prompts for each slot from day 21
    if CITY:
        LAH2 = {'dal': {('TEX', y) for y in range(1972, 2021)}, 'mia': {(t, y) for t in ('FLO', 'MIA') for y in range(1993, 2021)},
                'pit': {('PIT', y) for y in range(1887, 2021)}, 'det': {('DET', y) for y in range(1901, 2021)}, 'tor': {('TOR', y) for y in range(1977, 2021)},
                'was': {('WS1', y) for y in range(1901, 1961)} | {('WS2', y) for y in range(1961, 1972)} | {('WAS', y) for y in range(2005, 2021)},
                'atl': {('ATL', y) for y in range(1966, 2021)}, 'den': {('COL', y) for y in range(1993, 2021)},
                'sea': {('SEA', y) for y in range(1977, 2021)} | {('SE1', 1969)}, 'hou': {('HOU', y) for y in range(1962, 2021)},
                'sf': {('SFN', y) for y in range(1958, 2021)} | {('OAK', y) for y in range(1968, 2021)}, 'min': {('MIN', y) for y in range(1961, 2021)}}
        MLB2 = {'dal': ['Rangers'], 'mia': ['Marlins'], 'pit': ['Pirates'], 'det': ['Tigers'], 'tor': ['Blue Jays'], 'was': ['Nationals'], 'atl': ['Braves'],
                'den': ['Rockies'], 'sea': ['Mariners'], 'hou': ['Astros'], 'sf': ['Giants', 'Athletics'], 'min': ['Twins']}
        LAB2 = {'dal': 'Dallas-Fort Worth', 'mia': 'Miami', 'pit': 'Pittsburgh', 'det': 'Detroit', 'tor': 'Toronto', 'was': 'Washington, D.C.', 'atl': 'Atlanta',
                'den': 'Denver', 'sea': 'Seattle', 'hou': 'Houston', 'sf': 'Bay Area', 'min': 'Minnesota'}
        R = lambda t, a, b: {(t, y) for y in range(a, b + 1)}
        LAH2.update({'phx': R('ARI', 1998, 2020), 'cle': R('CLE', 1901, 2020), 'stl': R('SLN', 1892, 2020) | R('SLA', 1902, 1953),
                     'kc': R('KC1', 1955, 1967) | R('KCA', 1969, 2020), 'bal': R('BAL', 1954, 2020), 'mil': R('ML1', 1953, 1965) | R('ML4', 1970, 1997) | R('MIL', 1998, 2020),
                     'tb': R('TBA', 1998, 2020), 'sd': R('SDN', 1969, 2020), 'cin': R('CIN', 1890, 2020), 'mtl': R('MON', 1969, 2004),
                     'ind': set(), 'clt': set(), 'van': set(), 'nsh': set(), 'nola': set(), 'pdx': set(), 'slc': set()})
        MLB2.update({'phx': ['Diamondbacks'], 'cle': ['Guardians'], 'stl': ['Cardinals'], 'kc': ['Royals'], 'bal': ['Orioles'], 'mil': ['Brewers'], 'tb': ['Rays'],
                     'sd': ['Padres'], 'cin': ['Reds'], 'mtl': [], 'ind': [], 'clt': [], 'van': [], 'nsh': [], 'nola': [], 'pdx': [], 'slc': []})
        LAB2.update({'phx': 'Phoenix', 'cle': 'Cleveland', 'stl': 'St. Louis', 'kc': 'Kansas City', 'bal': 'Baltimore', 'mil': 'Milwaukee', 'tb': 'Tampa Bay',
                     'sd': 'San Diego', 'cin': 'Cincinnati', 'ind': 'Indianapolis', 'clt': 'Charlotte', 'mtl': 'Montreal', 'van': 'Vancouver', 'nsh': 'Nashville',
                     'nola': 'New Orleans', 'pdx': 'Portland', 'slc': 'Utah'})
        for f in FAMS:
            if f['fam'] == 'city':
                for c, lab in LAB2.items():
                    if c in CITY:
                        v = set().union(*CITY[c].values()) | lahman(LAH2[c]) | set().union(*[fam_v('mlb_team', t) for t in MLB2[c]])
                        f['variants'][lab] = v
                        for n in v: f['people'].setdefault(n, btier(n))
                        if 'ANS_SPORTS' in g:
                            g['ANS_SPORTS']['city:' + lab] = sports_of(c, [('baseball', lahman(LAH2[c]) | set().union(*[fam_v('mlb_team', t) for t in MLB2[c]]))])
        if 'clubs' in CITY:
            CL = {'Real Madrid CF players': 'Real Madrid', 'FC Barcelona players': 'Barcelona', 'Juventus FC players': 'Juventus', 'AC Milan players': 'AC Milan',
                  'Inter Milan players': 'Inter Milan', 'FC Bayern Munich footballers': 'Bayern Munich', 'Borussia Dortmund players': 'Borussia Dortmund',
                  'Paris Saint-Germain FC players': 'Paris Saint-Germain', 'Atlético Madrid footballers': 'Atlético Madrid', 'AFC Ajax players': 'Ajax',
                  'Celtic F.C. players': 'Celtic', 'Rangers F.C. players': 'Rangers', 'S.L. Benfica footballers': 'Benfica', 'FC Porto players': 'Porto',
                  'Olympique de Marseille players': 'Marseille', 'AS Roma players': 'Roma', 'SSC Napoli players': 'Napoli', 'LA Galaxy players': 'LA Galaxy',
                  'Inter Miami CF players': 'Inter Miami', 'Club América footballers': 'Club América', 'Boca Juniors footballers': 'Boca Juniors',
                  'Club Atlético River Plate footballers': 'River Plate', 'CR Flamengo footballers': 'Flamengo', 'Santos FC players': 'Santos', 'Al-Nassr FC players': 'Al Nassr'}
            clv = {lab: set(CITY['clubs'].get(k, [])) for k, lab in CL.items() if CITY['clubs'].get(k)}
            FAMS.append(dict(fam='club_alltime', label='Clubs', q='Name anyone who has played for {v} (any era).', hint='Men\'s first team, any era, any competition.',
                             people=people_of(clv), variants=clv, known=5))
            # "played for both" soccer pairs (day 21+): Premier League pairs from PL appearances, club pairs from Wikipedia club categories
            spv = {f'{a} and {b} (any era)': clv.get(a, set()) & clv.get(b, set()) for a, b in
                   [('Real Madrid', 'Barcelona'), ('AC Milan', 'Inter Milan'), ('Juventus', 'AC Milan'), ('Juventus', 'Inter Milan'),
                    ('Real Madrid', 'Atlético Madrid'), ('Celtic', 'Rangers'), ('Boca Juniors', 'River Plate')]}
            # Premier League by city/region (day 21+), the soccer cousin of the city prompts
            PLC = {'London': ['Arsenal', 'Chelsea', 'Tottenham Hotspur', 'West Ham United', 'Crystal Palace', 'Fulham', 'Brentford', 'Queens Park Rangers', 'Charlton Athletic', 'Wimbledon'],
                   'Manchester': ['Manchester United', 'Manchester City'], 'Merseyside': ['Liverpool', 'Everton'],
                   'the North East': ['Newcastle United', 'Sunderland', 'Middlesbrough'],
                   'the Midlands': ['Aston Villa', 'Wolves', 'West Bromwich Albion', 'Leicester City', 'Nottingham Forest', 'Birmingham City', 'Coventry City', 'Derby County', 'Stoke City'],
                   'Yorkshire': ['Leeds United', 'Sheffield United', 'Sheffield Wednesday', 'Bradford City', 'Barnsley', 'Hull City', 'Huddersfield Town']}
            plc = {}
            for reg, clubs in PLC.items():
                miss = [c for c in clubs if not fam_v('epl_alltime', c)]
                if miss: print('  pl_city missing', reg, miss)
                plc[reg] = set().union(*[fam_v('epl_alltime', c) for c in clubs])
            print('  pl_city sizes', {k: len(v) for k, v in plc.items()})
            FAMS.append(dict(fam='pl_city', label='Premier League map', q='Name a player who has played for a {v} club in the Premier League.',
                             hint='1992-93 to today, one appearance counts.', people=people_of(plc), variants=plc, min=150, known=5))
            FAMS.append(dict(fam='soc_pair', label='Both sides', q='Name a player who has played for both {v}.', hint='One appearance for each counts.',
                             people=people_of(spv), variants=spv, min=40, known=2))
    if NF:
        BIGN = {'Dallas Cowboys': 'DAL', 'Green Bay Packers': 'GB', 'Pittsburgh Steelers': 'PIT', 'New England Patriots': 'NE', 'San Francisco 49ers': 'SF',
                'Chicago Bears': 'CHI', 'New York Giants': 'NYG', 'Philadelphia Eagles': 'PHI', 'Kansas City Chiefs': 'KC', 'Las Vegas Raiders (Oakland and LA count)': 'LV',
                'Denver Broncos': 'DEN', 'Miami Dolphins': 'MIA'}
        nav = {lab: set(NF.get(t, [])) for lab, t in BIGN.items()}
        FAMS.append(dict(fam='nfl_alltime', label='NFL by team', q='Name anyone who has played for the {v} (any era).', hint='Played in a game for the franchise, any era.',
                         people=people_of(nav), variants=nav, known=5))
    for f in FAMS:
        if f['fam'] == 'nfl_college':
            fr = g['fam_rows']
            for sc, lab in [('Oklahoma', 'Oklahoma'), ('UCLA', 'UCLA'), ('Auburn', 'Auburn'), ('Washington', 'Washington'), ('Arizona State', 'Arizona State'),
                            ('Wisconsin', 'Wisconsin'), ('Oregon', 'Oregon'), ('Iowa', 'Iowa'), ('California', 'Cal'), ('Michigan State', 'Michigan State'),
                            ('North Carolina', 'North Carolina'), ('Colorado', 'Colorado'), ('Arkansas', 'Arkansas'), ('Mississippi', 'Ole Miss'),
                            ('South Carolina', 'South Carolina'), ('Virginia Tech', 'Virginia Tech'), ('Kentucky', 'Kentucky'), ('Boston College', 'Boston College'),
                            ('BYU', 'BYU'), ('Utah', 'Utah'), ('Missouri', 'Missouri')]:
                if sc in fr and lab not in f['variants']: f['variants'][lab] = set(fr[sc])
            f['known'] = 3   # the added schools have fewer household names; the first 20 all have 5+
            # Sarah, Dec 10: one prompt each for the biggest NFL producers still missing (day 21+). Their stars are
            # ranked by Wikipedia reads, not the hand star list, so they pass without hand-picked stars.
            NEW13 = [('Iowa', 'Iowa'), ('Arizona State', 'Arizona State'), ('Maryland', 'Maryland'), ('Purdue', 'Purdue'), ('Illinois', 'Illinois'),
                     ('Colorado', 'Colorado'), ('Virginia Tech', 'Virginia Tech'), ('Virginia', 'Virginia'), ('Kentucky', 'Kentucky'), ('Baylor', 'Baylor'),
                     ('N.C. State', 'NC State'), ('Georgia Tech', 'Georgia Tech'), ('Missouri', 'Missouri')]
            for sc, lab in NEW13:
                if sc in fr: f['variants'][lab] = set(fr[sc])
            f['known_v'] = {lab: 0 for sc, lab in NEW13}
    # "played for both" pairs, more NFL feats and more NBA countries (day 21+)
    if NF:
        NP = [('Cowboys', 'DAL', 'Eagles', 'PHI'), ('Cowboys', 'DAL', 'Giants', 'NYG'), ('Packers', 'GB', 'Bears', 'CHI'), ('Packers', 'GB', 'Vikings', 'MIN'),
              ('Steelers', 'PIT', 'Ravens', 'BAL'), ('Steelers', 'PIT', 'Browns', 'CLE'), ('Patriots', 'NE', 'Jets', 'NYJ'), ('Chiefs', 'KC', 'Raiders', 'LV'),
              ('49ers', 'SF', 'Seahawks', 'SEA'), ('Broncos', 'DEN', 'Raiders', 'LV'), ('Giants', 'NYG', 'Eagles', 'PHI'), ('Bears', 'CHI', 'Lions', 'DET'),
              ('Patriots', 'NE', 'Colts', 'IND'), ('49ers', 'SF', 'Rams', 'LA'), ('Patriots', 'NE', 'Dolphins', 'MIA'), ('Commanders', 'WAS', 'Cowboys', 'DAL'),
              ('Jets', 'NYJ', 'Giants', 'NYG'), ('Bills', 'BUF', 'Dolphins', 'MIA'), ('Chiefs', 'KC', 'Broncos', 'DEN'), ('Chargers', 'LAC', 'Raiders', 'LV'),
              ('Chiefs', 'KC', 'Chargers', 'LAC'), ('Bills', 'BUF', 'Patriots', 'NE'), ('Colts', 'IND', 'Titans', 'TEN'), ('Saints', 'NO', 'Falcons', 'ATL'),
              ('Panthers', 'CAR', 'Saints', 'NO'), ('Buccaneers', 'TB', 'Saints', 'NO'), ('Buccaneers', 'TB', 'Falcons', 'ATL'), ('Cardinals', 'ARI', 'Rams', 'LA'),
              ('Seahawks', 'SEA', 'Cardinals', 'ARI'), ('Texans', 'HOU', 'Titans', 'TEN'), ('Jaguars', 'JAX', 'Colts', 'IND'), ('Bengals', 'CIN', 'Browns', 'CLE'),
              ('Bengals', 'CIN', 'Steelers', 'PIT'), ('Ravens', 'BAL', 'Browns', 'CLE'), ('Lions', 'DET', 'Vikings', 'MIN'), ('Bears', 'CHI', 'Vikings', 'MIN'),
              ('Packers', 'GB', 'Lions', 'DET'), ('Eagles', 'PHI', 'Commanders', 'WAS'), ('Giants', 'NYG', 'Commanders', 'WAS'), ('Cowboys', 'DAL', '49ers', 'SF'),
              ('Raiders', 'LV', '49ers', 'SF'), ('Jets', 'NYJ', 'Dolphins', 'MIA'), ('Bills', 'BUF', 'Jets', 'NYJ'),
              ('Broncos', 'DEN', 'Chargers', 'LAC'), ('Seahawks', 'SEA', 'Rams', 'LA'), ('Falcons', 'ATL', 'Panthers', 'CAR'), ('Buccaneers', 'TB', 'Panthers', 'CAR'),
              ('Jaguars', 'JAX', 'Titans', 'TEN'), ('Texans', 'HOU', 'Colts', 'IND'), ('Packers', 'GB', 'Cowboys', 'DAL'), ('Patriots', 'NE', 'Giants', 'NYG'),
              ('Steelers', 'PIT', 'Cowboys', 'DAL'), ('Chiefs', 'KC', 'Rams', 'LA'), ('Eagles', 'PHI', 'Steelers', 'PIT'), ('Bears', 'CHI', 'Giants', 'NYG')]
        npv = {f'{a} and {b}': set(NF.get(x, [])) & set(NF.get(y, [])) for a, x, b, y in NP}
        FAMS.append(dict(fam='nfl_pair', label='Both sides', q='Name anyone who has played for both the {v} (any era).', hint='Played in a game for each franchise, any era.',
                         people=people_of(npv), variants=npv, min=40, known=3))
    if NBF:
        BP = [('Lakers', 'Los Angeles Lakers', 'Celtics', 'Boston Celtics'), ('Knicks', 'New York Knicks', 'Bulls', 'Chicago Bulls'), ('Heat', 'Miami Heat', 'Cavaliers', 'Cleveland Cavaliers'),
              ('Lakers', 'Los Angeles Lakers', 'Clippers', 'LA Clippers'), ('Knicks', 'New York Knicks', 'Nets', 'Brooklyn Nets'), ('Celtics', 'Boston Celtics', '76ers', 'Philadelphia 76ers'),
              ('Warriors', 'Golden State Warriors', 'Lakers', 'Los Angeles Lakers'), ('Spurs', 'San Antonio Spurs', 'Lakers', 'Los Angeles Lakers'), ('Heat', 'Miami Heat', 'Knicks', 'New York Knicks'),
              ('Bulls', 'Chicago Bulls', 'Lakers', 'Los Angeles Lakers'), ('Celtics', 'Boston Celtics', 'Heat', 'Miami Heat'), ('Pistons', 'Detroit Pistons', 'Bulls', 'Chicago Bulls'),
              ('Celtics', 'Boston Celtics', 'Knicks', 'New York Knicks'), ('Lakers', 'Los Angeles Lakers', 'Heat', 'Miami Heat'),
              ('Knicks', 'New York Knicks', 'Lakers', 'Los Angeles Lakers'), ('Rockets', 'Houston Rockets', 'Lakers', 'Los Angeles Lakers'), ('Suns', 'Phoenix Suns', 'Lakers', 'Los Angeles Lakers'),
              ('Mavericks', 'Dallas Mavericks', 'Lakers', 'Los Angeles Lakers'), ('Celtics', 'Boston Celtics', 'Bulls', 'Chicago Bulls'), ('Celtics', 'Boston Celtics', 'Warriors', 'Golden State Warriors'),
              ('Knicks', 'New York Knicks', 'Pistons', 'Detroit Pistons'), ('Knicks', 'New York Knicks', '76ers', 'Philadelphia 76ers'), ('Heat', 'Miami Heat', 'Bulls', 'Chicago Bulls'),
              ('Heat', 'Miami Heat', 'Magic', 'Orlando Magic'), ('Cavaliers', 'Cleveland Cavaliers', 'Lakers', 'Los Angeles Lakers'), ('Cavaliers', 'Cleveland Cavaliers', 'Celtics', 'Boston Celtics'),
              ('Spurs', 'San Antonio Spurs', 'Rockets', 'Houston Rockets'), ('Spurs', 'San Antonio Spurs', 'Celtics', 'Boston Celtics'), ('Warriors', 'Golden State Warriors', 'Rockets', 'Houston Rockets'),
              ('Bucks', 'Milwaukee Bucks', 'Bulls', 'Chicago Bulls'), ('Nets', 'Brooklyn Nets', 'Celtics', 'Boston Celtics'), ('Clippers', 'LA Clippers', 'Warriors', 'Golden State Warriors'),
              ('76ers', 'Philadelphia 76ers', 'Lakers', 'Los Angeles Lakers'), ('Nuggets', 'Denver Nuggets', 'Lakers', 'Los Angeles Lakers'), ('Pistons', 'Detroit Pistons', 'Lakers', 'Los Angeles Lakers'),
              ('Knicks', 'New York Knicks', 'Hawks', 'Atlanta Hawks'), ('Mavericks', 'Dallas Mavericks', 'Spurs', 'San Antonio Spurs'), ('Thunder (or SuperSonics)', 'Oklahoma City Thunder', 'Rockets', 'Houston Rockets'),
              ('Suns', 'Phoenix Suns', 'Celtics', 'Boston Celtics'), ('Heat', 'Miami Heat', 'Mavericks', 'Dallas Mavericks'),
              ('Pacers', 'Indiana Pacers', 'Knicks', 'New York Knicks'), ('Celtics', 'Boston Celtics', 'Hawks', 'Atlanta Hawks'), ('Kings', 'Sacramento Kings', 'Lakers', 'Los Angeles Lakers'),
              ('Jazz', 'Utah Jazz', 'Lakers', 'Los Angeles Lakers'), ('Kings', 'Sacramento Kings', 'Warriors', 'Golden State Warriors'), ('Trail Blazers', 'Portland Trail Blazers', 'Lakers', 'Los Angeles Lakers'),
              ('Jazz', 'Utah Jazz', 'Suns', 'Phoenix Suns'), ('Celtics', 'Boston Celtics', 'Pistons', 'Detroit Pistons'), ('Magic', 'Orlando Magic', 'Lakers', 'Los Angeles Lakers'),
              ('Raptors', 'Toronto Raptors', 'Knicks', 'New York Knicks'), ('Rockets', 'Houston Rockets', 'Knicks', 'New York Knicks'), ('Bulls', 'Chicago Bulls', 'Cavaliers', 'Cleveland Cavaliers'),
              ('Bucks', 'Milwaukee Bucks', 'Celtics', 'Boston Celtics'), ('76ers', 'Philadelphia 76ers', 'Heat', 'Miami Heat'), ('Nets', 'Brooklyn Nets', '76ers', 'Philadelphia 76ers'),
              ('Pacers', 'Indiana Pacers', 'Celtics', 'Boston Celtics'), ('Pacers', 'Indiana Pacers', 'Bulls', 'Chicago Bulls'), ('Hawks', 'Atlanta Hawks', 'Bulls', 'Chicago Bulls'), ('Magic', 'Orlando Magic', 'Celtics', 'Boston Celtics'), ('Magic', 'Orlando Magic', 'Knicks', 'New York Knicks'), ('Raptors', 'Toronto Raptors', 'Celtics', 'Boston Celtics'), ('Raptors', 'Toronto Raptors', 'Lakers', 'Los Angeles Lakers'), ('Grizzlies', 'Memphis Grizzlies', 'Lakers', 'Los Angeles Lakers'), ('Wizards', 'Washington Wizards', 'Bulls', 'Chicago Bulls'), ('Wizards', 'Washington Wizards', 'Knicks', 'New York Knicks'), ('Timberwolves', 'Minnesota Timberwolves', 'Celtics', 'Boston Celtics'), ('Timberwolves', 'Minnesota Timberwolves', 'Lakers', 'Los Angeles Lakers'), ('Jazz', 'Utah Jazz', 'Celtics', 'Boston Celtics'), ('Nuggets', 'Denver Nuggets', 'Knicks', 'New York Knicks'), ('Thunder (or SuperSonics)', 'Oklahoma City Thunder', 'Warriors', 'Golden State Warriors'), ('Trail Blazers', 'Portland Trail Blazers', 'Celtics', 'Boston Celtics'), ('Suns', 'Phoenix Suns', 'Heat', 'Miami Heat'), ('Spurs', 'San Antonio Spurs', 'Warriors', 'Golden State Warriors'), ('Bucks', 'Milwaukee Bucks', 'Lakers', 'Los Angeles Lakers'), ('76ers', 'Philadelphia 76ers', 'Bulls', 'Chicago Bulls'), ('Clippers', 'LA Clippers', 'Celtics', 'Boston Celtics'), ('Pelicans', 'New Orleans Pelicans', 'Lakers', 'Los Angeles Lakers'), ('Nets', 'Brooklyn Nets', 'Lakers', 'Los Angeles Lakers'), ('Heat', 'Miami Heat', 'Warriors', 'Golden State Warriors'),
              ('Pistons', 'Detroit Pistons', 'Heat', 'Miami Heat'), ('Cavaliers', 'Cleveland Cavaliers', 'Knicks', 'New York Knicks'), ('Rockets', 'Houston Rockets', 'Celtics', 'Boston Celtics'), ('Rockets', 'Houston Rockets', 'Mavericks', 'Dallas Mavericks'), ('Suns', 'Phoenix Suns', 'Mavericks', 'Dallas Mavericks'), ('Suns', 'Phoenix Suns', 'Knicks', 'New York Knicks'), ('Kings', 'Sacramento Kings', 'Celtics', 'Boston Celtics'), ('Bucks', 'Milwaukee Bucks', 'Knicks', 'New York Knicks'), ('Warriors', 'Golden State Warriors', 'Knicks', 'New York Knicks'), ('Warriors', 'Golden State Warriors', 'Mavericks', 'Dallas Mavericks'), ('Hawks', 'Atlanta Hawks', 'Lakers', 'Los Angeles Lakers'), ('Rockets', 'Houston Rockets', 'Nuggets', 'Denver Nuggets')]
        fpset = lambda t: {x for x in NBF.get(t, '').split(';') if x} | fam_v('nba_team', t)
        bpv = {f'{a} and {b}': fpset(x) & fpset(y) for a, x, b, y in BP}
        FAMS.append(dict(fam='nba_pair', label='Both sides', q='Name a player who has played for both the {v} (any era).', hint='Franchise history counts.',
                         people=people_of(bpv), variants=bpv, min=40, known=3))
    # baseball "played for both" pairs, any era (Lahman plus recent rosters, via mlb_alltime)
    MP = [('Yankees', 'Red Sox'), ('Yankees', 'Mets'), ('Dodgers', 'Giants'), ('Cubs', 'Cardinals'), ('Cubs', 'White Sox'), ('Yankees', 'Dodgers'),
          ('Mets', 'Phillies'), ('Braves', 'Mets'), ('Astros', 'Rangers'), ('Yankees', 'Blue Jays'), ('Dodgers', 'Padres'), ('Red Sox', 'Cardinals'),
          ('Yankees', 'Orioles'), ('Cubs', 'Brewers'), ('Dodgers', 'Angels'), ('Giants', 'Athletics'), ('Phillies', 'Braves'), ('Red Sox', 'Dodgers'),
          ('Yankees', 'Cubs'), ('Tigers', 'Guardians'), ('Reds', 'Cardinals'), ('Mariners', 'Yankees')]
    mpv = {f'{a} and {b}': fam_v('mlb_alltime', a) & fam_v('mlb_alltime', b) for a, b in MP}
    if all(mpv.values()):
        FAMS.append(dict(fam='mlb_pair', label='Both sides', q='Name anyone who has played for both the {v} (any era).', hint='Played in a game for each franchise, any era.',
                         people=people_of(mpv), variants=mpv, min=40, known=3))
    # MLB pitcher x team and position player x team, every franchise (replaces the "both" pairs; Sarah, Dec 10).
    # Lahman 1871-2021 (per franchise: pitcher = 30%+ of his games there on the mound; position player = 30%+ elsewhere) + MLB rosters 2021 on.
    MLBF = {'Angels': 'ANA', 'Diamondbacks': 'ARI', 'Braves': 'ATL', 'Orioles': 'BAL', 'Red Sox': 'BOS', 'Cubs': 'CHC', 'White Sox': 'CHW',
            'Reds': 'CIN', 'Guardians': 'CLE', 'Rockies': 'COL', 'Tigers': 'DET', 'Marlins': 'FLA', 'Astros': 'HOU', 'Royals': 'KCR',
            'Dodgers': 'LAD', 'Brewers': 'MIL', 'Twins': 'MIN', 'Mets': 'NYM', 'Yankees': 'NYY', 'Athletics': 'OAK', 'Phillies': 'PHI',
            'Pirates': 'PIT', 'Padres': 'SDP', 'Mariners': 'SEA', 'Giants': 'SFG', 'Cardinals': 'STL', 'Rays': 'TBD', 'Rangers': 'TEX',
            'Blue Jays': 'TOR', 'Nationals (or Expos)': 'WSN'}
    fy, frc = {}, {}
    for r in csv.DictReader(open(g['L'] + 'Teams.csv')):
        fy[r['franchID']] = min(fy.get(r['franchID'], 9999), int(r['yearID'])); frc[(r['yearID'], r['teamID'])] = r['franchID']
    gp_, ga_ = collections.Counter(), collections.Counter()   # per (name, franchise): Babe Ruth pitched for Boston, hit for New York
    for r in csv.DictReader(open(g['L'] + 'Appearances.csv')):
        if r['playerID'] in g['P']:
            k_ = (g['mname'](r['playerID']), frc.get((r['yearID'], r['teamID'])))
            gp_[k_] += int(r['G_p'] or 0); ga_[k_] += int(r['G_all'] or 0)
    MP_, MH_ = collections.defaultdict(set), collections.defaultdict(set)
    for (n_, f_), ga in ga_.items():
        if gp_[(n_, f_)] >= max(1, 0.3 * ga): MP_[f_].add(n_)
        if ga - gp_[(n_, f_)] >= max(1, 0.3 * ga): MH_[f_].add(n_)
    RP_, RH_ = set(), set()
    if os.path.exists(D + 'mlb_pos_recent.json'):
        for n_, ps in json.load(open(D + 'mlb_pos_recent.json')).items():
            if 'P' in ps or 'TWP' in ps: RP_.add(n_)
            if any(p_ != 'P' for p_ in ps): RH_.add(n_)
    for sd, who, lpool, rpool in (('p', 'a pitcher', MP_, RP_), ('h', 'a position player (not a pitcher)', MH_, RH_)):
        vv = {}
        for lab, fid in MLBF.items():
            names = fam_v('mlb_alltime', lab)
            if names and fid in fy: vv[f'{lab} ({fy[fid]} onwards, franchise history counts)'] = names & (lpool[fid] | rpool)
        FAMS.append(dict(fam='mlb_side_' + sd, label='MLB ' + ('pitchers' if sd == 'p' else 'position players') + ' by team',
                         q=f'Name {who} who has played for the {{v}}.', hint='Played in a game for the franchise, any era.',
                         people=people_of(vv), variants=vv, min=50, known=0))
    for f in FAMS:
        if f['fam'] == 'wc_team': f['known'] = 3   # day 21+: Mexico, Portugal, Belgium... (the first 13 all clear 8)
    if NBF:
        PI_ = [f for f in (l.split('|') for l in NB['pi'].split('\n')) if len(f) >= 11]
        nm_ = lambda f: (f[0] + ' ' + f[1]).strip()
        for cid, ctry, warm in (('h_aus', 'Australia', ['Ben Simmons', 'Patty Mills', 'Andrew Bogut', 'Joe Ingles', 'Josh Giddey', 'Dyson Daniels']),
                                ('h_srb', 'Serbia', ['Nikola Jokic', 'Bogdan Bogdanovic', 'Peja Stojakovic', 'Vlade Divac', 'Nikola Jovic', 'Boban Marjanovic']),
                                ('h_esp', 'Spain', ['Pau Gasol', 'Marc Gasol', 'Ricky Rubio', 'Jose Calderon', 'Juancho Hernangomez', 'Willy Hernangomez']),
                                ('h_ger', 'Germany', ['Dirk Nowitzki', 'Dennis Schroder', 'Franz Wagner', 'Moritz Wagner', 'Detlef Schrempf', 'Daniel Theis']),
                                ('h_cro', 'Croatia', ['Drazen Petrovic', 'Toni Kukoc', 'Dario Saric', 'Ivica Zubac', 'Bojan Bogdanovic', 'Mario Hezonja']),
                                ('h_bra', 'Brazil', ['Nene', 'Leandro Barbosa', 'Anderson Varejao', 'Tiago Splitter', 'Raul Neto', 'Gui Santos']),
                                ('h_arg', 'Argentina', ['Manu Ginobili', 'Luis Scola', 'Andres Nocioni', 'Carlos Delfino', 'Facundo Campazzo', 'Pablo Prigioni']),
                                ('h_ltu', 'Lithuania', ['Arvydas Sabonis', 'Domantas Sabonis', 'Zydrunas Ilgauskas', 'Jonas Valanciunas', 'Sarunas Marciulionis', 'Linas Kleiza'])):
            c_ = vcat(cid, 'h_intl', 'Global game', f'Name an NBA player from {ctry}.', 'Country as NBA.com lists it.',
                      [(nm_(f), htier(nm_(f))) for f in PI_ if f[4].strip() == ctry], warm, mn=15)
            c_.known = 2
    FM = json.load(open(D + 'nfl_feats_more.json', encoding='utf-8')) if os.path.exists(D + 'nfl_feats_more.json') else {}
    for sid, lab, q, hint in [('rtd2', 'Ground game', 'Name an NFL player who ran for 2 touchdowns in a game.', 'g'),
                              ('rectd2', 'Big plays', 'Name an NFL player who caught 2 touchdown passes in a game.', 'g'),
                              ('rec10', 'Volume', 'Name an NFL player who caught 10 passes in a game.', 'g'),
                              ('int3', 'Pick parties', 'Name an NFL quarterback who threw 3 interceptions in a game.', 'g'),
                              ('ptd4', 'Air raid', 'Name an NFL quarterback who threw 4 TD passes in a game.', 'g'),
                              ('ptd5', 'Air raid', 'Name an NFL quarterback who threw 5 TD passes in a game.', 'g'),
                              ('pass400', 'Air raid', 'Name an NFL quarterback who threw for 400 yards in a game.', 'g'),
                              ('rush200', 'Ground game', 'Name an NFL player who ran for 200 yards in a game.', 'g'),
                              ('rec200', 'Big plays', 'Name an NFL player with a 200-yard receiving game.', 'g'),
                              ('s4000p', 'Big seasons', 'Name an NFL quarterback with a 4,000-yard passing season.', 's'),
                              ('s30ptd', 'Big seasons', 'Name an NFL quarterback with a 30-touchdown-pass season.', 's'),
                              ('s100rec', 'Big seasons', 'Name an NFL player with a 100-catch season.', 's'),
                              ('s10rectd', 'Big seasons', 'Name an NFL player with 10 receiving touchdowns in a season.', 's')]:
        if FM.get(sid):
            cat('f_' + sid, lab, q, 'Regular season or playoffs, 1999 to this week.' if hint == 'g' else 'Regular season, 1999 to now.',
                [(n, btier(n, 3)) for n in FM[sid]], fam='f_more')
    NPOS_ALL = json.load(open(D + 'nfl_pos.json')) if os.path.exists(D + 'nfl_pos.json') else {}
    SAF = {'S', 'SAF', 'FS', 'SS'}
    cat('n_saf', 'Safeties', 'Name an NFL safety.', 'Anyone listed at safety since 1974.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if SAF & ({r['position']} | set(NPOS_ALL.get(r['gsis_id'], []))) or wpos(r, 'S')], fam='nfl_def',
        warm=['Ed Reed', 'Troy Polamalu', 'Brian Dawkins', 'Kam Chancellor', 'Earl Thomas', 'Derwin James', 'Kyle Hamilton', 'Minkah Fitzpatrick'])
    if PR:
        cat('pl_deb00', 'Premier League', 'Name a player who played in the Premier League in 2000-01 or later.', 'Any Premier League season from 2000-01 on.',
            [(f[1], ppeople.get(f[1], 3)) for f in PR if f[1] in ppeople and f[5].isdigit() and int(f[5]) >= 2000], fam='epl_decade',
            warm=['Cristiano Ronaldo', 'Wayne Rooney', 'Mohamed Salah', 'Erling Haaland', 'Harry Kane', 'Sergio Aguero', 'Didier Drogba', 'Kevin De Bruyne'])
    EAST = ['Boston Bruins', 'Buffalo Sabres', 'Detroit Red Wings', 'Florida Panthers', 'Montreal Canadiens', 'Ottawa Senators', 'Tampa Bay Lightning',
            'Toronto Maple Leafs', 'Carolina Hurricanes', 'Columbus Blue Jackets', 'New Jersey Devils', 'New York Islanders', 'New York Rangers',
            'Philadelphia Flyers', 'Pittsburgh Penguins', 'Washington Capitals']
    east = set().union(*[fam_v('nhl_alltime', t) | fam_v('nhl_team', t) for t in EAST])
    if all(fam_v('nhl_alltime', t) for t in EAST):
        cat('conf_nhle', 'NHL East', 'Name anyone who has played for a current NHL Eastern Conference team (any era).',
            'Bruins, Sabres, Red Wings, Panthers, Canadiens, Senators, Lightning, Maple Leafs, Hurricanes, Blue Jackets, Devils, Islanders, Rangers, Flyers, Penguins, Capitals. Franchise history counts.',
            [(n, btier(n, npeople.get(n, 4))) for n in sorted(east)], fam='conf',
            warm=['Wayne Gretzky', 'Sidney Crosby', 'Alex Ovechkin', 'Mario Lemieux', 'Bobby Orr', 'Steve Yzerman', 'Gordie Howe', 'Auston Matthews', 'Nikita Kucherov', 'Brad Marchand'])
    # Olympians who never won a medal: Olympedia through Beijing 2022 (data/oly_nomed.json, build/olympedia_nomed.py; by
    # athlete id, so namesakes don't matter), then 2018-2026 entrants from Wikipedia's competitor categories
    # (data/oly_competitors_recent.json, build/wiki_oly_competitors.py). Anyone who medaled at any Games is out.
    if os.path.exists(D + 'oly_nomed.json') and os.path.exists(D + 'oly_competitors_recent.json'):
        ON = json.load(open(D + 'oly_nomed.json', encoding='utf-8'))
        later = {key(r['n']) for r in g['RECENT']}                         # 2018-2026 medalists
        won = later | {key(n) for n in ON['medaled']}
        nm = {}
        for n in ON['nomed']:
            # a name shared with any medalist doesn't count (Dec 11, Sarah: "Muhammad Ali" passed via a 2016 namesake), nor the lone "China"
            if key(n) not in won and n != 'China': nm.setdefault(key(n), (n, [a_ for a_ in g['oalts'](n) if key(a_) not in won]))
        junk = re.compile(r'\d{4}|season|team|national|squad|competition|tournament|championship', re.I)
        for games, names in json.load(open(D + 'oly_competitors_recent.json', encoding='utf-8')).items():
            for n in names:
                if not junk.search(n) and key(n) not in won: nm.setdefault(key(n), (n, []))
        c_ = Cat('oly_nomed', 'Olympians', 'Name an Olympian who never won a medal.', 'Competed at any Summer or Winter Games, 1896 to 2026, and never medaled.', fam='oly_nomed')
        for k_, (n, al) in sorted(nm.items()): c_.add(n, btier(n), al)
        for n in ['Eddie Edwards', 'Lolo Jones', 'Tonya Harding', 'Steve Prefontaine', 'Mary Decker-Slaney', 'Yao Ming', 'Dirk Nowitzki', 'Steve Nash',
                  'Luka Doncic', 'Giannis Antetokounmpo', 'Shai Gilgeous-Alexander', 'Cristiano Ronaldo', 'Mohamed Salah', 'Ryan Giggs', 'Luis Suarez',
                  'Rory McIlroy', 'Jon Rahm', 'Naomi Osaka', 'Andy Roddick', 'Eric Moussambani', 'Pita Taufatofua', 'Elizabeth Swaney']:
            if key(n) in c_.e: c_.e[key(n)][1] = 0
            elif os.environ.get('WARN_WARM'): print('  warm-up not an answer:', 'oly_nomed', n)
        for n, al in {'Eddie Edwards': ['Eddie the Eagle'], 'Mary Decker-Slaney': ['Mary Decker', 'Mary Slaney'], 'Eric Moussambani': ['Eric the Eel']}.items():
            if key(n) in c_.e: c_.e[key(n)] += [a for a in al if a not in c_.e[key(n)]]
        new.append(c_)
    # Olympians who played a ball sport (Sarah, Dec 11): Olympedia 1896 to Beijing 2022 + Paris 2024 Wikipedia categories (build/oly_ball.py)
    if os.path.exists(D + 'oly_ball.json'):
        c_ = Cat('oly_ball', 'Olympians', 'Name an Olympian who played a ball sport at the Olympics (1896-2024 Games).',
                 'Football, basketball, volleyball, handball, water polo, field hockey, tennis, table tennis, golf, rugby, baseball, softball, polo and more. Not badminton or ice hockey.', fam='oly_ball')
        for n, sps in json.load(open(D + 'oly_ball.json', encoding='utf-8'))['people']: c_.add(n, btier(n), g['oalts'](n))
        for n in ['LeBron James', 'Michael Jordan', 'Kobe Bryant', 'Kevin Durant', 'Stephen Curry', 'Lionel Messi', 'Neymar', 'Serena Williams',
                  'Roger Federer', 'Rafael Nadal', 'Novak Djokovic', 'Andy Murray', 'Venus Williams', 'Rory McIlroy', 'Scottie Scheffler', 'Mark McGwire',
                  'Alex Morgan', 'Megan Rapinoe', 'Abby Wambach', 'Mia Hamm', 'Diana Taurasi', 'Sue Bird', 'Kerri Walsh Jennings', 'Misty May-Treanor']:
            if key(n) in c_.e: c_.e[key(n)][1] = 0
            elif os.environ.get('WARN_WARM'): print('  warm-up not an answer:', 'oly_ball', n)
        new.append(c_)

    # NBA salaries (Sarah, Dec 11): 2026-27 cap hit $5M+ from Spotrac team cap pages (data/sal_nba_2026.json)
    if os.path.exists(D + 'sal_nba_2026.json'):
        alias_ = {}
        for c0 in CATS + new:
            for k_, e_ in c0.e.items():
                if len(e_) > 2: alias_.setdefault(k_, set()).update(a for a in e_[2:] if isinstance(a, str))
        c_ = Cat('sal_nba', 'NBA salaries', 'Name an NBA player making $5 million or more this season (2026-27 salary).',
                 'Cap hit of $5M or more on a 2026-27 NBA roster, per Spotrac.', fam='sal_nba')
        for n in json.load(open(D + 'sal_nba_2026.json', encoding='utf-8'))['players']:
            c_.add(n, btier(n), sorted(alias_.get(key(n), ())))
        for n in ['Stephen Curry', 'Kevin Durant', 'Giannis Antetokounmpo', 'Luka Doncic', 'Nikola Jokic', 'Jayson Tatum', 'Anthony Edwards',
                  'Joel Embiid', 'Shai Gilgeous-Alexander', 'Ja Morant', 'Victor Wembanyama', 'Devin Booker', 'Jimmy Butler', 'Kawhi Leonard', 'Damian Lillard']:
            if key(n) in c_.e: c_.e[key(n)][1] = 0
            elif os.environ.get('WARN_WARM'): print('  warm-up not an answer:', 'sal_nba', n)
        new.append(c_)

    # ---------- Sarah, Dec 10: NBA and WNBA are separate games, and "played for both" pairs are out (day 21+) ----------
    # 1) every "NBA or WNBA" prompt gets an NBA-only and a WNBA-only version: same answers, split by league
    #    (NBA.com / WNBA.com all-time indexes, ESPN box-score leagues). WNBA versions need 50+ answers.
    if NB:
        HXL = collections.defaultdict(set)
        if os.path.exists(D + 'hoops_extra.json'):
            for k_, v_ in json.load(open(D + 'hoops_extra.json')).items():
                for f_, ns in v_.items():
                    if f_ != 'games':
                        for n_ in ns: HXL[key(n_)].add(k_.split('|')[0])
        LGK = collections.defaultdict(set)
        for n_, r_ in hrows.items(): LGK[key(n_)].add(r_['lg'])
        def leagues(e):
            for src in (LGK, HXL):
                for n_ in [e[0]] + e[2:]:
                    if key(n_) in src: return src[key(n_)]
            return {'nba'}   # pre-1983 greats added from Wikipedia's NBA lists
        allc = {c.id: c for c in CATS + new}
        SPLIT = [('h_p40', 'who scored 40 in a game', 1), ('h_p50', 'who scored 50 in a game', 1), ('h_p35', 'who scored 35 in a game', 0),
                 ('h_td', 'with a triple-double', 1), ('h_r20', 'with a 20-rebound game', 1), ('h_a15', 'with a 15-assist game', 1),
                 ('h_t8', 'who made 8 threes in a game', 1), ('h_b7', 'with 7 blocks in a game', 1), ('h_pr2020', 'with a 20-point, 20-rebound game', 1),
                 ('h_s6', 'with 6 steals in a game', 0), ('h_p30r15', 'with 30 points and 15 rebounds in a game', 1),
                 ('h_a12', 'with a 12-assist game', 0), ('h_t7', 'who made 7 threes in a game', 0), ('h_15yr', 'who played 15+ seasons', 1)]
        for cid, phrase, wnew in SPLIT:
            c0 = allc.get(cid)
            if not c0: continue
            span_n, span_w = ('(1946-47 to now)', '(1997 to now)') if cid == 'h_15yr' else ('(1983-84 onwards)', '(1997 onwards)')
            hint_n = 'NBA regular season or playoffs.' if cid != 'h_15yr' else 'NBA seasons played.'
            for lg, pre, art, span, ok in (('nba', 'hn_', 'an NBA', span_n, 1), ('wnba', 'wn_', 'a WNBA', span_w, wnew)):
                if not ok: continue   # a WNBA-only version already exists (w_p35, w_s6, w_a12, w_t7)
                c = Cat(pre + cid[2:], c0.label, f'Name {art} player {phrase} {span}.', hint_n if lg == 'nba' else 'WNBA regular season or playoffs.',
                        fam=pre + (c0.fam[2:] if c0.fam.startswith('h_') else c0.fam))
                for k_, e in c0.e.items():
                    if lg in leagues(e): c.e[k_] = list(e)
                c.min, c.known = 50, 3
                new.append(c)
        # 2) team x position for every NBA and WNBA team (guard / forward / center), from Wikipedia's position categories
        POSW = json.load(open(D + 'hoops_pos_wiki.json', encoding='utf-8')) if os.path.exists(D + 'hoops_pos_wiki.json') else None
        if POSW:
            posk = collections.defaultdict(set)
            for p_, titles in POSW.items():
                for t_ in titles:
                    n_ = re.sub(r'\s*\([^)]*\)$', '', t_)
                    posk[key(n_)].add(p_); posk[fl_key(n_)].add(p_)
            # each player's own article (infobox + its position categories), keyed by the NBA.com name: catches name forms the
            # category titles miss (Marcelo/Marcelinho Huertas, Anfernee/Penny Hardaway) and players with no category (Sarah, Dec 16)
            POSI = json.load(open(D + 'hoops_pos_infobox.json', encoding='utf-8')) if os.path.exists(D + 'hoops_pos_infobox.json') else {}
            def pos_of(n_): return (posk.get(key(n_)) or posk.get(fl_key(n_)) or set()) | set(POSI.get(n_, {}).get('p', ''))
            def season0(names):
                ys = [int(hrows[n_]['frm']) for n_ in names if n_ in hrows and str(hrows[n_]['frm']).isdigit()]
                return min(ys) if ys else None
            def span(y, w): return f'{y}-{str(y + 1)[2:]} to now' if not w else f'{y} to now'
            rosters = {}
            for team, names in NB['fp'].items(): rosters[('nba', team)] = {x for x in names.split(';') if x}
            for team, names in NB['wfp'].items():
                tn = team.split('#')[0]
                if tn: rosters.setdefault(('wnba', tn), set()).update(x for x in names.split(';') if x)
            PW = {'G': 'guard', 'F': 'forward', 'C': 'center'}
            tp = collections.defaultdict(dict); tpeople = {}
            JOIN = json.load(open(D + 'league_joined.json', encoding='utf-8')) if os.path.exists(D + 'league_joined.json') else {}
            for (lg, team), names in sorted(rosters.items()):
                y0 = JOIN.get(lg, {}).get('Los Angeles Clippers' if team == 'LA Clippers' else team) or season0(names)
                lab = f'{team} ({span(y0, lg == "wnba")})' if y0 else team
                for p_ in 'GFC':
                    vs = {n_ for n_ in names if p_ in pos_of(n_)}
                    for n_ in vs: tpeople[n_] = htier(n_)
                    tp[(lg, p_)][lab] = vs
            for (lg, p_), variants in sorted(tp.items()):
                FAMS.append(dict(fam=f'{lg}_tpos_{p_.lower()}', label=('NBA' if lg == 'nba' else 'WNBA') + ' by team and position',
                                 q=f'Name a {PW[p_]} who has played for the {{v}}.', hint='Franchise history counts. Position as listed on Wikipedia.',
                                 people=tpeople, variants=variants, min=50, known=0))

    # 4) G League (and D-League) players who also played in the NBA: Wikipedia's G League player categories x NBA.com rosters (Sarah, Dec 10)
    GLW = json.load(open(D + 'gleague_wiki.json', encoding='utf-8')) if NB and os.path.exists(D + 'gleague_wiki.json') else None
    if GLW:
        def fl2(n_): p_ = key(n_).split(); return (p_[0] + ' ' + p_[-1]) if len(p_) > 2 else key(n_)
        glk = set()
        for t_ in GLW:
            n_ = re.sub(r'\s*\([^)]*\)$', '', t_); glk.add(key(n_)); glk.add(fl2(n_))
        nba_names = sorted({x for names in NB['fp'].values() for x in names.split(';') if x})
        gl = [(n_, htier(n_)) for n_ in nba_names if key(n_) in glk or fl2(n_) in glk]
        cat('hn_gl', 'Called up', 'Name a G League player who has also played in an NBA game (2001-02 onwards, no preseason).',
            'Played for any G League or D-League team, and in at least one NBA game.', gl,
            warm=['Danny Green', 'Fred VanVleet', 'Alex Caruso', 'Duncan Robinson', 'Jordan Clarkson', 'Pascal Siakam', 'Clint Capela'])
        print('  hn_gl', len(gl))

    # 3) NFL offense x team and defense x team, every franchise (Sarah, Dec 10), nflverse rosters 1920-2012 + snap counts 2013 on
    SIDE = json.load(open(D + 'nfl_franchise_side.json', encoding='utf-8')) if os.path.exists(D + 'nfl_franchise_side.json') else None
    if SIDE:
        NFLN = {'ARI': 'Arizona Cardinals', 'ATL': 'Atlanta Falcons', 'BAL': 'Baltimore Ravens', 'BUF': 'Buffalo Bills', 'CAR': 'Carolina Panthers',
                'CHI': 'Chicago Bears', 'CIN': 'Cincinnati Bengals', 'CLE': 'Cleveland Browns', 'DAL': 'Dallas Cowboys', 'DEN': 'Denver Broncos',
                'DET': 'Detroit Lions', 'GB': 'Green Bay Packers', 'HOU': 'Houston Texans', 'IND': 'Indianapolis Colts', 'JAX': 'Jacksonville Jaguars',
                'KC': 'Kansas City Chiefs', 'LV': 'Las Vegas Raiders', 'LAC': 'Los Angeles Chargers', 'LA': 'Los Angeles Rams', 'MIA': 'Miami Dolphins',
                'MIN': 'Minnesota Vikings', 'NE': 'New England Patriots', 'NO': 'New Orleans Saints', 'NYG': 'New York Giants', 'NYJ': 'New York Jets',
                'PHI': 'Philadelphia Eagles', 'PIT': 'Pittsburgh Steelers', 'SF': 'San Francisco 49ers', 'SEA': 'Seattle Seahawks',
                'TB': 'Tampa Bay Buccaneers', 'TEN': 'Tennessee Titans', 'WAS': 'Washington Commanders'}
        for sd, art, word in (('O', 'an', 'offensive'), ('D', 'a', 'defensive')):
            vv = {f'{NFLN[c_]} ({x_["first"]} onwards, franchise history counts)': set(x_[sd]) for c_, x_ in SIDE.items() if c_ in NFLN}
            FAMS.append(dict(fam='nfl_side_' + sd.lower(), label='NFL ' + ('offense' if sd == 'O' else 'defense') + ' by team',
                             q=f'Name {art} {word} player who has played for the {{v}}.', hint='Played on that side of the ball for the franchise.',
                             people=people_of(vv), variants=vv, min=50, known=0))
    # Super Bowl titles (Sarah, Dec 11): Wikipedia "List of Super Bowl champions" x nflverse season rosters 1966-2012
    # (active or traded mid-season) and snap counts 2013 on (took a snap that season), by franchise (build/nfl_franchises.py)
    SBL = json.load(open(D + 'nfl_sb.json', encoding='utf-8')) if os.path.exists(D + 'nfl_sb.json') else None
    FSZ = json.load(open(D + 'nfl_franchise_seasons.json', encoding='utf-8')) if os.path.exists(D + 'nfl_franchise_seasons.json') else None
    # + injured reserve / PUP at season's end: they got rings too (Sarah, Dec 16: Sebastian Vollmer 2016 PUP, Ty Law 2004 IR)
    FRS = json.load(open(D + 'nfl_franchise_reserve.json', encoding='utf-8')) if os.path.exists(D + 'nfl_franchise_reserve.json') else {}
    FRN, FRS = set(FRS.get('namesakes', ())), FRS.get('reserve', {})   # a namesake's reserve season never adds a 2nd ring (Tony Hill, Willie Jones)
    if SBL and FSZ:
        TC = {'Baltimore Colts': 'IND', 'Indianapolis Colts': 'IND', 'Oakland Raiders': 'LV', 'Los Angeles Raiders': 'LV', 'Las Vegas Raiders': 'LV',
              'St. Louis Rams': 'LA', 'Los Angeles Rams': 'LA', 'Washington Redskins': 'WAS', 'Washington Commanders': 'WAS', 'San Diego Chargers': 'LAC',
              'Los Angeles Chargers': 'LAC', 'Tennessee Titans': 'TEN', 'Arizona Cardinals': 'ARI', 'Arizona Cardinals': 'ARI'}
        NFLC = {'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI',
                'Cincinnati Bengals': 'CIN', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Green Bay Packers': 'GB', 'Kansas City Chiefs': 'KC',
                'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
                'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA',
                'Tampa Bay Buccaneers': 'TB'} | TC
        NOWN = {'IND': 'Colts', 'LV': 'Raiders', 'LA': 'Rams', 'WAS': 'Washington Redskins', 'LAC': 'Chargers', 'TEN': 'Titans'}
        rings, app, byteam, ronly = collections.Counter(), set(), collections.defaultdict(set), set()
        y1 = max(y for y, w, l in SBL)
        for y, w, l in SBL:
            for tm, won in ((w, 1), (l, 0)):
                c_ = NFLC.get(tm)
                ns = set(FSZ.get(c_, {}).get(str(y), ())) if c_ else set()
                rs = set(FRS.get(c_, {}).get(str(y), ())) - ns if c_ else set()
                ns |= rs
                if c_ and not ns: print('  no roster', y, tm)
                app |= ns
                if won:
                    for n_ in ns:
                        if n_ in rs and n_ in FRN: ronly.add(n_); continue
                        rings[n_] += 1
                    byteam[NOWN.get(c_, tm.split()[-1] if tm != 'San Francisco 49ers' else '49ers')] |= ns
        pt = lambda n_: g['people'].get(n_, 4)
        span = f'(1966-{y1} seasons)'
        cat('n_sbwin', 'Super Bowl', f'Name a player who won a Super Bowl {span}.', 'On the winning team that season. Injured reserve counts.', [(n_, pt(n_)) for n_ in set(rings) | ronly], fam='n_sbwin',
            warm=['Tom Brady', 'Patrick Mahomes', 'Travis Kelce', 'Jerry Rice', 'Joe Montana', 'Peyton Manning', 'Jalen Hurts', 'Eli Manning'])
        cat('n_sbapp', 'Super Bowl', f'Name a player who won an AFC or NFC title {span}.', 'On either Super Bowl team that season (injured reserve counts); pre-1970 AFL and NFL champions count.',
            [(n_, pt(n_)) for n_ in app], fam='n_sbwin', warm=['Tom Brady', 'Patrick Mahomes', 'Travis Kelce', 'Jerry Rice', 'Joe Montana', 'Peyton Manning'])
        cat('n_sbring2', 'Super Bowl', f'Name a player who won two or more Super Bowls {span}.', 'On the winning team in two or more seasons. Injured reserve counts.',
            [(n_, pt(n_)) for n_, k_ in rings.items() if k_ >= 2], fam='n_sbwin', warm=['Tom Brady', 'Patrick Mahomes', 'Travis Kelce', 'Joe Montana', 'Jerry Rice'])
        FAMS.append(dict(fam='nfl_sbteam', label='Super Bowl', q='Name a player who won a Super Bowl with the {v}' + f' {span}.', hint='On that team in a season it won the Super Bowl. Injured reserve counts.',
                         people={n_: pt(n_) for v_ in byteam.values() for n_ in v_}, variants=dict(byteam), min=50, known=0))

    # College to pro, one school per prompt (Sarah, Dec 11): NBA.com / WNBA.com college field + Wikipedia school player
    # categories (build/wiki_college_pros.py, catches transfers), kept only when the name is on the league's own list.
    CW = json.load(open(D + 'college_wiki.json', encoding='utf-8')) if NB and os.path.exists(D + 'college_wiki.json') else None
    if CW:
        SHORT = {'Louisiana State': 'LSU', 'Connecticut': 'UConn', 'North Carolina State': 'NC State', "St. John's (NY)": "St. John's", 'Southern California': 'USC',
                 'Miami (FL)': 'Miami (FL)', 'Nevada-Las Vegas': 'UNLV', 'Brigham Young': 'BYU', "St. Joseph's (PA)": "Saint Joseph's", 'Long Island-Brooklyn': 'LIU Brooklyn',
                 'New York University': 'NYU', 'Detroit': 'Detroit Mercy'}
        for lg, blob, word, span in (('nba', NB['pi'], 'an NBA', '1946-47 to now'), ('wnba', NB['w'], 'a WNBA', '1997 to now')):
            names, bycol = {}, collections.defaultdict(set)
            for line in blob.split('\n'):
                f_ = line.split('|')
                if len(f_) < 11: continue
                n_ = (f_[0] + ' ' + f_[1]).strip(); names[key(n_)] = n_
                if f_[3].strip(): bycol[f_[3].strip()].add(n_)
            def fl3(n_): p_ = key(n_).split(); return (p_[0] + ' ' + p_[-1]) if len(p_) > 2 else key(n_)
            fln = {}
            for k_, n_ in names.items(): fln.setdefault(fl3(n_), n_)
            vv = {}
            for col, titles in CW.get(lg, {}).items():
                s_ = set(bycol.get(col, ()))
                for t_ in titles:
                    n_ = re.sub(r'\s*\([^)]*\)$', '', t_)
                    hit = names.get(key(n_))
                    if hit: s_.add(hit)
                if len(s_) >= 50: vv[SHORT.get(col, col)] = s_
            FAMS.append(dict(fam=lg + '_college', label=('NBA' if lg == 'nba' else 'WNBA') + ' by college',
                             q=f'Name {word} player who played college ball at {{v}} ({span}' + (', no preseason' if lg == 'nba' else '') + ').', hint='Played college ball there, even for a year or after a transfer.',
                             people={n_: htier(n_) for v_ in vv.values() for n_ in v_}, variants=vv, min=50, known=0))
            if lg == 'nba':   # Dec 13 (Sarah): one prompt for the five blue bloods together, same lists (was hand-made, PR 220)
                b5 = set().union(*[vv.get(s5, set()) for s5 in ('Duke', 'North Carolina', 'Kentucky', 'Kansas', 'UCLA')])
                c5 = cat('hn_blue5', 'Blue bloods', 'Name an NBA player who played college ball at Duke, North Carolina, Kentucky, Kansas or UCLA (1946-47 to now, no preseason).',
                         'Any of the five blue bloods. One regular-season or playoff NBA game counts.', [(n_, htier(n_)) for n_ in sorted(b5)], fam='hn_blue5')
                c5.min, c5.known = 100, 3

    # MLB by college (Sarah, Dec 11): Lahman CollegePlaying (through 2014) + Wikipedia school baseball player categories
    CWM = json.load(open(D + 'college_wiki_mlb.json', encoding='utf-8')) if os.path.exists(D + 'college_wiki_mlb.json') else None
    mall_ = {x.id: x for x in CATS}.get('mlb_all')
    if CWM and mall_:
        mat = next((f_['people'] for f_ in FAMS if f_['fam'] == 'mlb_alltime'), {})   # its tiers know modern stars
        mk = {}
        for e in mall_.e.values():
            for n_ in [e[0]] + e[2:]: mk.setdefault(key(n_), (e[0], min(e[1], mat.get(e[0], 9))))
        lah = collections.defaultdict(set)
        for r in csv.DictReader(open(g['L'] + 'CollegePlaying.csv')):
            if r['playerID'] in g['P']: lah[r['schoolID']].add(g['mname'](r['playerID']))
        vv, mp = {}, {}
        for short, x_ in CWM.items():
            s_ = set()
            for n_ in list(lah.get(x_['lahman'], ())) + [re.sub(r'\s*\([^)]*\)$', '', t_) for t_ in x_['titles']]:
                hit = mk.get(key(n_))
                if hit: s_.add(hit[0]); mp[hit[0]] = hit[1]
            if len(s_) >= 50: vv[short] = s_
        FAMS.append(dict(fam='mlb_college', label='MLB by college', q='Name an MLB player who played college baseball at {v} (1871 to now).',
                         hint='Played college baseball there, even for a year.', people=mp, variants=vv, min=50, known=0))

    # College football teams (Sarah, Dec 11): bowl wins and national titles, Wikipedia (build/wiki_cfb.py)
    CFBW = json.load(open(D + 'cfb_wiki.json', encoding='utf-8')) if os.path.exists(D + 'cfb_wiki.json') else None
    if CFBW:
        d1 = {x.id: x for x in CATS}.get('d1hoops')
        al = {}
        al_t = {}
        for e in (d1.e.values() if d1 else []):
            al[e[0]] = [a_ for a_ in e[2:] if '(' not in a_]; al_t[e[0]] = e[1]
        FIX = {'Miami (Florida)': ['Miami', 'Miami (FL)', 'The U', 'Canes', 'Hurricanes', 'Miami Hurricanes'], 'Miami (Ohio)': ['Miami (OH)', 'RedHawks', 'Miami RedHawks'],
               'Miami (FL)': ['Miami', 'Miami (Florida)', 'The U', 'Canes', 'Hurricanes', 'Miami Hurricanes'],
               'Connecticut': al.get('UConn', []) + ['UConn'], 'North Carolina State': al.get('NC State', []) + ['NC State', 'N.C. State', 'Wolfpack'],
               'Louisiana–Monroe': al.get('Louisiana-Monroe', []) + ['Louisiana-Monroe', 'ULM'], 'FIU': al.get('Florida International', []) + ['Florida International'],
               'Pittsburgh': al.get('Pittsburgh', []), 'Ole Miss': al.get('Ole Miss', []) + ['Mississippi'], 'Penn': ['Pennsylvania', 'Quakers', 'UPenn'],
               'Washington & Jefferson': ['Washington and Jefferson', 'W&J'], 'Centre': ['Centre College', 'Praying Colonels'], 'Chicago': ['UChicago', 'University of Chicago', 'Maroons'],
               'Detroit': ['Detroit Mercy', 'Titans'], 'Army': al.get('Army', []) + ['West Point']}
        for k_, xs in {'Alabama': ['Bama', 'Roll Tide'], 'Florida State': ['FSU', 'Noles'], 'Oklahoma': ['OU'], 'Notre Dame': ['ND', 'Irish'],
                       'Tennessee': ['Vols'], 'Georgia': ['Dawgs', 'UGA'], 'Penn State': ['PSU'], 'Ohio State': ['tOSU', 'OSU'], 'Virginia Tech': ['VT', 'Hokies'],
                       'Texas A&M': ['A&M', 'TAMU'], 'Michigan': ['UM'], 'Wisconsin': ['UW'], 'Nebraska': ['Huskers'], 'Louisiana State': ['LSU']}.items():
            FIX[k_] = FIX.get(k_, al.get(k_, [])) + xs
        BW = CFBW['bowls']; games = {k: sum(v) for k, v in BW.items()}
        rank = {k: i for i, k in enumerate(sorted(games, key=lambda k: -games[k]))}
        def ctier(k):
            r = rank.get(k, 999)
            return 0 if r < 15 else 1 if r < 40 else 2 if r < 70 else 3 if r < 100 else 4
        def team_cat(cid, lab, q, hint, names, gem):
            c = Cat(cid, lab, q, hint)
            for k in sorted(names, key=lambda k: rank.get(k, 999)):
                c.add(k, 5 if k == gem else ctier(k), FIX.get(k, al.get(k, [])))
            c.min, c.known = 50, 8
            new.append(c); return c
        won = [k for k, v in BW.items() if v[0] > 0] + [k for k, v in CFBW.get('bowls_former', {}).items() if v[0] > 0 and k not in BW]
        team_cat('cfb_bowlwin', 'Bowl season', 'Name an FBS college football program that has won an FBS bowl game (through the 2025-26 bowls).',
                 'Any school with a major-college bowl win while it was FBS (Idaho counts). Lower-division bowls don\'t count.', won, 'Coastal Carolina')
        w10 = [k for k, v in BW.items() if v[0] >= 10]
        team_cat('cfb_bowl10', 'Bowl season', 'Name a current FBS college football program with 10 or more bowl wins (through the 2025-26 bowls).',
                 'Current FBS schools, all-time bowl wins.', w10, min(w10, key=lambda k: games[k]))
        team_cat('cfb_champ', 'National champs', 'Name a school with a major college football national title (1869 through the 2025 season).',
                 'Any title from a major NCAA-listed selector, or one the school claims.', [{'Miami (FL)': 'Miami (Florida)'}.get(x, x) for x in CFBW['champs']], 'Centre')
        # every program by division, current season (Sarah, Dec 11): Wikipedia's FBS / FCS / Division II / Division III lists
        DIV = json.load(open(D + 'cfb_divisions.json', encoding='utf-8')) if os.path.exists(D + 'cfb_divisions.json') else None
        if DIV:
            nick_n = collections.Counter(nk.lower() for rows in DIV.values() for _, nk in rows)
            for cid, parts, q, hint in (('cfb_d1', ('fbs', 'fcs'), 'Name a Division I college football team (2026 season).', 'FBS or FCS. School name, or school and nickname.'),
                                        ('cfb_d2', ('d2',), 'Name a Division II college football team (2026 season).', 'NCAA Division II. School name, or school and nickname.'),
                                        ('cfb_d3', ('d3',), 'Name a Division III college football team (2026 season).', 'NCAA Division III. School name, or school and nickname.')):
                c = Cat(cid, 'College football', q, hint)
                for part in parts:
                    for sch, nk in DIV[part]:
                        sch0 = re.sub(r'\s*\([^)]*\)$', '', sch)
                        alts = [sch0 + ' ' + nk] + ([nk] if nick_n[nk.lower()] == 1 and len(nk) > 3 else []) + ([sch0] if sch0 != sch else [])
                        for b_ in list(alts) + [sch]:
                            b2 = b_.replace('\u2013', '-')
                            vs_ = {b2, re.sub(r'^St\. ', 'Saint ', b2), re.sub(r'^Saint ', 'St. ', b2)}
                            m_ = re.match(r'Wisconsin-(\S+)(.*)', b2)
                            if m_: vs_ |= {'UW-' + m_.group(1) + m_.group(2), 'UW ' + m_.group(1) + m_.group(2)}
                            alts += [v_ for v_ in vs_ if v_ not in alts]
                        if sch == 'Washington (St. Louis)': alts += ['WashU', 'Washington University', 'WashU Bears']
                        if part in ('fbs', 'fcs'):
                            alts += [a_ for a_ in FIX.get(sch, al.get(sch, al.get(sch0, []))) if a_.lower() not in nick_n or nick_n[a_.lower()] == 1]
                        t_ = ctier(sch) if part == 'fbs' and sch in rank else (min(3, max(1, al_t.get(sch, 3))) if part != 'd3' and part != 'd2' else 3)
                        c.add(sch, t_, [a_ for a_ in alts if a_ != sch])
                c.min, c.known = 50, (8 if cid == 'cfb_d1' else 0)
                new.append(c)
    # Questions with a rule built in (Sarah, Dec 11, from Krillion): an inclusion or exclusion between two sourced lists,
    # or a size cutoff. Each list keeps its own source; tiers take the better-known of the two.
    allc2 = {c.id: c for c in CATS + new}
    def both(cid, lab, q, hint, a_id, b_id, keep, fam=None, warm=()):
        A, B = allc2.get(a_id), allc2.get(b_id)
        if not A or not B: return
        bk = {key(x) for e in B.e.values() for x in [e[0]] + [y for y in e[2:] if isinstance(y, str)]}
        c = Cat(cid, lab, q, hint, fam=fam)
        for k_, e in A.e.items():
            inb = any(key(x) in bk for x in [e[0]] + [y for y in e[2:] if isinstance(y, str)])
            if inb == keep:
                be = B.e.get(k_)
                c.add(e[0], min(e[1], be[1]) if be else e[1], [y for y in e[2:] if isinstance(y, str)])
        for n_ in warm:
            if key(n_) in c.e: c.e[key(n_)][1] = 0
        c.min, c.known = 50, 3
        new.append(c)
    both('r_ringnoas', 'Role players', 'Name an NBA champion who never made an All-Star team (1947-2026).', 'Won a title, zero All-Star selections.',
         'h_champ', 'nba', False, warm=['Robert Horry', 'Derek Fisher', 'Steve Kerr', 'Andre Iguodala', 'Danny Green', 'Kevon Looney'])
    both('r_asnoring', 'Ringless', 'Name an NBA All-Star who never won an NBA title (1951-2026 All-Star Games).', 'At least one All-Star selection, zero championships.',
         'nba', 'h_champ', False, warm=['Charles Barkley', 'Karl Malone', 'John Stockton', 'Patrick Ewing', 'Allen Iverson', 'Chris Paul', 'Reggie Miller'])
    both('r_wshof', 'Rings and plaques', 'Name a World Series champion who is in the Baseball Hall of Fame (inducted as a player).', 'On a title team (1903 to now) and inducted as a player.',
         'mlb_ws', 'b_hof', True, warm=['Babe Ruth', 'Derek Jeter', 'Mariano Rivera', 'Lou Gehrig', 'Mickey Mantle', 'David Ortiz'])
    both('r_sbhof', 'Rings and plaques', 'Name a Super Bowl champion who is in the Pro Football Hall of Fame (1966-2025 seasons).', 'Won a Super Bowl as a player and inducted.',
         'n_sbwin', 'n_hof', True, warm=['Joe Montana', 'Jerry Rice', 'Peyton Manning', 'Terry Bradshaw', 'Emmitt Smith', 'Troy Aikman'])
    SCAP = json.load(open(D + 'stadium_capacity.json', encoding='utf-8')) if os.path.exists(D + 'stadium_capacity.json') else None
    vc = allc2.get('venue')
    if SCAP and vc:
        vk = {key(x): e for e in vc.e.values() for x in [e[0]] + [y for y in e[2:] if isinstance(y, str)]}
        c = Cat('r_stad75', 'Big houses', 'Name a stadium that seats 75,000 or more.', "Any sport, any country, by Wikipedia's list of stadiums by capacity.")
        for shown, art, cap in SCAP:
            if cap < 75000: continue
            art_ = re.sub(r'\s*\([^)]*\)$', '', art)
            ve = vk.get(key(shown)) or vk.get(key(art_))
            al = [x for x in {shown, art_} | set(y for y in (ve[2:] if ve else []) if isinstance(y, str)) if x != (ve[0] if ve else shown)]
            c.add(ve[0] if ve else shown, ve[1] if ve else 3, al)
        # nicknames and other names people use (Sarah, Dec 13 preview: "the Shoe", "Happy Valley", "River Plate" bricked)
        STAD_AKA = {'Beaver Stadium': ['Happy Valley'], 'Ohio Stadium': ['The Shoe'],
                    'Estadio Monumental': ['River Plate', 'El Monumental', 'Estadio Mas Monumental', 'Mas Monumental', 'Estadio Antonio Vespucio Liberti', 'Monumental'],
                    'Darrell K Royal–Texas Memorial Stadium': ['DKR', 'Darrell K Royal Stadium', 'Texas Memorial Stadium', 'Royal-Memorial Stadium'],
                    'Memorial Stadium': ['Clemson Memorial Stadium', 'Nebraska Memorial Stadium'], 'Twickenham Stadium': ['Twickenham', 'Allianz Stadium Twickenham'],
                    'Narendra Modi Stadium': ['Motera Stadium', 'Motera'], 'Rungrado 1st of May Stadium': ['May Day Stadium', 'Rungrado'],
                    'Salt Lake Stadium': ['Yuva Bharati Krirangan'], 'Donald W. Reynolds Razorback Stadium': ['Razorback Stadium'],
                    'Williams-Brice Stadium': ['Williams–Brice Stadium'], 'Camp Nou': ['Nou Camp', 'Estadi Camp Nou'],
                    'Santiago Bernabeu': ['Santiago Bernabeu Stadium', 'Estadio Santiago Bernabeu'], 'Stade des Martyrs': ['Stade des Martyrs de la Pentecote'],
                    'Bukit Jalil National Stadium': ['Bukit Jalil', 'National Stadium Bukit Jalil'], 'Rose Bowl': ['Rose Bowl Stadium'], 'Croke Park': ['Croker']}
        for e in c.e.values():
            for a in STAD_AKA.get(e[0], []):
                if a not in e[2:]: e.append(a)
        c.min, c.known = 50, 3
        new.append(c)
        # 50,000+ version (Sarah, Dec 13: r_stad75 was too few). Same source; every alternate name players were credited
        # for on the live list (Highmark, Casino Del Sol, Vaught Hemmingway...) is kept in data/stadium_aka.json so a
        # rebuild keeps it (Sarah, Dec 14: every source or fix found goes into the build for good).
        SAKA = json.load(open(D + 'stadium_aka.json', encoding='utf-8')) if os.path.exists(D + 'stadium_aka.json') else {}
        c5 = Cat('r_stad50', 'Big houses', 'Name a stadium that seats 50,000 or more.', "Any sport, any country, by Wikipedia's list of stadiums by capacity.")
        for shown, art, cap in SCAP:
            if cap < 50000: continue
            art_ = re.sub(r'\s*\([^)]*\)$', '', art)
            ve = vk.get(key(shown)) or vk.get(key(art_))
            al = [x for x in {shown, art_} | set(y for y in (ve[2:] if ve else []) if isinstance(y, str)) if x != (ve[0] if ve else shown)]
            c5.add(ve[0] if ve else shown, ve[1] if ve else 3, al)
        for e in c5.e.values():
            for a in STAD_AKA.get(e[0], []) + SAKA.get(e[0], []):
                if a not in e[2:] and a != e[0]: e.append(a)
        c5.min, c5.known = 50, 3
        new.append(c5)
    # Old names of today's franchises count on the "name a team" prompt (Sarah, Dec 11, from Krillion turning Sears Tower
    # into Willis Tower). Relocations and renames per each franchise's Wikipedia history. Names that now belong to another
    # team (New York Giants baseball, St. Louis Cardinals football, Colorado Rockies hockey, Washington Senators) are left out.
    TEAMOLD = {'Las Vegas Raiders': ['Oakland Raiders', 'Los Angeles Raiders', 'LA Raiders'], 'Los Angeles Chargers': ['San Diego Chargers'],
               'Los Angeles Rams': ['St. Louis Rams', 'Cleveland Rams'], 'Washington Commanders': ['Washington Redskins', 'Washington Football Team', 'Redskins'],
               'Tennessee Titans': ['Houston Oilers', 'Tennessee Oilers'], 'Indianapolis Colts': ['Baltimore Colts'], 'New England Patriots': ['Boston Patriots'],
               'Arizona Cardinals': ['Phoenix Cardinals', 'Chicago Cardinals'], 'Kansas City Chiefs': ['Dallas Texans'], 'New York Jets': ['New York Titans'],
               'Oklahoma City Thunder': ['Seattle SuperSonics', 'Seattle Sonics', 'SuperSonics', 'Sonics'], 'Utah Jazz': ['New Orleans Jazz'],
               'New Orleans Pelicans': ['New Orleans Hornets', 'New Orleans/Oklahoma City Hornets'], 'Charlotte Hornets': ['Charlotte Bobcats', 'Bobcats'],
               'Brooklyn Nets': ['New Jersey Nets', 'New York Nets'], 'Memphis Grizzlies': ['Vancouver Grizzlies'], 'Washington Wizards': ['Washington Bullets', 'Baltimore Bullets', 'Capital Bullets'],
               'Sacramento Kings': ['Kansas City Kings', 'Cincinnati Royals', 'Rochester Royals'], 'Los Angeles Clippers': ['San Diego Clippers', 'Buffalo Braves'],
               'Los Angeles Lakers': ['Minneapolis Lakers'], 'Golden State Warriors': ['Philadelphia Warriors', 'San Francisco Warriors'],
               'Philadelphia 76ers': ['Syracuse Nationals'], 'Atlanta Hawks': ['St. Louis Hawks', 'Milwaukee Hawks', 'Tri-Cities Blackhawks'], 'Detroit Pistons': ['Fort Wayne Pistons'],
               'Houston Rockets': ['San Diego Rockets'], 'Cleveland Guardians': ['Cleveland Indians', 'Indians'], 'Washington Nationals': ['Montreal Expos', 'Expos'],
               'Miami Marlins': ['Florida Marlins'], 'Los Angeles Angels': ['Anaheim Angels', 'California Angels', 'Los Angeles Angels of Anaheim'],
               'Tampa Bay Rays': ['Tampa Bay Devil Rays', 'Devil Rays'], 'Houston Astros': ['Houston Colt .45s', 'Colt .45s'], 'Milwaukee Brewers': ['Seattle Pilots'],
               'Los Angeles Dodgers': ['Brooklyn Dodgers'], 'Athletics': ['Oakland Athletics', "Oakland A's", 'Kansas City Athletics', 'Philadelphia Athletics', "A's"],
               'Atlanta Braves': ['Milwaukee Braves', 'Boston Braves'], 'Baltimore Orioles': ['St. Louis Browns'], 'Minnesota Twins': [],
               'Texas Rangers': [], 'Carolina Hurricanes': ['Hartford Whalers', 'Whalers'], 'Colorado Avalanche': ['Quebec Nordiques', 'Nordiques'],
               'Dallas Stars': ['Minnesota North Stars', 'North Stars'], 'Winnipeg Jets': ['Atlanta Thrashers', 'Thrashers'], 'New Jersey Devils': ['Kansas City Scouts'],
               'Calgary Flames': ['Atlanta Flames'], 'Anaheim Ducks': ['Mighty Ducks of Anaheim', 'Mighty Ducks', 'Anaheim Mighty Ducks'],
               'Sporting Kansas City': ['Kansas City Wizards', 'Kansas City Wiz'], 'New York Red Bulls': ['MetroStars', 'NY/NJ MetroStars', 'New York/New Jersey MetroStars'],
               'Houston Dynamo': ['Houston Dynamo FC'], 'CF Montreal': ['Montreal Impact', 'Impact', 'Club de Foot Montreal']}
    # ---------- Sarah, Dec 13: age prompts + "fun" NBA/NFL name and journeyman prompts (data/ages.json via build/ages.py) ----------
    if os.path.exists(D + 'ages.json'):
        AG = json.load(open(D + 'ages.json', encoding='utf-8'))
        PD = lambda s: datetime.date.fromisoformat(s[:10])
        def yrs_at(b, on): return (on.year - b.year) - ((on.month, on.day) < (b.month, b.day))
        alias_ = {}
        for c0 in CATS + new:
            for k_, e_ in c0.e.items():
                best_ = alias_.setdefault(k_, [9, set()]); best_[0] = min(best_[0], e_[1])
                if len(e_) > 2: best_[1].update(a for a in e_[2:] if isinstance(a, str))
        tier_ = lambda n, d=4: min(alias_.get(key(n), [9])[0], d)
        def acat(cid, label, q, hint, names, warm=(), tier=None):
            c_ = Cat(cid, label, q, hint, fam=cid)
            for n in sorted(set(names)):
                c_.add(n, tier(n) if tier else tier_(n), sorted(alias_.get(key(n), [9, set()])[1]))
            for n in warm:
                if key(n) in c_.e: c_.e[key(n)][1] = 0
                elif os.environ.get('WARN_WARM'): print('  warm-up not an answer:', cid, n)
            c_.min, c_.known = 50, 5      # easy prompts: 50+ answers (Sarah, Dec 10)
            new.append(c_)
        by = lambda m, lo=None, hi=None: [n for n, b in m.items() if b and (lo is None or int(b[:4]) >= lo) and (hi is None or int(b[:4]) <= hi)]
        # ages by birth year, so the rule never shifts with the calendar: "under 25" = born 2002 or later, "30 or older" = born 1996 or earlier
        acat('hn_u25', 'Young core', 'Name a current NBA player under 25 (born in 2002 or later).',
             'On an NBA roster now or played in a 2026-27 game, per ESPN.', by(AG['nba_now'], lo=2002),
             warm=['Victor Wembanyama', 'Cooper Flagg', 'Paolo Banchero', 'Chet Holmgren', 'Scoot Henderson', 'Jalen Williams', 'Amen Thompson', 'Ausar Thompson', 'Cade Cunningham'],
             tier=htier)
        acat('hn_30', 'Vets', 'Name a current NBA player who is 30 or older (born in 1996 or earlier).',
             'On an NBA roster now or played in a 2026-27 game, per ESPN.', by(AG['nba_now'], hi=1996),
             warm=['LeBron James', 'Stephen Curry', 'Kevin Durant', 'James Harden', 'Chris Paul', 'Giannis Antetokounmpo', 'Nikola Jokic', 'Jimmy Butler', 'Kawhi Leonard'], tier=htier)
        acat('wn_u25', 'Young core', 'Name a WNBA player under 25 who played in the 2026 season (born in 2002 or later).',
             'Regular season or playoffs, per ESPN box scores.', by(AG['wnba_2026'], lo=2002),
             warm=['Caitlin Clark', 'Paige Bueckers', 'Angel Reese', 'Cameron Brink', 'JuJu Watkins', 'Kamilla Cardoso'], tier=htier)
        acat('wn_30', 'Vets', 'Name a WNBA player who played in the 2026 season and is 30 or older (born in 1996 or earlier).',
             'Regular season or playoffs, per ESPN box scores.', by(AG['wnba_2026'], hi=1996),
             warm=["A'ja Wilson", 'Breanna Stewart', 'Sabrina Ionescu', 'Kelsey Plum', 'Jewell Loyd', 'Jonquel Jones', 'Napheesa Collier', 'Alyssa Thomas'], tier=htier)
        acat('n_u25', 'Young guns', 'Name an NFL player under 25 who played in the 2026 season (born in 2002 or later).',
             'At least one snap in a 2026 game, per nflverse.', by(AG['nfl_2026'], lo=2002),
             warm=['Caleb Williams', 'Jayden Daniels', 'Drake Maye', 'Malik Nabers', 'Marvin Harrison Jr.', 'Brock Bowers', 'Travis Hunter', 'Ashton Jeanty', 'Puka Nacua', 'Bijan Robinson'])
        acat('n_30', 'Vets', 'Name an NFL player 30 or older who played in the 2026 season (born in 1996 or earlier).',
             'At least one snap in a 2026 game, per nflverse.', by(AG['nfl_2026'], hi=1996),
             warm=['Aaron Rodgers', 'Travis Kelce', 'Patrick Mahomes', 'Derrick Henry', 'Josh Allen', 'Lamar Jackson', 'Matthew Stafford', 'Davante Adams', 'Stefon Diggs'])
        nfl_ = g['nfl']; ntier_ = g['nfl_tier']; nt = {r['display_name']: ntier_(r) for r in nfl_}
        dd = {int(y): PD(v) for y, v in AG['nfl_draft'].items()}
        acat('n_draft21', 'Early declares', 'Name an NFL player who was drafted at 21 or younger (2000-2026 drafts).',
             "Age on the draft's first day.", [r['display_name'] for r in nfl_ if r['draft_year'].isdigit() and int(r['draft_year']) in dd and r['birth_date']
                                              and yrs_at(PD(r['birth_date']), dd[int(r['draft_year'])]) <= 21],
             warm=['Josh Allen', "Ja'Marr Chase", 'Justin Jefferson', 'Will Anderson Jr.', 'Jamal Adams', 'Derrick Henry', 'Christian McCaffrey', 'Saquon Barkley'], tier=lambda n: nt.get(n, 4))
        mlb_ = AG['mlb']
        def mlbn(f): return [v[0] for v in mlb_.values() if v[1] and f(v)]
        acat('b_u25', 'Young guns', 'Name an MLB player under 25 who played in 2026 (born in 2002 or later).', 'Any 2026 game, per MLB.',
             mlbn(lambda v: v[4] == 2026 and int(v[1][:4]) >= 2002),
             warm=['Jackson Holliday', 'Paul Skenes', 'Jackson Chourio', 'James Wood', 'Elly De La Cruz', 'Junior Caminero', 'Jackson Merrill'])
        acat('b_35', 'Vets', 'Name an MLB player 35 or older who played in 2026 (born in 1991 or earlier).', 'Any 2026 game, per MLB.',
             mlbn(lambda v: v[4] == 2026 and int(v[1][:4]) <= 1991),
             warm=['Mike Trout', 'Paul Goldschmidt', 'Freddie Freeman', 'Clayton Kershaw', 'Max Scherzer', 'Justin Verlander', 'Jose Altuve', 'Giancarlo Stanton'])
        acat('b_age40', 'Old school', 'Name an MLB player who played at 40 or older (1876-2026).', 'Age on the day of his last MLB game.',
             mlbn(lambda v: v[3] and yrs_at(PD(v[1]), PD(v[3])) >= 40),
             warm=['Nolan Ryan', 'Satchel Paige', 'Jamie Moyer', 'Bartolo Colon', 'Rickey Henderson', 'Julio Franco', 'Ichiro Suzuki', 'Randy Johnson', 'Roger Clemens', 'Albert Pujols'])
        acat('b_teen', 'Teen phenoms', 'Name an MLB player who played in the majors as a teenager (19 or younger, 1876-2026).', 'Age on the day of his first MLB game.',
             mlbn(lambda v: v[2] and yrs_at(PD(v[1]), PD(v[2])) <= 19),
             warm=['Ken Griffey Jr.', 'Alex Rodriguez', 'Bryce Harper', 'Juan Soto', 'Adrian Beltre', 'Felix Hernandez', 'Mel Ott', 'Robin Yount'])
        acat('k_u25', 'Young guns', 'Name a current NHL player under 25 (born in 2002 or later).', 'On an NHL roster now, per ESPN.', by(AG['nhl_now'], lo=2002),
             warm=['Connor Bedard', 'Macklin Celebrini', 'Lane Hutson', 'Matvei Michkov', 'Cole Caufield', 'Moritz Seider', 'Trevor Zegras'])
        # fun ones: names from the official all-time indexes (NBA.com, nflverse), journeymen from franchise rosters
        nba_names = [n for n, r in hrows.items() if r['lg'] == 'nba']
        PRES_ = {re.sub(r'[^a-z]', '', last.lower()) for first, last in json.load(open(os.path.join(D, 'us_presidents.json')))}
        COL_ = {'black', 'white', 'red', 'green', 'yellow', 'blue', 'brown', 'orange', 'pink', 'purple', 'gray', 'grey'}
        SUF = r'\s+(Jr\.?|Sr\.?|II|III|IV|V)$'
        last_ = lambda n: re.sub(r'[^a-z]', '', re.sub(SUF, '', n).split(' ', 1)[-1].lower()) if ' ' in n else ''
        first_ = lambda n: (re.search(r'[A-Za-z]', n) or re.search('', '')).group(0).lower()
        allit = lambda n: ' ' in re.sub(SUF, '', n) and first_(n) == first_(re.sub(SUF, '', n).split(' ', 1)[1])
        INIT = r"^(([A-Z]\.){2}|[A-Z]{2}|[A-Z]\.[A-Z]\.?) "
        acat('hn_pres', 'Name game', 'Name an NBA player who shares a last name with a U.S. president (1946-47 to now).', 'Last name only: Jackson, Johnson, Adams, Carter...',
             [n for n in nba_names if last_(n) in PRES_], warm=['LeBron James', 'Magic Johnson', 'Jaren Jackson Jr.', 'Vince Carter', 'Steven Adams', 'Kevin Garnett'], tier=htier)
        acat('hn_color', 'Name game', 'Name an NBA player whose last name is a color (black, white, red, green, yellow, blue, brown, orange, pink, purple or gray; 1946-47 to now).',
             'Last name only, Grey or Gray both count.', [n for n in nba_names if last_(n) in COL_], warm=['Draymond Green', 'Jaylen Brown', 'Jalen Green', 'Jo Jo White', 'Danny Green', 'Derrick White'], tier=htier)
        acat('hn_allit', 'Name game', 'Name an NBA player whose first and last names start with the same letter (1946-47 to now).', 'Like Paul Pierce or Moses Malone. First name as NBA.com lists it.',
             [n for n in nba_names if allit(n)], warm=['Paul Pierce', 'Moses Malone', 'Kyle Kuzma', 'Kyle Korver', 'Jaren Jackson Jr.', 'Shaedon Sharpe'], tier=htier)
        acat('hn_jr', 'Name game', 'Name an NBA player who goes by Jr., II, III or IV (1946-47 to now).', 'As NBA.com lists the name.',
             [n for n in nba_names if re.search(SUF, n)], warm=['Jaren Jackson Jr.', 'Gary Trent Jr.', 'Michael Porter Jr.', 'Kelly Oubre Jr.', 'Larry Nance Jr.', 'Tim Hardaway Jr.', 'Marvin Bagley III'], tier=htier)
        acat('hn_initials', 'Name game', 'Name an NBA player who goes by initials, like J.J. Redick or OG Anunoby (1946-47 to now).', 'Initials as the first name, as NBA.com lists it.',
             [n for n in nba_names if re.match(INIT, n)], warm=['J.J. Redick', 'OG Anunoby', 'RJ Barrett', 'P.J. Tucker', 'C.J. McCollum', 'T.J. Warren', 'J.R. Smith'], tier=htier)
        # NBA journeymen already exist (h_fr7, 7+ franchises), so no 8+ step here
        nfln = [r['display_name'] for r in nfl_]
        acat('n_allit', 'Name game', 'Name an NFL player whose first and last names start with the same letter (1974 onwards).', 'Like Shannon Sharpe or Marcus Mariota. First name as nflverse lists it.',
             [n for n in nfln if allit(n)], warm=['Shannon Sharpe', 'Sterling Sharpe', 'Marcus Mariota', 'Patrick Peterson', 'Dan Dierdorf'], tier=lambda n: nt.get(n, 4))
        # no NFL Jr./II prompt: nflverse drops most suffixes (Patrick Surtain II, Michael Pittman Jr.), so right answers would be rejected
        acat('n_hyph', 'Name game', 'Name an NFL player with a hyphenated last name (1974 onwards).', 'Last name only, like JuJu Smith-Schuster.',
             [n for n in nfln if '-' in re.sub(SUF, '', n).split(' ', 1)[-1]], warm=['JuJu Smith-Schuster', 'Jaxon Smith-Njigba', 'Clyde Edwards-Helaire', 'Ha Ha Clinton-Dix'], tier=lambda n: nt.get(n, 4))
        acat('n_apos', 'Name game', "Name an NFL player with an apostrophe in his name, like Ja'Marr Chase (1974 onwards).", 'First or last name.',
             [n for n in nfln if "'" in n], warm=["Ja'Marr Chase", "Le'Veon Bell", "De'Von Achane", "D'Andre Swift", "Ka'imi Fairbairn", "Tre'Davious White"], tier=lambda n: nt.get(n, 4))
        acat('n_initials', 'Name game', 'Name an NFL player who goes by initials, like J.J. Watt or CJ Stroud (1974 onwards).', 'Initials as the first name, as nflverse lists it.',
             [n for n in nfln if re.match(INIT, n)], warm=['J.J. Watt', 'CJ Stroud', 'T.J. Watt', 'A.J. Brown', 'DK Metcalf', 'C.J. Mosley', 'T.J. Hockenson', 'D.J. Moore'], tier=lambda n: nt.get(n, 4))
        gs = {r['gsis_id']: r['display_name'] for r in nfl_}
        acat('n_6fr', 'Journeymen', 'Name an NFL player who played for 6 or more franchises (1974 onwards).', 'Relocations count as one franchise (Oilers = Titans).',
             [gs[x] for x, t in AG['nfl_fr'].items() if len(t) >= 6 and x in gs], warm=['Ryan Fitzpatrick', 'Josh McCown', 'Joe Flacco', 'Jameis Winston'], tier=lambda n: nt.get(n, 4))

    tc = next((c for c in CATS + new if c.id == 'teams'), None)
    if tc:
        taken = {key(x): k for k, e in tc.e.items() for x in [e[0]] + [a for a in e[2:] if isinstance(a, str)]}
        for tn, al in TEAMOLD.items():
            e = tc.e.get(key(tn))
            if not e: raise SystemExit('team alias target missing: ' + tn)
            for a in al:
                if taken.get(key(a), key(tn)) != key(tn): raise SystemExit(f'team alias {a} already belongs to {taken[key(a)]}')
                if a not in e: e.append(a); taken[key(a)] = key(tn)
    # Sarah, Dec 13 (NFL-only / NBA-only games): players from a CURRENT conference school, one filter, big pools.
    # Members: data/conf_2026.json (build/wiki_conf.py, Wikipedia's Division I list, primary conference). The school is the
    # college NBA.com lists (one per player) / every school nflverse lists (transfers count at each).
    if os.path.exists(D + 'conf_2026.json'):
        CF = json.load(open(D + 'conf_2026.json'))
        def cnorm(x):
            x = x.lower().replace('&amp;', '&').replace('univ.', 'university')
            x = re.sub(r'(\w) st\.', r'\1 state', x); x = re.sub(r'^st\.', 'st', x)
            x = re.sub(r'^the |^university of |, university of$| university$', '', x.strip())
            return re.sub(r'[^a-z0-9&]+', ' ', x).strip()
        conf_of = lambda col: CF['members'].get(CF['keys'].get(cnorm(col or ''), ''))
        CX = {'SEC': ('sec', 'Kentucky, Alabama, LSU, Texas'), 'Big Ten': ('b10', 'Michigan, Ohio State, UCLA, Indiana'), 'ACC': ('acc', 'Duke, North Carolina, Syracuse, Miami'),
              'Big 12': ('b12', 'Kansas, Arizona, Baylor, Houston'), 'Big East': ('be', 'UConn, Villanova, Georgetown, St. John\'s')}
        HW = {'SEC': ['Shaquille O\'Neal', 'Anthony Davis', 'Devin Booker', 'Kevin Durant', 'Charles Barkley', 'Dominique Wilkins'],
              'Big Ten': ['Magic Johnson', 'Kareem Abdul-Jabbar', 'Isiah Thomas', 'Draymond Green', 'Russell Westbrook', 'Reggie Miller', 'Bill Walton', 'Kevin Love', 'Kevin McHale', 'Mike Conley', 'Zach LaVine', 'Victor Oladipo'],
              'ACC': ['Michael Jordan', 'Kyrie Irving', 'Jayson Tatum', 'Carmelo Anthony', 'Tim Duncan', 'Zion Williamson'],
              'Big 12': ['Joel Embiid', 'Paul Pierce', 'Andre Iguodala', 'Hakeem Olajuwon', 'Wilt Chamberlain', 'Lauri Markkanen'],
              'Big East': ['Patrick Ewing', 'Allen Iverson', 'Ray Allen', 'Kemba Walker', 'Jalen Brunson', 'Dwyane Wade']}
        if NB:
            for cf, (sid, eg) in CX.items():
                cat('hn_conf_' + sid, 'Conference call', f'Name an NBA player who played college ball at a current {cf} school (1946-47 to now, no preseason).',
                    f'{cf} members for 2026-27 ({eg}...), whatever conference the school was in back then. The college NBA.com lists.',
                    [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and conf_of(r['col']) == cf], fam='hn_conf', warm=HW[cf])
        for cf, (sid, eg) in CX.items():
            if cf == 'Big East': continue   # no Big East football
            rows_ = [r for r in nfl if any(conf_of(c.strip()) == cf and CF['keys'].get(cnorm(c.strip())) != 'Notre Dame' for c in (r['college_name'] or '').split(';'))]
            cat('n_conf_' + sid, 'Conference call', f'Name an NFL player who played college football at a current {cf} school (1974 onwards).',
                f'{cf} football members for the 2026 season ({eg}...), whatever conference the school was in back then. Transfers count.',
                [(r['display_name'], nfl_tier(r)) for r in rows_], fam='n_conf')
    # Sarah, Dec 13 fun batch (vowels, heights, top-5 colleges, CFP schools, trades, March Madness): lists built by the
    # Dec 13 thread from nflverse players/trades, ESPN 2026-27 rosters and Wikipedia's all-time NCAA tournament records,
    # kept in data/fun_batch.json (rerun that thread's generator to refresh; ESPN heights are current-roster only)
    if os.path.exists(D + 'fun_batch.json'):
        for cid, v in json.load(open(D + 'fun_batch.json')).items():
            c = Cat(cid, v['cat']['label'], v['cat']['q'], v['cat']['hint'], fam=v['cat'].get('fam'))
            for e in v['entries']: c.add(e[0], e[1], e[2:])
            if cid == 'n_trade' and os.path.exists(D + 'nfl_trades_recent.json'):
                # trades after nflverse's trades.csv stopped (April 2026): Wikipedia season pages + ESPN transactions
                # (build/nfl_trades_recent.py; Josh Downs, Dec 17). Namesakes: the most recent nflverse player of that name.
                have = {key(e[0]) for e in v['entries']}
                byk = {}
                for r in nfl:
                    if not r['rookie_season']: continue
                    k = key(r['display_name'])
                    if k not in byk or int(r['last_season'] or 0) > int(byk[k]['last_season'] or 0): byk[k] = r
                for t in json.load(open(D + 'nfl_trades_recent.json')):
                    k = key(t['name'])
                    if k in have or k not in byk: continue
                    have.add(k); c.add(byk[k]['display_name'], nfl_tier(byk[k]), [])
            new.append(c)
    # 4) "Name a <league> player whose last name starts with <letter>" (Sarah, Dec 11): every league, every letter with 100+ players.
    #    Last name = last word (Jr./Sr./II dropped); a surname with a particle counts under both letters (De Bruyne: D or B,
    #    Van Exel: V or E). One-name players (Fernandinho) go by that name. Lists: every player who appeared in a game.
    PART = {'de', 'da', 'di', 'du', 'van', 'von', 'der', 'den', 'del', 'della', 'la', 'le', 'st', 'dos', 'das', 'ten', 'ter', 'el', 'al', 'mac'}
    SUFX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
    def asc(s): return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    def initials(n):
        t = [w for w in re.sub(r'\(.*?\)', '', asc(n)).replace(',', ' ').split() if w]
        while len(t) > 2 and t[-1].lower().strip('.') in SUFX: t.pop()
        if not t: return set()
        if len(t) == 1: idx_ = [0]
        else:
            i = len(t) - 1
            while i > 1 and t[i - 1].lower().strip('.') in PART: i -= 1
            idx_ = {i, len(t) - 1}
        out_ = set()
        for i in idx_:
            c_ = re.sub(r'[^A-Za-z]', '', t[i])
            if c_: out_.add(c_[0].upper())
        return out_
    def cat_by(cid):
        return next((c_ for c_ in CATS + new if c_.id == cid), None)
    alts_by = {}                                  # aliases already on file for a name, from every prompt (A.J. Brown, Zeke...)
    for c_ in CATS + new:
        for k_, e_ in c_.e.items():
            for a_ in e_[2:]:
                if a_ not in alts_by.setdefault(k_, []): alts_by[k_].append(a_)
    pools = []
    NE = json.load(open(D + 'nfl_everyone.json', encoding='utf-8')) if os.path.exists(D + 'nfl_everyone.json') else None
    if NE:
        pools.append(('ini_nfl', 'football', 'an NFL', '1920 to now', 'Last name only. Jr. and III are ignored. Any NFL game since 1920 counts, playoffs too.',
                      [[n, btier(n)] + alts_by.get(key(n), []) for n in NE['players']]))
    # NBA letters come from data/fun_batch.json (same rule); no hockey or soccer (Sarah, Dec 11), skip WNBA and MLB (Dec 13)
    for fam_, sport_, lg_, span_, hint_, rows in pools:
        by_l = collections.defaultdict(list)
        for e_ in rows:
            for L in initials(e_[0]): by_l[L].append(e_)
        made = []
        for L in sorted(by_l):
            if len(by_l[L]) < 100: continue
            cid = f'{fam_}_{L.lower()}'
            prev = [c_ for c_ in new if c_.id == cid]     # the 1974-onwards version from fun_batch.json: keep all its answers
            new[:] = [c_ for c_ in new if c_.id != cid]
            c = cat(cid, 'Name game', f'Name {lg_} player whose last name starts with {L} ({span_}).', hint_, [], fam=fam_)
            for e_ in by_l[L]: c.add(e_[0], min(e_[1], btier(e_[0])), e_[2:])   # best tier the name has on any prompt
            for p_ in prev:
                for e_ in p_.e.values(): c.add(e_[0], e_[1], [e_[0]] + e_[2:])   # keep its spelling too
            c.min, c.known = 100, 0   # Sarah: every letter with 100+ players
            made.append(cid)
        SPORT[sport_] += ''.join(' ' + m for m in made if m not in SPORT[sport_].split())
        print('  ' + fam_, len(made), 'prompts', {m[-1].upper(): len(cat_by(m).e) for m in made})

    # ---------- Hot 100 songs that name-drop sports (Sarah, Dec 17) ----------
    # data/songs_hot100.json from build/hot100_songs.py: Billboard Hot 100 history x LRCLIB lyrics x our athlete/team/venue
    # lists x Wikipedia (pro athlete check). Display "Title (Artist)", the bare title is an alias. Tier by chart run.
    SG = os.path.join(D, 'songs_hot100.json')
    if os.path.exists(SG):
        SONGS = json.load(open(SG, encoding='utf-8'))
        top = {id(x) for x in sorted([x for x in SONGS if x['peak'] == 1], key=lambda x: -x['wks'])[:6]}
        def stier(x): return 0 if id(x) in top else 1 if x['peak'] == 1 else 2 if x['peak'] <= 10 else 3 if x['peak'] <= 40 else 4
        def sname(x):
            a = re.split(r'\s+(?:Featuring|Feat\.?|With|X|x|&|And|Duet With)\s+|,\s*', x['a'])[0].strip()
            return f"{x['t']} ({a})"
        def scat(cid, label, q, hint, keep):
            c = cat(cid, label, q, hint, [], fam='songs')
            for x in SONGS:
                if keep(x):
                    t = x['t']; alts = [t] + ([re.sub(r'\s*\(.*?\)\s*', ' ', t).strip()] if '(' in t else [])
                    c.add(sname(x), stier(x), alts)
            c.min, c.known = 100, 0
            print('  ' + cid, len(c.e))
        scat('songs_drop', 'Songs', 'Name a Billboard Hot 100 song whose lyrics name a pro athlete, team or stadium (all time).',
             'The song has to say the name (Kobe, LeBron, Yankee Stadium). Title alone is fine.', lambda x: True)
        scat('songs_nba', 'NBA songs', 'Name a Billboard Hot 100 song whose lyrics name an NBA player or team (all time).',
             'The song has to say the name (Kobe, Shaq, the Knicks). Title alone is fine.', lambda x: any(m[2] == 'nba' for m in x['m']))
    # ---------- "Name a sport that..." sport-type prompts (Sarah, Dec 18) ----------
    # data/sport_types.json from build/wiki_sport_types.py: Wikipedia "List of sports" sections + sport categories + each
    # sport's Infobox sport (players per side, singles/doubles, ball/puck/shuttlecock). Common names (Soccer, Hockey, Ping pong)
    # come from the live "Name a sport" list's spellings. Tiers rank by a year of Wikipedia page views (cutoffs() split);
    # the 100 is the least-read answer that still gets 30,000+ reads a year (obscure but gettable); Wikipedia language count
    # (25+ languages) stands in until page views are in.
    STF = os.path.join(D, 'sport_types.json')
    if os.path.exists(STF):
        ST = json.load(open(STF, encoding='utf-8'))
        live = json.load(open(os.path.join(os.path.dirname(D.rstrip('/')), 'site', 'data', 'c_sports.json'), encoding='utf-8')) if os.path.exists(os.path.join(os.path.dirname(D.rstrip('/')), 'site', 'data', 'c_sports.json')) else []
        common = {}
        for row in live:
            for n_ in [row[0]] + row[2:]: common.setdefault(key(n_), row)
        def sname(t, v):
            for n_ in [t, v['n']] + v['a']:
                if key(n_) in common: r_ = common[key(n_)]; return r_[0], [x for x in [t, v['n']] + v['a'] + r_[2:] if x != r_[0]]
            return v['n'], [x for x in [t] + v['a'] if x != v['n']]
        STG = {}
        def stcat(cid, label, q, hint, keep):
            rows = [(t, v) for t, v in ST.items() if keep(v)]
            usepv = sum(1 for t, v in rows if v['pv'] >= 0) >= .85 * len(rows)
            rows.sort(key=lambda x: (-x[1]['pv'],) if usepv else (-x[1].get('lang', 0), -x[1]['len']))
            c = cat(cid, label, q, hint, [], fam=cid); n_ = len(rows)   # own family each; index.html rareG keeps two sp_ days apart
            c0 = min(10, max(3, round(1.2 * n_ ** .3))); c1 = min(c0 * 2, n_)   # same split as build.py cutoffs()
            c2 = min(n_, max(c1 + 6, round(2.2 * n_ ** .5))); c3 = min(n_, max(c2 + 12, round(6 * n_ ** .5), c2 + round(.15 * n_)))
            for i_, (t, v) in enumerate(rows):
                nm, al = sname(t, v)
                c.add(nm, 0 if i_ < c0 else 1 if i_ < c1 else 2 if i_ < c2 else 3 if i_ < c3 else 4, al)
            gem = [sname(t, v)[0] for t, v in rows if (v['pv'] >= 30000 if usepv else v.get('lang', 0) >= 25)]
            if gem: STG[cid] = gem[-1]; c.e[key(gem[-1])][1] = 5
            c.min, c.known = 20, 0
            print('  ' + cid, len(c.e), 'gem', STG.get(cid))
        hb = 'Any sport on Wikipedia\'s list of sports counts, from the big ones to backyard games.'
        stcat('sp_team', 'Team sports', 'Name a team sport.', hb, lambda v: v['team'])
        stcat('sp_indiv', 'Solo sports', 'Name an individual sport.', 'You compete on your own (golf, boxing, skiing). ' + hb, lambda v: v['indiv'])
        stcat('sp_ball', 'Ball sports', 'Name a ball sport.', hb, lambda v: v['ball'])
        stcat('sp_noball', 'No ball', 'Name a sport played without a ball.', 'Pucks, shuttlecocks and stones count as no ball (hockey, badminton, curling).', lambda v: not v['ball'])
        stcat('sp_water', 'Water sports', 'Name a water sport.', 'In, on or under the water. ' + hb, lambda v: v['water'])
        stcat('sp_combat', 'Fight night', 'Name a combat sport or martial art.', hb, lambda v: v['combat'])
        stcat('sp_motor', 'Motorsports', 'Name a motorsport.', 'Cars, bikes, boats, planes... ' + hb, lambda v: v['motor'])
        stcat('sp_animal', 'Animal sports', 'Name a sport with animals (horses, dogs, bulls...).', hb, lambda v: v['animal'])
        stcat('sp_stick', 'Stick sports', 'Name a sport played with a stick.', 'Hockey sticks, lacrosse sticks, polo mallets... ' + hb, lambda v: v['stick'])
        stcat('sp_net', 'Racquet or net', 'Name a racquet or net sport.', 'Played with a racquet/paddle or over a net: tennis, pickleball, volleyball... (a goal net doesn\'t count). ' + hb, lambda v: v['rack'] or v['net'])   # racquet-only (62) was under Sarah's 100-answer minimum (Dec 18)
        g['ST_GEMS'] = STG

    # ---------- Athletes with their own business / charity (Sarah, Dec 18) ----------
    # data/athlete_ventures.json from build/athlete_ventures.py: Wikidata "founded by" + every athlete bio on Wikipedia
    # (sentence rules there). Tier: best tier the name has on other prompts, else its Wikipedia language count.
    AV = os.path.join(D, 'athlete_ventures.json')
    if os.path.exists(AV):
        VEN = json.load(open(AV, encoding='utf-8'))
        VAL = {}                                   # spellings/nicknames other prompts already accept (Shaq, MJ...)
        for c_ in CATS + new:
            for k_, e_ in c_.e.items(): VAL.setdefault(k_, set()).update(e_[2:])
        def vtier(v):
            s_ = v.get('sl', 0)
            return min(best.get(key(v['n']), 9), 0 if s_ >= 100 else 1 if s_ >= 50 else 2 if s_ >= 25 else 3 if s_ >= 12 else 4)
        def vcat(cid, label, q, hint, kind, lg=None):
            rows = [v for v in VEN.values() if v[kind] and (lg is None or lg in v['lg'])]
            if len(rows) < 100: print('  ' + cid, 'only', len(rows), '(skipped)'); return
            c = cat(cid, label, q, hint, [], fam='ventures')
            for v in sorted(rows, key=lambda v: -v.get('sl', 0)): c.add(v['n'], vtier(v), sorted(VAL.get(key(v['n']), ())))
            c.min, c.known = 100, 0
            print('  ' + cid, len(c.e))
        hb = 'Restaurants, brands, companies, gyms, record labels all count. Endorsements and team stakes don\'t.'
        hc = 'Foundations, charities and nonprofits they started all count.'
        vcat('ath_biz', 'Off the field', 'Name an athlete with their own business (all time).', 'Any sport. ' + hb, 'bz')
        vcat('ath_charity', 'Off the field', 'Name an athlete with their own charity or foundation (all time).', 'Any sport. ' + hc, 'np')
        vcat('n_biz', 'Off the field', 'Name an NFL player with their own business (all time).', 'Played in an NFL game. ' + hb, 'bz', 'nfl')
        vcat('n_charity', 'Off the field', 'Name an NFL player with their own charity or foundation (all time).', 'Played in an NFL game. ' + hc, 'np', 'nfl')
        vcat('hn_biz', 'Off the field', 'Name an NBA player with their own business (all time).', 'Played in an NBA game (regular season or playoffs, no preseason). ' + hb, 'bz', 'nba')
        vcat('hn_charity', 'Off the field', 'Name an NBA player with their own charity or foundation (all time).', 'Played in an NBA game (regular season or playoffs, no preseason). ' + hc, 'np', 'nba')
    CATS.extend(new)
    return new


SPORT = {'basketball': 'hn_blue5 hn_conf_sec hn_conf_b10 hn_conf_acc hn_conf_b12 hn_conf_be c_mm_e8 c_mm_s16 c_mm_no16 hn_2010on hn_vowelf ini_nba_a ini_nba_b ini_nba_c ini_nba_d ini_nba_e ini_nba_f ini_nba_g ini_nba_h ini_nba_j ini_nba_k ini_nba_l ini_nba_m ini_nba_n ini_nba_o ini_nba_p ini_nba_r ini_nba_s ini_nba_t ini_nba_w fin_nba_a fin_nba_b fin_nba_c fin_nba_d fin_nba_e fin_nba_g fin_nba_h fin_nba_j fin_nba_k fin_nba_l fin_nba_m fin_nba_n fin_nba_p fin_nba_r fin_nba_s fin_nba_t fin_nba_w c_mmwin hn_vowel hn_h82 hn_h76 h_champ h_finals h_lost h_ring2 h_ring3 nba_ringteam nba_ringdec nba_class h_oly h_olyg h_pk2 h_pk3 h_pk4 h_pk5 h_fra h_can h_afr h_3dec h_undr w_r1 w_10yr w_uconn w_p35 w_t7 w_s6 w_a12 c_d3hoops h_euro h_no1 h_allnba h_alldef h_rookie h_three h_honor h_contest h_10yr h_top10 h_ppg10 h_ppg20 h_tech h_flag h_eject h_disc h_r2 h_hof h_fr7 h_p35 h_ppg15 nba_drdec h_p50 h_s6 h_p30r15 h_a12 h_t7 h_r1 h_top5 h_intl h_15yr nba_decade nba_conf nba_pair h_aus h_srb h_esp h_ger h_cro h_bra h_arg h_ltu hn_p40 hn_p50 hn_p35 hn_td hn_r20 hn_a15 hn_t8 hn_b7 hn_pr2020 hn_s6 hn_p30r15 hn_a12 hn_t7 hn_15yr wn_t8 wn_p40 wn_p50 wn_td wn_r20 wn_a15 wn_b7 wn_pr2020 wn_p30r15 wn_15yr nba_tpos_g nba_tpos_f nba_tpos_c wnba_tpos_g wnba_tpos_f wnba_tpos_c hn_gl nba_college wnba_college r_ringnoas r_asnoring sal_nba hn_u25 hn_30 wn_u25 wn_30 hn_pres hn_color hn_allit hn_jr hn_initials songs_nba hn_biz hn_charity', 'hockey': 'k_pim1000 k_susp nhl_fwd k_c k_lw k_rw k_g200 k_d300 nhl_season k_t6 k_g300 k_a400 k_gw100 k_hof k_d k_g k_gp1000 k_p500 k_p300 k_gw200 nhl_decade conf_nhle conf_nhlw k_u25',
         'soccer': 'epl_nat s_gk wc_win s_red wc_3 s_g30 s_a200 s_g50 s_a300 s_clubs4 epl_decade pl_deb00 club_alltime soc_pair pl_city', 'baseball': 'b_2010on b_mgr b_ped mlb_pos b_c400d b_c300sb b_c100sv b_c1500k b_sb30 b_fr6 b_hof mlbyr_season b_c2000h b_c300hr b_c1000rbi b_c2000k b_c150w b_2020 b_avg300 mlb_roy mlb_pair mlb_side_p mlb_side_h mlb_college r_wshof b_u25 b_35 b_age40 b_teen',
         'football': 'n_conf_sec n_conf_b10 n_conf_acc n_conf_b12 n_2010on n_vowelf ini_nfl_a ini_nfl_b ini_nfl_c ini_nfl_d ini_nfl_e ini_nfl_f ini_nfl_g ini_nfl_h ini_nfl_i ini_nfl_j ini_nfl_k ini_nfl_l ini_nfl_m ini_nfl_n ini_nfl_o ini_nfl_p ini_nfl_r ini_nfl_s ini_nfl_t ini_nfl_v ini_nfl_w ini_nfl_y fin_nfl_a fin_nfl_b fin_nfl_c fin_nfl_d fin_nfl_e fin_nfl_f fin_nfl_g fin_nfl_h fin_nfl_i fin_nfl_j fin_nfl_k fin_nfl_l fin_nfl_m fin_nfl_n fin_nfl_o fin_nfl_p fin_nfl_q fin_nfl_r fin_nfl_s fin_nfl_t fin_nfl_v fin_nfl_w fin_nfl_z n_col5a n_col5b n_cfp26 n_qb77 n_wr76 n_wr69 n_te78 n_trade n_vowel c_d3 c_d3fb qb_r2 qb_r3 qb_r4 qb_late qb_undr qb_10yr qb_10td qb_rtd wr_r2 wr_r3 wr_undr wr_rtd rb_r2 rb_r3 rb_undr rb_ctd rb_10td te_r2 te_r3 te_undr te_5td f_sack3 f_sack2 f_s10sk f_int2 f_dtd f_sack f_int c_hof f_rush100 f_rush200 f_rec100 f_rec200 f_pass300 f_pass400 f_ptd4 f_ptd5 f_s1000r f_s1000c f_s4000p f_pen f_pen_rtp f_pen_ur f_pen_pi f_pen_taunt f_pen_fm n_coach nfl_round n_w340 n_h80 n_short n_w180 n_pres n_color n_age35 n_age21 n_late n_k n_p n_hof nfl_class n_te n_lb n_db n_dl n_undrafted n_top5 nfl_r1pos nfl_roy n_saf nfl_div nfl_alltime nfl_pair f_rtd2 f_rectd2 f_rec10 f_int3 f_ptd4 f_ptd5 f_pass400 f_rush200 f_rec200 f_s4000p f_s30ptd f_s100rec f_s10rectd nfl_side_o nfl_side_d cfb_bowlwin cfb_bowl10 cfb_champ cfb_d1 cfb_d2 cfb_d3 n_sbwin n_sbapp n_sbring2 nfl_sbteam r_sbhof n_u25 n_30 n_draft21 n_allit n_hyph n_apos n_initials n_6fr n_biz n_charity', 'motor': 'f1_pod f1_pts', 'olympics': 'oly_5med oly_3gold oly_nomed oly_ball'}
