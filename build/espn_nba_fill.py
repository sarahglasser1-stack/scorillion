import json,re,urllib.request,sys,os,time,concurrent.futures as cf
OUT='/mnt/project-files/hoops-feats/'
E_='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='
def get(u,js=True):
    for k in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read().decode()
            return json.loads(r) if js else r
        except Exception as e: time.sleep(2+3*k)
def nextdata(u):
    s=get(u,False)
    if not s: return None
    m=re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',s)
    return json.loads(m.group(1)) if m else None
DAYS={}
def nba_games(date):
    if date not in DAYS:
        d=nextdata(f'https://www.nba.com/games?date={date}')
        gs=[]
        def walk(x):
            if isinstance(x,dict):
                if 'gameId' in x and 'homeTeam' in x and isinstance(x['homeTeam'],dict): gs.append(x)
                for v in x.values(): walk(v)
            elif isinstance(x,list):
                for v in x: walk(v)
        walk(d or {}); DAYS[date]=gs
    return DAYS[date]
def fill(eid):
    s=get(E_+eid) or {}
    comp=(s.get('header',{}).get('competitions') or [{}])[0]
    names={ {'chahornets':'hornets','vancouver':'grizzlies'}.get(c['team'].get('name','').lower(),c['team'].get('name','').lower()) for c in comp.get('competitors',[])}   # nicknames: bucks, bulls
    import datetime as dt
    t=dt.datetime.fromisoformat(comp.get('date','').replace('Z','+00:00'))-dt.timedelta(hours=5)
    for day in (t.date(), t.date()-dt.timedelta(1), t.date()+dt.timedelta(1)):
        for g in nba_games(day.isoformat()):
            nn={g['homeTeam'].get('teamName','').lower(), g['awayTeam'].get('teamName','').lower()}
            if nn==names:
                b=nextdata(f"https://www.nba.com/game/{g['gameId']}/box-score")
                gm=(b or {}).get('props',{}).get('pageProps',{}).get('game',{})
                lines=[]
                for side in ('homeTeam','awayTeam'):
                    for p in gm.get(side,{}).get('players',[]):
                        st=p.get('statistics',{})
                        n=(p.get('firstName','')+' '+p.get('familyName','')).strip()
                        lines.append([n,eid,st.get('points',0),st.get('reboundsTotal',0),st.get('assists',0),st.get('blocks',0),st.get('steals',0),st.get('threePointersMade',0)])
                tot=sum(l[2] for l in lines)
                return eid,g['gameId'],tot,lines
    return eid,None,0,[]
y=int(sys.argv[1]); h=json.load(open(OUT+f'holes_{y}.json'))
res=[]
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(fill,h['empty']): res.append(r)
bad=[r[0] for r in res if r[2]<50]
keep=[l for r in res for l in r[3] if l[2]>=30 or l[3]>=15 or l[4]>=10 or l[5]>=5 or l[6]>=5 or l[7]>=6 or sum(t>=10 for t in l[2:7])>=2]
json.dump(dict(season=y,filled=[[r[0],r[1]] for r in res if r[2]>=50],unfilled=bad,lines=keep),open(OUT+f'fill_{y}.json','w'))
print(y,'holes',len(h['empty']),'filled',len(res)-len(bad),'unfilled',bad[:5],flush=True)
