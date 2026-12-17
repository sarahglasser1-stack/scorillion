"""Team-name questions (Sarah, Dec 17: "name a team with 'A' in the name, name a team with 2 vowels ... name an fcs and
name an fbs team"). Main-game prompts from day DAY, spliced into site/data like build/sport_bios.py.
- Letters: the current NFL / NBA / MLB / NHL teams in the "Pro teams" list (c_teams.json; MLS left out because its
  names have no nickname). The nickname is the team name without the city ("Red Sox", "Maple Leafs", "Athletics").
- FBS / FCS: data/cfb_divisions.json (Wikipedia's FBS and FCS program lists for the 2026 season), with the names and
  aliases the "Division I college football team" list (c_cfb_d1.json) already accepts.
Usage: python3 build/team_letters.py"""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, S = os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site', 'data')
DAY = 21
idx = json.load(open(os.path.join(S, 'index.json')))
MLS = {'Inter Miami', 'LA Galaxy', 'LAFC', 'Seattle Sounders', 'Atlanta United', 'Portland Timbers', 'New York City FC', 'Toronto FC', 'Orlando City', 'Columbus Crew',
       'Philadelphia Union', 'FC Cincinnati', 'Nashville SC', 'Austin FC', 'Real Salt Lake', 'Sporting Kansas City', 'Charlotte FC', 'Chicago Fire', 'D.C. United',
       'CF Montreal', 'Vancouver Whitecaps', 'Minnesota United', 'St. Louis City SC', 'San Diego FC', 'Colorado Rapids', 'Houston Dynamo', 'New England Revolution',
       'San Jose Earthquakes', 'New York Red Bulls', 'Utah Hockey Club'}
TWO = ('Red Sox', 'White Sox', 'Blue Jays', 'Maple Leafs', 'Red Wings', 'Blue Jackets', 'Golden Knights', 'Trail Blazers')
def nick(n):
    for x in TWO:
        if n.endswith(x): return x
    return n.split()[-1]
teams = [e for e in json.load(open(os.path.join(S, 'c_teams.json'))) if e[0] not in MLS]
V = 'aeiou'
new = {
 'tm_a': ('Name an NFL, NBA, MLB or NHL team with the letter A in its nickname, like the Yankees.', 'Current teams. The nickname is the name without the city (Maple Leafs, not Toronto).',
          [e for e in teams if 'a' in nick(e[0]).lower()]),
 'tm_v2': ('Name an NFL, NBA, MLB or NHL team whose nickname has exactly two vowels, like the Lakers.', 'A, E, I, O and U only (Y doesn\'t count). Current teams, nickname without the city.',
           [e for e in teams if sum(ch in V for ch in nick(e[0]).lower()) == 2]),
}
cfb = json.load(open(os.path.join(D, 'cfb_divisions.json')))
d1 = {e[0]: e for e in json.load(open(os.path.join(S, 'c_cfb_d1.json')))}
for div, lab in (('fbs', 'FBS'), ('fcs', 'FCS')):
    es = [d1[s] for s, _ in cfb[div] if s in d1]
    miss = [s for s, _ in cfb[div] if s not in d1]
    if miss: raise SystemExit(f'{div}: not in c_cfb_d1: {miss}')
    new['cfb_' + div] = (f'Name an {lab} college football team (2026 season).', f'NCAA Division I {lab} for 2026 ({"the top level: SEC, Big Ten, ACC, Big 12..." if div == "fbs" else "the Football Championship Subdivision: Big Sky, CAA, MVFC, SWAC..."}). School name, or school and nickname.', es)
idx['cats'] = [c for c in idx['cats'] if c['id'] not in new]
for cid, (q, hint, es) in new.items():
    es = sorted({e[0]: e for e in es}.values())
    json.dump(es, open(os.path.join(S, f'c_{cid}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    cf = cid.startswith('cfb')
    idx['cats'].append(dict(id=cid, fam='cfb_d1' if cf else 'tm_letters', label='College football' if cf else 'Pro teams', q=q, hint=hint, n=len(es),
                            e=sum(1 for e in es if e[1] <= 1), s='football' if cf else 'mixed', d=DAY))
    print(f'{cid:8} {len(es):4}  {q}')
json.dump(idx, open(os.path.join(S, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
