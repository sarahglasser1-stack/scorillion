"""Every MLB player's bio from the MLB Stats API (statsapi.mlb.com, the source behind mlb.com player pages), Dec 17 (Sarah:
height, weight, birthplace, first/last name, seasons played for PLAY MLB). One call per season, 1876-2026:
/api/v1/sports/1/players?season=Y. Writes data/mlb_bios.json {id: [name, first, last, height_in, weight, birth_state,
birth_country, debut, last_played, [seasons], position]}. Only players with an MLB debut (so never-called-up roster
names are left out); a season counts only between the player's debut and last game.
Usage: python3 build/mlb_bios.py [first_year] (re-pulls from first_year on; default: all)"""
import json, os, sys, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mlb_bios.json')
first = int(sys.argv[1]) if len(sys.argv) > 1 else 1876
old = json.load(open(OUT)) if os.path.exists(OUT) and first > 1876 else {}
def get(y):
    for t in range(4):
        try:
            with urllib.request.urlopen(f'https://statsapi.mlb.com/api/v1/sports/1/players?season={y}', timeout=60) as r: return json.load(r)['people']
        except Exception as e:
            time.sleep(2 * (t + 1))
    raise SystemExit(f'season {y}: statsapi unreachable')
def inches(h):
    try: f, i = h.replace('"', '').split("'"); return int(f) * 12 + int(i.strip() or 0)
    except Exception: return None
out = {k: v for k, v in old.items()}
if first > 1876:
    for v in out.values(): v[9] = [y for y in v[9] if y < first]
for y in range(first, 2027):
    for p in get(y):
        deb, last = p.get('mlbDebutDate'), p.get('lastPlayedDate')
        if not deb or int(deb[:4]) > y or (last and int(last[:4]) < y): continue
        k = str(p['id'])
        if k not in out:
            out[k] = [p.get('fullName'), p.get('useName') or p.get('firstName'), p.get('useLastName') or p.get('lastName'), inches(p.get('height') or ''),
                      p.get('weight'), p.get('birthStateProvince'), p.get('birthCountry'), deb, last, [], (p.get('primaryPosition') or {}).get('abbreviation')]
        if y not in out[k][9]: out[k][9].append(y)
    print(y, len(out), end='\r')
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print('\n', len(out), 'players')
