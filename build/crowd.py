"""What players really picked: python3 build/crowd.py

Krillion's rarity starts from a familiarity database. The best one we have is our own players: every daily round
logs the answer each player ended on (Supabase `guesses`). supabase/rarity-signals.sql adds pick_counts(day), which
hands out only counted-up totals (no player ids, no single rows) to the game's public key.

Writes data/crowd.json: {"2026-12-07": {"prompt id": {"n": players on that prompt, "a": {"answer": players}}}}.
Past days never change, so only days not saved yet (plus the last two, which can still be filling in) are fetched.
build.py uses it in rarity(): a name lots of people picked on an earlier, bigger list can't sit deep on a later one.
"""
import datetime, json, os, re, sys
from zoneinfo import ZoneInfo
import requests

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'data', 'crowd.json')
D0 = datetime.date(2026, 12, 4)


def supa():
    """The game's public URL and publishable key, read from site/index.html (safe to ship; it's in every page load)."""
    h = open(os.path.join(ROOT, 'site', 'index.html'), encoding='utf-8').read()
    m = re.search(r'const SUPA=\{url:"([^"]+)",key:"([^"]+)"\}', h)
    return m.group(1), m.group(2)


def main():
    url, key = supa()
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    today = datetime.datetime.now(ZoneInfo('America/New_York')).date()
    days = [D0 + datetime.timedelta(days=i) for i in range((today - D0).days + 1)]
    for d in days:
        ds = d.isoformat()
        if ds in have and (today - d).days > 1: continue
        rows = []
        while True:   # Supabase hands out at most 1,000 rows per response: page through them
            r = requests.post(url + '/rest/v1/rpc/pick_counts', params={'limit': 1000, 'offset': len(rows)}, json={'d': ds}, timeout=60,
                              headers={'apikey': key, 'Content-Type': 'application/json'})
            if r.status_code == 404 or 'PGRST202' in r.text:
                print('pick_counts() is not installed yet: run supabase/rarity-signals.sql in the Supabase SQL editor'); return
            r.raise_for_status()
            got = r.json(); rows += got
            if len(got) < 1000: break
        day = {}
        for row in rows:
            p = day.setdefault(row['prompt'], {'n': row['total'], 'a': {}})
            p['a'][row['answer']] = row['players']
        have[ds] = day
        print(ds, len(day), 'prompts', sum(p['n'] for p in day.values()), 'prompt plays')
    tmp = OUT + '.tmp'; json.dump(dict(sorted(have.items())), open(tmp, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True); os.replace(tmp, OUT)


if __name__ == '__main__':
    main()
