"""Merge data/rivalry_lists.json (build/wiki_rivalry_lists.py) into site/data/c_rivalry.json: a list item that matches an
existing answer (same name/alias, same words, or one side's words inside the other for "A vs B" pairs) adds aliases;
anything new joins at tier 4; ARTICLES (hand rivalries with their own Wikipedia article) keep their tier. Safe to re-run."""
import json,re,unicodedata,html,sys
def norm(s): return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',html.unescape(s)).encode('ascii','ignore').decode().lower()).strip()
STOP=r'\b(f c|fc|a f c|afc|c f|cf|the|rivalry|rivalries|football|soccer|vs|v|versus|derby|afl|nfl|nba|nhl|mlb|sports|of)\b'
def tk(s):
    s=norm(s).replace('usa','united states'); s=re.sub(STOP,' ',s); return frozenset(s.split())
C='site/data/c_rivalry.json'
cur=json.load(open(C)); src=json.load(open('data/rivalry_lists.json')); lists=src['lists']
E=[list(e) for e in cur]
def names(e): return [e[0]]+[a for a in e[2:] if isinstance(a,str)]
PAIR=re.compile(r' vs\.? | v |–|-')
TP={}
def build_idx():
    A={};T={}
    for e in E:
        for x in names(e):
            A.setdefault(norm(x),e); t=tk(x)
            if len(t)>=2: T.setdefault(t,e)
            if len(t)>=2 and PAIR.search(x): TP.setdefault(t,(e,x))
    return A,T
def find(al,A,T,sub=True):
    for x in al:
        if norm(x) in A: return A[norm(x)]
    for x in al:
        t=tk(x)
        if len(t)>=2 and t in T: return T[t]
    if sub:
        for x in al:
            t=tk(x)
            if len(t)<2: continue
            if not PAIR.search(x): continue
            c={id(e):e for tt,(e,xx) in TP.items() if (t<=tt or tt<=t)}
            if len(c)==1: return next(iter(c.values()))
    return None
added=0;merged=0
A,T=build_idx()
for page,items in lists.items():
    for n,al in items.items():
        n=html.unescape(n); al=[html.unescape(a) for a in al]
        e=find([n]+al,A,T)
        if e is None:
            e=[n,4]; E.append(e); added+=1
        else: merged+=1
        for x in [n]+al:
            if x!=e[0] and x not in e: e.append(x)
        for x in names(e):
            A.setdefault(norm(x),e); t=tk(x)
            if len(t)>=2: T.setdefault(t,e)
            if len(t)>=2 and PAIR.search(x): TP.setdefault(t,(e,x))
back=[]
for n,(t,tier) in src['articles'].items():
    e=A.get(norm(t)) or A.get(norm(n))
    if e is None: e=[t,tier]; E.append(e); A[norm(t)]=e
    e[1]=min(e[1],tier)
    for x in (n,t):
        if x!=e[0] and x not in e: e.append(x)
    if e[0]==t and t!=n: e[0]=n; e[:]=[n,e[1]]+[x for x in dict.fromkeys([t]+e[2:]) if x!=n]
    A.setdefault(norm(n),e); back.append((n,e[0]))
known=[]
for n,v in src.get('known',{}).items():
    e=find([n]+v[1:],A,T,sub=True)
    if e is None: print('known not found:',n); continue
    e[1]=min(e[1],v[0])
    for x in [n]+v[1:]:
        if x!=e[0] and x not in e: e.append(x)
    if e[0]!=n: e.insert(2,e[0]); e[0]=n; e[:]=[e[0],e[1]]+[x for x in dict.fromkeys(e[2:]) if x!=n]
    known.append((n,e[0]))
print(known)
print('list items merged',merged,'added',added,'articles',len(back),'total',len(E))
json.dump(E,open(C,'w'),ensure_ascii=False,separators=(',',':'))
