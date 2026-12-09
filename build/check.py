"""Safety check for a data refresh: python3 build/check.py OLD_INDEX NEW_INDEX

Exits non-zero (and prints why) when the new site/data/index.json would
break the live game:
  - a prompt was removed (slateFor() replays every day since launch from the
    prompt list, so removing one reshuffles every slate, past ones included);
  - a prompt was added without a start day ('d') after today's game. New prompts
    must be listed in build/added.json with the first game day they may appear
    (game 1 = day 0); the game skips them on earlier days, so played days
    never change;
  - a prompt's start day changed when either the old or new day has been played;
  - a prompt changed sport (breaks the no-back-to-back-sports rule history);
  - a prompt fell below its answer minimum (150, or 80 for team prompts),
    unless it was already below before the refresh;
  - a prompt lost more than 10% of its answers;
  - any site/data JSON file doesn't parse, or a build file has merge-conflict markers;
  - a new prompt has no real source in build/sources.json (Sarah, Dec 9: no more hand-written answer lists).
"""
import glob, json, os, re, sys, datetime
from zoneinfo import ZoneInfo

LAUNCH = datetime.date(2026, 12, 4)  # LAUNCH in site/index.html (game 1)


LOCKED_THROUGH = 20  # last game day whose prompts must not change (2026-12-24)


def today_index():
    return (datetime.datetime.now(ZoneInfo('America/New_York')).date() - LAUNCH).days


def prompts(path):
    d = json.load(open(path))
    out = {}
    for c in d['cats']:
        out[c['id']] = dict(n=c.get('n', 0), s=c.get('s', 'mixed'), team=False, d=c.get('d', 0))
    for f in d['fams']:
        team = bool(re.search(r'(_team|draftteam)$', f['fam']))
        for v in f['v']:
            out[f['fam'] + ':' + v[0]] = dict(n=v[1], s=f.get('s', 'mixed'), team=team, d=v[3] if len(v) > 3 else 0)
    return out


def main(old_path, new_path):
    old, new = prompts(old_path), prompts(new_path)
    errs = []
    today = today_index()
    # Days 0-20 (Dec 4-24, 2026) are locked: outreach and Instagram posts are planned around them.
    lock = max(today, LOCKED_THROUGH)
    for k in sorted(set(old) - set(new)):
        if old[k]['d'] <= lock:  # a prompt that has never been shown (starts after the lock) may still be pulled
            errs.append(f'prompt removed: {k}')
    added = sorted(set(new) - set(old))
    for k in added:
        if new[k]['d'] <= lock:
            errs.append(f'prompt added: {k} starts on day {new[k]["d"]}, but days through {lock} are live or locked; list it in build/added.json with day {lock + 1} or later')
    for k in sorted(set(old) & set(new)):
        o, n = old[k], new[k]
        if o['d'] != n['d'] and min(o['d'], n['d']) <= lock:
            errs.append(f'{k}: start day changed {o["d"]} -> {n["d"]} on a day that has been played')
        if o['s'] != n['s']:
            errs.append(f'{k}: sport changed {o["s"]} -> {n["s"]}')
        floor = 80 if n['team'] else 150
        if n['n'] < floor and o['n'] >= floor:
            errs.append(f'{k}: {n["n"]} answers, below the {floor} minimum')
        if n['n'] < o['n'] * 0.9:
            errs.append(f'{k}: answers dropped {o["n"]} -> {n["n"]}')
    src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sources.json')))
    for k in added:
        e = src.get(k, src.get(k.split(':')[0], ''))
        if not e or e.startswith('hand'):
            errs.append(f'prompt added: {k} has no real source in build/sources.json (hand-written lists are not allowed)')
    grew = sum(1 for k in set(old) & set(new) if new[k]['n'] > old[k]['n'])
    print(f'{len(new)} prompts ({len(added)} new, from day {min((new[k]["d"] for k in added), default="-")}), {grew} gained answers, {len(errs)} problems')
    errs += broken_files(os.path.dirname(os.path.abspath(new_path)))
    hand = sorted(k for k, v in src.items() if v.startswith('hand'))
    if hand: print(f'  note: {len(hand)} prompts still use hand-written lists: {" ".join(hand)}')
    for e in errs:
        print('  ' + e)
    return 1 if errs else 0


def broken_files(data_dir):
    """Every data file must parse (the game fetches c_*.json / f_*.json lazily, so a bad one only breaks
    the day its prompt comes up), and no source file may keep merge-conflict markers."""
    errs = []
    for f in sorted(glob.glob(os.path.join(data_dir, '*.json'))):
        try:
            json.load(open(f))
        except ValueError as e:
            errs.append(f'{os.path.basename(f)}: not valid JSON ({e})')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in glob.glob(os.path.join(root, 'build', '*')) + [os.path.join(root, 'site', 'index.html')]:
        if os.path.isfile(f) and re.search(r'^(<{7} |>{7} )', open(f, errors='ignore').read(), re.M):
            errs.append(f'{os.path.relpath(f, root)}: merge-conflict markers')
    return errs


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
