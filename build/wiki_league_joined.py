"""First season of each current NBA / WNBA franchise in its league, from the team tables in Wikipedia's
"National Basketball Association" and "Women's National Basketball Association" articles -> data/league_joined.json.
NBA uses the "Joined" column (ABA years don't count, as on NBA.com). Used for the date range in team x position prompts."""
import json, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'scorillion-build/1.0 (https://scorillion.io)'
def raw(t): return subprocess.run(['curl', '-s', '-A', UA, f'https://en.wikipedia.org/w/index.php?title={t}&action=raw'], capture_output=True, text=True).stdout
out = {}
for lg, title in (('nba', 'National_Basketball_Association'), ('wnba', "Women's_National_Basketball_Association")):
    txt = raw(title); teams = {}
    for row in txt.split('\n|-'):
        m = re.search(r'!\s*scope="row"\s*\|\s*\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', row)
        if not m: continue
        ys = re.findall(r'\|\s*(?:align=center\||colspan="2"[^|]*\|)?\s*(\d{4})\*?\s*$', row, re.M)
        if ys: teams[(m.group(2) or m.group(1)).strip()] = int(ys[-1])
    out[lg] = teams
    print(lg, len(teams), teams)
json.dump(out, open(os.path.join(ROOT, 'data', 'league_joined.json'), 'w'), ensure_ascii=False, indent=1)
