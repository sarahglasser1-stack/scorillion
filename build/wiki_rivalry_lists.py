"""Second rivalry source (Sarah, Dec 18: "look for a second source and find more").
Wikipedia "List of sports rivalries" + its main sub-lists (NFL/NHL/NBA/MLB/CFB/football/tennis/rugby/AFL/UK/college),
parsed from raw wikitext: table rows (pairs like Magic Johnson vs Larry Bird, rivalry/derby/cup/series links),
section headings ("Battle of Florida: Panthers vs. Lightning"), {{main|X rivalry}} and bullet lines.
Also verifies that each hand-listed rivalry in ARTICLES has its own Wikipedia article (title checked live).
  python3 build/wiki_rivalry_lists.py   -> data/rivalry_lists.json   (then python3 build/rivalry_merge.py)
"""
import subprocess, urllib.parse, time
import re,json,sys,glob,os,html
KW=re.compile(r'rivalr|\bderby|\bderbi|bowl\b|\bcup\b|classic|cl[áa]sico|\bgame\b|series|\bwar\b|trophy|battle|fight|showdown|thrilla|rumble|match\b|clash',re.I)
BAD=re.compile(r'^(\d|List of|Category:|File:|Image:|Template:|Wikipedia:|Help:)|season$|\d{4}', re.I)
JUNK=re.compile(r'^(Major League|National (Basketball|Football|Hockey) (Association|League)|MLS rivalry cups|College|FBS|FCS|Rivalries in|Derbies in.*|Rivalry|The Rivalry|Sports rivalry|Derby|Local derby|Football derby|Big Three|Big Four|Big Six|Professional|History|Records|Notes)$|^Rivalries? ',re.I)
def clean(s):
    s=re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>','',s,flags=re.S)
    s=re.sub(r'\{\{(?:flagicon|flagathlete|flagIOC|nowrap|sortname)\|([^}|]*)[^}]*\}\}',lambda m: '' if 'flagicon' in m.group(0) else m.group(1),s)
    s=re.sub(r'\{\{flag\|([^}|]*)[^}]*\}\}',r'[[\1]]',s)
    s=re.sub(r'\{\{[^{}]*\}\}','',s)
    s=re.sub(r"'''?|<[^>]+>",'',s)
    return s
def links(s):
    out=[]
    for t,d in re.findall(r'\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]',s):
        t=t.strip(); d=(d or t).strip()
        if BAD.search(t) and not KW.search(t): continue
        out.append((t,d))
    return out
def core(t): return re.sub(r'\s*\((?:[^)]*)\)$','',re.sub(r'\s+(?:(?:college |men\'s |women\'s |international |club )?(?:football|basketball|soccer|hockey|ice hockey|baseball|rugby union|rugby league|rugby|sports|tennis|cricket|boxing)\s+)?(rivalry|rivalries)$','',t,flags=re.I)).strip()
TEAMW=re.compile(r'\\b(F\\.?C\\.?|RFC|RUFC|A\\.?F\\.?C|CF|SC|HC|HB|BC|Club|United|City|Town|Athletic|Rovers|Racing|Union|States|Kingdom|Republic|Australia|Admiral|Tigers|Bulls|Lions|Eagles|Giants|Dogs|Sharks|Kings|Stars|Wolves|Bears|Hawks|Red|Blue|Mercedes|Ford|Toyota|Honda|Ferrari|Benz|Bull|Real|Sporting|University|College|School|Academy|Cricket|Rugby|Hockey|Basketball|Football|Baseball|Soccer)\\b')
def pair(a,b):
    n=f'{a} vs {b}'; al={f'{b} vs {a}',f'{a}–{b}',f'{a}-{b}'}
    la,lb=a.split()[-1],b.split()[-1]
    # surname aliases ("Bird vs Johnson") only for two-word person-like names, never for clubs/companies/countries
    if len(a.split())==2 and len(b.split())==2 and la!=lb and not TEAMW.search(a+' '+b): al|={f'{la} vs {lb}',f'{lb} vs {la}',f'{la}–{lb}'}
    return n,al
def parse(txt):
    mains=[x.strip() for m in re.findall(r'\{\{\s*[Mm]ain\|([^}]*)\}\}',txt) for x in m.split('|') if '=' not in x]
    tg=[]
    for m in re.finditer(r'\{\{\s*Trophy game\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}',txt):   # NCAA list rows
        parts=re.split(r'\|(?![^\[]*\]\])',m.group(1))
        if len(parts)>=4: tg.append(parts[:4])
    txt=clean(html.unescape(txt)); ent={}
    def add(n,al):
        n=re.sub(r'<ref.*$','',n).strip()
        if not n or len(n)>80 or BAD.search(n) or JUNK.search(n) or re.search(r'[<>{}=]',n): return
        if not (KW.search(n) or re.search(r' vs |–',n)): return   # a lone team/person isn't a rivalry
        ent.setdefault(n,set()).update(re.sub(r'<ref.*$','',a).strip() for a in al if a and a!=n and not re.search(r'[{}=|]|<ref',a))
    rows=re.split(r'\n\|-[^\n]*',txt)
    for r in rows:
        if '\n|' not in r and '||' not in r: continue
        lines=[l for l in r.split('\n') if l.startswith('|') and not l.startswith('|}') and not l.startswith('{|')]
        cells=[]
        for l in lines:
            for c in l[1:].split('||'):
                c=re.sub(r'^\s*[a-z]+="[^"]*"\s*\|','',c.strip()); cells.append(c)
        if not cells: continue
        kw=[(t,d) for c in cells for t,d in links(c) if KW.search(t) or KW.search(d)]
        if kw:
            t,d=kw[0]; c=core(t); al={t,d,c}
            m=re.match(r'^(.+?)\s*–\s*(.+)$',core(d) if KW.search(t) else '')
            if m and len(m.group(1))<40 and len(m.group(2))<40: al|=pair(m.group(1),m.group(2))[1]|{pair(m.group(1),m.group(2))[0]}
            named=[links(c) for c in cells[:2]]
            if len(named)==2 and len(named[0])==1 and len(named[1])==1 and not KW.search(named[0][0][0]+named[1][0][0]):
                a,b=named[0][0][1],named[1][0][1]
                if a!=b and not re.search(r'\d',a+b):
                    n2,al2=pair(a,b)
                    add(n2,al2|{x for tt,dd in kw if not re.search('rivalr',tt,re.I) for x in (tt,dd)})
                    for tt,dd in kw:
                        if re.search('rivalr',tt,re.I): add(core(tt),{tt,dd})
                    continue
            add(core(d) if not re.search('rivalr',d,re.I) else c,al)
            continue
        named=[links(c) for c in cells[:3]]
        if len(named)>=2 and len(named[0])==1 and len(named[1])==1:
            a,b=named[0][0][1],named[1][0][1]
            if a!=b and not re.search(r'\d',a+b): n,al=pair(a,b); add(n,al)
    for nm,tr,a,b in tg:
        L=links(nm); dn=re.sub(r'\[\[|\]\]','',nm).split('|')[-1].strip(); al=set()
        if L: dn=L[0][1]; al|={L[0][0],core(L[0][0])}
        T=links(tr); trd=(T[0][1] if T else re.sub(r'\[\[|\]\]','',tr)).strip()
        if trd: al.add(trd)
        la,lb=links(a),links(b)
        if la and lb: n2,al2=pair(la[0][1],lb[0][1]); al|=al2|{n2}
        add(dn,al)
    for t in mains:
        t=t.split('#')[0].strip()
        if KW.search(t) and not t.startswith('List'): add(core(t),{t})
    for l in txt.split('\n'):
        m=re.match(r'^=+\s*(.*?)\s*=+$',l)
        if m:
            h=re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]',r'\1',m.group(1))
            nm=None
            if ':' in h: nm,h=[x.strip() for x in h.split(':',1)]
            p=re.split(r'\s+(?:vs?\.?|versus)\s+',h)
            if len(p)==2 and all(0<len(x)<45 for x in p):
                n,al=pair(p[0],p[1])
                if nm: add(nm,al|{n})
                else: add(n,al)
            continue
        if not l.startswith('*'): continue
        L=links(l)
        if not L: continue
        k=[x for x in L if KW.search(x[0])]
        if k: t,d=k[0]; add(core(d) if not re.search('rivalr',d,re.I) else core(t),{t,d,core(t)})
        elif len(L)>=2 and re.search(r'\bvs?\.?\b|versus|–',l): n,al=pair(L[0][1],L[1][1]); add(n,al)
    return ent
PAGES=["List_of_sports_rivalries","List_of_NBA_rivalries","List_of_NFL_rivalries","List_of_NHL_rivalries","Major_League_Baseball_rivalries",
 "List_of_NCAA_college_football_rivalry_games","List_of_association_football_rivalries","List_of_tennis_rivalries","List_of_international_rugby_rivalries",
 "Rivalries_in_the_Australian_Football_League","List_of_sports_rivalries_in_the_United_Kingdom","University_and_college_rivalry"]
# rivalries players name that sit in no list: each must have its own Wikipedia article (checked below), tier = how well known
ARTICLES={"Monon Bell":("Monon Bell",3),"Fremont Cannon":("Fremont Cannon",3),"Bedlam":("Bedlam Series",2),"Celtics vs 76ers":("76ers–Celtics rivalry",1),
 "Derby du Rhone":("Olympique Lyonnais–AS Saint-Étienne rivalry",3),"Eternal Derby (Belgrade)":("Eternal derby (Serbia)",3),"Clasico Rosarino":("Rosario derby",3),
 "Le Crunch":("History of rugby union matches between England and France",3),"State of Origin":("State of Origin series",2),"Varsity Match":("The Varsity Match",3),
 "El Clasico Joven":("Clásico Joven",3),"Paraguay Superclasico":("Paraguayan football derby",3),"Derbi Asturiano":("Asturian derby",3),"Derbi gallego":("Galician derby",3),
 "Derbi Canario":("Canary Islands derby",3),"Rhein Derby":("Rhine derby",3),"Frankenderby":("Bavarian football derbies",3),"Basil D'Oliveira Trophy":("Basil D'Oliveira Trophy",3),
 "M23 Derby":("Brighton & Hove Albion F.C.–Crystal Palace F.C. rivalry",3),"Clasico Capitalino (Mexico)":("Clásico Capitalino",3)}
# hand rivalries that the lists above carry under another name (matched in build/rivalry_merge.py): tier + the names players type
KNOWN={"Ali vs Frazier": [1], "Bird vs Magic": [1, "Magic vs Bird"], "I-70 Series": [2, "Cardinals vs Royals"], "Citrus Series": [2, "Rays vs Marlins"], "49ers vs Cowboys": [2], "Ryder Cup": [2, "USA vs Europe"], "Morales vs Barrera": [2, "Barrera vs Morales"], "Pacquiao vs Marquez": [2, "Marquez vs Pacquiao"], "Jones vs Cormier": [2, "Cormier vs Jones"], "McGregor vs Khabib": [2, "Khabib vs McGregor"], "Chamberlain vs Russell": [2, "Wilt vs Russell"], "Coe vs Ovett": [2, "Ovett vs Coe"], "Harding vs Kerrigan": [2, "Kerrigan vs Harding"], "Q-Clash": [3, "Brisbane vs Gold Coast"]}
def raw(t):
    u="https://en.wikipedia.org/w/index.php?title="+urllib.parse.quote(t.replace(" ","_"))+"&action=raw"
    for i in range(4):
        r=subprocess.run(["curl","-s","-A","scorillion-build/1.0",u],capture_output=True,text=True).stdout
        if r and not r.lstrip().startswith("<!DOCTYPE"): return r
        time.sleep(2*(i+1))
    return ""
if __name__=="__main__":
    out={"lists":{},"articles":{},"known":KNOWN}
    for pg in PAGES:
        t=raw(pg); e=parse(t); out["lists"][pg]={k:sorted(v) for k,v in e.items()}; print(pg,len(e)); time.sleep(1)
    for n,(t,tier) in ARTICLES.items():
        if raw(t): out["articles"][n]=[t,tier]
        else: print("no article:",n,t)
        time.sleep(0.7)
    json.dump(out,open(os.path.join(os.path.dirname(__file__),"..","data","rivalry_lists.json"),"w"),ensure_ascii=False,indent=0)
