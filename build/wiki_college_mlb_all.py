"""Every NCAA Division I baseball program (Wikipedia "List of NCAA Division I baseball programs": school, nickname, state,
conference) and each one's "<School> <Nickname> baseball players" category, for the MLB college state / region /
conference questions (Sarah, Dec 17). -> data/college_wiki_mlb_all.json {school: {nick, state, conf, titles}}.
Conference = 2026-27 membership (the list's current conference). Rerun each offseason."""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get, page
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = get('https://en.wikipedia.org/wiki/List_of_NCAA_Division_I_baseball_programs')
t = h[h.find('<table class="wikitable sortable'):]; t = t[:t.find('</table>')]
clean = lambda c: re.sub(r'\[\d+\]', '', re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(c)))).strip()
out = {}
for r in re.findall(r'<tr[^>]*>(.*?)</tr>', t, re.S):
    raw = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
    if len(raw) < 5: continue
    cells = [clean(c) for c in raw]
    school, nick, state, conf = cells[0], cells[1], cells[2], cells[4]
    m = re.search(r'title="([^"]+)"', raw[1])                  # the nickname links to "<Team> baseball", e.g. "Binghamton Bearcats baseball"
    team = html.unescape(m.group(1)).replace(' baseball', '').strip() if m else ''
    short = re.sub(r'\s+' + re.escape(nick) + r'$', '', team) if team.endswith(nick) else re.sub(r'\s*\(.*', '', school)
    p = page(team + ' baseball players')[0] if team else None
    out[short] = dict(nick=nick, state=state, conf=conf, team=team, school=school, titles=p or [])
    print(short, '|', team, state, conf, len(p or []), flush=True)
json.dump(out, open(os.path.join(ROOT, 'data', 'college_wiki_mlb_all.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'programs,', sum(1 for v in out.values() if v['titles']), 'with a player category')
