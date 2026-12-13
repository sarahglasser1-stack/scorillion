"""Wikipedia team player categories for the schools that sent the most players to the NBA / WNBA (by NBA.com's
college field), e.g. "Wisconsin Badgers men's basketball players". Catches transfers that NBA.com's single
'last college' field misses. Output data/college_wiki.json {league: {NBA.com college name: [article titles]}}.
more.py keeps only names that are also on the league's own player list. (Sarah, Dec 11)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLMAP = json.load(open(sys.argv[1]))
EXTRA = {'Long Island-Brooklyn': 'LIU Brooklyn Blackbirds', 'Brigham Young': 'BYU Cougars', "St. Joseph's (PA)": "Saint Joseph's Hawks",
         'Detroit': 'Detroit Mercy Titans', 'New York University': 'NYU Violets'}
COLMAP['nba'].update(EXTRA)
COLMAP['wnba'].update({'Georgia': 'Georgia Lady Bulldogs', 'Louisiana Tech': 'Louisiana Tech Lady Techsters', 'Penn State': 'Penn State Lady Lions', 'Tennessee': 'Tennessee Lady Volunteers'})
out = {}
for lg, sfx in (('nba', " men's basketball players"), ('wnba', " women's basketball players")):
    for col, team in sorted(COLMAP[lg].items()):
        p, _ = page(team + sfx)
        if p is None: p, _ = page(team + ' basketball players')
        out.setdefault(lg, {})[col] = sorted(p or [])
        print(lg, col, team, len(p or []), flush=True)
json.dump(out, open(os.path.join(ROOT, 'data', 'college_wiki.json'), 'w'), ensure_ascii=False, indent=0)
