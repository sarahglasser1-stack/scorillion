"""Familiarity scores for every answer: python3 build/fame.py [--minutes=N] [--all]

Krillion rates rarity against "a familiarity database of how often a word or name
actually turns up in what people read". Our sports version: how many times the
answer's English Wikipedia article was read over the last 60 days.

Reads the built prompts in site/data, looks up each answer's article, and writes
data/fame.json: {"<name>|<sport group>": [article title or null, views]}.
Only answers missing from data/fame.json are fetched (pass --all to refetch
everything), so tiers stay put week to week and a refresh only adds new names.
Wikipedia allows anonymous clients only a few hundred requests an hour, so this
goes one prompt at a time in the order prompts come up (build/slates.json),
saves after each, and stops cleanly after --minutes. Run it again to continue.
An answer whose article can't be pinned down (no page, a disambiguation page, or a
page about someone outside the sport) is stored as [null, -1]; build.py then keeps
its stat-based fame guess for it.
"""
import json, os, re, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.environ.get('SCORILLION_OUT', os.path.join(ROOT, 'site', 'data'))
OUT = os.path.join(ROOT, 'data', 'fame.json')
API = 'https://en.wikipedia.org/w/api.php'
PACE = 0.5
PARTIAL_F = os.path.join(ROOT, 'data', '.fame_partial.json')   # resumable lookups; deleted when a run finishes
PARTIAL = json.load(open(PARTIAL_F)) if os.path.exists(PARTIAL_F) else {}
PARTIAL = {t: p for t, p in PARTIAL.items() if p is None or p.get('v')}   # 0 views = never got its pageviews; look again  # seconds between requests; one request at a time, as Wikimedia asks of bots
S = requests.Session()
S.headers['User-Agent'] = 'scorillion-build/1.1 (https://scorillion.io/; daily sports trivia game; familiarity scores) python-requests'
STOP = None   # time budget end; checked between batches so a huge prompt can stop midway and resume next run


class OutOfTime(Exception): pass

# prompts whose answers are teams, places or things (same list as NONPERSON in site/index.html)
NONPERSON = set('teams clubs mascot leagues sports venue brands d1hoops rivalry trophy horse vgames movies moment worldclubs wteams f1_teams f1_tracks nick animal nbateams nhlteams minors songs_drop songs_nba sp_team sp_indiv sp_partner sp_big sp_small sp_ball sp_noball sp_racket sp_water sp_winter sp_combat sp_motor sp_animal sp_stick sp_net sp_board'.split())
GROUP = {'basketball': 'basketball', 'football': 'football', 'baseball': 'baseball', 'hockey': 'hockey', 'soccer': 'soccer',
         'motor': 'motor', 'golf': 'golf', 'tennis': 'tennis'}
ANYSPORT = (r'athlete|player|swimmer|gymnast|sprinter|runner|skier|skater|cyclist|boxer|wrestler|fencer|rower|jumper|thrower|hurdler|'
            r'biathlete|footballer|coach|olympi|jockey|golfer|racing|driver|fighter|martial|cricketer|sailor|canoeist|kayaker|shooter|archer|'
            r'weightlifter|judoka|diver|triathlete|bobsledder|luger|snowboarder|curler|equestrian|sport|decathlete|heptathlete|marathon|'
            r'broadcaster|commentator|announcer|sportscaster|executive|owner|agent|commissioner|manager|referee|umpire|trainer|pundit|'
            r'mountaineer|surfer|skateboarder|climber|pentathlete|bowler|darts|snooker|pool|billiards|chess|poker|rugby|lacrosse|handball|volleyball|polo')
MATCH = {
    'basketball': r'basketball', 'baseball': r'baseball', 'hockey': r'hockey', 'golf': r'golf', 'tennis': r'tennis',
    'football': r'american football|gridiron|canadian football|football (coach|executive)',
    'soccer': r'footballer|soccer|association football|football (manager|coach|player|executive|administrator)',
    'motor': r'racing|driver|motorcycle|formula|rider|nascar|indycar|rally',
    'any': ANYSPORT, 'thing': r'.',
}
SUFFIX = {
    'basketball': ['(basketball)', '(basketball, born {y})'][:1],
    'baseball': ['(baseball)', '(pitcher)', '(outfielder)', '(infielder)', '(catcher)', '(first baseman)'],
    'hockey': ['(ice hockey)'],
    'football': ['(American football)', '(wide receiver)', '(running back)', '(quarterback)', '(linebacker)', '(defensive end)',
                 '(cornerback)', '(tight end)', '(safety)', '(defensive tackle)', '(offensive tackle)', '(guard)', '(center)',
                 '(placekicker)', '(punter)', '(fullback)', '(gridiron football)'],
    'soccer': ['(footballer)', '(soccer)', '(soccer, born {y})'][:2],
    'motor': ['(racing driver)'], 'golf': ['(golfer)'], 'tennis': ['(tennis)'],
    'any': ['(athlete)', '(swimmer)', '(gymnast)', '(sprinter)', '(rower)', '(cyclist)', '(fencer)', '(wrestler)', '(skier)', '(boxer)'],
    'thing': [],
}


def group_of(cid, sport):
    if cid in NONPERSON: return 'thing'
    return GROUP.get(sport, 'any')


BIG = 12000  # in the few giant prompts (any athlete, anyone who played in MLB...), only names the stat-based guess rates
             # 0-3 are looked up; their tens of thousands of deep names stay deep. build.py uses the same rule.
def wanted(n, old_tier): return n <= BIG or old_tier <= 3


def prompt_names():
    """{prompt id: (sport group, [(name, old tier)])} for every prompt about people."""
    idx = json.load(open(os.path.join(SITE, 'index.json')))
    out = {}
    for c in idx['cats']:
        if c['id'] in NONPERSON: continue
        out[c['id']] = (group_of(c['id'], c.get('s')), [(e[0], e[1]) for e in json.load(open(os.path.join(SITE, 'c_' + c['id'] + '.json')))])
    for f in idx['fams']:
        if f['fam'] in NONPERSON: continue
        d = json.load(open(os.path.join(SITE, 'f_' + f['fam'] + '.json')))
        for v in d['v']:
            out[f['fam'] + ':' + v['v']] = (group_of(f['fam'], f.get('s')), [tuple(d['p'][i][:2]) for i in v['i']])
    return out


def order(pids):
    """Prompts in the order they come up: tomorrow's slate first (build/slates.json, written by build/slates.js), today's last."""
    sl = os.path.join(HERE, 'slates.json')
    days = json.load(open(sl)) if os.path.exists(sl) else []
    import datetime; from zoneinfo import ZoneInfo
    today = (datetime.datetime.now(ZoneInfo('America/New_York')).date() - datetime.date(2026, 12, 4)).days
    seq = [p for d in days[today + 1:] + days[:today + 1][::-1] for p in d]
    seen, out = set(), []
    for p in seq + sorted(pids):
        if p in pids and p not in seen: seen.add(p); out.append(p)
    return out


def views(pv):
    """Typical daily readers over 60 days, ignoring the busiest tenth of days (a big game or trade spikes one day)."""
    v = sorted((x or 0) for x in (pv or {}).values())
    if not v: return 0
    v = v[:max(1, len(v) - len(v) // 10)]
    return round(sum(v) / len(v), 1)


def query(titles):
    """titles -> {asked title: page dict or None}. Follows normalization and redirects."""
    for i in range(10):
        try:
            time.sleep(PACE)
            r = S.get(API, params=dict(action='query', format='json', formatversion=2, prop='pageviews|pageprops', ppprop='disambiguation|wikibase-shortdesc',
                                       pvipdays=60, redirects=1, titles='|'.join(titles), maxlag=5), timeout=60)
            if r.status_code == 200:
                d = r.json()
                if 'error' not in d: break
            elif r.status_code == 429:   # Wikimedia's rate limit: back off and go slower
                print(f"    429, waiting {r.headers.get('retry-after')}s", flush=True); time.sleep(float(r.headers.get('retry-after') or 0) or 30 * (i + 1)); continue
        except (requests.RequestException, ValueError):
            pass
        time.sleep(5 * (i + 1))
    else:
        raise RuntimeError('wikipedia api unreachable')
    q = d.get('query', {})
    # Wikipedia hands out pageviews for only part of a batch per response; follow 'continue' until every page has them
    cont = d.get('continue'); n = 0
    while cont and 'pvipcontinue' in cont and n < 20:
        n += 1; time.sleep(PACE)
        r2 = S.get(API, params=dict(action='query', format='json', formatversion=2, prop='pageviews', pvipdays=60, redirects=1,
                                    titles='|'.join(titles), maxlag=5, **cont), timeout=60)
        if r2.status_code == 429:
            print(f"    429, waiting {r2.headers.get('retry-after')}s", flush=True); time.sleep(float(r2.headers.get('retry-after') or 30)); n -= 1; continue
        if r2.status_code != 200: time.sleep(5); continue
        d2 = r2.json(); more = {p['title']: p for p in d2.get('query', {}).get('pages', [])}
        for p in q.get('pages', []):
            pv = (more.get(p['title']) or {}).get('pageviews')
            if pv: p['pageviews'] = {**(p.get('pageviews') or {}), **pv}
        cont = d2.get('continue')
    hop = {}
    for k in ('normalized', 'redirects'):
        for x in q.get(k, []): hop[x['from']] = x['to']
    pages = {p['title']: p for p in q.get('pages', [])}
    out = {}
    for t in titles:
        u, seen = t, set()
        while u in hop and u not in seen: seen.add(u); u = hop[u]
        p = pages.get(u)
        out[t] = None if (p is None or p.get('missing') or p.get('invalid')) else p
    return out


def ok(p, g):
    if p is None: return False
    pp = p.get('pageprops') or {}
    if 'disambiguation' in pp: return False
    if g == 'thing': return True
    sd = (pp.get('wikibase-shortdesc') or '').lower()
    if g == 'soccer' and 'american football' in sd: return False
    return bool(re.search(MATCH[g], sd))


def run(titles_by_key, workers=1):
    """titles_by_key: {key: [candidate titles]} -> {key: [title, views]} for the first candidate that fits."""
    flat = sorted({t for ts in titles_by_key.values() for t in ts})
    got = {t: PARTIAL[t] for t in flat if t in PARTIAL}
    todo = [t for t in flat if t not in got]
    chunks = [todo[i:i + 50] for i in range(0, len(todo), 50)]

    for n, ch in enumerate(chunks):
        res = {t: (None if p is None else {'title': p['title'], 'pageprops': p.get('pageprops') or {}, 'v': views(p.get('pageviews'))}) for t, p in query(ch).items()}
        got.update(res); PARTIAL.update(res); print(f"    {time.strftime('%H:%M:%S')} +{len(ch)}", flush=True)
        save_partial()
        if STOP and time.time() > STOP and n < len(chunks) - 1: raise OutOfTime
    save_partial()
    out = {}
    for k, ts in titles_by_key.items():
        g = k.rsplit('|', 1)[1]
        for t in ts:
            if ok(got.get(t), g): out[k] = [got[t]['title'], got[t]['v']]; break
    return out, got


def save_partial():
    """Lookups for a prompt that isn't finished yet. Committed with fame.json so the next run picks up where this one stopped."""
    tmp = PARTIAL_F + '.tmp'
    json.dump(dict(sorted(PARTIAL.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, PARTIAL_F)


def clean(t):
    return t if not re.search(r'[\[\]{}|#<>]', t) else None


def save(cache):
    tmp = OUT + '.tmp'
    json.dump(dict(sorted(cache.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, OUT)


def main(refetch=False, minutes=None):
    cache = json.load(open(OUT)) if os.path.exists(OUT) and not refetch else {}
    cache = {k: v for k, v in cache.items() if not (v[0] and not v[1])}   # matched but 0 views: pageviews never arrived, look again
    global STOP
    stop = STOP = time.time() + minutes * 60 if minutes else None
    P = prompt_names(); pids = order(set(P)); done = 0
    for pid in pids:
        g, es = P[pid]
        keys = sorted({nm + '|' + g for nm, t in es if wanted(len(es), t)} - set(cache))
        keys = [k for k in keys if clean(k.rsplit('|', 1)[0])]
        if not keys: done += 1; continue
        if stop and time.time() > stop: print(f'time budget used up; {done} of {len(pids)} prompts complete'); break
        first = {k: [k.rsplit('|', 1)[0]] for k in keys}
        try:
            found, got = run(first)
        except OutOfTime:
            print(f'time budget used up midway through {pid}; its lookups so far are saved in data/.fame_partial.json'); break
        retry = {}
        for k in keys:
            if k in found: continue
            name = k.rsplit('|', 1)[0]
            if got.get(name) is None: continue          # no page at all: nobody writes about them
            retry[k] = [f'{name} {sfx}' for sfx in SUFFIX[g] if '{' not in sfx]
        if retry:
            try:
                found.update(run(retry)[0])
            except OutOfTime:
                print(f'time budget used up midway through {pid}; its lookups so far are saved in data/.fame_partial.json'); break
        for k in keys: cache[k] = found.get(k, [None, -1])
        save(cache); done += 1
        print(f'{pid}: {len(keys)} looked up, {sum(1 for k in keys if cache[k][0])} matched ({done}/{len(pids)} prompts)', flush=True)
    save(cache)
    print(f'{done} of {len(pids)} prompts complete' + (' (all done)' if done == len(pids) else ''))
    if done == len(pids) and os.path.exists(PARTIAL_F): os.remove(PARTIAL_F)
    return 0


if __name__ == '__main__':
    m = [a for a in sys.argv[1:] if a.startswith('--minutes=')]
    sys.exit(main('--all' in sys.argv, float(m[0].split('=')[1]) if m else None))
