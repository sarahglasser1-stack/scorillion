"""data/nfl_feats_more.json: more NFL game and season feats (Dec 8, for 100 days without repeats).

Games: nflverse weekly player stats, regular season and playoffs, 1999-2024 (data/player_stats.csv) plus 2025 to this
week (stats_player/stats_player_week_<year>.csv). Seasons: regular season only, summed by player and season.
Run: python3 build/nfl_feats_more.py
"""
import collections, csv, io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D, NFLV, THIS_YEAR

GAME = {'rush200': lambda f: f('rushing_yards') >= 200, 'rec200': lambda f: f('receiving_yards') >= 200, 'pass400': lambda f: f('passing_yards') >= 400,
        'ptd4': lambda f: f('passing_tds') >= 4, 'ptd5': lambda f: f('passing_tds') >= 5, 'rtd2': lambda f: f('rushing_tds') >= 2,
        'rectd2': lambda f: f('receiving_tds') >= 2, 'rec10': lambda f: f('receptions') >= 10, 'int3': lambda f: f('interceptions') >= 3}
SEASON = {'s4000p': ('passing_yards', 4000), 's30ptd': ('passing_tds', 30), 's100rec': ('receptions', 100), 's1500r': ('rushing_yards', 1500),
          's1500c': ('receiving_yards', 1500), 's10rectd': ('receiving_tds', 10)}

def rows():
    for r in csv.DictReader(open(D + 'player_stats.csv')): yield r
    for y in range(2025, THIS_YEAR + 1):
        for r in csv.DictReader(io.StringIO(curl(NFLV + f'stats_player/stats_player_week_{y}.csv'))):
            r['interceptions'] = r.get('passing_interceptions', '0'); yield r

if __name__ == '__main__':
    out = collections.defaultdict(set); tot = collections.defaultdict(collections.Counter)
    for r in rows():
        n = r['player_display_name']; f = lambda k: float(r.get(k) or 0)
        for k, ok in GAME.items():
            if ok(f): out[k].add(n)
        if r['season_type'] == 'REG':
            for k, (col, _) in SEASON.items(): tot[(n, r['season'])][k] += f(col)
    for (n, _), c in tot.items():
        for k, (_, t) in SEASON.items():
            if c[k] >= t: out[k].add(n)
    json.dump({k: sorted(v) for k, v in sorted(out.items())}, open(D + 'nfl_feats_more.json', 'w'), ensure_ascii=False, indent=0)
    print({k: len(v) for k, v in sorted(out.items())})
