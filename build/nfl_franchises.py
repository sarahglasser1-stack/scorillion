"""data/nfl_franchises.json: {current franchise code: [everyone who played for it, any era]} for the NFL division prompts.

nflverse seasonal rosters 1920-2012 (players listed active, or traded mid-season) and snap counts from 2013 (anyone who
took a snap; Super Bowl rows carry the wrong team, so they're skipped). Old codes map to today's franchise by year:
Chicago/St. Louis/Phoenix Cardinals -> ARI, Cleveland/LA/St. Louis Rams -> LA, Baltimore Colts -> IND, Houston Oilers
-> TEN, Oakland/LA Raiders -> LV, San Diego Chargers -> LAC, Dallas Texans -> KC, Titans of New York -> NYJ,
Decatur/Chicago Staleys -> CHI, Boston Braves/Redskins -> WAS, Boston Patriots -> NE, Portsmouth Spartans -> DET,
Steagles/Card-Pitt -> both teams. Defunct teams that share a code (1920s Detroit, 1947-50 Baltimore Colts) are left out.
Run: python3 build/nfl_franchises.py   (about 3 minutes)
"""
import csv, io, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D, NFLV, THIS_YEAR

# roster position -> side of the ball (rosters before 2013; two-way-era positions count where they're listed)
SIDE = {p: 'O' for p in 'QB RB HB FB TB BB WB WR TE E SE FL OL T OT G OG C LS'.split()} | {p: 'D' for p in 'DL DE DT NT LB OLB ILB MLB DB CB S SAF FS SS'.split()}
SIDE.pop('LS')

def franchise(c, y):
    if c in ('ARI', 'ARZ', 'PHO', 'CHC') or (c == 'STL' and 1960 <= y <= 1987): return ['ARI']
    if c in ('RAM', 'SL') or (c == 'LA' and y >= 1946) or (c == 'STL' and y >= 1995) or (c == 'CLE' and 1937 <= y <= 1945): return ['LA']
    if c == 'IND' or (c == 'BAL' and 1953 <= y <= 1983): return ['IND']
    if c == 'BLT' or (c == 'BAL' and y >= 1996): return ['BAL']
    if c == 'CLV' or (c == 'CLE' and (1946 <= y <= 1995 or y >= 1999)): return ['CLE']
    if c == 'TEN' or (c == 'HOU' and 1960 <= y <= 1996): return ['TEN']
    if c == 'HST' or (c == 'HOU' and y >= 2002): return ['HOU']
    if c in ('OAK', 'RAI', 'LV'): return ['LV']
    if c in ('SD', 'LAC') or (c == 'CHR' and y == 1960): return ['LAC']
    if c == 'KC' and y >= 1963 or c == 'TEX' and y >= 1960: return ['KC']
    if c in ('NYT', 'NYJ'): return ['NYJ']
    if c in ('DEC', 'CHS', 'CHB') or (c == 'CHI' and y >= 1960): return ['CHI']
    if (c == 'WAS' and y >= 1937) or (c == 'BOS' and 1932 <= y <= 1936): return ['WAS']
    if c == 'NE' or (c == 'BOS' and 1960 <= y <= 1970): return ['NE']
    if c == 'P-P': return ['PHI', 'PIT']
    if c == 'C-P': return ['ARI', 'PIT']
    if c == 'NYG' and y >= 1925 or c == 'NY' and y >= 1925: return ['NYG']
    if c == 'DET' and y >= 1934 or c == 'POR' and 1930 <= y <= 1933: return ['DET']
    if c == 'DAL' and y >= 1960 or c == 'COW': return ['DAL']
    if c == 'PHI' and y >= 1933: return ['PHI']
    if c == 'PIT' and y >= 1933: return ['PIT']
    if c == 'MIN' and y >= 1961: return ['MIN']
    if c == 'CIN' and y >= 1968: return ['CIN']
    if c == 'BUF' and y >= 1960: return ['BUF']
    if c == 'MIA' and y >= 1966: return ['MIA']
    if c == 'SF' and y >= 1946: return ['SF']
    if c in ('GB', 'ATL', 'NO', 'DEN', 'SEA', 'TB', 'CAR', 'JAX'): return [c]
    return []

if __name__ == '__main__':
    out = collections.defaultdict(set)
    side = collections.defaultdict(lambda: collections.defaultdict(set))   # franchise -> 'O'/'D' -> names (Sarah, Dec 10: offense x team, defense x team)
    first = {}   # franchise -> first season with a roster
    seasons = collections.defaultdict(lambda: collections.defaultdict(set))   # franchise -> season -> names, Super Bowl era (title prompts, Sarah Dec 11)
    # franchise -> season -> names on injured reserve / PUP at season's end (Sarah, Dec 16: Sebastian Vollmer spent 2016 on PUP
    # and still got the Super Bowl LI ring; Ty Law finished 2004 on IR). Only the Super Bowl prompts use this, never "played for".
    reserve = collections.defaultdict(lambda: collections.defaultdict(set))
    births = collections.defaultdict(set)   # name -> birth dates; 2+ = namesakes (Tony Hill the 1977 WR vs the 1992 DE)
    for y in range(1920, THIS_YEAR + 1):
        roster = list(csv.DictReader(io.StringIO(curl(NFLV + f'rosters/roster_{y}.csv'))))
        for r in roster:
            if r.get('birth_date'): births[r['full_name']].add(r['birth_date'])
            if y >= 1966 and r['status'] in ('RES', 'PUP'):
                for f in franchise(r['team'], y): reserve[f][y].add(r['full_name'])
        if y >= 2013:
            for r in csv.DictReader(io.StringIO(curl(NFLV + f'snap_counts/snap_counts_{y}.csv'))):
                if r['game_type'] != 'SB':
                    for f in franchise(r['team'], y):
                        out[f].add(r['player']); seasons[f][y].add(r['player'])
                        # snap counts say which side he actually played: offense or defense snaps
                        if float(r.get('offense_snaps') or 0) > 0: side[f]['O'].add(r['player'])
                        if float(r.get('defense_snaps') or 0) > 0: side[f]['D'].add(r['player'])
                        # ...and his listed position counts too, like the pre-2013 rosters: a linebacker who only played
                        # special teams for a team is still one of its defensive players (Jason Cabinda, 2019 Lions; Dec 15)
                        for pos in (r.get('position') or '').upper().split('/'):
                            if SIDE.get(pos): side[f][SIDE[pos]].add(r['player'])
        else:
            for r in roster:
                if r['status'] in ('ACT', 'TRC', 'TRD', 'TRT', 'TRL'):
                    for f in franchise(r['team'], y):
                        out[f].add(r['full_name']); first[f] = min(first.get(f, y), y)
                        if y >= 1966: seasons[f][y].add(r['full_name'])
                        sd = SIDE.get((r.get('position') or '').upper())
                        if sd: side[f][sd].add(r['full_name'])
    json.dump({k: sorted(v) for k, v in sorted(out.items())}, open(D + 'nfl_franchises.json', 'w'), ensure_ascii=False, indent=0)
    json.dump({k: {'first': first.get(k), 'O': sorted(v['O']), 'D': sorted(v['D'])} for k, v in sorted(side.items())}, open(D + 'nfl_franchise_side.json', 'w'), ensure_ascii=False, indent=0)
    json.dump({k: {str(y): sorted(n) for y, n in sorted(v.items())} for k, v in sorted(seasons.items())}, open(D + 'nfl_franchise_seasons.json', 'w'), ensure_ascii=False, indent=0)
    json.dump({'reserve': {k: {str(y): sorted(n) for y, n in sorted(v.items())} for k, v in sorted(reserve.items())},
               'namesakes': sorted(n for n, b in births.items() if len(b) > 1)}, open(D + 'nfl_franchise_reserve.json', 'w'), ensure_ascii=False, indent=0)
    print({k: (len(v['O']), len(v['D'])) for k, v in sorted(side.items())})
    print({k: len(v) for k, v in sorted(out.items())})
