"""Wikipedia "List of stadiums by capacity" (every stadium seating 40,000+) -> data/stadium_capacity.json
[[shown name, article, capacity]], for "Name a stadium that seats 75,000 or more" (Sarah, Dec 11)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = get('https://en.wikipedia.org/w/index.php?title=List_of_stadiums_by_capacity&action=raw')
rows = []
for r in s.split('\n|-')[1:]:
    # cells come either on one line ("|| 60,108") or one per line ("\n|60,108"), e.g. Highmark Stadium
    m = re.match(r'\s*\|\s*\[\[([^|\]]+)(?:\|([^\]]+))?\]\]\s*(?:\|\||\n\s*\|)\s*([\d,]+)', r)
    if m: rows.append([m.group(2) or m.group(1), m.group(1), int(m.group(3).replace(',', ''))])
json.dump(rows, open(os.path.join(ROOT, 'data', 'stadium_capacity.json'), 'w'), ensure_ascii=False, indent=0)
print(len(rows), 'stadiums')
