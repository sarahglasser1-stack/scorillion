# Finds ESPN NBA games whose box score is blank (holes_<y>.json); then build/espn_nba_fill.py fills them from NBA.com box-score pages.
# python3 build/espn_nba_holes.py <season end year>; python3 build/espn_nba_fill.py <season end year>
import json,urllib.request,concurrent.futures as cf,sys
B='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
import datetime as dt
y=int(sys.argv[1])
def g(u):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(u,timeout=40))
        except Exception: pass
days=[];d=dt.date(y-1,10,1)
while d<=dt.date(y,6,30): days.append(d.strftime('%Y%m%d')); d+=dt.timedelta(1)
def evs(day):
    j=g(B+'scoreboard?dates='+day+'&limit=50') or {}
    return [e['id'] for e in j.get('events',[]) if e.get('status',{}).get('type',{}).get('completed') and e.get('season',{}).get('type') in (2,3,5)]
with cf.ThreadPoolExecutor(12) as ex: ids=sorted({i for l in ex.map(evs,days) for i in l})
def pts(eid):
    b=g(B+'summary?event='+eid) or {}
    t=0
    for side in b.get('boxscore',{}).get('players',[]):
        for st in side.get('statistics',[]):
            ks=st.get('keys') or []
            if 'points' not in ks: continue
            i=ks.index('points')
            for a in st.get('athletes',[]):
                try: t+=int(a['stats'][i])
                except: pass
    return eid,t
with cf.ThreadPoolExecutor(12) as ex: r=list(ex.map(pts,ids))
z=[e for e,t in r if t<50]
json.dump(dict(y=y,games=len(ids),empty=z),open(f"/mnt/project-files/hoops-feats/holes_{y}.json","w"));print(y,len(ids),"empty",len(z))
