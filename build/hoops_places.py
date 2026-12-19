"""NBA + G League team names and cities, all time (Sarah, Dec 18: "city where a team or its g league plays. name of a g league").
Sources (Wikipedia): NBA G League (current teams + "Defunct or moved teams", with "As the ..." / "Became the ..." names),
List of defunct National Basketball Association teams, National Basketball Association (current teams), and the infobox
"history" line of every current NBA franchise (all its names: Washington Bullets, Charlotte Bobcats...). Writes data/hoops_places.json {teams: [[name, league]], cities: [[city, league]]}."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import fun_wiki as fw
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
def lab(m): return (m.group(2) or m.group(1)).strip()
def rows(w):
    for r in re.split(r'\n\|-[^\n]*', w):
        yield r
def city_of(cell):
    m = LK.search(cell)
    return lab(m).split(',')[0].strip() if m else None
def main():
    teams, cities = {}, {}
    def T(n, lg):
        for x in re.split(r'/|\s+and\s+', n):
            x = re.sub(r"\(.*?\)|''+|\*|\^", '', x).strip()
            if len(x) > 3 and not re.search(r'(?i)^(none|n/a|folded|g league ignite)$', x): teams.setdefault(x, lg)
    def C(c, lg):
        if c and len(c) > 2: cities.setdefault(c, lg)
    # G League
    w = fw.refs(fw.wikitext('NBA G League'))
    sec = w[w.index('===Current teams==='):w.index('===Team timeline===')]
    for r in rows(sec):
        m = re.search(r'!\s*scope="row"\s*\|\s*(\[\[[^\]]+\]\])', r)
        cells = [c.strip() for c in re.split(r'\n\||\|\|', r) if c.strip()]
        if m:
            T(lab(LK.search(m.group(1))), 'G League now')
            after = r[m.end():]; c = city_of(after); C(c, 'G League now')
        elif len(cells) >= 2 and LK.match(cells[0].lstrip('|').strip()):
            T(lab(LK.search(cells[0])), 'G League'); C(city_of(cells[1]), 'G League')
        for n in re.findall(r"(?:As|Became) the \[\[([^\]]+)\]\]", r): T(n.split('|')[-1], 'G League')
        for n in re.findall(r"(?:As|Became) the ([A-Z][\w.' ]+?)(?:\}\}|,|\.|$)", r): T(n, 'G League')
    # NBA: current teams
    CUR = set()
    w = fw.refs(fw.wikitext('National Basketball Association'))
    a = w.find('==Teams=='); sec = w[a:w.find('\n==', a + 10)]
    for r in rows(sec):
        cells = [c.strip() for c in re.split(r'\n\||\n!|\|\|', r) if c.strip()]
        for i, c in enumerate(cells):
            m = LK.search(c)
            if m and re.search(r'\b(Hawks|Celtics|Nets|Hornets|Bulls|Cavaliers|Mavericks|Nuggets|Pistons|Warriors|Rockets|Pacers|Clippers|Lakers|Grizzlies|Heat|Bucks|Timberwolves|Pelicans|Knicks|Thunder|Magic|76ers|Suns|Trail Blazers|Kings|Spurs|Raptors|Jazz|Wizards)$', lab(m)):
                teams[lab(m)] = 'NBA now'; CUR.add(lab(m))
                if i + 1 < len(cells): cities[city_of(cells[i + 1])] = 'NBA now'
                break
    # NBA: defunct (team + city columns) and relocated (old and new names)
    w = fw.refs(fw.wikitext('List of defunct National Basketball Association teams'))
    for r in rows(w):
        cells = [c.strip() for c in re.split(r'\n\||\n!|\|\|', r) if c.strip()]
        if len(cells) >= 2 and 'scope="row"' in cells[0]:
            m = LK.search(cells[0]); 
            if m and 'Never played' not in r: T(lab(m), 'NBA'); C(city_of(cells[1]), 'NBA')
    # every name each current franchise has had: the "history" line of its Wikipedia infobox (Washington Bullets, Charlotte Bobcats...)
    for t in [k for k, v in list(teams.items()) if k in CUR]:
        w = fw.wikitext(t); m = re.search(r'\|\s*history\s*=(.*?)\n\s*\|\s*[a-z_]+\s*=', w, re.S)
        if not m: print('  no history', t); continue
        h = re.sub(r'<ref.*?(</ref>|/>)', '', m.group(1), flags=re.S)
        h = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", h)
        for n in re.split(r"<br\s*/?>|'''|\n", h):
            n = n.strip(" '*")
            if re.search(r'\d|present|^(BAA|NBL|ABA|NBA)$', n) or len(n) < 5: continue
            T(n, 'NBA'); city = re.sub(r'\s+(Trail Blazers|Red Skins|[\w.]+)$', '', n).strip()
            if city != n: C(city, 'NBA')
    for j in ('National Basketball Association', 'Winning percentage', 'NBA Playoffs', 'Irv Levin', 'Oklahoma City', 'Tampa', 'Albuquerque', 'Agua Caliente', 'New Orleans', '{{ubl|'): teams.pop(j, None)
    for j in [k for k in teams if '{' in k or '|' in k]: teams.pop(j, None)
    for j in ('National Basketball', 'Winning', 'NBA', 'Irv', 'Capital', 'Oklahoma', 'Golden State', 'Fort Wayne Zollner', 'Rochester Eber'): cities.pop(j, None)
    if cities.pop('New Orleans/Oklahoma City', None): C('Oklahoma City', 'NBA')
    out = dict(teams=sorted([[k, v] for k, v in teams.items()]), cities=sorted([[k, v] for k, v in cities.items()]))
    json.dump(out, open(os.path.join(ROOT, 'data', 'hoops_places.json'), 'w'), ensure_ascii=False, indent=0)
    print('teams', len(teams), 'cities', len(cities))
    print([k for k, v in teams.items()]); print(list(cities))
if __name__ == '__main__': main()
