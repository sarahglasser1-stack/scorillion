"""Safety check for a data refresh: python3 build/check.py OLD_INDEX NEW_INDEX

Exits non-zero (and prints why) when the new site/data/index.json would
break the live game:
  - the set of prompts changed (slateFor() replays every day since launch from
    the prompt list, so adding or removing a prompt reshuffles every slate);
  - a prompt changed sport (breaks the no-back-to-back-sports rule history);
  - a prompt fell below its answer minimum (150, or 80 for team prompts),
    unless it was already below before the refresh;
  - a prompt lost more than 10% of its answers.
"""
import json, re, sys


def prompts(path):
    d = json.load(open(path))
    out = {}
    for c in d['cats']:
        out[c['id']] = dict(n=c.get('n', 0), s=c.get('s', 'mixed'), team=False)
    for f in d['fams']:
        team = bool(re.search(r'(_team|draftteam)$', f['fam']))
        for v in f['v']:
            out[f['fam'] + ':' + v[0]] = dict(n=v[1], s=f.get('s', 'mixed'), team=team)
    return out


def main(old_path, new_path):
    old, new = prompts(old_path), prompts(new_path)
    errs = []
    for k in sorted(set(old) - set(new)):
        errs.append(f'prompt removed: {k}')
    for k in sorted(set(new) - set(old)):
        errs.append(f'prompt added: {k}')
    for k in sorted(set(old) & set(new)):
        o, n = old[k], new[k]
        if o['s'] != n['s']:
            errs.append(f'{k}: sport changed {o["s"]} -> {n["s"]}')
        floor = 80 if n['team'] else 150
        if n['n'] < floor and o['n'] >= floor:
            errs.append(f'{k}: {n["n"]} answers, below the {floor} minimum')
        if n['n'] < o['n'] * 0.9:
            errs.append(f'{k}: answers dropped {o["n"]} -> {n["n"]}')
    grew = sum(1 for k in set(old) & set(new) if new[k]['n'] > old[k]['n'])
    print(f'{len(new)} prompts, {grew} gained answers, {len(errs)} problems')
    for e in errs:
        print('  ' + e)
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
