"""Every player on a major-league roster, 1871 to this season, from Retrosheet (Chadwick Bureau's GitHub copy).
A second baseball source next to Lahman (1871-2020) and the MLB Stats API, so no season or league is missing.
Sarah, Dec 18: "find multiple [databases] to cross reference" (Lahman's copy stops at 2020; Negro Leagues Hall of
Famers like Biz Mackey and Leon Day were missing from "anyone who played in MLB").

Leagues kept: the ones MLB counts as major (NL, AL, AA, UA, PL, FL, NA 1871-75) plus the seven Negro Leagues MLB
recognized in 2020 (1920-1948: NNL I, ECL, ANL, EWL, NSL, NNL II, NAL). Pre-1920 Black baseball, exhibition All-Star
teams and the 1950s Negro American League are left out. Players with no first name on file (" Stewart") are skipped.

Writes data/retro_players.json {retroID: [first last, nickname last, first year, last year, hof 0/1, [teams]]}.
Retrosheet ids are Lahman's People.retroID and the Chadwick register's key_retro, so build.py joins on them.
Run (about 3 minutes; sparse git clone, nothing else is downloaded):
  python3 build/retrosheet_players.py [existing clone dir]"""
import csv, glob, json, os, subprocess, sys, tempfile
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
MAJOR = {'NL', 'AL', 'AA', 'UA', 'PL', 'FL', 'NA'}
NEGRO = {'NN1', 'ECL', 'ANL', 'EW', 'NSL', 'NN2', 'NAL', 'NNL'}

def clone():
    d = tempfile.mkdtemp() + '/r'
    run = lambda *a, **k: subprocess.run(a, check=True, **k)
    run('git', 'clone', '-q', '--filter=blob:none', '--no-checkout', '--depth', '1', 'https://github.com/chadwickbureau/retrosheet', d)
    run('git', '-C', d, 'sparse-checkout', 'init', '--no-cone')
    open(d + '/.git/info/sparse-checkout', 'w').write('/reference/\n/seasons/*/*.ROS\n')
    run('git', '-C', d, 'checkout', '-q', 'master')
    return d

R = sys.argv[1] if len(sys.argv) > 1 else clone()
lg = {r['TEAM']: set(r['LEAGUE'].split(';')) for r in csv.DictReader(open(R + '/reference/teams.csv', encoding='latin-1'))}
bio = {r['PLAYERID']: r for r in csv.DictReader(open(R + '/reference/biofile.csv', encoding='latin-1'))}
out = {}
for f in sorted(glob.glob(R + '/seasons/*/*.ROS')):
    y = int(f.split('/')[-2])
    for row in csv.reader(open(f, encoding='latin-1')):
        if len(row) < 6 or not row[2].strip() or row[2].startswith('?'): continue
        ls = lg.get(row[5], set())
        if not (ls & MAJOR or (1920 <= y <= 1948 and ls & NEGRO)): continue
        b = bio.get(row[0], {})
        first = f"{row[2]} {row[1]}".strip()
        nick = f"{b.get('NICKNAME', '').strip()} {b.get('LAST', row[1]).strip()}".strip() if b.get('NICKNAME', '').strip() else ''
        o = out.setdefault(row[0], [first, nick if nick != first else '', y, y, 1 if b.get('HOF', '').strip() else 0, []])
        o[2], o[3] = min(o[2], y), max(o[3], y)
        if row[5] not in o[5]: o[5].append(row[5])
json.dump(out, open(os.path.join(D, 'retro_players.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
ys = [v[3] for v in out.values()]
print(len(out), 'players', min(v[2] for v in out.values()), '-', max(ys))
