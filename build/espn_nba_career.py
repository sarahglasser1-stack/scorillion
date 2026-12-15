"""Career regular-season points per game for every player on a current NBA roster, from ESPN's athlete stats API
-> data/nba_career_ppg.json {name: ppg} (Dec 14, Sarah: wire every missing source in).
NBA.com's player index (nba.json 'pi', which feeds h_ppg10/h_ppg15/h_ppg20 and tiers) shows the CURRENT season's average
for active players, not the career one (Dec 10: Klay Thompson, Chris Paul, Kevin Love missing; Ty Jerome in). build.py
uses these career numbers for active players. Rerun with the weekly refresh: python3 build/espn_nba_career.py"""
import json, os, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = 'https://site.api.espn.com/apis'
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'scorillion-build/1.0'}), timeout=30))
        except Exception: time.sleep(3 * (i + 1))
    return None
teams = get(B + '/site/v2/sports/basketball/nba/teams')['sports'][0]['leagues'][0]['teams']
out = {}
for t in teams:
    r = get(f"{B}/site/v2/sports/basketball/nba/teams/{t['team']['id']}/roster") or {}
    for a in r.get('athletes', []):
        s = get(f"{B}/common/v3/sports/basketball/nba/athletes/{a['id']}/stats")
        if not s: continue
        for c in s.get('categories', []):
            if c.get('name') == 'averages' and 'PTS' in c.get('labels', []):
                try: out[a['fullName']] = float(c['totals'][c['labels'].index('PTS')])
                except (ValueError, IndexError): pass
    print(t['team']['displayName'], len(out), flush=True)
json.dump(dict(sorted(out.items())), open(os.path.join(ROOT, 'data', 'nba_career_ppg.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'players')
