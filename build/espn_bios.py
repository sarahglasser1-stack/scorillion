"""ESPN athlete bios (birthplace + awards) for sport-game questions (Sarah, Dec 18 7:12 PM: born in a state/country for every
sport, missing awards). site.api.espn.com/apis/common/v3/sports/<sp>/<lg>/athletes/<id> (displayBirthPlace) and .../bio (awards).
Usage: python3 build/espn_bios.py fetch nfl IDS_FILE OUT.jsonl   (resumable; one JSON line per id)
       python3 build/espn_bios.py merge nfl OUT.jsonl  -> data/espn_bios_nfl.json"""
import json, os, sys, time, urllib.request, urllib.error, concurrent.futures as cf, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = dict(nfl='football/nfl', nba='basketball/nba', wnba='basketball/wnba', nhl='hockey/nhl', mlb='baseball/mlb')
def g(u):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(u, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 + 3 * k)
        except Exception: time.sleep(2 + 3 * k)
    return None
def one(lg, i):
    b = 'https://site.api.espn.com/apis/common/v3/sports/' + PATH[lg] + '/athletes/' + i
    a = g(b); bio = g(b + '/bio')
    if a is None or bio is None: return None
    a = a.get('athlete', {}) or {}
    return dict(id=i, name=a.get('displayName'), born=a.get('displayBirthPlace'), dob=a.get('displayDOB'),
                awards=[[w.get('name'), w.get('seasons')] for w in (bio.get('awards') or [])],
                teams=[[t.get('displayName'), t.get('seasons')] for t in (bio.get('teamHistory') or [])])
if __name__ == '__main__':
    mode, lg = sys.argv[1], sys.argv[2]
    if mode == 'fetch':
        ids = [l.strip() for l in open(sys.argv[3]) if l.strip()]; out = sys.argv[4]
        done = set()
        if os.path.exists(out):
            for l in open(out):
                try: done.add(json.loads(l)['id'])
                except Exception: pass
        todo = [i for i in ids if i not in done]; lock = threading.Lock(); fh = open(out, 'a'); n = [0]
        def job(i):
            r = one(lg, i)
            if r is None: return
            with lock:
                fh.write(json.dumps(r, ensure_ascii=False) + '\n'); n[0] += 1
                if n[0] % 500 == 0: fh.flush(); print(n[0], len(todo), flush=True)
        with cf.ThreadPoolExecutor(16) as ex: list(ex.map(job, todo))
        fh.close(); print('done', n[0], 'of', len(todo))
    else:
        rows = {}
        for l in open(sys.argv[3]):
            r = json.loads(l); rows[r['id']] = r
        json.dump(rows, open(os.path.join(ROOT, 'data', f'espn_bios_{lg}.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
        print(len(rows))
