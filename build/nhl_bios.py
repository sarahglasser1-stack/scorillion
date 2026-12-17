"""Bio for every NHL player in data/nhl_all.txt (NHL web API: api-web.nhle.com/v1/player/{id}/landing): name, position,
listed height/weight, birthplace (city, state/province, country), shoots/catches, draft. Feeds build/sport_bios.py
(Sarah, Dec 17: the same name / size / birthplace / position questions for every sport).
Writes data/nhl_bios.json {id: [name, first, last, pos, height_in, weight, city, state_prov, country, shoots, draft_year, draft_round, draft_overall]}.
Usage: python3 build/nhl_bios.py [cache dir]"""
import json, os, sys, concurrent.futures as cf, requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nhl_bios'
os.makedirs(CACHE, exist_ok=True)
S = requests.Session(); H = {'User-Agent': 'Mozilla/5.0'}
ids = [l.split('|')[0] for l in open(os.path.join(ROOT, 'data', 'nhl_all.txt')) if l.strip()]
def one(i):
    f = os.path.join(CACHE, i + '.json')
    if not os.path.exists(f):
        for _ in range(4):
            try:
                r = S.get(f'https://api-web.nhle.com/v1/player/{i}/landing', headers=H, timeout=60)
                if r.status_code == 200: open(f, 'w').write(r.text); break
            except Exception: pass
        else: return None
    d = json.load(open(f)); g = lambda k: (d.get(k) or {}).get('default') if isinstance(d.get(k), dict) else d.get(k)
    dd = d.get('draftDetails') or {}
    return i, [f"{g('firstName')} {g('lastName')}", g('firstName'), g('lastName'), d.get('position'), d.get('heightInInches'), d.get('weightInPounds'),
               g('birthCity'), g('birthStateProvince'), d.get('birthCountry'), d.get('shootsCatches'), dd.get('year'), dd.get('round'), dd.get('overallPick')]
with cf.ThreadPoolExecutor(8) as ex: out = dict(x for x in ex.map(one, ids) if x)
json.dump(out, open(os.path.join(ROOT, 'data', 'nhl_bios.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'of', len(ids))
