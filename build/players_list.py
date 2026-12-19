#!/usr/bin/env python3
"""Daily "players list" (Sarah, Dec 18): one morning list of what players told us yesterday, so answer gaps get
fixed without a Claude scan. Free: runs in GitHub Actions with the game's public key, no AI.

  1. Yesterday's most common REJECTED guesses per question (rpc top_misses: 3+ different players, daily game).
     "close calls" (partial / ambiguous) are split out: those are usually a spelling or alias fix.
  2. New App Store reviews for the Scorillion app (Apple's public reviews feed, US store).

Writes Markdown to stdout (or --out). Most big misses are honest wrong answers (Neymar in 2010): the list is
for a quick human look, the source check still happens before anything is added (standing rule: sourced lists).

usage: python3 build/players_list.py [--day YYYY-MM-DD] [--top 6] [--out FILE]
"""
import argparse, datetime, json, os, re, sys, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SB = 'https://erpedzvregwvjrbhsdes.supabase.co/rest/v1/rpc/'
BUNDLE = 'io.scorillion.app'
ET = ZoneInfo('America/New_York')


def key():
    html = open(os.path.join(ROOT, 'site', 'index.html'), encoding='utf-8').read()
    return re.search(r'sb_publishable_[A-Za-z0-9_-]+', html).group(0)


def rpc(name, body):
    k = key()
    req = urllib.request.Request(SB + name, data=json.dumps(body).encode(),
                                 headers={'apikey': k, 'Authorization': 'Bearer ' + k, 'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=120))


def questions():
    """prompt id -> question text, from the live site's index (cats by id, fams as 'fam:variant')."""
    idx = json.load(open(os.path.join(ROOT, 'site', 'data', 'index.json'), encoding='utf-8'))
    q = {c['id']: c['q'] for c in idx.get('cats', [])}
    fams = {f['fam']: f['q'] for f in idx.get('fams', [])}
    return q, fams


def qtext(pid, q, fams):
    if pid in q: return q[pid]
    if ':' in pid:
        fam, v = pid.split(':', 1)
        if fam in fams: return fams[fam].replace('{v}', v)
    return pid


def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'scorillion-players-list'})
    return json.load(urllib.request.urlopen(req, timeout=60))


def app_reviews(since):
    """Recent App Store reviews (US). Returns (lines, note)."""
    try:
        hits = get_json(f'https://itunes.apple.com/lookup?bundleId={BUNDLE}&country=us').get('results', [])
        if not hits: return [], 'not on the US App Store search yet'
        app_id = hits[0]['trackId']
        feed = get_json(f'https://itunes.apple.com/us/rss/customerreviews/page=1/id={app_id}/sortby=mostrecent/json')
    except Exception as e:
        return [], f"couldn't read Apple's feed ({type(e).__name__})"
    out = []
    for e in feed.get('feed', {}).get('entry', []) or []:
        if not isinstance(e, dict) or 'im:rating' not in e: continue  # the first entry can be the app itself
        when = datetime.datetime.fromisoformat(e['updated']['label'])
        if when < since: continue
        stars = int(e['im:rating']['label'])
        title = e.get('title', {}).get('label', '').strip()
        body = ' '.join(e.get('content', {}).get('label', '').split())
        out.append(f"- {'★' * stars}{'☆' * (5 - stars)} **{title}**: {body[:400]}")
    return out, None


def main():
    ap = argparse.ArgumentParser()
    yday = (datetime.datetime.now(ET) - datetime.timedelta(days=1)).date().isoformat()
    ap.add_argument('--day', default=yday)
    ap.add_argument('--top', type=int, default=6)
    ap.add_argument('--out')
    a = ap.parse_args()

    q, fams = questions()
    rows = rpc('top_misses', {'d': a.day})
    by = {}
    for r in rows:
        g = (r.get('guess') or '').strip()
        if len(g) < 3: continue
        by.setdefault(r['prompt'], []).append(r)

    nice = datetime.date.fromisoformat(a.day).strftime('%a %b %-d')
    L = [f'# players list · {nice}', '',
         "yesterday's most common wrong answers (3+ players each), by question. most are honest misses; "
         "anything that looks like a real answer gets a source check before it's added.", '']
    close = []
    # questions in order of how many players a miss caught
    for pid, rs in sorted(by.items(), key=lambda kv: -max(r['players'] for r in kv[1])):
        miss = [r for r in rs if r['how'] == 'miss'][:a.top]
        close += [(pid, r) for r in rs if r['how'] in ('partial', 'ambiguous')]
        if not miss: continue
        L.append(f'**{qtext(pid, q, fams)}**  `{pid}`')
        L.append('  ' + ' · '.join(f"{r['guess']} ({r['players']})" for r in miss))
        L.append('')
    if not by: L += ['_no misses logged for this day (3+ players)._', '']

    if close:
        L += ['## close calls', 'the game said "needs the full name" or "which one?". one-word names are usually by design (full name needed); only a star known by one name (like neymar) or a common spelling is worth a fix.', '']
        for pid, r in sorted(close, key=lambda x: -x[1]['players'])[:12]:
            L.append(f"- {r['guess']} ({r['players']}, {r['how']}) on `{pid}`")
        L.append('')

    since = datetime.datetime.combine(datetime.date.fromisoformat(a.day), datetime.time(0), ET)
    revs, note = app_reviews(since)
    L += ['## app store reviews', '']
    L += revs if revs else [f"_none new{' (' + note + ')' if note else ''}._"]
    L.append('')

    md = '\n'.join(L)
    if a.out: open(a.out, 'w', encoding='utf-8').write(md)
    else: sys.stdout.write(md)


if __name__ == '__main__':
    main()
