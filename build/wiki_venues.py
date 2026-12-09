"""Home grounds of every club in ~50 pro soccer leagues, top flights and second divisions, from each league's
current season page on English Wikipedia (the clubs table's Stadium/Venue/Ground/Arena column). Writes
data/venues_world.json = {league: [season, [[page title, name as shown], ...]]}. Sarah, Dec 8: "include minor and
smaller professional leagues" (Åråsen Stadion in Lillestrøm was a brick). Wikipedia rate-limits; ~1 page a minute.
Usage: python3 build/wiki_venues.py [league ...]   (no args = all; existing leagues in the file are kept)"""
import os,sys,json,re,time,urllib.request,urllib.parse
def wt(p):
    u='https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode(dict(action='parse',page=p,prop='wikitext',format='json',redirects=1))
    for i in range(8):
        try:
            r=urllib.request.Request(u,headers={'User-Agent':'scorillion-build/1.0 (data refresh)'})
            d=json.load(urllib.request.urlopen(r,timeout=30))
            return d.get('parse',{}).get('wikitext',{}).get('*')
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(10*(i+1)); continue
            return None
    return None
AUT=['Premier League','EFL Championship','EFL League One','EFL League Two','La Liga','Segunda División','Serie A','Serie B','Bundesliga','2. Bundesliga','Ligue 1','Ligue 2','Eredivisie','Belgian Pro League','Primeira Liga','Scottish Premiership','Swiss Super League','Austrian Football Bundesliga','Süper Lig','Super League Greece','Ekstraklasa','Czech First League','Croatian Football League','Serbian SuperLiga','Danish Superliga','A-League Men','Saudi Pro League','Ukrainian Premier League','Liga I','Israeli Premier League','Liga MX']
CAL=['Eliteserien','Allsvenskan','Veikkausliiga','League of Ireland Premier Division','Campeonato Brasileiro Série A','Argentine Primera División','J1 League','K League 1','Chinese Super League','Major League Soccer','Liga Profesional de Fútbol']
def stad(t):
    for m in re.finditer(r'(?s)\{\|.*?\n\|\}',t):
        s=re.sub(r'(?s)<ref.*?(</ref>|/>)','',m.group(0))
        hdr=[h.strip() for h in re.findall(r'\n!\s*([^\n]*)',s)]
        hs=[re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]',r'\1',h).split('|')[-1].strip().lower() for h in hdr]
        idx=[i for i,h in enumerate(hs) if re.search(r'stadium|venue|ground|arena',h)]
        if not idx: continue
        rows=s.split('\n|-')[1:]; res=[]
        for r in rows:
            cells=re.findall(r'\n[|!]\s*([^\n]*)',r)
            cells=[c for c in cells]
            # split inline || cells
            flat=[]
            for c in cells: flat+= [x for x in re.split(r'\|\||!!',c)]
            if len(flat)<=idx[0]: continue
            c=flat[idx[0]]
            c=re.sub(r'^[^[]*?\|(?=[^\]]*$)','',c) if '[[' not in c else c
            l=re.findall(r'\[\[([^|\]]*)(?:\|([^\]]*))?\]\]',c)
            if l: res.append([l[0][0].strip(), (l[0][1] or l[0][0]).strip()])
        if len(res)>=6: return res
    return []

AUT += ['Swiss Challenge League','Eerste Divisie','Scottish Championship','National League (English football)','3. Liga','Liga Portugal 2','Danish 1st Division','Challenger Pro League','TFF First League','Super League 2','2. Liga (Austria)','Primera Federación']
CAL += ['Norwegian First Division','Superettan','USL Championship','Campeonato Brasileiro Série B','J2 League','Ykkösliiga']
if __name__ == '__main__':
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'venues_world.json')
    out = json.load(open(path)) if os.path.exists(path) else {}
    for L in (sys.argv[1:] or AUT + CAL):
        got = None
        for yr in (['2026–27', '2025–26'] if L in AUT else ['2026', '2025']):
            t = wt(f'{yr} {L}')
            r = stad(t) if t else []
            if r: got = [yr, r]; break
            time.sleep(2)
        if got: out[L] = got
        print(L, got[0] if got else None, len(got[1]) if got else 0, flush=True)
        json.dump(dict(sorted(out.items())), open(path, 'w'), ensure_ascii=False, indent=0)
        time.sleep(2)
