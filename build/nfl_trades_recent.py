"""Recent NFL trades -> data/nfl_trades_recent.json (Sarah, Dec 17: Josh Downs, traded Colts -> Chiefs on Nov 10, 2026,
missed "Name an NFL player who has been traded").
n_trade comes from nflverse nfldata trades.csv, which stopped updating in April 2026, so every trade after the draft
(the whole 2026 trade deadline) was missing. Two more sources fill the gap:
  1. Wikipedia "<year> NFL season", section "Trades" (notable trades: players on both sides, 4th-round pick or better,
     or a Pro Bowler), for the current and previous season. Every linked player in a trade line counts.
  2. ESPN's league transactions feed (site.api.espn.com .../nfl/transactions), every page of the current season:
     each sentence that mentions a trade; the players named in that sentence count.
more.py adds these names to n_trade when they match an nflverse player who played (data/nfl_players.csv).
Rerun weekly or before n_trade is reused: python3 build/nfl_trades_recent.py"""
import html, json, os, re, sys, urllib.parse, urllib.request, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'scorillion-build/1.0'}
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else (datetime.date.today().year if datetime.date.today().month >= 3 else datetime.date.today().year - 1)
POS = r'(?:QB|RB|WR|TE|OT|OL|T|G|C|DT|DE|DL|NT|EDGE|LB|ILB|OLB|CB|S|DB|K|P|LS|FB)'


def wiki_trades(year):
    data = urllib.parse.urlencode({'pages': f'{year} NFL season', 'curonly': '1'}).encode()
    req = urllib.request.Request('https://en.wikipedia.org/w/index.php?title=Special:Export', data=data, headers=UA)
    x = html.unescape(urllib.request.urlopen(req, timeout=60).read().decode())
    i = x.find('=== Trades ===')
    if i < 0: return []
    sec = x[i + 14:]
    sec = sec[:re.search(r'\n==', sec).start()] if re.search(r'\n==', sec) else sec
    sec = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', sec, flags=re.S)
    out = []
    for line in sec.splitlines():
        if not line.startswith('*'): continue
        date = re.match(r'\*\s*([A-Z][a-z]+ \d+)', line)
        for a, b in re.findall(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', line):
            if re.search(r'NFL|Draft|Super Bowl|season', a): continue
            out.append({'name': (b or a).strip(), 'date': f"{year} {date.group(1)}" if date else str(year), 'src': f'Wikipedia {year} NFL season'})
    return out


def espn_trades():
    out, page = [], 1
    while True:
        u = f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/transactions?limit=100&page={page}'
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
        for t in d.get('transactions', []):
            for sent in re.split(r'(?<=[a-z0-9)])\.\s+', t.get('description', '')):
                if not re.search(r'\btrad', sent, re.I): continue
                for m in re.findall(POS + r"\s+((?:[A-Z][\w.'-]*\s?){2,4}?)(?=\s(?:and|to|from|in|for|with)\b|[.,;]|$)", sent):
                    out.append({'name': m.strip().rstrip('.'), 'date': t['date'][:10], 'src': 'ESPN transactions'})
        if page >= d.get('pageCount', 1) or not d.get('transactions'): break
        page += 1
    return out


rows = wiki_trades(YEAR) + wiki_trades(YEAR - 1) + espn_trades()
seen, res = set(), []
for r in rows:
    if r['name'].lower() in seen: continue
    seen.add(r['name'].lower()); res.append(r)
json.dump(res, open(os.path.join(ROOT, 'data', 'nfl_trades_recent.json'), 'w'), indent=0, ensure_ascii=False)
print(len(res), 'traded players from Wikipedia + ESPN')
