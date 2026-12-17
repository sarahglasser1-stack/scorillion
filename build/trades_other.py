"""Trade logs for NBA, WNBA, NHL and MLB -> data/trades_<league>.json (Sarah, Dec 17: "do the same for other sports",
after Josh Downs missed the NFL traded question; NFL itself is build/nfl_trades_recent.py + nflverse trades.csv).
  NBA:  Wikipedia "List of <season> NBA season transactions", Trades section (every season Wikipedia has a page for)
  WNBA: Wikipedia "List of <year> WNBA season transactions", Trades section
  NHL:  Wikipedia "<season> NHL transactions", Trades section
  MLB:  MLB Stats API transactions (statsapi.mlb.com, typeCode TR), 2009 onwards (earlier years are nearly empty there)
  EPL:  Wikipedia "List of English football transfers summer/winter", moves with a fee (Sarah, Dec 17: soccer transfer question)
Every player linked/named on either side of a trade counts. build.py keeps only names that match its league's player
list (people who played in a game), so draft picks, coaches and never-played prospects drop out there.
Output: {"seasons": [first, last], "players": {name: [seasons]}}. Rerun weekly: python3 build/trades_other.py [nba nhl ...]"""
import datetime, html, json, os, re, sys, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'scorillion-build/1.0'}
NOW = datetime.date.today().year
SKIP = re.compile(r'NBA|WNBA|NHL|draft|Draft|season|League|Cup|Trophy|Award|[Ff]ree agen|(^|\s)(The )?[A-Z][a-z]+ (Wings|Liberty|Sky|Sun|Storm|Mercury|Lynx|Fever|Aces|Dream|Mystics|Sparks|Valkyries|Tempo|Fire)$')


def export(titles, step=40):
    out = {}
    for i in range(0, len(titles), step):
        data = urllib.parse.urlencode({'pages': '\n'.join(titles[i:i + step]), 'curonly': '1'}).encode()
        x = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?title=Special:Export', data=data, headers=UA), timeout=180).read().decode()
        for p in x.split('<page>')[1:]:
            out[re.search('<title>(.*?)</title>', p).group(1)] = html.unescape(p)
    return out


def trades_section(p):
    m = re.search(r'\n(==+) ?Trades ?\1', p)
    if not m: return ''
    s = p[m.end():]
    end = re.search(r'\n={2,%d}[^=]' % len(m.group(1)), s)
    s = s[:end.start()] if end else s
    return re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', s, flags=re.S)


def wiki(league, title, years):
    pages = export([title(y) for y in years])
    players = {}
    for y in years:
        p = pages.get(title(y), '')
        if '#REDIRECT' in p[:5000]: continue
        for a, b in re.findall(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', trades_section(p)):
            if SKIP.search(a) or ':' in a: continue
            n = re.sub(r'\s*\(.*?\)$', '', (b or a)).strip()
            if len(n.split()) < 2: continue
            players.setdefault(n, [])
            if y not in players[n]: players[n].append(y)
    return players


def mlb():
    players = {}
    for y in range(2009, NOW + 1):
        u = f'https://statsapi.mlb.com/api/v1/transactions?startDate={y}-01-01&endDate={y}-12-31'
        for t in json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180)).get('transactions', []):
            if t.get('typeCode') != 'TR' or not t.get('person', {}).get('fullName'): continue
            n = t['person']['fullName']
            players.setdefault(n, [])
            if y not in players[n]: players[n].append(y)
    return players


def epl():
    """Wikipedia "List of English football transfers summer <y>" / "winter <y>–<yy>": rows with a fee
    (an amount or "Undisclosed"); loans, frees, releases and trials don't count. Season = the summer's year."""
    titles = {}
    for y in range(2000, NOW + 1):
        titles[f'List of English football transfers summer {y}'] = y
        titles[f'List of English football transfers winter {y}–{str(y + 1)[2:]}'] = y
    pages = export(list(titles), 4)
    players = {}
    for t, y in titles.items():
        p = pages.get(t, '')
        if not p or '#REDIRECT' in p[:5000]: continue
        p = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', p, flags=re.S)
        for row in re.split(r'\n\|-', p):
            m = (re.search(r'\{\{sortname\|([^|}]+)\|([^|}]*)', row, re.I) or re.search(r'\{\{#invoke:sort\|name\|([^|}]+)\|([^|}]*)', row, re.I)
                 or re.search(r'\{\{(?:#invoke:)?sort\|(?:sort\|)?[^|{}]+\|[^\n]*?\[\[(?:[^\]|]+\|)?([^\]|]+)\]\]()', row, re.I))
            if not m: continue
            fee = re.split(r'\|\||\n\|', row)[-1]
            fee = re.sub(r'\{\{ntsh\|[^}]*\}\}|\{\{efn[^}]*\}\}|\[\[[^\]]*\]\]|<[^>]+>', '', fee, flags=re.I).strip().lower()
            if not fee or re.search(r'loan|free|releas|trial|end of|retire|undisclosed loan', fee): continue
            if not re.search(r'£|€|\$|undisclosed|compensation|\d', fee): continue
            n = (m.group(1) + ' ' + m.group(2)).strip()
            players.setdefault(n, [])
            if y not in players[n]: players[n].append(y)
    return players


def season(y): return f'{y}–{str(y + 1)[2:]}' if y != 1999 else '1999–2000'


JOBS = {
    'nba': lambda: wiki('nba', lambda y: f'List of {season(y)} NBA season transactions', range(1946, NOW + 1)),
    'wnba': lambda: wiki('wnba', lambda y: f'List of {y} WNBA season transactions', range(1997, NOW + 1)),
    'nhl': lambda: wiki('nhl', lambda y: f'{season(y)} NHL transactions', range(1917, NOW + 1)),
    'mlb': mlb,
    'epl': epl,
}
for lg in (sys.argv[1:] or JOBS):
    pl = JOBS[lg]()
    ys = sorted({y for v in pl.values() for y in v})
    json.dump({'seasons': [ys[0], ys[-1]] if ys else [], 'players': pl},
              open(os.path.join(ROOT, 'data', f'trades_{lg}.json'), 'w'), ensure_ascii=False, indent=0)
    print(lg, len(pl), 'players,', len(ys), 'seasons', ys[:3], '...', ys[-2:])
