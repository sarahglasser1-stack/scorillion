"""data/movies_wiki.json -> (answer, aliases) for the movies prompt. Used by build.py (add_source) and movies_merge.py."""
import json, re, html, unicodedata
def norm(s):
    s = unicodedata.normalize('NFKD', html.unescape(s)).encode('ascii', 'ignore').decode().lower().replace('&', ' and ')
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    return re.sub(r'^the ', '', s).replace(' ', '')
NOT_FILM = r'soundtrack|song|album|video game|novel|book|TV series|television series|miniseries|character|comics|manga|anime\b|play\)|musical|franchise\)|band\)|horse\)|racehorse|greyhound|dog\)|person|footballer|boxer|wrestler|athlete'
# a film titled just like a sport ("Golf", "Sumo", "Test") would make the sport's name a sports-movie answer; newsreel
# series and a video game filed among the films aren't movies
SPORT_OK = {'Murderball', 'Dodgeball', 'Ping Pong', 'The Rounders'}   # known films first, sport names second
NOT_TITLES = {'Universal Newspaper Newsreel', 'Sébastien Loeb Rally Evo', 'Test', 'Darts', 'WMAC Masters'}
def _sport_names(f):
    import os
    p = os.path.join(os.path.dirname(os.path.abspath(f)), '..', 'site', 'data', 'c_sports.json')
    if not os.path.exists(p): return set()
    return {norm(x) for e in json.load(open(p)) for x in [e[0]] + [a for a in e[2:] if isinstance(a, str)]}
def film_names(f):
    d = json.load(open(f)); out = {}; sports = _sport_names(f)
    titles = [t for v in d.get('cats', {}).values() for t in v] + [t for v in d.get('lists', {}).values() for t in v]
    # Hindi/Tamil/Bengali... titles are romanized several ways: "Bhaag Milkha Bhaag" is also typed "Bhag Milkha Bhag"
    SA = r'Indian|Bangladeshi|Pakistani|Sri Lankan|Nepali|Hindi|Tamil|Telugu|Malayalam|Kannada|Marathi|Bengali|Punjabi|Gujarati|Odia|Urdu|Bollywood'
    south_asian = {re.sub(r'^:[a-z]{2,3}:', '', html.unescape(t)) for c, v in list(d.get('cats', {}).items()) + list(d.get('lists', {}).items()) if re.search(SA, c) for t in v}
    for t in titles:
        t = re.sub(r'^:[a-z]{2,3}:', '', html.unescape(t).replace('_', ' ').strip())
        if not t or re.match(r'(List|Lists|Category|File|Template|Portal|Index|Outline)\b', t) or len(t) > 90: continue
        m = re.match(r'^(.*?)\s*\(([^)]*)\)$', t)
        if m and re.search(NOT_FILM, m.group(2), re.I): continue
        core = m.group(1).strip() if m and re.search(r'film|movie|documentary|\d{4}', m.group(2), re.I) else t
        if len(re.sub(r'[^A-Za-z0-9]', '', core)) < 2 or core in NOT_TITLES or (norm(core) in sports and core not in SPORT_OK): continue   # "The U" is a film; "U" alone after dropping The
        al = out.setdefault(core, set())
        if core != t: al.add(t)
        if t in south_asian:
            v = re.sub(r'([aeiou])\1', r'\1', core)
            if v != core: al.add(v)
        if ': ' in core:   # "Bhaag Milkha Bhaag" style subtitles: "M.S. Dhoni: The Untold Story" also answers to "M.S. Dhoni"
            head = core.split(': ')[0].strip()
            if len(norm(head)) >= 6: al.add(head)
    # a subtitle head that is another film's title ("Space Jam" for "Space Jam: A New Legacy") or shared by two films
    # ("Bring It On: All or Nothing" / "Bring It On: Fight to the Finish") would merge sequels: keep only unique heads
    cores = {norm(c) for c in out}; hc = {}
    for c, al in out.items():
        for a in al:
            if ': ' in c and a == c.split(': ')[0].strip(): hc[norm(a)] = hc.get(norm(a), 0) + 1
    for c, al in out.items():
        if ': ' in c:
            h = c.split(': ')[0].strip()
            if h in al and (norm(h) in cores or hc.get(norm(h), 0) > 1): al.discard(h)
    return sorted(out.items())
