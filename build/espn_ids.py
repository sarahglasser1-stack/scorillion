"""Find ESPN athlete ids by name (site.api.espn.com/apis/search/v2) for leagues whose all-time lists have no ESPN ids (NBA, WNBA).
Usage: python3 build/espn_ids.py nba NAMES_FILE OUT.tsv   (resumable). Only an exact name match in that league counts."""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.parse, concurrent.futures as cf, threading
def key(s): return re.sub(r'(jr|sr|ii|iii|iv)$', '', re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', re.sub(r',?\s+(Jr\.?|Sr\.?|II|III|IV)$', '', s or '')).encode('ascii', 'ignore').decode().lower()))
def g(u):
    for k in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={'Accept-Encoding': 'identity'}), timeout=30); return json.load(r)
        except Exception: time.sleep(2 + 3 * k)
    return None
lg, src, out = sys.argv[1:4]
OK = dict(nba=('nba', 'nba-development'), wnba=('wnba',))
names = [l.strip() for l in open(src) if l.strip()]
done = set(l.split('\t')[0] for l in open(out)) if os.path.exists(out) else set()
fh = open(out, 'a'); lock = threading.Lock()
def job(line):
    al = line.split('|'); n = al[0]; keys = {key(a) for a in al}
    hit = []
    for qn in al[:3]:
      d = g('https://site.api.espn.com/apis/search/v2?' + urllib.parse.urlencode(dict(query=qn, limit=25, type='player')))
      if d is None: return
      for r in d.get('results', []):
          for c in r.get('contents', []):
            if c.get('defaultLeagueSlug') in OK.get(lg, (lg,)) and key(c.get('displayName')) in keys:
                hit.append(c.get('uid', '').split('~a:')[-1])
      if hit: break
    with lock: fh.write(n + '\t' + ','.join(dict.fromkeys(hit)) + '\n'); fh.flush()
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(job, [n for n in names if n.split('|')[0] not in done]))
print('done')
