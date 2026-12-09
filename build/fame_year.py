"""A full year of Wikipedia reads: python3 build/fame_year.py [--minutes=N]

fame.py can only see the last 60 days (the most the en.wikipedia.org API gives), so a trade, a viral clip or a
namesake in the news swings a name's tier. This reads 12 full months per article from the Wikimedia pageview API
(wikimedia.org, which the cloud environment must allow) and skips each article's busiest month, so one burst
can't make a journeyman look famous. Writes data/fame_year.json: {"title": typical reads a day over the year}.
build.py prefers it to the 60-day number for any prompt where most titles have it.

Titles come from data/fame.json in slate order (tomorrow first); saved every 200 titles; run again to continue.
"""
import datetime, json, os, sys, time, urllib.parse
import requests

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'data', 'fame_year.json')
API = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{}/monthly/{}/{}'
S = requests.Session()
S.headers['User-Agent'] = 'scorillion-build/1.1 (https://scorillion.io/; daily sports trivia game; familiarity scores) python-requests'


def window():
    today = datetime.date.today().replace(day=1)
    end = today - datetime.timedelta(days=1)                       # last day of the last full month
    start = (end.replace(day=1) - datetime.timedelta(days=330)).replace(day=1)
    return start.strftime('%Y%m%d00'), end.strftime('%Y%m%d00')


def yearly(title, a, b):
    for i in range(8):
        try:
            r = S.get(API.format(urllib.parse.quote(title.replace(' ', '_'), safe=''), a, b), timeout=30)
            if r.status_code == 404: return 0.0                     # no reads recorded in the window
            if r.status_code == 429: time.sleep(float(r.headers.get('retry-after') or 10 * (i + 1))); continue
            if r.status_code == 200:
                m = sorted(x['views'] for x in r.json().get('items', []))
                if not m: return 0.0
                m = m[:-1] if len(m) > 3 else m                     # drop the busiest month (one burst)
                return round(sum(m) / (30.4 * len(m)), 1)
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    raise RuntimeError('wikimedia.org unreachable: add wikimedia.org to the cloud environment\'s Allowed domains')


def main():
    mins = next((float(x.split('=')[1]) for x in sys.argv[1:] if x.startswith('--minutes=')), None)
    stop = time.time() + 60 * mins if mins else None
    fame = json.load(open(os.path.join(ROOT, 'data', 'fame.json')))
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    import fame as F
    pn = F.prompt_names(); seq = []
    for pid in F.order(set(pn)):
        g, es = pn[pid]
        seq += [fame[nm + '|' + g][0] for nm, _ in es if (fame.get(nm + '|' + g) or [None])[0]]
    seq += sorted(f[0] for f in fame.values() if f and f[0])
    seen, todo = set(have), []
    for t in seq:
        if t not in seen: seen.add(t); todo.append(t)
    a, b = window(); print(f'{len(have)} done, {len(todo)} to go, window {a[:8]}-{b[:8]}', flush=True)

    def save():
        tmp = OUT + '.tmp'; json.dump(dict(sorted(have.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, OUT)
    for n, t in enumerate(todo, 1):
        have[t] = yearly(t, a, b); time.sleep(0.1)
        if n % 200 == 0:
            save(); print(f"    {time.strftime('%H:%M:%S')} {len(have)} done", flush=True)
            if stop and time.time() > stop: print('out of time; run again to continue'); break
    save()


if __name__ == '__main__':
    main()
