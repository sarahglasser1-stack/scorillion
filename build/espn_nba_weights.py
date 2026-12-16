"""Current NBA rosters' listed weights from ESPN (site.api.espn.com team rosters) -> data/nba_weights_espn.json.
Sarah, Dec 16: "current NBA player listed at 250 pounds or more" (NBA.com's historical weights aren't reachable from the build).
Run: python3 build/espn_nba_weights.py (refresh.py can call it weekly)."""
import json, os, urllib.request
D = os.path.join(os.path.dirname(__file__), '..', 'data') + '/'
H = {'User-Agent': 'Mozilla/5.0'}
def main():
    out = {}
    for t in range(1, 31):
        url = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{t}/roster'
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30))
        for a in d.get('athletes', []):
            if a.get('weight'): out[a['displayName']] = int(a['weight'])
    if len(out) < 400: raise SystemExit(f'only {len(out)} players, keeping the old file')
    json.dump(dict(sorted(out.items())), open(D + 'nba_weights_espn.json', 'w'), ensure_ascii=False, indent=0)
    print('wrote', len(out), 'players')
if __name__ == '__main__': main()
