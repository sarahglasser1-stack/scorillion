"""data/nfl_everyone.json: everyone who played in an NFL game, any team, 1920 to now (Sarah, Dec 11: the
"last name starts with <letter>" prompts). Same rules as build/nfl_franchises.py but every team counts, defunct
1920s clubs included: nflverse seasonal rosters 1920-2012 (listed active, or traded mid-season) and nflverse snap
counts from 2013 (anyone who took a snap, playoffs included). Run: python3 build/nfl_everyone.py  (about 3 minutes)
"""
import csv, io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D, NFLV, THIS_YEAR

if __name__ == '__main__':
    names, last = set(), {}
    for y in range(1920, THIS_YEAR + 1):
        if y >= 2013:
            rows = [r['player'] for r in csv.DictReader(io.StringIO(curl(NFLV + f'snap_counts/snap_counts_{y}.csv')))]
        else:
            rows = [r['full_name'] for r in csv.DictReader(io.StringIO(curl(NFLV + f'rosters/roster_{y}.csv')))
                    if r['status'] in ('ACT', 'TRC', 'TRD', 'TRT', 'TRL')]
        if not rows and y < THIS_YEAR: sys.exit(f'no rows for {y}: source down, keeping the old file')
        for n in rows:
            n = (n or '').strip()
            if n and not n.startswith('?'): names.add(n); last[n] = y
    json.dump({'through': max(last.values()), 'players': sorted(names)}, open(D + 'nfl_everyone.json', 'w'), ensure_ascii=False, indent=0)
    print(len(names), 'players through', max(last.values()))
