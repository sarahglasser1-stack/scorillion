"""Super Bowl winners and losers by season, from Wikipedia "List of Super Bowl champions" -> data/nfl_sb.json
[[season, winning team, losing team], ...]. Both teams were their conference (or league) champions. (Sarah, Dec 11)"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = get('https://en.wikipedia.org/w/index.php?title=List_of_Super_Bowl_champions&action=raw')
a = s.index('|+ Super Bowl championships'); t = s[a:s.index('\n|}', a)]
out = []
for row in t.split('\n|-')[1:]:
    m = re.findall(r'\[\[(\d{4}) ([^|\]]+?) season\|', row)
    m = [x for x in m if x[1] not in ('American Football League', 'NFL', 'National Football League', 'AFL')]
    if len(m) >= 2 and m[0][0] == m[1][0] and re.search(r"'''\d+'''", row): out.append([int(m[0][0]), m[0][1], m[1][1]])
json.dump(out, open(os.path.join(ROOT, 'data', 'nfl_sb.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), out[:2], out[-2:])
