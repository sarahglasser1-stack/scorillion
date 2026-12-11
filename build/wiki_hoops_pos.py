"""Basketball positions from Wikipedia position categories -> data/hoops_pos_wiki.json
{"G": [article titles], "F": [...], "C": [...]}. A player can sit in more than one (combo guards/forwards).
Used for the NBA/WNBA team x position prompts (Sarah, Dec 10). Rerun each offseason."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import members
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = {'G': ['Point guards', 'Shooting guards', 'Guards (basketball)'], 'F': ['Small forwards', 'Power forwards', 'Forwards (basketball)'], 'C': ['Centers (basketball)']}
out = {}
for pos, cats in CATS.items():
    s = set()
    for c in cats:
        m = members(c)
        print(c, None if m is None else len(m), flush=True)
        assert m, c
        s.update(m)
    out[pos] = sorted(s)
json.dump(out, open(os.path.join(ROOT, 'data', 'hoops_pos_wiki.json'), 'w'), ensure_ascii=False, indent=0)
print({k: len(v) for k, v in out.items()})
