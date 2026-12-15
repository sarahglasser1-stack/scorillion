"""Negro leagues players by position -> data/negro_pos_wiki.json (Dec 14, Sarah: wire every missing source in).
MLB counts the Negro leagues (1920-48) as major leagues since 2020, but Lahman (our mlb_pos source) has none of them, so
"Name an MLB catcher" missed Josh Gibson, Biz Mackey, Roy Campanella's Baltimore years etc.
Players = every article in the "<team> players" subcategories of Wikipedia's "Negro league baseball players";
position = Wikipedia's "Major League Baseball <position>" / "Baseball <position>" categories. A name counts at a position
when it's in both. Rerun each offseason: python3 build/wiki_negro_pos.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_, teams = page('Negro league baseball players')
players = set()
for t in teams:
    p, _ = page(t)
    players |= set(p or [])
print('negro league players', len(players), 'from', len(teams), 'team categories')
POS = {'catcher': 'catchers', 'first baseman': 'first basemen', 'second baseman': 'second basemen', 'third baseman': 'third basemen',
       'shortstop': 'shortstops', 'outfielder': 'outfielders'}
out = {}
for pos, pl in POS.items():
    s = set()
    for cat in ('Major League Baseball ' + pl, 'Baseball ' + pl):
        p, _ = page(cat)
        s |= set(p or [])
    out[pos] = sorted(players & s)
    print(pos, len(out[pos]))
json.dump(out, open(os.path.join(ROOT, 'data', 'negro_pos_wiki.json'), 'w'), ensure_ascii=False, indent=0)
