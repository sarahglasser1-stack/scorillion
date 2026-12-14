"""Wikipedia position categories for NFL position prompts -> data/nfl_wiki_pos.json (Sarah, Dec 14: wire every missing source in).
nflverse only has a coarse 'DB'/'DL' position for most pre-2000 players (Kenny Easley, Steve Atwater era), so a safety
prompt built from nflverse positions alone misses them. Wikipedia files every player article under its position category
("American football safeties", ...). more.py counts an nflverse player for a position prompt when his nflverse position
GROUP fits (DB for safeties) and Wikipedia's category for that position has his name.
Also: Wikipedia "List of first overall National Football League draft picks" (Bo Jackson 1986: nflverse only has his 1987
round-7 pick). Rerun each offseason: python3 build/wiki_nfl_pos.py"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page, get
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = {'S': 'American football safeties', 'CB': 'American football cornerbacks', 'LB': 'American football linebackers',
        'DE': 'American football defensive ends', 'DT': 'American football defensive tackles', 'TE': 'American football tight ends',
        'LS': 'American football long snappers'}
out = {}
for pos, cat in CATS.items():
    p, _ = page(cat)
    if p is None: sys.exit('fetch failed: ' + cat)
    out[pos] = p
    print(pos, len(p))
# first overall picks: the table's player cell links the article
s = get('https://en.wikipedia.org/w/index.php?title=List_of_first_overall_NFL_draft_picks&action=raw')
no1 = []
for r in s.split('\n|-')[1:]:
    m = re.search(r"\[\[(\d{4}) NFL [Dd]raft\|\d{4}\]\][^\n]*\n([^\n]*)", r)
    if not m: continue
    cell = m.group(2)
    sn = re.search(r"\{\{sortname\|([^|}]+)\|([^|}]+)((?:\|[^|}]+)*)\}\}", cell)
    if sn:
        link = [x for x in sn.group(3).split('|') if x and '=' not in x]
        name = sn.group(1) + ' ' + sn.group(2) if not link else re.sub(r'\s*\(.*?\)$', '', link[0])
    else:
        lk = re.search(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", cell)
        if not lk: continue
        name = lk.group(2) or re.sub(r'\s*\(.*?\)$', '', lk.group(1))
    no1.append([int(m.group(1)), name.strip()])
out['no1'] = no1
print('no1', len(no1), no1[-3:])
json.dump(out, open(os.path.join(ROOT, 'data', 'nfl_wiki_pos.json'), 'w'), ensure_ascii=False, indent=0)
