#!/usr/bin/env python3
"""Morning re-tier (Sarah, Dec 11): once a day at 7 AM ET, answers that many of today's players already picked
stop being deep. Caps by share of the prompt's players so far: 0.3%+ -> buzzer-beater at most, 1%+ -> glue guy,
3%+ -> layup. Tiers only ever get more common; the day's 100 (tier 5) never moves; warm-ups stay warm-ups.
Patches today's site/data c_/f_ files in place (main's bytes, tier values only) and records the changes in
build/review.json so a rebuild keeps them. Players who finished before the run keep their scores.

usage: python3 build/morning.py [--day YYYY-MM-DD] [--min-players 1000] [--dry-run]
"""
import argparse, datetime, json, os, re, sys, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); D = os.path.join(ROOT, 'site', 'data')
URL = 'https://erpedzvregwvjrbhsdes.supabase.co/rest/v1/rpc/pick_counts'
CAPS = ((.03, 1), (.01, 2), (.003, 3))

def key():
    html = open(os.path.join(ROOT, 'site', 'index.html'), encoding='utf-8').read()
    return re.search(r'sb_publishable_[A-Za-z0-9_-]+', html).group(0)

def picks(day):
    k, rows, off = key(), [], 0
    while True:
        req = urllib.request.Request(f'{URL}?order=prompt,answer&limit=1000&offset={off}', data=json.dumps({'d': day}).encode(),
                                     headers={'apikey': k, 'Authorization': 'Bearer ' + k, 'Content-Type': 'application/json'})
        page = json.load(urllib.request.urlopen(req, timeout=120))
        rows += page; off += len(page)
        if len(page) < 1000: return rows

def cap(share):
    for s, t in CAPS:
        if share >= s: return t
    return 9

def dump(o): return json.dumps(o, separators=(',', ':'), ensure_ascii=False)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--day', default=datetime.datetime.now(ZoneInfo('America/New_York')).date().isoformat())
    ap.add_argument('--min-players', type=int, default=1000)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    by = {}
    for r in picks(a.day): by.setdefault(r['prompt'], []).append(r)
    rv_path = os.path.join(HERE, 'review.json'); rv_raw = open(rv_path, encoding='utf-8').read(); rv = json.loads(rv_raw)
    changes, files = [], {}
    # namesakes judged by their own sport (build.py rule 7): today's picks are mostly guesses at the famous namesake
    nsf = os.path.join(ROOT, 'data', 'namesakes.json'); NS = json.load(open(nsf, encoding='utf-8')) if os.path.exists(nsf) else {}
    for pid, rows in sorted(by.items()):
        total = max(r['total'] for r in rows)
        if total < a.min_players: print(f'skip {pid}: {total} players'); continue
        share = {r['answer']: r['players'] / total for r in rows}
        if ':' in pid:
            fam, v = pid.split(':', 1); f = f'f_{fam}.json'
        else:
            fam, v = pid, None; f = f'c_{pid}.json'
        path = os.path.join(D, f)
        if not os.path.exists(path): print(f'skip {pid}: no {f}'); continue
        if f not in files:
            raw = open(path, encoding='utf-8').read(); files[f] = [raw, json.loads(raw)]
        data = files[f][1]
        def lower(name, t):
            if t in (0, 5): return t                       # warm-ups and the day's 100 stay put
            if name in NS.get(pid, ()): return t           # namesake of a famous player from another sport
            c = cap(share.get(name, 0))
            if c < t:
                changes.append((pid, name, t, c, round(100 * share[name], 2)))
                rv.setdefault(pid, {})[name] = c
                return c
            return t
        if v is None:
            for e in data: e[1] = lower(e[0], e[1])
        else:
            for var in data['v']:
                if var['v'] != v: continue
                var['t'] = [lower(data['p'][i][0], t) for i, t in zip(var['i'], var['t'])]
    for pid, name, t0, t1, pct in changes: print(f'{pid}: {name} {t0} -> {t1} ({pct}% of players)')
    print(f'{len(changes)} answers re-tiered on {a.day}')
    if a.dry_run or not changes: return
    for f, (raw, data) in files.items():
        out = dump(data) + ('\n' if raw.endswith('\n') else '')
        if out != raw: open(os.path.join(D, f), 'w', encoding='utf-8').write(out)
    ind = 2 if rv_raw.lstrip().startswith('{\n') or '\n  "' in rv_raw[:80] else None
    open(rv_path, 'w', encoding='utf-8').write(json.dumps(rv, indent=ind, ensure_ascii=False) + ('\n' if rv_raw.endswith('\n') else ''))

if __name__ == '__main__':
    sys.exit(main())
