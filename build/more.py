"""Batch prompts added after launch (Dec 2026): more non-team prompts so daily games don't repeat.

Everything here is built from the same official data build.py already reads, so answers
stay as current and fact-checked as the rest of the game. Called from build.py with its globals.
New prompt ids must also be listed in build/added.json with a future start day.
"""
import collections, csv, json, os


def add(g):
    Cat, CATS, FAMS, D, key = g['Cat'], g['CATS'], g['FAMS'], g['D'], g['key']
    new = []

    def cat(cid, label, q, hint, items, fam=None, warm=()):
        c = Cat(cid, label, q, hint, fam=fam)
        for n, t in items:
            c.add(n, t)
        for n in warm:
            if key(n) in c.e: c.e[key(n)][1] = 0
        new.append(c)
        return c

    # ---------- NBA / WNBA (NBA.com) ----------
    NB, htier, hrows = g.get('NB'), g.get('htier'), g.get('hrows', {})
    if NB:
        ST = NB['stat']
        def feat(sid):
            return [(n, htier(n)) for lg in ('00', '10') for n in ST.get(sid + '_' + lg, '').split(';') if n]
        hh = 'NBA games since 1983-84, WNBA since 1997.'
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
        cat('h_r1', 'NBA Draft', 'Name an NBA first-round draft pick.', 'Any year since 1947, whether or not they panned out.',
            [(n, htier(n)) for n, y, r, p in picks if r == 1], warm=['LeBron James', 'Kobe Bryant', 'Michael Jordan', 'Shaquille O\'Neal', 'Victor Wembanyama'])
        cat('h_top5', 'NBA Draft', 'Name a top-5 pick in the NBA draft.', 'Picks 1 through 5, any year since 1947.',
            [(n, htier(n)) for n, y, r, p in picks if r == 1 and p <= 5], fam='h_r1', warm=['LeBron James', 'Michael Jordan', 'Shaquille O\'Neal', 'Victor Wembanyama'])
        intl = []
        for line in NB['pi'].split('\n'):
            f = line.split('|')
            if len(f) >= 11 and f[4].strip() not in ('USA', '', 'None'):
                intl.append(((f[0] + ' ' + f[1]).strip(), htier((f[0] + ' ' + f[1]).strip())))
        cat('h_intl', 'Global game', 'Name an NBA player from outside the U.S.', 'Country as NBA.com lists it.', intl,
            warm=['Dirk Nowitzki', 'Giannis Antetokounmpo', 'Nikola Jokic', 'Luka Doncic', 'Victor Wembanyama', 'Hakeem Olajuwon', 'Yao Ming', 'Steve Nash'])
        cat('h_15yr', 'Lifers', 'Name an NBA or WNBA player who played 15+ seasons.', 'Seasons in the league, any teams, any era.',
            [(n, htier(n)) for n, r in hrows.items() if r['yrs'] >= 15], fam='l_hoops')
        dec = collections.defaultdict(set)
        for n, r in hrows.items():
            if r['lg'] == 'nba' and str(r['frm']).isdigit() and int(r['frm']) >= 1970: dec[str(r['frm'])[:3] + '0s'].add(n)
        FAMS.append(dict(fam='nba_decade', label='NBA by decade', q='Name an NBA player who debuted in the {v}.', hint='Their first NBA season started that decade.',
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
        cat('k_gw200', 'Goalies', 'Name an NHL goalie with 200 career wins.', hk, [(f[1], nt(f)) for f in gl if int(f[4] or 0) >= 200], fam='k_g',
            warm=['Patrick Roy', 'Martin Brodeur', 'Marc-Andre Fleury', 'Henrik Lundqvist', 'Dominik Hasek'])
        dec = collections.defaultdict(set)
        for f in NR:
            y = f[7] if f[2] != 'G' else f[6]
            if y.isdigit() and int(y) >= 1970: dec[y[:3] + '0s'].add(f[1])
        FAMS.append(dict(fam='nhl_decade', label='NHL by decade', q='Name an NHL player who debuted in the {v}.', hint='Their first NHL season started that decade.',
                         people=npeople, variants=dec, known=5))

    # ---------- Premier League (premierleague.com) ----------
    PR, ppeople = g.get('PR'), g.get('ppeople', {})
    if PR:
        pt = lambda f: ppeople.get(f[1], 3)
        rows = [f for f in PR if f[1] in ppeople]
        cat('s_g50', 'Premier League', 'Name a player with 50 Premier League goals.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[3] or 0) >= 50])
        cat('s_a300', 'Premier League', 'Name a player with 300 Premier League appearances.', '1992-93 to this week.', [(f[1], pt(f)) for f in rows if int(f[2] or 0) >= 300])
        cat('s_clubs4', 'Journeymen', 'Name a player who played for 4 or more Premier League clubs.', 'Premier League appearances only, 1992-93 to today.',
            [(f[1], pt(f)) for f in rows if len([c for c in f[6].split(';') if c]) >= 4])
        dec = collections.defaultdict(set)
        for f in rows:
            if f[4].isdigit(): dec[f[4][:3] + '0s'].add(f[1])
        FAMS.append(dict(fam='epl_decade', label='Premier League by decade', q='Name a player who made his Premier League debut in the {v}.',
                         hint='First Premier League appearance in that decade.', people=ppeople, variants=dec, known=5))

    # ---------- MLB (Lahman through 2021 + MLB Stats API 2022 to now) ----------
    bat, pit, P, mname, mtier, mpeople, REC = g['bat'], g['pit'], g['P'], g['mname'], g['mtier'], g['mpeople'], g.get('REC', {})
    car = collections.defaultdict(collections.Counter); tier = {}; nm = {}
    for (pid, y), st in bat.items():
        if pid in P: k = key(mname(pid)); car[k].update({'H': st['H'], 'HR': st['HR'], 'RBI': st['RBI'], 'SB': st['SB']}); tier[k] = mtier(pid); nm[k] = mname(pid)
    for (pid, y), st in pit.items():
        if pid in P: k = key(mname(pid)); car[k].update({'W': st['W'], 'SO': st['SO']}); tier[k] = mtier(pid); nm[k] = mname(pid)
    for yk, rows_ in REC.items():
        if int(yk[-4:]) < 2021: continue  # Lahman stops at 2020
        for line in rows_:
            f = line.split('|'); k = key(f[0]); nm.setdefault(k, f[0]); tier.setdefault(k, mpeople.get(f[0], 3))
            if yk.startswith('hitting'): car[k].update({'HR': int(f[1]), 'SB': int(f[2]), 'H': int(f[3]), 'RBI': int(f[4])})
            else: car[k].update({'SO': int(f[1]), 'W': int(f[2])})
    def career(stat, n): return [(nm[k], tier[k]) for k, c in car.items() if c[stat] >= n]
    cat('b_c2000h', 'Career milestones', 'Name an MLB player with 2,000 career hits.', 'Regular season, any era.', career('H', 2000),
        warm=['Pete Rose', 'Ty Cobb', 'Derek Jeter', 'Hank Aaron', 'Ichiro Suzuki', 'Albert Pujols', 'Miguel Cabrera'])
    cat('b_c300hr', 'Career milestones', 'Name an MLB player with 300 career home runs.', 'Regular season, any era.', career('HR', 300), fam='mlb_hr',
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
    for cid, lab, q, ps, warm in NPOS:
        cat(cid, lab, q, 'Anyone who has suited up since 1974.', [(r['display_name'], nfl_tier(r)) for r in nfl if r['position'] in ps], fam='nfl_def', warm=warm)
    cat('n_undrafted', 'Undrafted', 'Name an NFL player who went undrafted.', 'Made an NFL roster without being drafted, 1974 to now.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if not r['draft_round'] and r['rookie_season']],
        warm=['Kurt Warner', 'Tony Romo', 'Warren Moon', 'Wes Welker', 'Antonio Gates', 'Adam Vinatieri', 'James Harrison', 'Austin Ekeler'])
    cat('n_top5', 'NFL Draft', 'Name a top-5 pick in the NFL draft.', 'Picks 1 through 5, 1974 to now.',
        [(r['display_name'], nfl_tier(r)) for r in nfl if r['draft_pick'].isdigit() and int(r['draft_pick']) <= 5], fam='nfl_r1',
        warm=['Peyton Manning', 'Andrew Luck', 'Joe Burrow', 'Myles Garrett', 'Calvin Johnson', 'Caleb Williams', 'Cam Ward'])
    # NFL first-round picks by position (family, so only one a game)
    r1 = collections.defaultdict(set); GRP = {'QB': 'quarterback', 'RB': 'running back', 'WR': 'wide receiver', 'TE': 'tight end', 'OT': 'offensive lineman', 'G': 'offensive lineman',
                                              'C': 'offensive lineman', 'OL': 'offensive lineman', 'DE': 'defensive lineman', 'DT': 'defensive lineman', 'NT': 'defensive lineman', 'DL': 'defensive lineman',
                                              'LB': 'linebacker', 'OLB': 'linebacker', 'ILB': 'linebacker', 'MLB': 'linebacker', 'CB': 'defensive back', 'DB': 'defensive back', 'S': 'defensive back',
                                              'SAF': 'defensive back', 'FS': 'defensive back'}
    for r in nfl:
        if r['draft_round'] == '1' and r['position'] in GRP: r1[GRP[r['position']]].add(r['display_name'])
    FAMS.append(dict(fam='nfl_r1pos', label='NFL Draft', q='Name a {v} taken in the first round of the NFL draft.', hint='1974 draft to now.',
                     people=g['people'], variants=r1, min=150, known=5))

    # ---------- awards (Wikipedia lists) ----------
    AW = json.load(open(D + 'awards.json'))
    cat('mlb_roy', 'Rookies', 'Name an MLB Rookie of the Year.', 'AL or NL, 1947 to now.', [(n, mpeople.get(n, 2)) for n in AW.get('mlbroy', [])],
        warm=['Jackie Robinson', 'Mike Trout', 'Aaron Judge', 'Derek Jeter', 'Ichiro Suzuki', 'Shohei Ohtani'])
    cat('nfl_roy', 'Rookies', 'Name an NFL Offensive or Defensive Rookie of the Year.', 'AP award, either side of the ball.',
        [(n, g['people'].get(n, 2)) for n in AW.get('oroy', []) + AW.get('droy', [])], warm=['Barry Sanders', 'Lawrence Taylor', 'Justin Herbert', 'Randy Moss'])

    # ---------- F1 (f1db) ----------
    fpath = D + 'f1/f1db-races-race-results.csv'
    if os.path.exists(fpath):
        dn = {r['id']: r['name'] for r in csv.DictReader(open(D + 'f1/f1db-drivers.csv'))}
        pod = collections.Counter(r['driverId'] for r in csv.DictReader(open(fpath)) if r['positionNumber'].isdigit() and int(r['positionNumber']) <= 3)
        cat('f1_pod', 'Formula 1', 'Name an F1 driver who finished on the podium.', 'Top three in a World Championship Grand Prix, 1950 to now.',
            [(dn[d], 1 if c >= 50 else 2 if c >= 10 else 3 if c >= 3 else 4) for d, c in pod.items() if d in dn],
            warm=['Lewis Hamilton', 'Michael Schumacher', 'Max Verstappen', 'Ayrton Senna', 'Fernando Alonso'])

    # ================= batch 2 =================
    if NB: cat('h_ppg15', 'Scorers', 'Name an NBA player who averaged 15 points a game for his career.', 'Career regular-season scoring average, per NBA.com.',
        [(n, htier(n)) for n, r in hrows.items() if r['lg'] == 'nba' and r['ppg'] >= 15],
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
    cat('n_late', 'NFL Draft', 'Name an NFL player drafted in the sixth round or later.', 'Rounds 6 to 12, 1974 draft to now.',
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
        if r['draft_year'].isdigit() and int(r['draft_year']) >= 2001: cls[r['draft_year']].add(r['display_name'])
    FAMS.append(dict(fam='nfl_class', label='NFL Draft', q='Name a player from the {v} NFL draft.', hint='Any round, any team.', people=g['people'], variants=cls, known=5))
    yrs = collections.defaultdict(set)
    for r in csv.DictReader(open(g['L'] + 'Appearances.csv')):
        if int(r['yearID']) >= 2001 and r['playerID'] in P: yrs[r['yearID']].add(mname(r['playerID']))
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
                       'Short Track Speed Skating', 'Snowboarding', 'Freestyle Skiing', 'Luge'):
                if sp in bysport: f['variants'][sp.lower()] = bysport[sp]

    CATS.extend(new)
    return new


SPORT = {'basketball': 'h_ppg15 nba_drdec h_p50 h_s6 h_p30r15 h_a12 h_t7 h_r1 h_top5 h_intl h_15yr nba_decade', 'hockey': 'k_g300 k_a400 k_gw100 k_hof k_d k_g k_gp1000 k_p500 k_gw200 nhl_decade',
         'soccer': 's_g30 s_a200 s_g50 s_a300 s_clubs4 epl_decade', 'baseball': 'b_hof mlbyr_season b_c2000h b_c300hr b_c1000rbi b_c2000k b_c150w b_2020 b_avg300 mlb_roy',
         'football': 'n_late n_k n_p n_hof nfl_class n_te n_lb n_db n_dl n_undrafted n_top5 nfl_r1pos nfl_roy', 'motor': 'f1_pod'}
