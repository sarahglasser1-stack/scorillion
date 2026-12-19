"""Head coaches / managers, all time, per league (NBA, MLB, NHL) (Sarah, Dec 18: "head coaches, assistant coaches ... for PLAY NBA", plus NFL/MLB/NHL
versions). Source: Wikipedia "List of <team> head coaches" (NBA, NFL, NHL) and "List of <team> managers" (MLB) for every current
franchise (each page covers the franchise's whole history, relocations included), people checked as humans on Wikidata.
Interim and player-coaches count. Each row's first person is the coach (notes also name GMs and owners).
Plus this season's head coaches / managers from data/coach_staffs.json and data/mlb_managers_recent.json. Writes data/coaches_wiki.json {nba: [[name, sitelinks, [teams]]], ...}."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import fun_wiki as fw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NBA = "Atlanta Hawks|Boston Celtics|Brooklyn Nets|Charlotte Hornets|Chicago Bulls|Cleveland Cavaliers|Dallas Mavericks|Denver Nuggets|Detroit Pistons|Golden State Warriors|Houston Rockets|Indiana Pacers|Los Angeles Clippers|Los Angeles Lakers|Memphis Grizzlies|Miami Heat|Milwaukee Bucks|Minnesota Timberwolves|New Orleans Pelicans|New York Knicks|Oklahoma City Thunder|Orlando Magic|Philadelphia 76ers|Phoenix Suns|Portland Trail Blazers|Sacramento Kings|San Antonio Spurs|Toronto Raptors|Utah Jazz|Washington Wizards"
NFL = "Arizona Cardinals|Atlanta Falcons|Baltimore Ravens|Buffalo Bills|Carolina Panthers|Chicago Bears|Cincinnati Bengals|Cleveland Browns|Dallas Cowboys|Denver Broncos|Detroit Lions|Green Bay Packers|Houston Texans|Indianapolis Colts|Jacksonville Jaguars|Kansas City Chiefs|Las Vegas Raiders|Los Angeles Chargers|Los Angeles Rams|Miami Dolphins|Minnesota Vikings|New England Patriots|New Orleans Saints|New York Giants|New York Jets|Philadelphia Eagles|Pittsburgh Steelers|San Francisco 49ers|Seattle Seahawks|Tampa Bay Buccaneers|Tennessee Titans|Washington Commanders"
MLB = "Arizona Diamondbacks|Atlanta Braves|Baltimore Orioles|Boston Red Sox|Chicago Cubs|Chicago White Sox|Cincinnati Reds|Cleveland Guardians|Colorado Rockies|Detroit Tigers|Houston Astros|Kansas City Royals|Los Angeles Angels|Los Angeles Dodgers|Miami Marlins|Milwaukee Brewers|Minnesota Twins|New York Mets|New York Yankees|Oakland Athletics|Philadelphia Phillies|Pittsburgh Pirates|San Diego Padres|San Francisco Giants|Seattle Mariners|St. Louis Cardinals|Tampa Bay Rays|Texas Rangers|Toronto Blue Jays|Washington Nationals"
NHL = "Anaheim Ducks|Boston Bruins|Buffalo Sabres|Calgary Flames|Carolina Hurricanes|Chicago Blackhawks|Colorado Avalanche|Columbus Blue Jackets|Dallas Stars|Detroit Red Wings|Edmonton Oilers|Florida Panthers|Los Angeles Kings|Minnesota Wild|Montreal Canadiens|Nashville Predators|New Jersey Devils|New York Islanders|New York Rangers|Ottawa Senators|Philadelphia Flyers|Pittsburgh Penguins|San Jose Sharks|Seattle Kraken|St. Louis Blues|Tampa Bay Lightning|Toronto Maple Leafs|Utah Mammoth|Vancouver Canucks|Vegas Golden Knights|Washington Capitals|Winnipeg Jets"
LG = {'nba': (NBA, 'head coaches'), 'mlb': (MLB, 'managers'), 'nhl': (NHL, 'head coaches')}   # NFL already has n_coach (data/nfl_coaches.json)
SKIP = r'(?i)general manager|owner|president|assistant|\bGM\b'
def main():
    out = {}
    for lg, (teams, word) in LG.items():
        got = {}
        for t in teams.split('|'):
            page = f'List of {t} {word}'
            try: w = fw.wikitext(page)
            except Exception as e: print('  miss', page, e); continue
            if not w: print('  empty', page); continue
            if t == 'Utah Mammoth': continue   # no coach list yet (the title redirects to the team article); its coach comes from coach_staffs
            gs = fw.groups(page, first_only=True)   # the coach is the row's first person (notes name GMs, owners)
            ts = [p for g in gs for p in g]
            print(f'  {page}: {len(set(ts))}', flush=True)
            for p in ts: got.setdefault(p, set()).add(t)
        # this season's head coaches / managers (team staff pages, data/coach_staffs.json) + MLB managers list: covers hires the
        # per-team lists haven't caught up with
        CS = json.load(open(os.path.join(ROOT, 'data', 'coach_staffs.json')))['leagues'].get(lg, {})
        for yr in CS.values():
            for n, x in yr.items():
                if x.get('linked') and any(re.match(r'(?i)^(head coach|manager)( \(.*\))?$', r.strip()) for r in x['teams'].values()):
                    got.setdefault(x['linked'], set()).update(x['teams'])
        # current head coaches page (Utah Mammoth's André Tourigny etc.)
        cur = {'nba': 'List of NBA head coaches', 'nhl': 'List of NHL head coaches', 'mlb': 'List of Major League Baseball managers'}[lg]
        for g in fw.groups(cur):   # team, then coach in each row (non-humans drop out on Wikidata)
            for p in g: got.setdefault(p, set())
        if lg == 'mlb':
            for n in json.load(open(os.path.join(ROOT, 'data', 'mlb_managers_recent.json')))['managers']: got.setdefault(n, set())
        m = fw.wd(list(got))
        rows = {}
        for p, tt in got.items():
            if p in m:
                n, sl = m[p]; r = rows.setdefault(n, [n, sl, set()]); r[2] |= tt
        out[lg] = [[n, sl, sorted(tt)] for n, sl, tt in rows.values()]
        print(lg, len(out[lg]), flush=True)
    json.dump(out, open(os.path.join(ROOT, 'data', 'coaches_wiki.json'), 'w'), ensure_ascii=False, indent=0)
if __name__ == '__main__': main()
