"""How often each name shows up in books: python3 build/ngram.py [--minutes=N]

Wikipedia reads favor whoever is in the news now. Google Books Ngram counts a name across printed books
decade by decade (1950-2022), so Bob Cousy and Bill Russell get credit for the fame they had when they played.
Sarah, Dec 8: count old and new players fairly. build.py uses it only to lift a name (see rarity()).

Writes data/ngram.json: {"name": mean yearly frequency per billion words, 1950-2022}. Asks for 12 names per request
in slate order (tomorrow first), saves every request, and stops cleanly after --minutes; run again to continue.
Needs books.google.com in the cloud environment's Allowed domains.
"""
import json, os, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'data', 'ngram.json')
API = 'https://books.google.com/ngrams/json'
S = requests.Session()
S.headers['User-Agent'] = 'scorillion-build/1.1 (https://scorillion.io/; daily sports trivia game; familiarity scores) python-requests'
BAD = set(',+-*/()[]{}:=@')


def ask(names):
    for i in range(8):
        try:
            r = S.get(API, params=dict(content=','.join(names), year_start=1950, year_end=2022, corpus='en', smoothing=0, case_insensitive='true'), timeout=60)
            if r.status_code == 200:
                got = {}
                for x in r.json():
                    nm = x['ngram'].replace(' (All)', '')
                    ts = x.get('timeseries') or []
                    got[nm.lower()] = max(got.get(nm.lower(), 0), round(1e9 * sum(ts) / max(1, len(ts)), 3))
                return {n: got.get(n.lower(), 0.0) for n in names}
            if r.status_code == 429: time.sleep(float(r.headers.get('retry-after') or 30 * (i + 1))); continue
        except (requests.RequestException, ValueError):
            pass
        time.sleep(5 * (i + 1))
    raise RuntimeError('books.google.com unreachable')


def main():
    mins = next((float(a.split('=')[1]) for a in sys.argv[1:] if a.startswith('--minutes=')), None)
    stop = time.time() + 60 * mins if mins else None
    fame = json.load(open(os.path.join(ROOT, 'data', 'fame.json')))
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    import fame as F
    pn = F.prompt_names(); seq = []
    for pid in F.order(set(pn)):
        g, es = pn[pid]
        seq += [nm for nm, _ in es if (fame.get(nm + '|' + g) or [None])[0]]
    seq += sorted(k.rsplit('|', 1)[0] for k, f in fame.items() if f and f[0])
    seen, todo = set(have), []
    for n in seq:
        if n not in seen and not (set(n) & BAD) and 2 <= len(n.split()) <= 5: seen.add(n); todo.append(n)
    print(f'{len(have)} done, {len(todo)} to go', flush=True)
    for i in range(0, len(todo), 12):
        have.update(ask(todo[i:i + 12])); time.sleep(1)
        tmp = OUT + '.tmp'; json.dump(dict(sorted(have.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, OUT)
        if i % 600 == 0: print(f"    {time.strftime('%H:%M:%S')} {len(have)} done", flush=True)
        if stop and time.time() > stop: print('out of time; run again to continue'); return
    print('all names done')


if __name__ == '__main__':
    main()
