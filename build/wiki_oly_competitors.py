"""data/oly_competitors_recent.json: {games: [every athlete Wikipedia lists as a competitor]} for 2018-2026.

oly.csv (every entrant, 1896-2016) stops at Rio, so the never-medaled prompt (oly_nomed) takes later Olympians
from Wikipedia's "Competitors at the <Games>" category tree (sport subcategories, then event subcategories).
Wikipedia has an article for nearly every recent Olympian (about 90% of Paris 2024 entrants, all of Tokyo).
Run: python3 build/wiki_oly_competitors.py   (about 10 minutes)
"""
import html, json, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D

def members(cat):
    subs, pages, url = [], [], 'https://en.wikipedia.org/w/index.php?title=Category:' + urllib.parse.quote(cat.replace(' ', '_'))
    while url:
        h = curl(url)
        i = h.find('id="mw-subcategories"'); j = h.find('id="mw-pages"'); e = h.find('class="printfooter"')
        if i >= 0: subs += [urllib.parse.unquote(html.unescape(t)).replace('_', ' ') for t in re.findall(r'href="/wiki/Category:([^"#?&]+)"', h[i:j if j > i else e])]
        p = h[j:e] if j >= 0 else ''
        pages += [html.unescape(t) for t in re.findall(r'<li><a href="/wiki/[^"]*" title="([^"]+)"', p)]
        m = re.search(r'<a href="(/w/index\.php\?title=Category:[^"]*pagefrom=[^"]*)"[^>]*>next page</a>', p)
        url = 'https://en.wikipedia.org' + html.unescape(m.group(1)) if m else None
    return sorted(set(subs)), sorted(set(pages))

GAMES = ['2018 Winter Olympics', '2020 Summer Olympics', '2022 Winter Olympics', '2024 Summer Olympics', '2026 Winter Olympics']
if __name__ == '__main__':
    out = {}
    for gm in GAMES:
        seen, names, fr = set(), set(), [('Competitors at the ' + gm, 0)]
        while fr:
            c, d = fr.pop()
            if c in seen: continue
            seen.add(c); subs, pages = members(c)
            names |= {re.sub(r' \([^)]*\)$', '', t) for t in pages if not re.match(r'(List|Lists|Template|Category|Portal) |.* at the \d{4} ', t)}
            if d < 3: fr += [(s, d + 1) for s in subs if re.search(r'Olympic', s) and not re.search(r'Paralympic|Youth|venues|events|templates|officials|coaches|flag bearers|images|by country$', s, re.I)]
        out[gm] = sorted(names); print(gm, len(names), flush=True)
    json.dump(out, open(D + 'oly_competitors_recent.json', 'w'), ensure_ascii=False, indent=0)
