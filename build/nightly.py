"""Nightly rarity review for the next game: python3 build/nightly.py list|check [--day=N]

Krillion sets rarity from a familiarity database plus "an LLM and a manual pass". Ours: Wikipedia reads
(build/fame.py) and honors ceilings (build.py), then a nightly pass over the next day's 7 prompts that fixes what
reads get wrong (news bursts, namesakes, retired stars). Fixes go in build/review.json as
{"prompt id": {"name": tier}} with tiers 0 warm-up, 1 layup, 2 glue guy, 3 buzzer-beater, 4 sleeper.

  list   prints each of the day's prompts: every name rated warm-up to buzzer-beater, plus honored players
         rated sleeper, with their Wikipedia reads, so the reviewer can spot misfits.
  check  flags what still looks wrong after the review (run after build.py). Exit code 1 if anything is flagged.
Day defaults to tomorrow (America/New_York); day 0 = 2026-12-04.
"""
import datetime, json, os, sys, unicodedata, re
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, 'site', 'data')
TN = ['warm-up', 'layup', 'glue guy', 'buzzer-beater', 'sleeper', 'GEM']


def day_arg():
    for a in sys.argv[2:]:
        if a.startswith('--day='): return int(a.split('=')[1])
    return (datetime.datetime.now(ZoneInfo('America/New_York')).date() - datetime.date(2026, 12, 4)).days + 1


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)


def entries(pid):
    """[(name, tier)] for a prompt id as the game sees it."""
    if ':' not in pid:
        return [(e[0], e[1]) for e in json.load(open(os.path.join(SITE, 'c_' + pid + '.json')))]
    fam, v = pid.split(':', 1)
    d = json.load(open(os.path.join(SITE, 'f_' + fam + '.json')))
    x = next(x for x in d['v'] if x['v'] == v)
    return [(d['p'][i][0], t) for i, t in zip(x['i'], x['t'])]


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'list'
    day = day_arg()
    slates = json.load(open(os.path.join(HERE, 'slates.json')))
    fame = json.load(open(os.path.join(ROOT, 'data', 'fame.json')))
    review = json.load(open(os.path.join(HERE, 'review.json'))) if os.path.exists(os.path.join(HERE, 'review.json')) else {}
    aw = json.load(open(os.path.join(ROOT, 'data', 'awards.json')))
    HOFS = {'football': 'hof_nfl', 'basketball': 'hof_nba', 'hockey': 'hof_nhl'}
    MVPS = {'football': 'nflmvp sb_mvp', 'basketball': 'nbamvp fmvp', 'baseball': 'mlbmvp wsmvp', 'hockey': 'hart smythe'}
    idx = json.load(open(os.path.join(SITE, 'index.json')))
    sport = {c['id']: c.get('s') for c in idx['cats']} | {f['fam']: f.get('s') for f in idx['fams']}
    flags = 0
    print(f'day {day} ({datetime.date(2026, 12, 4) + datetime.timedelta(days=day)})')
    for pid in slates[day]:
        try: es = entries(pid)
        except (FileNotFoundError, StopIteration): print(f'\n## {pid}: no data file'); continue
        reads = {}
        for n, _ in es:
            for g in ('football', 'basketball', 'baseball', 'hockey', 'soccer', 'any', 'thing', 'motor', 'golf', 'tennis'):
                f = fame.get(n + '|' + g)
                if f: reads[n] = f[1]; break
        g = sport.get(pid.split(':')[0])
        hof = {norm(n) for n in json.load(open(os.path.join(ROOT, 'data', HOFS[g] + '.json')))} if g in HOFS else set()
        mvp = {norm(n) for k in MVPS.get(g, '').split() for n in aw.get(k, [])}
        rv = review.get(pid, {})
        print(f'\n## {pid}  ({len(es)} answers; reviewed: {len(rv)})')
        shown = sorted(((t, -(reads.get(n) or 0), n) for n, t in es if t <= 3 or norm(n) in hof | mvp), key=lambda x: (x[0], x[1]))
        for t, r, n in shown:
            tag = ('HOF ' if norm(n) in hof else '') + ('MVP ' if norm(n) in mvp else '')
            mark = ' (reviewed)' if n in rv else ''
            if cmd == 'list':
                print(f'  {TN[t]:13} {n:28} reads/day {-r:>8}  {tag}{mark}')
            if cmd == 'check':
                bad = None
                if t >= 4 and t != 5 and tag and (-r) >= 100 and n not in rv: bad = 'honored player rated sleeper'
                if t == 0 and not tag and (-r) < 150 and n not in rv: bad = 'warm-up with no honors and few reads'
                if bad: flags += 1; print(f'  FLAG {TN[t]:13} {n:28} reads/day {-r:>8}  {tag}: {bad}')
    if cmd == 'check':
        print(f'\n{flags} flagged')
        sys.exit(1 if flags else 0)


if __name__ == '__main__':
    main()
