"""Every NBA team-season Wikipedia article (raw wikitext) -> data/nba_season_rosters.json: per team-season, the roster template
(player2: number, name) plus every player in the season's player-statistics table (so mid-season trades count).
Sources: "List of <franchise> seasons" (links to each season article), en.wikipedia.org/w/index.php?action=raw.
Used for teammate questions ("played with LeBron") and jersey numbers per team (Sarah, Dec 18).
Usage: python3 build/nba_season_pages.py CACHE_DIR"""
import json, os, re, sys, time, urllib.request, urllib.parse, concurrent.futures as cf
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = sys.argv[1]; os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
def raw(t):
    f = os.path.join(CACHE, re.sub(r'[^\w.-]', '_', t) + '.txt')
    if os.path.exists(f): return open(f).read()
    for k in range(8):
        try:
            r = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title=t, action='raw', redirect='yes')), headers=UA), timeout=40).read().decode()
            m = re.match(r'#REDIRECT\s*\[\[([^\]|#]+)', r, re.I)
            if m: r = raw(m.group(1).strip())
            open(f, 'w').write(r); return r
        except urllib.error.HTTPError as e:
            if e.code == 404: open(f, 'w').write(''); return ''
            time.sleep(3 + 5 * k)
        except Exception: time.sleep(3 + 5 * k)
    return ''
FR = ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls', 'Cleveland Cavaliers', 'Dallas Mavericks', 'Denver Nuggets',
      'Detroit Pistons', 'Golden State Warriors', 'Houston Rockets', 'Indiana Pacers', 'Los Angeles Clippers', 'Los Angeles Lakers', 'Memphis Grizzlies', 'Miami Heat',
      'Milwaukee Bucks', 'Minnesota Timberwolves', 'New Orleans Pelicans', 'New York Knicks', 'Oklahoma City Thunder', 'Orlando Magic', 'Philadelphia 76ers',
      'Phoenix Suns', 'Portland Trail Blazers', 'Sacramento Kings', 'San Antonio Spurs', 'Toronto Raptors', 'Utah Jazz', 'Washington Wizards']
import unicodedata
def key(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
ALLK = {key(e[0]) for e in json.load(open(os.path.join(ROOT, 'site', 'data', 'c_nba_all.json')))} | {key(a) for e in json.load(open(os.path.join(ROOT, 'site', 'data', 'c_nba_all.json'))) for a in e[2:] if isinstance(a, str)}
seasons = []
for fr in FR:
    w = raw(f'List of {fr} seasons')
    ts = sorted(set(re.findall(r'\[\[((?:18|19|20)\d\d[–-]\d\d(?:\d\d)? [^\]|]+? season)(?:\|[^\]]*)?\]\]', w)))
    ts = [t for t in ts if 'NBA' not in t.split(' season')[0][8:] or 'Ice' in t] if False else [t for t in ts if not re.search(r'(NBA|BAA|ABA|NBL) season$', t)]
    seasons += [(fr, t) for t in ts]
print(len(seasons), 'season pages')
def name(f, l): return (f.strip() + ' ' + l.strip()).strip()
def parse(item):
    fr, t = item; w = raw(t)
    nums = {}
    for m in re.finditer(r'\{\{\s*player2\s*\|([^{}]*)\}\}', w):
        a = dict(re.findall(r'(\w+)\s*=\s*([^|]*)', m.group(1)))
        n = name(a.get('first', ''), a.get('last', '')); n = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', n)
        if n: nums[n] = a.get('num', '').strip()
    stats = set()
    i = w.lower().find('player statistics')
    if i < 0: i = w.lower().find('statistics')
    if i >= 0:
        mm = re.compile(r'\n==[^=]').search(w, w.find('\n', i) + 1); sec = w[i:mm.start() if mm else None]
        for m in re.finditer(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', sec):
            stats.add(re.sub(r'\s*\([^)]*\)$', '', (m.group(2) or m.group(1)).strip()))
            stats.add(re.sub(r'\s*\([^)]*\)$', '', m.group(1).strip()))
        for m in re.finditer(r'\{\{\s*sortname\s*\|\s*([^|{}]+)\|\s*([^|{}]+)', sec):
            stats.add(name(m.group(1), m.group(2)))
    yr = int(t[:4]) + 1
    return dict(team=fr, page=t, season=yr, nums=nums, players=sorted(set(nums) | {x for x in stats if key(x) in ALLK}))
with cf.ThreadPoolExecutor(4) as ex: out = list(ex.map(parse, seasons))
json.dump(out, open(os.path.join(ROOT, 'data', 'nba_season_rosters.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(out), sum(1 for o in out if o['players']), sum(len(o['players']) for o in out))
