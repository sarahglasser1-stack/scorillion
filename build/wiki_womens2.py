"""More sources for PLAY WOMEN'S (Sarah, Dec 18 4:36 PM: leagues, coaches, awards...).
Writes data/womens_wiki2.json:
  cats:    {key: [article titles]}  Wikipedia category members (read from the category page itself; api.php rate-limits us)
  leagues: {title: [aliases]}  women's sports leagues and tours, from two sources:
           1. Wikidata: a sports league whose competition class (P2094) is a women's sport, top level only
              (no "league level above"), with an English Wikipedia page; cups, college, youth and regional leagues dropped
           2. Wikipedia "List of professional sports leagues": every women's entry (women's golf tours, netball, ...)
           aliases = Wikidata English aliases + short names (WNBA, NWSL, WTA ...)
Rerun each offseason:  python3 build/wiki_womens2.py"""
import html, json, os, re, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
H = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
OUT = D + 'womens_wiki2.json'

CATS = {
    'coach': ["American women's basketball coaches"],
    'wbb_aa': ["All-American college women's basketball players"],
    # positions (WNBA players are matched against these)
    'pos_center': ['Centers (basketball)'], 'pos_guard': ['Point guards', 'Shooting guards', 'Guards (basketball)'],
    'pos_forward': ['Small forwards', 'Power forwards (basketball)', 'Forwards (basketball)'],
    # soccer positions (NWSL / national team players are matched against these)
    'pos_goalkeeper': ["Women's association football goalkeepers"], 'pos_defender': ["Women's association football defenders"],
    'pos_midfielder': ["Women's association football midfielders"], 'pos_sforward': ["Women's association football forwards"],
}

def get(url, data=None, hdr=None, tries=6):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**H, **(hdr or {})}), timeout=120).read()
        except Exception as e:
            if i == tries - 1: raise
            print('  retry', str(e)[:60], file=sys.stderr); time.sleep(5 * (i + 1))

def members(cat):
    out, frm = [], None
    while True:
        s = get('https://en.wikipedia.org/w/index.php?title=Category:' + urllib.parse.quote(cat.replace(' ', '_'))
                + ('&pagefrom=' + urllib.parse.quote(frm) if frm else '')).decode()
        m = s.find('id="mw-pages"')
        if m < 0: break
        part = s[m:]; part = part[:part.find('<div class="printfooter"')]
        out += [html.unescape(t) for t in re.findall(r'<li[^>]*><a href="/wiki/[^"]+" title="([^"]+)"', part)]
        n = re.search(r'href="[^"]*pagefrom=([^"#&]+)[^"]*"[^>]*>next page', part)
        if not n: break
        frm = urllib.parse.unquote(html.unescape(n.group(1))).replace('+', ' '); time.sleep(0.5)
    return list(dict.fromkeys(t for t in out if not t.startswith(('List of', 'Category:'))))

def sparql(q):
    d = get('https://query.wikidata.org/sparql', urllib.parse.urlencode({'query': q}).encode(), {'Accept': 'application/sparql-results+json'})
    return json.loads(d)['results']['bindings']

cats = {k: list(dict.fromkeys(t for c in cs for t in members(c))) for k, cs in CATS.items()}
for k, v in cats.items(): print(k, len(v))

# ---- leagues, source 1: Wikidata
BAD = re.compile(r'cup|champion|tournament|trophy|classic|ncaa|naia|uaap|list of|regional|region|count(y|ies)|district|greater |valley|'
                 r'division [2-9]|second|third|fourth|\b[2-9]\.|b-liga|nationalliga b|tweede|derde|eerste|youth|junior|girls|midget|u-?\d|college|collegiate|'
                 r'university|school|u sports|rseq|conference|super ?cup|series|nations league|games|derby|shield|combination|amateur|reserve|'
                 r'playoff|qualif|provincial|martlet|sevens|globe|^\d', re.I)
LOCAL = re.compile(r'^(Dublin|Mayo|Brisbane|Calcutta|Odisha|Manipur|Kerala|Karnataka|Tamil Nadu|Livonia|Ontario|Manitoba|Central Ontario|Central Victoria|'
                   r'North Wales|North West|Northern Combination|Sussex|Devon|Derbyshire|Thames|Midwest|Eastern|Southern|South East|Highlands|Istanbul|'
                   r'National Premier Leagues Victoria|Campeonato Paraibano|Campeonato Paranaense|Craig League|Coconut Hoops|Mid-Atlantic|Western Women\'s Hockey|'
                   r'Western Women\'s Collegiate|Eastern Collegiate|Pacific Coast|Golden Coast|SAFA|Lebanese Basketball League)', re.I)
rows = sparql('SELECT ?l ?n (SAMPLE(?up) AS ?u) WHERE { ?l wdt:P31/wdt:P279* wd:Q623109 ; wdt:P2094 ?c . '
              '?c rdfs:label ?cc FILTER(lang(?cc)="en" && STRSTARTS(LCASE(?cc),"women")) '
              '?a schema:about ?l ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?n . OPTIONAL { ?l wdt:P2499 ?up } } GROUP BY ?l ?n')
wd = {b['n']['value'] for b in rows if 'u' not in b and not BAD.search(b['n']['value']) and not LOCAL.search(b['n']['value'])}
print('wikidata leagues', len(rows), '->', len(wd))

# ---- leagues, source 2: Wikipedia "List of professional sports leagues" (women's entries, women's golf tours, netball)
raw = get('https://en.wikipedia.org/w/index.php?title=List_of_professional_sports_leagues&action=raw').decode()
wp, mixed, sec, sub = set(), set(), '', ''
for line in raw.splitlines():
    h = re.match(r'^(=+)\s*(.*?)\s*=+\s*$', line)
    if h:
        lv = len(h.group(1)); t = re.sub(r'\[\[(?:[^]|]*\|)?([^]]*)\]\]', r'\1', h.group(2))
        if lv == 2: sec, sub = t, ''
        elif lv == 3: sub = t
        continue
    m = re.match(r'^\*+.*?\[\[([^]|#]+)(?:\|[^]]*)?\]\]', line)
    if not m: continue
    t = m.group(1).strip()
    women = re.search(r"women|ladies|femen|femin|female|frauen|dames|wnba|lpga|\bwta\b|netball|kvinn|damallsvenskan|toppserien|liga f\b", t + ' ' + line[:120], re.I) \
        or (sec == 'Golf' and sub == "Women's") or 'Netball' in sec
    if re.search(r'both men and women', line): mixed.add(t)
    elif women and not BAD.search(t): wp.add(t)
wd -= mixed   # leagues the list says are for both men and women
print('wikipedia list leagues', len(wp), '| mixed dropped', len(mixed))

# ---- aliases (Wikidata English aliases + short names) for every title, and resolve redirects to the article title
titles = sorted(wd | wp)
leagues = {}
for i in range(0, len(titles), 150):
    vals = ' '.join('"%s"@en' % t.replace('"', '\\"') for t in titles[i:i + 150])
    for b in sparql('SELECT ?t ?al WHERE { VALUES ?t { %s } ?a schema:about ?l ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?t . '
                    'OPTIONAL { { ?l skos:altLabel ?al FILTER(lang(?al)="en") } UNION { ?l wdt:P1813 ?al FILTER(lang(?al)="en") } } }' % vals):
        a = leagues.setdefault(b['t']['value'], [])
        if 'al' in b and b['al']['value'] not in a: a.append(b['al']['value'])
    time.sleep(1)
missing = [t for t in titles if t not in leagues]   # redirects: follow them to the article; red links are dropped
for t in missing:
    try: r = get('https://en.wikipedia.org/w/index.php?title=' + urllib.parse.quote(t.replace(' ', '_')) + '&action=raw', tries=2)
    except Exception: r = b''
    m = re.match(r'#REDIRECT\s*\[\[([^]#|]+)', r.decode(errors='ignore'), re.I)
    if m:
        to = m.group(1).strip(); a = leagues.setdefault(to, [])
        if t not in a: a.append(t)
        missing = [x for x in missing if x != t]
    time.sleep(0.3)
for t, a in leagues.items(): leagues[t] = [x.strip("'\" ") for x in a if x.strip("'\" ") and x.strip("'\" ") != t]
print('leagues', len(leagues), 'dropped (no article/Wikidata):', missing[:20], len(missing))
json.dump({'cats': cats, 'leagues': leagues}, open(OUT, 'w'), ensure_ascii=False, indent=0)
print('->', OUT)
