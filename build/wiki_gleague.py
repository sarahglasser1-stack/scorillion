"""Players in Wikipedia's "NBA G League players by club" categories (every G League / D-League team's player category,
current and defunct) -> data/gleague_wiki.json. Matched to NBA.com's all-time index in more.py for
"Name a G League player who later made the NBA" (Sarah, Dec 10)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import members, page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = set(); seen = set(); q = [('NBA G League players by club', 0), ('NBA G League players', 0), ('NBA Development League players', 0)]
while q:
    c, d = q.pop(0)
    if c in seen: continue
    seen.add(c); p, s = page(c)
    if p is None: continue
    out.update(p); print(c, len(p), len(s), flush=True)
    if d < 3: q += [(x, d + 1) for x in s if x.endswith(' players') and 'women' not in x and 'by club' not in x]
json.dump(sorted(out), open(os.path.join(ROOT, 'data', 'gleague_wiki.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'players from', len(seen), 'categories')
