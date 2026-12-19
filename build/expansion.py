"""Expansion-team questions (Sarah, Dec 18 night: "leagues or teams that were added in the 2000s"). Source: Wikipedia "Expansion team"
(every league's expansion list, raw wikitext). Teams that joined from a merger count as listed; announced future teams (after 2026) don't.
Main game only from day 78 (Feb 20), so earlier unlocked main days (and the Q1 swaps Sarah approved) don't reshuffle.
Usage: python3 build/expansion.py   (idempotent: x_exp_*)"""
import json, os, re, sys, hashlib, urllib.request, urllib.parse, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'site', 'data') + '/'
DAY = 21   # Sarah, Dec 18 8 PM: main game too, from Dec 25
w = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title='Expansion team', action='raw')),
                           headers={'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}), timeout=60).read().decode()
w = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->', '', w, flags=re.S)
BIG = ('Major League Baseball', 'National Basketball Association', 'National Football League', 'National Hockey League', 'Major League Soccer',
       "Women's National Basketball Association", "National Women's Soccer League")
lg, rows = None, []
for l in w.split('\n'):
    m = re.match(r'^===+\s*(.*?)\s*===+', l)
    if m: lg = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', m.group(1)).strip(); continue
    if not l.startswith('*') or not lg or re.search(r'League of Legends|esports|Vodacom|Pacific', lg, re.I): continue   # esports isn't a sport here
    y = re.search(r'\b(18|19|20)\d\d\b', l)
    if not y or int(y.group(0)) > 2026: continue
    body = l.split(':', 1)[1] if ':' in l[:60] else l
    body = re.sub(r'\([^)]*\)', '', body)
    for part in re.split(r';|,|\band\b', body):
        part = part.split(' – ')[0].split(' - ')[0]
        links = re.findall(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', part)
        t = (links[0] if links else re.sub(r'\[\[|\]\]', '', part)).strip(' .*')
        t = re.sub(r'^(revival of|the)\s+', '', t, flags=re.I); t = re.sub(r'\s+join(s|ed)?\b.*$', '', t)
        if t and 3 <= len(t) <= 40 and not re.search(r'\d{3}|expansion|draft|league|season|cup|IRB', t, re.I) and t[0].isupper():
            rows.append((int(y.group(0)), lg, t))
def build(lo, hi):
    es = {}
    for y, l, t in rows:
        if lo <= y <= hi: es[t] = [t, 1 if l.startswith(BIG[:4]) else 2 if l.startswith(BIG) else 4]
    return list(es.values())
Q = [('x_exp_2000', 2000, 2026, 'Name a pro team that joined its league as an expansion team from 2000 to 2026 (any league, any sport).'),
     ('x_exp_6099', 1960, 1999, 'Name a pro team that joined its league as an expansion team from 1960 to 1999 (any league, any sport).')]
idx = json.load(open(S + 'index.json')); own = re.compile(r'^x_exp_')
GEMS = json.load(open(os.path.join(ROOT, 'build', 'gems.json'))); SJ = json.load(open(os.path.join(ROOT, 'build', 'sources.json')))
ADDED = json.load(open(os.path.join(ROOT, 'build', 'added.json')))
for X in (GEMS, SJ, ADDED):
    for k in [k for k in X if own.match(k)]: del X[k]
idx['cats'] = [c for c in idx['cats'] if not own.match(c['id'])]
for cid, lo, hi, q in Q:
    es = build(lo, hi); es.sort(key=lambda e: (e[1], e[0]))
    g = sorted((hashlib.md5((cid + e[0]).encode()).hexdigest(), e[0]) for e in es if e[1] == 4)[0][1]
    for e in es:
        if e[0] == g: e[1] = 5
    json.dump(es, open(S + f'c_{cid}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    idx['cats'].append(dict(id=cid, fam='x_exp', label='Expansion teams', q=q, hint="Teams on Wikipedia's expansion-team list for every league; the year it joined counts.", n=len(es), e=sum(1 for e in es if e[1] <= 1), s='mixed', d=DAY))
    GEMS[cid] = g; ADDED[cid] = DAY; SJ[cid] = 'Wikipedia "Expansion team" (every league\'s expansion list), build/expansion.py'
    print(cid, len(es), g, [e[0] for e in es[:12]])
open(os.path.join(ROOT, 'build', 'gems.json'), 'w').write(json.dumps(GEMS, ensure_ascii=False, indent=2) + '\n')
open(os.path.join(ROOT, 'build', 'sources.json'), 'w').write(json.dumps(SJ, ensure_ascii=False, indent=1) + '\n')
open(os.path.join(ROOT, 'build', 'added.json'), 'w').write(json.dumps(ADDED, ensure_ascii=False, indent=0) + '\n')
json.dump(idx, open(S + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
