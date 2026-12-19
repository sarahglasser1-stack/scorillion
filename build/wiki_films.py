"""Sports movies from Wikipedia (Sarah, Dec 18: Bhaag Milkha Bhaag check; all-international rule, Dec 9; sourced lists only, Dec 16).
Walks the whole Category:Sports films tree (by sport, by country, by language, by decade/year, biopics, docs, animated, TV films,
silent films) plus the "List of <sport> films" pages, so Indian, Korean, Japanese, Iranian... sports films are in, not only
U.S./English lists. Writes data/movies_wiki.json = {"cats": {category: [title, ...]}, "lists": {page: [title, ...]}}.
build.py film_names() turns it into answers for the `movies` prompt. Rerun yearly: python3 build/wiki_films.py"""
import json, os, re, sys, html, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page, get
# subcategories that are not sports films (people, awards, songs...) or not sports (chess, Go, hunting, bullfighting, kung fu)
SKIP = (r'stub templates|Template|Wikipedia|images|video games|songs|soundtracks|albums|characters|actors|actresses|directors|'
        r'screenwriters|producers|composers|award|festival|television series|TV series|episodes|Sports mass media|Sport by country|'
        r'^Films by|by genre and|^Films about (?!.*(sport|athlet|ball|racing|boxing|wrestl|skat|ski|surf|swim|cycl|golf|tennis|cricket|hockey|rugby|olymp|doping|parasport|horse|run|climb|mountain|row|sail|fenc|archer|shoot|triathlon|gymnast|bowling|polo|judo|karate|sumo|mixed martial|football|soccer|baseball|basketball|volleyball|handball|darts|snooker|billiard|pool|lacrosse|softball|curling|bobsle|luge|canoe|kayak|diving|marathon))|Mass media|novels|books|comics|manga|anime series|plays|musicals|'
        r'chess|\bGo films|hunting|gladiator|Cockfighting|Bullfighting|hiking|Ballroom|Martial arts films$|Kung fu|Wuxia|Jidaigeki|'
        r'Indian martial arts|Martial arts films by|martial arts films|Samurai|Ninja|fictional|Fictional|Lost sports films|Sports film remakes|'
        r'Films about sports betting|esports|Esports|Parkour|Dance|dance|Spaghetti|Western|cancelled|unproduced|upcoming|Upcoming|'
        r'Rodeo|parachuting|Horse sports in film')
KEEP_MA = r'Martial arts tournament films|Karate films|Judo films|Sumo films|Ssireum films|Kabaddi films|Mixed martial arts films|Kickboxing films|Muay Thai films|Taekwondo films'
# a subcategory is followed only if its name says "films" AND names a sport (or "sport"): the tree links back up to
# generic genre containers ("Drama films by year", "Comedy films by country") that would pull in every film
SPORTW = (r'sport|ball|racing|boxing|box\b|wrestl|skat|ski\b|skiing|surf|swim|cycl|bicycl|golf|tennis|cricket|hockey|rugby|olymp|horse|climb|'
          r'mountain|rowing|sail|fenc|archer|shoot|gymnast|bowl|polo|judo|karate|sumo|ssireum|kabaddi|muay thai|martial arts tournament|'
          r'mixed martial|kickbox|soccer|curling|bobsle|diving|marathon|running|track and field|athlet|doping|cheerlead|roller|rodeo|kart|'
          r'motor|nascar|snooker|billiard|cue|greyhound|lacrosse|hurling|gaelic|handball|volley|bodybuild|rafting|canoe|mushing|triathlon|'
          r'darts|fifa|world cup|super bowl|lucha|badminton|boules|snowboard|motocross|table tennis|water polo|arm wrestling|sumo|'
          r'nfl|nba|30 for 30|goal!|inazuma|space jam|air bud|rocky|creed|mighty ducks|bad news bears|karate kid|major league|'
          r'bring it on|cars films|dale earnhardt|parasport|women\'s sports|Muhammad Ali|Pel[eé]|Maradona')
ROOT = 'Sports films'
import functools, pickle
_CACHE = '/tmp/wiki_films_cache.pkl'
_c = pickle.load(open(_CACHE, 'rb')) if os.path.exists(_CACHE) else {}
_page = page
def page(c):
    if c not in _c:
        _c[c] = _page(c)
        if len(_c) % 25 == 0: pickle.dump(_c, open(_CACHE, 'wb'))
    return _c[c]
def run(depth=4):
    q = [(ROOT, 0)]; seen = set(); out = {}
    while q:
        c, d = q.pop(0)
        if c in seen: continue
        seen.add(c); p, s = page(c)
        if p is None: continue
        out[c] = [t for t in p if not re.match(r'(List|Lists|Index|Outline|Portal|Template) ', t)]
        print(d, c, len(p), len(s), file=sys.stderr, flush=True)
        if d < depth:
            q += [(x, d + 1) for x in s if re.search(r'\bfilms\b', x, re.I) and (d == 0 or re.search(SPORTW, x, re.I)) and (re.search(KEEP_MA, x) or not re.search(SKIP, x))]   # film categories only (franchise/culture/century trees leak)
    return out
# "List of <sport> films" pages: italic film titles in tables/bullets (wikitext via action=raw)
LISTS_CAT = 'Lists of sports films'   # every page in it, plus the sport lists it doesn't hold
LISTS_MORE = ['List of cricket films', 'List of golf films', 'List of rugby league films', 'List of surfing films', 'List of tennis films',
              'List of mixed martial arts films', 'List of skateboarding films']
SKIP_LISTS = r'based on sports books'   # books/novels list includes non-film works
def raw(t):
    h = get('https://en.wikipedia.org/w/index.php?action=raw&title=' + urllib.parse.quote(t.replace(' ', '_')))
    if h and h.lstrip().upper().startswith('#REDIRECT'):
        m = re.search(r'\[\[([^\]|#]+)', h); return raw(m.group(1)) if m else None
    return h
def list_titles(w):
    """film titles from a list page: the first cell of each table row / bullet (italic or linked), and {{Episode list}}
    Title/RTitle fields (30 for 30). Refs and summaries are skipped, so cited outlets (''The Undefeated'') and films
    mentioned in a description (''12 Angry Men''-style) don't leak in."""
    w = re.sub(r'<ref[^>]*/>', '', re.sub(r'<ref[^>/]*>.*?</ref>', '', w, flags=re.S))
    out = set()
    def take(cell, one_word=False):
        cell = cell.strip()
        m = re.match(r"''\s*\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]\s*''", cell) or re.match(r"\[\[([^\]|#]+)\|\s*''[^\]]+''\s*\]\]", cell)
        if m: out.add(html.unescape(m.group(1).strip())); return
        m = re.match(r"''([^'\[\]{}|]{2,80}?)''(?!')", cell)
        if m and (one_word or ' ' in m.group(1).strip()): out.add(html.unescape(m.group(1).strip()))   # unlinked one-word titles ("Darts") read like a sport
    for line in w.split('\n'):
        m = re.match(r'\s*\|\s*R?Title\s*=(.*)', line)
        if m: take(m.group(1), True); continue   # 30 for 30 titles are films even as one word (Unguarded)
        m = re.match(r'\s*(?:\|(?!\}|-|\+)|!|[*#]+)\s*(.*)', line)
        if not m or re.match(r'\w+\s*=', m.group(1)): continue
        take(m.group(1))
        m = re.match(r"\s*[*#]+\s*\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]\s*\(\s*\d{4}", line)   # * [[Title]] (1999)
        if m: out.add(html.unescape(m.group(1).strip()))
    return sorted(x for x in out if not re.match(r'(List|Category|File|Image|Template|Wikipedia|Portal):?', x))
if __name__ == '__main__':
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    lists = {}
    for t in sorted(set(page(LISTS_CAT)[0] + LISTS_MORE)):
        if re.search(SKIP_LISTS, t): continue
        w = raw(t)
        if not w: print('no page', t, file=sys.stderr); continue
        lists[t] = list_titles(w); print(t, len(lists[t]), file=sys.stderr, flush=True); time.sleep(1)
    if 'lists' in sys.argv[1:]:   # refresh only the list pages, keep the crawled categories
        old = json.load(open(os.path.join(D, 'movies_wiki.json'))); json.dump({'cats': old['cats'], 'lists': lists}, open(os.path.join(D, 'movies_wiki.json'), 'w'), ensure_ascii=False, indent=0); sys.exit()
    cats = run(); pickle.dump(_c, open(_CACHE, 'wb'))
    json.dump({'cats': cats, 'lists': lists}, open(os.path.join(D, 'movies_wiki.json'), 'w'), ensure_ascii=False, indent=0)
