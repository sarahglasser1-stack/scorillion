"""How many Wikipedia languages have a page on each answer: python3 build/langs.py [--minutes=N]

A steadier fame signal than 60 days of reads (Sarah, Dec 8: "let's keep evolving this"). A news burst doubles a page's
reads for a month, but nobody writes a Swahili article about a journeyman because he trended. A star of any era has
dozens of language editions, a deep cut has one or two. build.py blends this with the reads (see rarity()).

Reads the article titles already pinned down in data/fame.json and writes data/langs.json: {"title": languages}
and data/links.json: {"title": other English articles that link to it} (Wikipedia's "what links here").
Only en.wikipedia.org is used (the one Wikimedia host the cloud setup reaches). Titles come in slate order
(tomorrow first), 50 per request, saved after every request, so a run can stop any time and the next run continues.
"""
import json, os, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'data', 'langs.json')
API = 'https://en.wikipedia.org/w/api.php'
S = requests.Session()
S.headers['User-Agent'] = 'scorillion-build/1.1 (https://scorillion.io/; daily sports trivia game; familiarity scores) python-requests'


def get(params):
    for i in range(12):
        try:
            time.sleep(0.5)
            r = S.get(API, params=params, timeout=60)
            if r.status_code == 200:
                d = r.json()
                if 'error' not in d: return d
            elif r.status_code == 429:
                w = float(r.headers.get('retry-after') or 0) or 30 * (i + 1)
                print(f'    429, waiting {w:.0f}s', flush=True); time.sleep(w); continue
        except (requests.RequestException, ValueError):
            pass
        time.sleep(5 * (i + 1))
    raise RuntimeError('wikipedia api unreachable')


LINKS_F = os.path.join(ROOT, 'data', 'links.json')


def count(titles, langs=True):
    """titles (exact article titles from fame.json) -> ({title: other-language editions}, {title: articles linking in}).
    The link count ("what links here", from Wikipedia's search index) rides along in the same request."""
    n = {t: 0 for t in titles}; li = {}; cont = {}
    while True:
        q = dict(action='query', format='json', formatversion=2, prop='langlinks|cirrusdoc' if langs else 'cirrusdoc',
                 cdincludes='incoming_links', titles='|'.join(titles), **cont)
        if langs: q['lllimit'] = 'max'
        d = get(q)
        for p in d.get('query', {}).get('pages', []):
            if p.get('title') in n:
                n[p['title']] += len(p.get('langlinks') or [])
                for c in p.get('cirrusdoc') or []:
                    v = (c.get('source') or {}).get('incoming_links')
                    if v is not None: li[p['title']] = v
        cont = d.get('continue') or {}
        if not langs or 'llcontinue' not in cont: return n, li
        cont = {k: v for k, v in cont.items() if k in ('llcontinue', 'continue')}


def main():
    mins = next((float(a.split('=')[1]) for a in sys.argv[1:] if a.startswith('--minutes=')), None)
    stop = time.time() + 60 * mins if mins else None
    fame = json.load(open(os.path.join(ROOT, 'data', 'fame.json')))
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    # titles in the order their prompts come up, same order fame.py uses
    import fame as F
    pn = F.prompt_names(); seq = []
    for pid in F.order(set(pn)):
        g, es = pn[pid]
        for nm, _ in es:
            f = fame.get(nm + '|' + g)
            if f and f[0]: seq.append(f[0])
    seq += sorted(f[0] for f in fame.values() if f and f[0])
    seen, todo = set(have), []
    for t in seq:
        if t not in seen: seen.add(t); todo.append(t)
    links = json.load(open(LINKS_F)) if os.path.exists(LINKS_F) else {}
    # titles whose language count came in before link counts were added: links only
    back = [t for t in seq if t in have and t not in links]
    back = list(dict.fromkeys(back))
    print(f'{len(have)} titles done, {len(todo)} to go, {len(back)} need link counts', flush=True)

    def save():
        for f, d in ((OUT, have), (LINKS_F, links)):
            tmp = f + '.tmp'; json.dump(dict(sorted(d.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, f)
    jobs = [(todo[i:i + 50], True) for i in range(0, len(todo), 50)] + [(back[i:i + 50], False) for i in range(0, len(back), 50)]
    for ch, lg in jobs:
        n, li = count(ch, lg)
        if lg: have.update(n)
        links.update({t: li.get(t, 0) for t in ch})
        save(); print(f"    {time.strftime('%H:%M:%S')} {len(have)} languages, {len(links)} links", flush=True)
        if stop and time.time() > stop: print('out of time; run again to continue'); return
    print('all titles done')


if __name__ == '__main__':
    main()
