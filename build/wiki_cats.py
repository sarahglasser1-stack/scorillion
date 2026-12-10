"""Members of Wikipedia categories (the /wiki/Category: HTML pages, 200 per page; api.php is rate-limited from the cloud).
Used for prompt lists that need a real source instead of a hand list (Sarah, Dec 9).
  python3 build/wiki_cats.py wsoccer   -> data/wsoccer_wiki.json  (women's league / World Cup / national-team player categories)
  python3 build/wiki_cats.py rivalry   -> data/rivalry_wiki.json  (Category:Sports rivalries tree + football/college trees)
Rerun each offseason."""
import html, json, os, re, sys, time, urllib.request, urllib.parse
def get(url):
    for i in range(6):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scorillion-build/1.0 (data refresh)'}), timeout=30).read().decode()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(5 * (i + 1))
    return None
def members(cat):
    out = []; url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote('Category:' + cat.replace(' ', '_'))
    while url:
        h = get(url)
        if h is None: return None
        i = h.find('id="mw-pages"'); s = h[i:] if i >= 0 else ''
        j = s.find('<div class="printfooter"'); s = s[:j] if j > 0 else s
        out += [html.unescape(t) for t in re.findall(r'<li><a href="/wiki/[^"]+" title="([^"]+)"', s) if not t.startswith('Category:')]
        m = re.search(r'<a href="(/w/index.php\?title=Category:[^"]+pagefrom=[^"]+)"[^>]*>next page', s)
        url = ('https://en.wikipedia.org' + m.group(1).replace('&amp;', '&')) if m else None
        time.sleep(1)
    return sorted(set(out))
NAT = ["England", "Germany", "France", "Brazil", "Sweden", "Norway", "Japan", "Spain", "Netherlands", "Italy", "China", "Denmark", "Scotland",
       "Wales", "Republic of Ireland", "Mexico", "Nigeria", "Colombia", "Argentina", "New Zealand", "South Korea", "Switzerland", "Iceland",
       "Belgium", "Austria", "Portugal", "Finland", "Jamaica", "Zambia", "Morocco", "Chile", "Costa Rica", "Philippines", "Haiti",
       "Northern Ireland", "Russia", "Ukraine", "Poland", "Czech Republic"]
SETS = {'wsoccer': ["National Women's Soccer League players", "Women's Super League players", "Women's Professional Soccer players",
                    "Women's United Soccer Association players", "Frauen-Bundesliga players", "Liga F players", "Damallsvenskan players",
                    "Serie A (women's football) players", "A-League Women players", "Première Ligue players", "Seconde Ligue players",
                    "Women's Premier Soccer League players"]
                   + ["%d FIFA Women's World Cup players" % y for y in (1991, 1995, 1999, 2003, 2007, 2011, 2015, 2019, 2023)]
                   + ["%s women's international soccer players" % c for c in ("United States", "Canada", "Australia", "South Africa")]
                   + ["%s women's international footballers" % c for c in NAT]}
def page(cat):
    """(articles, subcategories) of one category"""
    pages, subs = [], []; url = 'https://en.wikipedia.org/wiki/' + urllib.parse.quote('Category:' + cat.replace(' ', '_'))
    while url:
        h = get(url)
        if h is None: return None, None
        i = h.find('id="mw-subcategories"'); j = h.find('id="mw-pages"')
        if i >= 0: subs += [html.unescape(x) for x in re.findall(r'title="Category:([^"]+)"', h[i:j if j > i else None])]
        url = None
        if j >= 0:
            s = h[j:]; k = s.find('<div class="printfooter"'); s = s[:k] if k > 0 else s
            pages += [html.unescape(t) for t in re.findall(r'<li><a href="/wiki/[^"]+" title="([^"]+)"', s) if not t.startswith('Category:')]
            m = re.search(r'<a href="(/w/index.php\?title=Category:[^"]+pagefrom=[^"]+)"[^>]*>next page', s)
            url = ('https://en.wikipedia.org' + m.group(1).replace('&amp;', '&')) if m else None
        time.sleep(1)
    return sorted(set(pages)), sorted(set(subs))
def tree(roots, out):
    """walk each (root category, depth): {category: [articles]}"""
    seen = set()
    for root, depth in roots:
        q = [(root, 0)]
        while q:
            c, d = q.pop(0)
            if c in seen: continue
            seen.add(c); p, s = page(c)
            if p is None: continue
            out[c] = p; print(c, len(p), len(s), file=sys.stderr, flush=True)
            if d < depth: q += [(x, d + 1) for x in s if not re.search(r'stub|Template|Wikipedia|images|video games|songs|films|people|players|coaches|venues|stadiums|trophies|awards', x, re.I)]
    return out
TREES = {'rivalry': [('Sports rivalries', 3), ('Association football rivalries', 2), ('College football rivalries in the United States', 1),
                     ('College basketball rivalries in the United States', 1)]}
if __name__ == '__main__':
    which = sys.argv[1]; res = {}
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    if which in TREES:
        json.dump(tree(TREES[which], {}), open(os.path.join(D, which + '_wiki.json'), 'w'), ensure_ascii=False, indent=0); sys.exit()
    for c in SETS[which]:
        m = members(c); print(c, None if m is None else len(m), file=sys.stderr)
        if m: res[c] = m
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    json.dump(res, open(os.path.join(D, which + '_wiki.json'), 'w'), ensure_ascii=False, indent=0)
