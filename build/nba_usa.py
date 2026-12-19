"""c_hn_usa: "Name an NBA player born in the U.S. (all time)." (Sarah, Dec 18 8:15 PM ET)
Every NBA player on NBA.com's all-time player index (data/nba.json 'pi', regular season or playoffs)
minus Wikipedia's "List of NBA players born outside the United States" (except U.S. territories) (data/nba_born_abroad.json)
and minus anyone NBA.com lists with a non-US country (the h_intl list). Tiers come from the NBA decade family."""
import json, os, unicodedata, re
R = os.path.join(os.path.dirname(__file__), '..'); D = R + '/data/'; S = R + '/site/data/'
key = lambda n: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower())
NB = json.load(open(D + 'nba.json'))
abroad = {key(n) for n in json.load(open(D + 'nba_born_abroad.json', encoding='utf-8'))['names']}
abroad |= {key(n) for n, *_ in json.load(open(S + 'c_h_intl.json'))}
# Sarah, Dec 18: U.S. territories count (Tim Duncan, Puerto Rico); Wikipedia's birthplace column, build/wiki_nba_territories.py
abroad -= {key(n) for n in json.load(open(D + 'nba_born_territories.json', encoding='utf-8'))['names']}
tier = {}
for n, t, *_ in json.load(open(S + 'f_nba_decade.json'))['p']: tier.setdefault(key(n), t)
out = {}
for line in NB['pi'].split('\n'):
    f = line.split('|')
    if len(f) < 11: continue
    n = (f[0] + ' ' + f[1]).strip()
    if not n or key(n) in abroad: continue
    out.setdefault(n, [n, tier.get(key(n), 4)])
rows = sorted(out.values(), key=lambda x: (x[1], x[0]))
json.dump(rows, open(S + 'c_hn_usa.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(rows), sum(1 for r in rows if r[1] <= 1))
