"""Current Division I conference members (Wikipedia "List of NCAA Division I institutions", primary conference column).
Writes data/conf_2026.json: {"members": {school: conf}, "keys": {normalized college name: school}} for the
"played college ball at a current SEC / Big Ten / ACC / Big 12 / Big East school" prompts (Sarah, Dec 13: NBA/NFL-only games).
Rerun when conferences realign (each summer): python3 build/wiki_conf.py
"""
import json, os, re, urllib.request
ROOT = os.path.join(os.path.dirname(__file__), '..')
URL = 'https://en.wikipedia.org/w/index.php?title=List_of_NCAA_Division_I_institutions&action=raw'
CONF = {'Southeastern Conference': 'SEC', 'Big Ten Conference': 'Big Ten', 'Atlantic Coast Conference': 'ACC', 'Big 12 Conference': 'Big 12', 'Big East Conference': 'Big East'}

def norm(s):
    s = s.lower().replace('&amp;', '&').replace('univ.', 'university')
    s = re.sub(r'(\w) st\.', r'\1 state', s); s = re.sub(r'^st\.', 'st', s)
    s = re.sub(r'^the |^university of |, university of$| university$', '', s.strip())
    return re.sub(r'[^a-z0-9&]+', ' ', s).strip()

# how NBA.com / nflverse spell some member schools
ALIAS = {'louisiana state': 'LSU', 'southern california': 'USC', 'brigham young': 'BYU', 'central florida': 'UCF', 'connecticut': 'UConn', 'uconn': 'UConn',
         'mississippi': 'Ole Miss', 'texas christian': 'TCU', 'southern methodist': 'SMU', 'north carolina state': 'NC State', 'miami': 'Miami (Florida)',
         'miami fla': 'Miami (Florida)', 'miami fl': 'Miami (Florida)', 'pitt': 'Pittsburgh', 'st john s ny': "St. John's", 'st john s n y': "St. John's",
         'texas at austin': 'Texas', 'california berkeley': 'California', 'colorado boulder': 'Colorado', 'illinois urbana champaign': 'Illinois',
         'nebraska lincoln': 'Nebraska', 'georgia institute of technology': 'Georgia Tech', 'pennsylvania state': 'Penn State'}

def strip_tpl(t, name):
    out, i = [], 0
    while True:
        j = t.find('{{' + name, i)
        if j < 0: out.append(t[i:]); break
        out.append(t[i:j]); depth, k = 0, j
        while k < len(t):
            if t.startswith('{{', k): depth += 1; k += 2
            elif t.startswith('}}', k):
                depth -= 1; k += 2
                if depth == 0: break
            else: k += 1
        i = k
    return ''.join(out)

def link(s):
    m = re.search(r'\[\[([^|\]]+)(?:\|([^\]]+))?\]\]', s)
    return m.group(1) if m else s.strip()

def main():
    req = urllib.request.Request(URL, headers={'User-Agent': 'scorillion-build/1.0'})
    t = urllib.request.urlopen(req, timeout=60).read().decode('utf-8')
    a = t.index('{| class="wikitable sortable"'); tab = t[a:t.index('\n|}', a)]
    tab = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', strip_tpl(tab, 'refn'), flags=re.S)
    members = {}
    for r in tab.split('\n|-')[1:]:
        cells = [re.sub(r'^\s*bgcolor="[^"]*"\s*\|', '', c).strip() for c in re.split(r'\n\|', r) if c.strip() and not c.startswith('!')]
        if len(cells) < 8: continue
        conf = CONF.get(link(cells[7]))
        if not conf: continue
        common = re.sub(r'\[\[|\]\]|\{\{.*?\}\}', '', cells[1]).split('|')[-1].strip() or re.sub(r'\s+\S+$', '', link(cells[2]).replace(' Red Storm', ' X'))
        members[common] = [conf, link(cells[0]).split(' (')[0]]
    keys = {}
    for nm, (c, school) in members.items():
        for k in (norm(nm), norm(school)): keys[k] = nm
    for k, v in ALIAS.items():
        if v in members: keys[k] = v
    cnt = {}
    for c, _ in members.values(): cnt[c] = cnt.get(c, 0) + 1
    assert cnt == {'SEC': 16, 'Big Ten': 18, 'ACC': 18, 'Big 12': 16, 'Big East': 11}, cnt
    json.dump({'source': URL.split('&')[0], 'members': {k: v[0] for k, v in sorted(members.items())}, 'keys': dict(sorted(keys.items()))},
              open(os.path.join(ROOT, 'data', 'conf_2026.json'), 'w'), indent=1, ensure_ascii=False)
    print(cnt)

if __name__ == '__main__':
    main()
