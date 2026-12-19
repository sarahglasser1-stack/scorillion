"""More facts for PLAY WOMEN'S (Sarah, Dec 18: position, family in another sport, state, college).
Source: Wikidata (wbgetentities API, by English Wikipedia title), matched to the same titles the women's lists use
(data/womens_wiki.json + data/womens_wiki2.json), so every answer is already on one of our sourced women's lists.
Writes data/womens_wikidata.json:
  people: {title: {pos: [labels], st: [US states of birth], edu: [schools], fam: [[relation, title, [sports]]]}}
  (fam = a relative with an English Wikipedia page; sports = the relative's sport (P641) or occupations (P106))
Rerun each offseason:  python3 build/wikidata_womens.py"""
import json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
H = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
OUT = D + 'womens_wikidata.json'
API = 'https://www.wikidata.org/w/api.php?format=json&action=wbgetentities&'

CACHE = os.environ.get('WD_CACHE')   # optional resume cache (a path outside the repo): reruns skip answered calls
_c = json.load(open(CACHE)) if CACHE and os.path.exists(CACHE) else {}
_n = [0]
GAVE = []
KEEP = {'P413', 'P69', 'P19', 'P31', 'P131', 'P641', 'P106', 'P3373', 'P22', 'P25', 'P26', 'P40', 'P1038'}
def slim(es):   # keep only the claims this script reads (ids), labels and the English sitelink
    out = {}
    for q, e in es.items():
        cl = {p: [{'mainsnak': {'datavalue': {'value': {'id': c['mainsnak']['datavalue']['value']['id']}}}} for c in v
                  if isinstance(c['mainsnak'].get('datavalue', {}).get('value'), dict) and 'id' in c['mainsnak']['datavalue']['value']]
              for p, v in e.get('claims', {}).items() if p in KEEP}
        out[q] = {'claims': cl, 'labels': e.get('labels', {}), 'sitelinks': e.get('sitelinks', {})}
    return out
def get(q, tries=6):
    if q in _c: return _c[q]
    for i in range(tries):
        try:
            time.sleep(1.0); r = slim(json.load(urllib.request.urlopen(urllib.request.Request(API + q, headers=H), timeout=90)).get('entities', {}))
            if CACHE:
                _c[q] = r; _n[0] += 1
                if _n[0] % 10 == 0: json.dump(_c, open(CACHE, 'w'))
            return r
        except Exception as e:
            print('  retry', i, str(e)[:60], file=sys.stderr); time.sleep(10 * (i + 1))
    print('  GAVE UP', q[:120], file=sys.stderr); GAVE.append(q); return {}

def ids(e, p): return [c['mainsnak']['datavalue']['value']['id'] for c in e.get('claims', {}).get(p, []) if 'datavalue' in c['mainsnak']]
def chunks(xs, n): return [xs[i:i + n] for i in range(0, len(xs), n)]

W = json.load(open(D + 'womens_wiki.json'))
T = set()
for k, ts in W['cats'].items(): T |= set(ts)
for n, r in W['wnba'].items(): T.add(r.get('t', n))
for g, rows in W['oly'].items():
    for r in rows: T.add(r[4])
W2 = json.load(open(D + 'womens_wiki2.json'))
for k in ('coach', 'wbb_aa'): T |= set(W2['cats'].get(k, []))
T = sorted(T)
if len(sys.argv) > 1: T = T[:int(sys.argv[1])]
print(len(T), 'titles')

# 1. the athletes
ent = {}
def fetch_people(ts):
    return get('sites=enwiki&props=claims|sitelinks&sitefilter=enwiki&titles=' + urllib.parse.quote('|'.join(ts)))
with ThreadPoolExecutor(1) as ex:
    for i, es in enumerate(ex.map(fetch_people, chunks(T, 50))):
        for q, e in es.items():
            if 'sitelinks' in e and 'enwiki' in e['sitelinks']: ent[q] = e
        if i % 20 == 0: print(i * 50, len(ent), file=sys.stderr)
REL = {'P3373': 'sibling', 'P22': 'father', 'P25': 'mother', 'P26': 'spouse', 'P40': 'child', 'P1038': 'relative'}

# 2. everything they point at: positions, schools, birthplaces, relatives
need = set()
for e in ent.values():
    for p in ('P413', 'P69', 'P19', *REL): need |= set(ids(e, p))
other = {}
def fetch_ids(xs): return get('props=labels|claims|sitelinks&languages=en&sitefilter=enwiki&ids=' + '|'.join(xs))
with ThreadPoolExecutor(1) as ex:
    for es in ex.map(fetch_ids, chunks(sorted(need), 50)): other.update(es)
print('linked items', len(other), file=sys.stderr)

# 3. birthplace -> US state: climb "located in" (P131) until an item that is a US state (Q35657)
STATE = 'Q35657'
def label(q, src=None): e = (src or other).get(q) or {}; return e.get('labels', {}).get('en', {}).get('value')
up = dict(other)
for _ in range(6):
    more = {p for q in list(up) for p in ids(up[q], 'P131') if p not in up}
    if not more: break
    with ThreadPoolExecutor(1) as ex:
        for es in ex.map(fetch_ids, chunks(sorted(more), 50)): up.update(es)
def us_state(q, seen=()):
    e = up.get(q)
    if not e or q in seen: return None
    if STATE in ids(e, 'P31'): return label(q, up)
    for p in ids(e, 'P131'):
        s = us_state(p, seen + (q,))
        if s: return s
    return None

# 4. sports of each relative (P641 sport, or P106 occupations)
jobs = {j for e in other.values() for j in ids(e, 'P641') + ids(e, 'P106')}
jl = dict(up)
with ThreadPoolExecutor(1) as ex:
    for es in ex.map(fetch_ids, chunks(sorted(jobs - set(up)), 50)): jl.update(es)

people = {}
for q, e in ent.items():
    t = e['sitelinks']['enwiki']['title']
    r = {'pos': [label(x) for x in ids(e, 'P413') if label(x)], 'edu': [label(x) for x in ids(e, 'P69') if label(x)],
         'st': sorted({s for x in ids(e, 'P19') for s in [us_state(x)] if s}), 'fam': []}
    for p, rel in REL.items():
        for x in ids(e, p):
            o = other.get(x) or {}
            rt = o.get('sitelinks', {}).get('enwiki', {}).get('title')
            if not rt: continue
            sp = sorted({label(j, jl) for j in ids(o, 'P641') + ids(o, 'P106') if label(j, jl)})
            r['fam'].append([rel, rt, sp])
    people[t] = r
CACHE and json.dump(_c, open(CACHE, 'w'))
json.dump({'done': not GAVE, 'people': people}, open(OUT, 'w'), ensure_ascii=False, indent=0)
print(len(people), 'people ->', OUT, '| calls that gave up (rerun to fill):', len(GAVE))
