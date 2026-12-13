"""Wikipedia college baseball team player categories for the schools with the most MLB players (Lahman's
CollegePlaying, which stops at 2014, plus big modern programs), e.g. "Vanderbilt Commodores baseball players".
-> data/college_wiki_mlb.json {short school: {lahman: schoolID or '', titles: [...]}}. more.py keeps names that are on
the MLB all-time list. (Sarah, Dec 11)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = [('Texas', 'texas', 'Texas Longhorns'), ('USC', 'usc', 'USC Trojans'), ('Arizona State', 'arizonast', 'Arizona State Sun Devils'),
     ('Stanford', 'stanford', 'Stanford Cardinal'), ('Michigan', 'michigan', 'Michigan Wolverines'), ('UCLA', 'ucla', 'UCLA Bruins'),
     ('Arizona', 'arizona', 'Arizona Wildcats'), ('LSU', 'lsu', 'LSU Tigers'), ('Holy Cross', 'holycross', 'Holy Cross Crusaders'),
     ('Florida State', 'floridast', 'Florida State Seminoles'), ('Oklahoma', 'oklahoma', 'Oklahoma Sooners'), ('Alabama', 'alabama', 'Alabama Crimson Tide'),
     ('North Carolina', 'unc', 'North Carolina Tar Heels'), ('California', 'california', 'California Golden Bears'), ('Illinois', 'illinois', 'Illinois Fighting Illini'),
     ('Florida', 'florida', 'Florida Gators'), ('Oklahoma State', 'okstate', 'Oklahoma State Cowboys'), ('Miami (FL)', 'miamifl', 'Miami Hurricanes'),
     ('Notre Dame', 'notredame', 'Notre Dame Fighting Irish'), ('Cal State Fullerton', 'calstfull', 'Cal State Fullerton Titans'),
     ('Georgia Tech', 'gatech', 'Georgia Tech Yellow Jackets'), ('Texas A&M', 'texasam', 'Texas A&M Aggies'), ('Clemson', 'clemson', 'Clemson Tigers'),
     ('Santa Clara', 'santaclara', 'Santa Clara Broncos'), ('South Carolina', 'scarolina', 'South Carolina Gamecocks'), ('Arkansas', 'arkansas', 'Arkansas Razorbacks'),
     ('Auburn', 'auburn', 'Auburn Tigers'), ('Long Beach State', 'longbeach', 'Long Beach State Dirtbags'), ('Ohio State', 'ohiost', 'Ohio State Buckeyes'),
     ('Mississippi State', 'missst', 'Mississippi State Bulldogs'), ('San Diego State', 'sandiegost', 'San Diego State Aztecs'), ('Fresno State', 'fresnost', 'Fresno State Bulldogs'),
     ('Tennessee', 'tennessee', 'Tennessee Volunteers'), ('Ole Miss', 'olemiss', 'Ole Miss Rebels'), ('Baylor', 'baylor', 'Baylor Bears'), ('Georgia', 'georgia', 'Georgia Bulldogs'),
     ('Wichita State', 'wichitast', 'Wichita State Shockers'), ('Vanderbilt', 'vandy', 'Vanderbilt Commodores'), ('Oregon State', 'oregonst', 'Oregon State Beavers'),
     ('Virginia', 'virginia', 'Virginia Cavaliers'), ('Louisville', 'louisville', 'Louisville Cardinals'), ('Rice', 'rice', 'Rice Owls'), ('Kentucky', 'kentucky', 'Kentucky Wildcats'),
     ('NC State', 'ncstate', 'NC State Wolfpack'), ('TCU', 'txchrist', 'TCU Horned Frogs'), ('Wake Forest', 'wake', 'Wake Forest Demon Deacons')]
out = {}
for short, sid, team in S:
    p, _ = page(team + ' baseball players')
    out[short] = dict(lahman=sid, titles=sorted(p or [])); print(short, len(p or []), flush=True)
json.dump(out, open(os.path.join(ROOT, 'data', 'college_wiki_mlb.json'), 'w'), ensure_ascii=False, indent=0)
