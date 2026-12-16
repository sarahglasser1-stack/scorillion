"""data/proteams_wiki.json: every current pro team in the U.S. and Canada by sport and league, from Wikipedia's
"List of professional sports teams in the United States and Canada" (future/former teams skipped). Used by the
"pro team that is not basketball or football" prompt (Sarah, Dec 16). Run: python3 build/wiki_proteams.py (rerun each offseason)"""
import sys,io,re,json,collections; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from wiki_cats import get
import pandas as pd
h=get('https://en.wikipedia.org/wiki/List_of_professional_sports_teams_in_the_United_States_and_Canada')
parts=re.split(r'(<h[23][^>]*>.*?</h[23]>)', h)
sport=sub=None; out=collections.defaultdict(set)
for p in parts:
    m=re.match(r'<h([23])[^>]*>(.*?)</h[23]>', p)
    if m:
        t=re.sub('<[^>]+>','',m.group(2)).strip()
        if m.group(1)=='2': sport=t; sub=None
        else: sub=t
        continue
    if not sport or '<table' not in p: continue
    p=re.split(r'Future teams|Former teams|Defunct', p)[0]
    try: tabs=pd.read_html(io.StringIO(p))
    except ValueError: continue
    for tb in tabs:
        cols=[str(c[-1] if isinstance(c,tuple) else c) for c in tb.columns]
        j=next((i for i,c in enumerate(cols) if re.match(r'(Team|Club)',c)),None)
        if j is None: continue
        for v in tb.iloc[:,j].dropna().astype(str):
            v=re.sub(r'\[.*?\]|\*|†|‡','',v).strip()
            if v and not re.match(r'(Team|Club|Conference|Division|League|On hiatus|Affiliate|TBA|TBD)',v): out[(sport,sub)].add(v)
tot=0
for k,v in out.items(): print(k,len(v), sorted(v)[:4]); 
json.dump({f'{a}|{b}':sorted(v) for (a,b),v in out.items()}, open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'data', 'proteams_wiki.json'), 'w'), indent=0)
nb=sum(len(v) for (a,b),v in out.items() if a not in ('Basketball','Football'))
print('not bball/football', nb, 'all', sum(len(v) for v in out.values()))
