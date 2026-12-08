"""How many Wikipedia languages have a page on each answer: python3 build/langs.py [--minutes=N]

A steadier fame signal than 60 days of reads (Sarah, Dec 8: "let's keep evolving this"). A news burst doubles a page's
reads for a month, but nobody writes a Swahili article about a journeyman because he trended. A star of any era has
dozens of language editions, a deep cut has one or two. build.py blends this with the reads (see rarity()).

Reads the article titles already pinned down in data/fame.json and writes data/langs.json: {"title": languages}.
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


def count(titles):
    """titles (exact article titles from fame.json) -> {title: number of other-language editions}."""
    n = {t: 0 for t in titles}; cont = {}
    while True:
        d = get(dict(action='query', format='json', formatversion=2, prop='langlinks', lllimit='max', titles='|'.join(titles), **cont))
        for p in d.get('query', {}).get('pages', []):
            if p.get('title') in n: n[p['title']] += len(p.get('langlinks') or [])
        cont = d.get('continue') or {}
        if 'llcontinue' not in cont: return n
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
    print(f'{len(have)} titles done, {len(todo)} to go', flush=True)
    for i in range(0, len(todo), 50):
        have.update(count(todo[i:i + 50]))
        tmp = OUT + '.tmp'; json.dump(dict(sorted(have.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, OUT)
        print(f"    {time.strftime('%H:%M:%S')} {len(have)} done", flush=True)
        if stop and time.time() > stop: print('out of time; run again to continue'); return
    print('all titles done')


if __name__ == '__main__':
    main()
