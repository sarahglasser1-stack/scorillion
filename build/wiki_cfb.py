"""College football team prompts (Sarah, Dec 11): Wikipedia "List of NCAA Division I FBS football bowl records"
(every current FBS program's bowl wins/losses/ties, through the latest bowl season) and "College football national
championships in NCAA Division I FBS" (major-selector titles by school + schools' own claims, 1869 on)
-> data/cfb_wiki.json."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = lambda t: get('https://en.wikipedia.org/w/index.php?title=' + t + '&action=raw')
link = lambda c: re.sub(r'\{\{[^}]*\}\}', '', re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', c)).strip('| !')
s = raw('List_of_NCAA_Division_I_FBS_football_bowl_records')
a, b = s.index('===Current FBS programs==='), s.index('=== Former FBS programs ===')
bowls = {}
for r in s[a:b].split('\n|-')[1:]:
    cells = [c.strip() for c in re.split(r'\n\|', '\n' + r.strip()) if c.strip()]
    try: bowls[link(cells[0])] = [int(cells[1]), int(cells[2]), int(cells[3])]
    except (ValueError, IndexError): pass
# former FBS programs (Idaho, now FCS): their FBS bowl wins count on cfb_bowlwin (Sarah, Dec 12)
bowls_former = {}
for r in s[b:s.index('\n==', b + 10)].split('\n|-')[1:]:
    cells = [c.strip() for c in re.split(r'\n\|', '\n' + r.strip()) if c.strip()]
    try: bowls_former[link(cells[0])] = [int(cells[1]), int(cells[2]), int(cells[3])]
    except (ValueError, IndexError): pass
s = raw('College_football_national_championships_in_NCAA_Division_I_FBS')
champs = set()
for sec in ('===Total championship selections from major selectors by school===', '===Claims by school==='):
    a = s.index(sec); t = s[a:s.index('\n==', a + len(sec))]
    champs |= {m.group(1) for m in re.finditer(r'\[\[[^|\]]*football[^|\]]*\|([^\]]*)\]\]', t)}
json.dump(dict(bowls=bowls, bowls_former=bowls_former, champs=sorted(champs)), open(os.path.join(ROOT, 'data', 'cfb_wiki.json'), 'w'), ensure_ascii=False, indent=0)
print(len(bowls), 'FBS programs,', len(champs), 'title schools')
