"""data/oly_ball.json: every Olympian who played a ball sport at the Olympic Games, Athens 1896 through Paris 2024.

Sarah, Dec 11: "name an olympian who played a ball sport". Sources:
- Olympedia via Keith Galli's scrape on GitHub (clean-data/results.csv + bios.csv), Summer and Winter Games through
  Beijing 2022. Youth Olympic Games rows (Summer 2010/14/18, Winter 2012/16/20) and the 1906 Intercalated Games are left out.
  Demonstration events count (Olympedia lists them; the 1984/1988 baseball teams are why).
- Paris 2024 from Wikipedia's "<sport> players at the 2024 Summer Olympics" categories, and the 1984/1988
  demonstration baseball teams from "Baseball players at the 1984/1988 Summer Olympics".
Ball sports: football, basketball (and 3x3), volleyball (and beach), handball, water polo, field hockey, tennis,
table tennis, golf, rugby (union and sevens), baseball, softball, polo, cricket, lacrosse, croquet, roque, jeu de paume,
racquets, Basque pelota, bandy, bicycle polo, Australian rules. Not badminton (shuttlecock), ice hockey (puck) or curling.
Writes {"people": [[name, [sports]]]}.  Run: python3 build/oly_ball.py
"""
import csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D
from wiki_oly_competitors import members

RAW = 'https://raw.githubusercontent.com/KeithGalli/Olympics-Dataset/master/clean-data/'
BALL = {'3x3 Basketball (Basketball)': 'Basketball', 'Australian Rules Football': 'Australian rules football', 'Bandy': 'Bandy',
        'Baseball (Baseball/Softball)': 'Baseball', 'Basketball (Basketball)': 'Basketball', 'Basque pelota': 'Basque pelota',
        'Beach Volleyball (Volleyball)': 'Volleyball', 'Bicycle Polo (Cycling)': 'Bicycle polo', 'Cricket': 'Cricket', 'Croquet': 'Croquet',
        'Football (Football)': 'Football', 'Golf': 'Golf', 'Handball': 'Handball', 'Hockey': 'Field hockey', 'Jeu De Paume': 'Jeu de paume',
        'Lacrosse': 'Lacrosse', 'Polo': 'Polo', 'Racquets': 'Racquets', 'Roque': 'Roque', 'Rugby (Rugby)': 'Rugby', 'Rugby Sevens (Rugby)': 'Rugby',
        'Softball (Baseball/Softball)': 'Softball', 'Table Tennis': 'Table tennis', 'Tennis': 'Tennis', 'Volleyball (Volleyball)': 'Volleyball',
        'Water Polo (Aquatics)': 'Water polo'}
CATS24 = {'Footballers': 'Football', 'Basketball players': 'Basketball', '3x3 basketball players': 'Basketball', 'Volleyball players': 'Volleyball',
          'Beach volleyball players': 'Volleyball', 'Handball players': 'Handball', 'Water polo players': 'Water polo', 'Tennis players': 'Tennis',
          'Table tennis players': 'Table tennis', 'Golfers': 'Golf', 'Field hockey players': 'Field hockey', 'Rugby sevens players': 'Rugby'}

def real_games(y, t):
    if t == 'Summer': return y % 4 == 0
    if t == 'Winter': return (y <= 1992 and y % 4 == 0) or (y >= 1994 and y % 4 == 2)
    return False

if __name__ == '__main__':
    src = (lambda f: open(sys.argv[1] + f, encoding='utf-8').read()) if len(sys.argv) > 1 else (lambda f: curl(RAW + f))
    name = {r['athlete_id']: r['name'].strip() for r in csv.DictReader(io.StringIO(src('bios.csv')))}
    sp = {}
    for r in csv.DictReader(io.StringIO(src('results.csv'))):
        if r['discipline'] in BALL and r['year'] and real_games(int(float(r['year'])), r['type']) and name.get(r['athlete_id']):
            n = re.sub(r',\s*(Jr|Sr)\.?$', r' \1.', name[r['athlete_id']])
            if n != 'China': sp.setdefault(n, set()).add(BALL[r['discipline']])
    n0 = len(sp)
    # demonstration baseball (Olympedia has only a few 1984/1988 rows): Mark McGwire, Barry Larkin, Tino Martinez, Jim Abbott...
    for cat, s in list(CATS24.items()) + [('Baseball players@1984', 'Baseball'), ('Baseball players@1988', 'Baseball')]:
        cat, yr = (cat.split('@') + ['2024'])[:2]
        subs, pages = members(cat + ' at the ' + yr + ' Summer Olympics')
        for sub in subs:
            if re.search(r'Olympic', sub): pages += members(sub)[1]
        for t in pages:
            if re.match(r'(List|Lists|Template|Category|Portal) |.* at the \d{4} ', t): continue
            sp.setdefault(re.sub(r' \([^)]*\)$', '', t), set()).add(s)
        print(cat, len(pages), flush=True)
    print(n0, 'through 2022,', len(sp), 'with Paris 2024')
    json.dump({'people': [[n, sorted(v)] for n, v in sorted(sp.items())]}, open(D + 'oly_ball.json', 'w'), ensure_ascii=False, indent=0)
