"""data/nba_born_abroad.json: NBA players born outside the United States (Sarah, Dec 9: "from outside the U.S."
must cover every country). NBA.com's country field is one nationality per player and lists many foreign-born
players as USA (Manute Bol, Patrick Ewing, Dominique Wilkins, Shawn Bradley, Mychal Thompson, Ben Gordon...).
Source: Wikipedia "List of NBA players born outside the United States" (every country table on the page).
Run: python3 build/wiki_nba_intl.py
"""
import json, os, re, subprocess
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
URL = 'https://en.wikipedia.org/w/index.php?action=raw&title=List_of_NBA_players_born_outside_the_United_States'
t = subprocess.run(['curl', '-sL', '-m', '120', '-A', 'scorillion-build/1.0 (https://scorillion.io)', URL], capture_output=True, text=True).stdout
assert len(t) > 100000, 'page fetch failed'
names = sorted({(m.group(1).strip() + ' ' + m.group(2).strip()).strip()
                for m in re.finditer(r'\{\{sortname\|([^|}]*)\|([^|}]*)', t)})
json.dump({'source': 'https://en.wikipedia.org/wiki/List_of_NBA_players_born_outside_the_United_States', 'names': names},
          open(D + 'nba_born_abroad.json', 'w'), ensure_ascii=False, indent=0)
print(len(names))
