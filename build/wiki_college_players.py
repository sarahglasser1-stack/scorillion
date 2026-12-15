"""Wikipedia college-team player categories (e.g. "Wisconsin Badgers men's basketball players"), every school, for
"Name a <school> player who played in an NBA / WNBA / MLB game" (Sarah, Dec 11). Crawled from the per-state trees
("College men's basketball players in <State>" -> team categories). Output data/college_wiki_<sport>.json:
{team category: [article titles]}. more.py intersects these with each league's own player list, so only real pros count."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOTS = {'mbb': "College men's basketball players in the United States", 'wbb': "College women's basketball players in the United States",
         'base': 'College baseball players in the United States', 'fb': 'College football players in the United States by state'}
sport = sys.argv[1]
out_f = os.path.join(ROOT, 'data', f'college_wiki_{sport}.json')
out = json.load(open(out_f)) if os.path.exists(out_f) else {}
p, states = page(ROOTS[sport])
for st in states or []:
    if ' in ' not in st or st.startswith('All-'): continue
    _, teams = page(st)
    for t in teams or []:
        if t in out or not t.endswith(' players') or ' in ' in t: continue
        pl, _ = page(t)
        if pl is None: continue
        out[t] = sorted(pl); print(t, len(pl), flush=True)
    json.dump(out, open(out_f, 'w'), ensure_ascii=False, indent=0)
json.dump(out, open(out_f, 'w'), ensure_ascii=False, indent=0)
print(len(out), 'teams')
