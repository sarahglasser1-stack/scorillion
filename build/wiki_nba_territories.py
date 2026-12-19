"""data/nba_born_territories.json: NBA players on that list who were born in the U.S. or a U.S. territory (Puerto Rico, U.S. Virgin Islands, Guam,
American Samoa, Northern Mariana Islands), from the birthplace column of Wikipedia's
"List of NBA players born outside the United States" (raw wikitext). Sarah, Dec 18: territories count as born in the U.S."""
import json, os, re, urllib.request, sys
D = os.path.join(os.path.dirname(__file__), '..', 'data') + '/'
URL = 'https://en.wikipedia.org/w/index.php?title=List_of_NBA_players_born_outside_the_United_States&action=raw'
src = open(sys.argv[1]).read() if len(sys.argv) > 1 else urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'scorillion-build'})).read().decode()
TER = re.compile(r'\b(PUR|PRI|VIR|ISV|GUM|GUM|ASA|MNP)\b|Puerto Rico|Virgin Islands|Guam|American Samoa|Northern Mariana')
out = []
for row in src.split('\n|-'):
    cells = [c.strip() for c in row.split('\n| ') if c.strip()]
    lines = [l for l in row.split('\n') if l.startswith('|')]
    if len(lines) < 3: continue
    m = re.search(r'\{\{sortname\|([^|}]+)\|([^|}]+)', row)
    if not m: continue
    nat, birth = lines[0], lines[1]
    if TER.search(birth) or (('—' in birth or '&mdash;' in birth) and TER.search(nat)) or re.search(r'\{\{USA\}\}', birth):
        out.append((m.group(1) + ' ' + m.group(2)).strip())   # born in a territory, or in the 50 states (U.S.-born Puerto Rico players)
json.dump({'source': URL.replace('&action=raw', ''), 'names': sorted(set(out))}, open(D + 'nba_born_territories.json', 'w'), ensure_ascii=False, indent=0)
print(len(set(out)), sorted(set(out)))
