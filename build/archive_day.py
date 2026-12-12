"""Adds yesterday's game to site/data/archive.json: the 7 prompts it really had, in play order.

Source is the guesses log (rpc dash_geo_k with the dashboard key, env DASH_KEY, the same per-prompt play counts the dashboard uses). Leftover copies
of an old cached page also log a few hundred plays of other prompts, so only prompts with at least a fifth of
the day's top count are kept, and the day is written only when exactly 7 are left (otherwise the game falls
back to slateFor() and a person should look). Play order = most plays first (players drop off each round).
Never overwrites a day that's already there. Run after midnight ET: python3 build/archive_day.py [YYYY-MM-DD]
"""
import datetime, json, os, re, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(ROOT, 'site', 'index.html')).read()
URL = re.search(r'SUPA=\{url:"([^"]+)",key:"([^"]+)"', HTML)
LAUNCH = datetime.date.fromisoformat(re.search(r'LAUNCH="(\d{4}-\d\d-\d\d)"', HTML).group(1))
PATH = os.path.join(ROOT, 'site', 'data', 'archive.json')


def main(day):
    num = (day - LAUNCH).days + 1
    today = datetime.datetime.now(ZoneInfo('America/New_York')).date()
    if day >= today:
        sys.exit(f'{day} is not finished yet')
    arch = json.load(open(PATH))
    if str(num) in arch['days']:
        print(f'game {num} ({day}) already in the archive'); return
    key = os.environ.get('DASH_KEY') or open(os.environ.get('DASH_KEY_FILE', '/mnt/project-files/dashboard/dash_key.txt')).read().strip()
    req = urllib.request.Request(URL.group(1) + '/rest/v1/rpc/dash_geo_k', data=json.dumps({'k': key, 'd': day.isoformat()}).encode(),
                                 headers={'apikey': URL.group(2), 'Content-Type': 'application/json'})
    rows = json.load(urllib.request.urlopen(req, timeout=60)).get('prompts') or []
    plays = {}
    for r in rows:
        plays[r['prompt']] = plays.get(r['prompt'], 0) + (r.get('plays') or 0)
    top = max(plays.values() or [0])
    keep = sorted((p for p, n in plays.items() if n * 5 >= top), key=lambda p: -plays[p])
    if len(keep) != 7:
        sys.exit(f'game {num} ({day}): {len(keep)} prompts above the cutoff, not writing it: {keep}')
    idx = json.load(open(os.path.join(ROOT, 'site', 'data', 'index.json')))
    ids = {c['id'] for c in idx['cats']} | {f['fam'] + ':' + v[0] for f in idx['fams'] for v in f['v']}
    missing = [p for p in keep if p not in ids]
    if missing:
        sys.exit(f'game {num} ({day}): prompts no longer in index.json: {missing}')
    arch['days'][str(num)] = keep
    arch['days'] = dict(sorted(arch['days'].items(), key=lambda kv: int(kv[0])))
    open(PATH, 'w').write(json.dumps(arch, ensure_ascii=False, indent=0) + '\n')
    print(f'game {num} ({day}): {keep}')


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else None
    main(datetime.date.fromisoformat(d) if d else datetime.datetime.now(ZoneInfo('America/New_York')).date() - datetime.timedelta(days=1))
