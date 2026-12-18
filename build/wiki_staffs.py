"""Coaching staffs this season, every team, NFL / NBA / MLB / WNBA (Sarah, Dec 17: "any NFL coach this season ... do that
for all nba nfl and just go through official team roster ... for every sport this season that we have and then also do
for future questions").

Source: each team's Wikipedia staff/roster template, which editors copy from the team's official staff page and date-stamp
(team sites themselves block cloud requests):
  NFL  "Template:<Team> staff"   head coaches, offensive / defensive / special teams coaches, strength and conditioning
                                   (front office, scouts, analysts, research and medical staff are left out)
  NBA  "Template:<Team> roster"  NBA roster footer head_coach + asst_coach
  WNBA "Template:<Team> roster"  sports roster head_coach + asst_coach
  MLB  "Template:<Team> roster"  Manager= + Coaches= (bullpen catchers, analysts and interpreters left out)
NFL head coaches who coached a 2026 game (nflverse, data/nfl_game_coaches.json) are added so a coach fired mid-season
still counts. NHL has no staff on its Wikipedia roster templates, so it is not here yet.

APPEND-ONLY: data/coach_staffs.json keeps every person seen per league and season, with the first date seen, so a coach
fired later in the season still counts. Re-run any time (e.g. with the Monday refresh) to add new hires:
  python3 build/wiki_staffs.py            fetch + update data/coach_staffs.json
Wikipedia's api.php rate-limits cloud requests, so this reads index.php?action=raw, one page at a time."""
import json, os, re, sys, time, datetime, unicodedata, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'coach_staffs.json')
UA = 'scorillion-build/1.2 (https://scorillion.io/; daily sports trivia game; coaching staff lists)'
NFL = '''Arizona Cardinals|Atlanta Falcons|Baltimore Ravens|Buffalo Bills|Carolina Panthers|Chicago Bears|Cincinnati Bengals|Cleveland Browns|Dallas Cowboys|Denver Broncos|Detroit Lions|Green Bay Packers|Houston Texans|Indianapolis Colts|Jacksonville Jaguars|Kansas City Chiefs|Las Vegas Raiders|Los Angeles Chargers|Los Angeles Rams|Miami Dolphins|Minnesota Vikings|New England Patriots|New Orleans Saints|New York Giants|New York Jets|Philadelphia Eagles|Pittsburgh Steelers|San Francisco 49ers|Seattle Seahawks|Tampa Bay Buccaneers|Tennessee Titans|Washington Commanders'''.split('|')
NBA = '''Atlanta Hawks|Boston Celtics|Brooklyn Nets|Charlotte Hornets|Chicago Bulls|Cleveland Cavaliers|Dallas Mavericks|Denver Nuggets|Detroit Pistons|Golden State Warriors|Houston Rockets|Indiana Pacers|Los Angeles Clippers|Los Angeles Lakers|Memphis Grizzlies|Miami Heat|Milwaukee Bucks|Minnesota Timberwolves|New Orleans Pelicans|New York Knicks|Oklahoma City Thunder|Orlando Magic|Philadelphia 76ers|Phoenix Suns|Portland Trail Blazers|Sacramento Kings|San Antonio Spurs|Toronto Raptors|Utah Jazz|Washington Wizards'''.split('|')
MLB = '''Arizona Diamondbacks|Athletics|Atlanta Braves|Baltimore Orioles|Boston Red Sox|Chicago Cubs|Chicago White Sox|Cincinnati Reds|Cleveland Guardians|Colorado Rockies|Detroit Tigers|Houston Astros|Kansas City Royals|Los Angeles Angels|Los Angeles Dodgers|Miami Marlins|Milwaukee Brewers|Minnesota Twins|New York Mets|New York Yankees|Philadelphia Phillies|Pittsburgh Pirates|San Diego Padres|San Francisco Giants|Seattle Mariners|St. Louis Cardinals|Tampa Bay Rays|Texas Rangers|Toronto Blue Jays|Washington Nationals'''.split('|')
WNBA = '''Atlanta Dream|Chicago Sky|Connecticut Sun|Dallas Wings|Golden State Valkyries|Indiana Fever|Las Vegas Aces|Los Angeles Sparks|Minnesota Lynx|New York Liberty|Phoenix Mercury|Portland Fire|Seattle Storm|Toronto Tempo|Washington Mystics'''.split('|')
SEASON = {'nfl': '2026', 'nba': '2026-27', 'mlb': '2027', 'wnba': '2027'}   # MLB/WNBA templates already show next season's staff (offseason)

def raw(title, hops=3):
    for a in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode({'title': title, 'action': 'raw'}), headers={'User-Agent': UA}), timeout=30)
            t = r.read().decode('utf-8'); break
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (a + 1))
    else: return None
    m = re.match(r'\s*#REDIRECT\s*\[\[([^\]|#]+)', t, re.I)
    return raw(m.group(1), hops - 1) if m and hops else t

def clean(s):
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'\{\{(?:small|nowrap)\|([^{}]*)\}\}', r'\1', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r"'''?|\{\{[^{}]*\}\}|&nbsp;|\((?:interim|acting)\)", ' ', s, flags=re.I)
    s = re.sub(r'\([^()]*\)|\s+(?:fired|resigned|left|hired|promoted)\b.*$', ' ', s, flags=re.I)
    return re.sub(r'\s+', ' ', s).strip(' ,;')

def linked(s):   # the Wikipedia article the staff page links to ('' if none)
    m = re.search(r'\[\[([^\]|#]+)', s); return m.group(1).strip().replace('_', ' ') if m else ''

# ---- NFL staff templates: "*Role – Name" lines under ;Section headings
NFL_KEEP = re.compile(r'head coach|offensive coach|defensive coach|special teams|strength|offense|defense', re.I)
NFL_DROP_ROLE = re.compile(r'analyst|research|scout|director|video|equipment|trainer|medical|nutrition|physician|therap|performance (?:dietitian|science)|sports science|mental|psycholog|chaplain|security|operations|administrat|personnel|executive|chief|president|owner|general manager|intern|fellow', re.I)
def nfl_staff(t):
    out, sec = [], ''
    for line in t.splitlines():
        if line.startswith(';'): sec = clean(line[1:]); continue
        if re.match(r"^'''[^']+'''\s*$", line.strip()): sec = clean(line); continue
        if not line.startswith('*') or not NFL_KEEP.search(sec): continue
        body = line.lstrip('*').strip()
        parts = re.split(r'\s+[–—-]\s+', body, maxsplit=1)
        if len(parts) < 2: continue
        role, who = clean(parts[0]), parts[1]
        if NFL_DROP_ROLE.search(role) and not re.search(r'coach|coordinator', role, re.I): continue
        if re.search(r'dietic|dietit|nutrition|wellness|player (?:development|engagement)|reconditioning coordinator|return to play coordinator|performance manager|director', role, re.I) and not re.search(r'strength', role, re.I): continue
        for w in re.split(r'\s+and\s+|\s*/\s*|,\s*', who):
            n = clean(w)
            if n and re.match(r"^[A-Z][\w.'’ -]+$", n) and len(n.split()) >= 2: out.append((n, role, sec, linked(w)))
    return out

def entries(block):
    out = []
    for m in re.finditer(r'\{\{sports roster/entry([^{}]*)\}\}', block):
        f = dict((k.strip(), v.strip()) for k, _, v in (x.partition('=') for x in m.group(1).split('|')) if k.strip())
        n = f.get('name') or (f.get('first', '') + ' ' + f.get('last', '')).strip()
        if n: out.append((clean(n), '' if 'nolink' in f else clean(f.get('link') or (n + (f' ({f["dab"]})' if f.get('dab') else '')))))
    for m in re.finditer(r'^\*\s*(.+)$', block, re.M):
        out.append((clean(m.group(1)), linked(m.group(1))))
    return out

def field(t, name, nxt=r'\n\|\s*\w+\s*='):
    m = re.search(r'\|\s*' + name + r'\s*=(.*?)(?=' + nxt + r'|\}\}\s*(?:<noinclude>|$))', t, re.S)
    return m.group(1) if m else ''

def hoops_staff(t):
    out = [(n, 'Head coach', 'Head coaches', l) for n, l in entries(field(t, 'head_coach'))]
    return out + [(n, 'Assistant coach', 'Assistant coaches', l) for n, l in entries(field(t, 'asst_coach'))]

MLB_DROP = re.compile(r'bullpen catcher|catcher \(bullpen\)|analyst|interpreter|translator|video|replay|strategist|trainer|director|batting practice|staff assistant|bp pitcher', re.I)
JUNK = re.compile(r'^(tba|tbd|vacant|none|position vacant)$', re.I)
def mlb_staff(t):
    out = []
    mg = re.search(r'\|\s*Manager\s*=(.*?)(?=\|\s*Coaches\s*=)', t, re.S)
    co = re.search(r'\|\s*Coaches\s*=(.*?)(?=\n\|\s*\w+\s*=|\n\}\})', t, re.S)
    for blk, role0, sec in ((mg, 'Manager', 'Manager'), (co, 'Coach', 'Coaches')):
        if not blk: continue
        for m in re.finditer(r'\{\{MLBplayer\|[^|]*\|(.*?)\}\}\s*(?:\{\{small\|\(([^)]*)\)\}\})?', blk.group(1)):
            role = m.group(2) or role0
            if MLB_DROP.search(role) and 'coach' not in role.lower(): continue
            out.append((clean(m.group(1)), role, sec, linked(m.group(1))))
    return out

ESPN = {'nfl': 'football/nfl', 'nba': 'basketball/nba', 'wnba': 'basketball/wnba', 'mlb': 'baseball/mlb'}
def check_espn(db):
    """Cross-check: every head coach/manager ESPN lists today must be on our list (prints any that aren't)."""
    for lg, path in ESPN.items():
        if lg not in db['leagues']: continue
        L = db['leagues'][lg][SEASON[lg]]
        norm = lambda x: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower())
        keys = {norm(k) for k in L}
        try: teams = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/{path}/teams', timeout=30))['sports'][0]['leagues'][0]['teams']
        except Exception as e: print('ESPN check skipped', lg, e); continue
        miss = []
        for t in teams:
            try: r = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{t["team"]["id"]}/roster', timeout=30))
            except Exception: continue
            for c in r.get('coach') or []:
                n = f"{c.get('firstName','')} {c.get('lastName','')}".strip()
                if norm(n) not in keys: miss.append((t['team']['displayName'], n))
        for tm, n in miss: L.setdefault(n, {'teams': {tm: 'Head coach (ESPN)'}, 'linked': n, 'seen': datetime.date.today().isoformat()})
        print(f'ESPN head coach check {lg}: {len(teams)} teams, added from ESPN: {miss}')

def main():
    today = datetime.date.today().isoformat()
    db = json.load(open(OUT)) if os.path.exists(OUT) else {'source': __doc__.split('\n\n')[1], 'leagues': {}}
    plan = [('nfl', NFL, '{} staff', nfl_staff), ('nba', NBA, '{} roster', hoops_staff), ('wnba', WNBA, '{} roster', hoops_staff), ('mlb', MLB, '{} roster', mlb_staff)]
    only = sys.argv[1:]
    for lg, teams, pat, fn in plan:
        if only and lg not in only: continue
        L = db['leagues'].setdefault(lg, {}).setdefault(SEASON[lg], {})
        for team in teams:
            t = raw('Template:' + pat.format(team))
            if not t: print('MISSING', lg, team); continue
            rows = fn(t)
            print(f'{lg:4} {team:26} {len(rows):3}', flush=True)
            for n, role, sec, ln in rows:
                if not n or JUNK.match(n): continue
                p = L.setdefault(n, {'teams': {}, 'linked': ln, 'seen': today})
                p['teams'].setdefault(team, role); p['linked'] = p['linked'] or ln
            time.sleep(1.0)
    if (not only or 'nfl' in only) and os.path.exists(os.path.join(ROOT, 'data', 'nfl_game_coaches.json')):   # fired head coaches still count
        L = db['leagues']['nfl'][SEASON['nfl']]
        for n, ys in json.load(open(os.path.join(ROOT, 'data', 'nfl_game_coaches.json')))['coaches'].items():
            if int(SEASON['nfl']) in ys and n not in L: L[n] = {'teams': {'(nflverse 2026 games)': 'Head coach'}, 'linked': n, 'seen': today}
    if not only or 'nba' in only:   # NBA head coaches fired this season (season article's "In-season" coaching changes rows)
        L = db['leagues']['nba'][SEASON['nba']]
        art = raw(SEASON['nba'].replace('-', '\u2013') + ' NBA season') or ''
        m = re.search(r'In-season(.*?)\|\}', art, re.S)
        for row in re.findall(r'^\|\s*\[\[([^\]]+)\]\]\s*\|\|(.*?)\|\|', m.group(1) if m else '', re.M):
            n = clean(row[1])
            if n and n not in L: L[n] = {'teams': {row[0]: 'Head coach (fired this season)'}, 'linked': n, 'seen': today}
    db['updated'] = today
    check_espn(db)
    json.dump(db, open(OUT, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    for lg, ss in db['leagues'].items():
        for s, L in ss.items(): print(lg, s, len(L))

if __name__ == '__main__': main()
