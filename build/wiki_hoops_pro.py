#!/usr/bin/env python3
"""data/hoops_pro.json: {"women": [...], "men": [...]} for the h_prow / h_prom prompts ("Name a professional women's/men's
basketball player"). Every article in Wikipedia's player categories for pro leagues, clubs and national teams worldwide
(category pages read through index.php, which isn't rate-limited like api.php). build/more.py adds NBA/WNBA (NBA.com) and
Olympic medalists on top. Rerun each offseason: python3 build/wiki_hoops_pro.py (resumes from WIKI_CACHE if killed)."""
import json, os, re, sys, time, html, urllib.parse, subprocess

UA = {'User-Agent': 'scorillion-build/1.0 (https://scorillion.io)'}
CACHE = os.environ.get('WIKI_CACHE', '/tmp/wiki_cat_cache.json')
_C = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
_n = [0]
def get(url):
    for i in range(6):
        r = subprocess.run(['curl', '-s', '-m', '30', '-A', UA['User-Agent'], '-w', '\n%{http_code}', url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition('\n')
        if code == '200': return body
        if code in ('404', '301'): return ''
        print('  retry', code, url[-60:], file=sys.stderr); time.sleep(5 * (i + 1))
    raise SystemExit('gave up ' + url)
def section(h, sid):
    i = h.find(f'id="{sid}"')
    if i < 0: return ''
    ends = [x for x in (h.find('id="mw-pages"', i + 10) if sid == 'mw-subcategories' else -1, h.find('class="printfooter"', i), h.find('id="catlinks"', i)) if x > 0]
    return h[i: min(ends) if ends else len(h)]
def scrape(cat):
    subs, pages, url = [], [], 'https://en.wikipedia.org/w/index.php?title=Category:' + urllib.parse.quote(cat.replace(' ', '_'))
    while url:
        h = get(url)
        s = section(h, 'mw-subcategories'); p = section(h, 'mw-pages')
        subs += [urllib.parse.unquote(html.unescape(t)).replace('_', ' ') for t in re.findall(r'href="/wiki/Category:([^"#?&]+)"', s)]
        pages += [html.unescape(t) for t in re.findall(r'<li><a href="/wiki/[^"]*" title="([^"]+)"', p)]
        m = re.search(r'<a href="(/w/index\.php\?title=Category:[^"]*pagefrom=[^"]*)"[^>]*>next page</a>', p)
        url = 'https://en.wikipedia.org' + html.unescape(m.group(1)) if m else None
    return sorted(set(subs)), sorted(set(pages))
def members(cat, typ):
    cat = cat.replace('_', ' ')
    if cat not in _C:
        t0 = time.time(); _C[cat] = scrape(cat); _n[0] += 1
        print(f'  {time.time()-t0:.1f}s {cat} {len(_C[cat][1])}', file=sys.stderr, flush=True)
        flush() if _n[0] % 3 == 0 else None
    return _C[cat][0 if typ == 'subcat' else 1]
def flush(): json.dump(_C, open(CACHE, 'w'))

BAD = r"by (competition|league|country|nationality)|Container|Sportswomen|Sportsmen|^(Women's )?basketball players$|^Basketball players( in| by| at)|TOC|national basketball teams$|^National basketball team players$|college|universit|NCAA|high school|wheelchair|3x3|coaches|executives|referees|junior|youth|under-\d|U\d\d|draft picks|^Lists? |navigational|templates|seasons$|venues|awards"
def crawl(roots, depth=2, extra_bad=None):
    seen, pages, frontier = set(), {}, [(r, 0) for r in roots]
    while frontier:
        c, d = frontier.pop()
        if c in seen: continue
        seen.add(c)
        for t in members(c, 'page'):
            if not re.match(r'(List|Lists|Template|Category|Portal) ', t): pages.setdefault(t, c)
        if d < depth:
            for s in members(c, 'subcat'):
                if not re.search(r'players', s, re.I) or re.search(BAD, s, re.I) or (extra_bad and re.search(extra_bad, s, re.I)): continue
                frontier.append((s, d + 1))
    return pages, seen
BADW = r"\b(effect|rivalry|Foundation|List|season|seasons|team|club|League|Association|Cup|draft|game|Games|Arena|Stadium|Award|Trophy|Championship|tournament|Basketball|basketball|history|Inc\.|controversy|incident|scandal|Act|film|show|song|album|Records)\b"
def clean(pages):
    out = set()
    for t in pages:
        n = re.sub(r'\s*\([^)]*\)$', '', t).strip()
        if t.startswith(("Template:", "Portal:", "Draft:")) or re.search(BADW, n) or not (2 <= len(n.split()) <= 5) or re.search(r'\d', n): continue
        out.add(n)
    return sorted(out)

WOMEN_ROOTS = [
"WNBA players",
"American Basketball League (1996–1998) players",
"National Women's Basketball League players",
"Unrivaled basketball players",
"Women's Professional Basketball League players",
"UpShot League players",
"Croatian Women's Basketball League players",
"FIBA Women's Basketball World Cup players",
"Ligue Féminine de Basketball players",
"WMPBL players",
"Women's Korean Basketball League players",
"Women's National Basketball League players",
"Úrvalsdeild kvenna (basketball) players",
"Women's Chinese Basketball Association players",
"Tauihi Basketball Aotearoa players",
"Women's basketball players in France by team",
"Women's basketball players in Greece by team",
"Women's basketball players in Israel by team",
"Women's basketball players in Japan by team",
"Women's basketball players in Puerto Rico by team",
"Women's basketball players in Serbia by team",
"Women's basketball players in Taiwan by team",
"Women's basketball players in Turkey by team",
"Basketball players by women's national team"
]
MEN_EXTRA = [
"NBA G League players by club",
"American Basketball Association players",
"Big3 players",
"National Basketball League (United States) players",
"Basketball Association of America players"
]
NOT_MEN = r"women|Women's|WNBA|ladies|female|\(women\)|girls"

if __name__ == '__main__':
    try:
        w, _ = crawl(WOMEN_ROOTS)
        men_roots = [x for x in members('Basketball players by team', 'subcat') if x.startswith('Basketball players in') and 'United States' not in x] + MEN_EXTRA
        m, _ = crawl(men_roots, extra_bad=NOT_MEN)
    finally: flush()
    women = clean(w); wk = set(women)
    out = dict(women=women, men=[n for n in clean(m) if n not in wk])
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'hoops_pro.json')
    open(path, 'w').write(json.dumps(out, ensure_ascii=False))
    print({k: len(v) for k, v in out.items()})
