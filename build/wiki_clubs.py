"""Every European club that has played in its country's top flight, from Wikipedia's season articles
("1975–76 Eredivisie", "2003 Allsvenskan"...): the league table's team links (Sports table name_XXX=[[...]] or the
League table section). Sarah, Dec 9: the "European soccer club" prompt used a hand list of ~330 clubs.
Writes data/clubs_wiki.json = {league: {season article: [club link, ...]}}. Slow (~2,500 pages): rerun each summer.
Usage: python3 build/wiki_clubs.py [cache_dir]"""
import json, os, re, sys, time, urllib.request, urllib.parse
CACHE = sys.argv[1] if len(sys.argv) > 1 else None
def raw(t):
    f=CACHE and os.path.join(CACHE,re.sub(r'[^\w.-]','_',t)+'.txt')
    if f and os.path.exists(f): return open(f).read()
    for i in range(6):
        try:
            u='https://en.wikipedia.org/w/index.php?'+urllib.parse.urlencode(dict(title=t,action='raw'))
            s=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read().decode()
            m=re.match(r'#REDIRECT\s*\[\[([^\]#|]+)',s,re.I)
            if m:
                s2=raw(m.group(1)) if m.group(1)!=t else ''
                s=s2
            f and open(f,'w').write(s); time.sleep(0.8); return s
        except urllib.error.HTTPError as e:
            if e.code==404:
                f and open(f,'w').write(''); time.sleep(0.5); return ''
            time.sleep(4*(i+1))
        except Exception: time.sleep(4*(i+1))
    return None
def section(s,names):
    m=re.search(r'\n==+\s*(?:%s)[^=\n]*==+'%names,s,re.I)
    if not m: return ''
    lvl=len(re.match(r'\n(=+)',m.group(0)).group(1)); rest=s[m.end():]
    e=re.search(r'\n={2,%d}[^=]'%lvl,rest)
    return rest[:e.start()] if e else rest
def teams(s):
    s=re.sub(r'(?s)<ref.*?(</ref>|/>)','',s)
    out=re.findall(r'name_[A-Za-z0-9_]+\s*=\s*(?:\{\{[^{}]*\}\}\s*)?\[\[([^\]#]+)\]\]',s)
    if not out:
        sec=section(s,'League table|Final table|Table|Standings|Final standings|League standings|Final league table')
        out=[t for t in re.findall(r'\[\[([^\]#]+)\]\]',sec)]
        out+=re.findall(r'\{\{(?:Fb[ _]cl[ _]team|fbcl team)[^}]*?t=\[\[([^\]]+)\]\]',sec,re.I)
    bad=re.compile(r'^(File|Image|Category|Wikipedia|Template|UEFA|List of|\d{4})|season|League|Cup|Championship|Liga|relegat|promot|play-?off|qualif|Division|Bundesliga|Serie|Ligue|Eredivisie|Allsvenskan|Premiership|Super ?League|Primeira|football$',re.I)
    return [t.strip() for t in out if not bad.search(t.split('|')[0])]
def crawl(L,y0,y1,cal=False,alt=()):
    res={}
    for y in range(y0,y1+1):
        names=[L,*alt]
        for n in names:
            if cal: t=f'{y} {n}'
            else:
                nx=y+1; t=f'{y}–{nx%100:02d} {n}' if nx%100 else f'{y}–{nx} {n}'
                if y==1999: t=f'1999–2000 {n}'
            s=raw(t)
            if s: 
                tm=teams(s)
                if tm: res[t]=sorted(set(tm)); break
    return res
UA={'User-Agent':'scorillion-build/1.0 (data refresh)'}
J=[('Eredivisie',1956,2026,0,()),('Austrian Football Bundesliga',1974,2026,0,()),('Swiss Super League',2003,2026,0,()),('Nationalliga A',1933,2002,0,('Swiss Nationalliga A',)),
('Russian Premier League',2011,2026,0,()),('Russian Premier League',2002,2010,1,()),('Russian Top Division',1998,2001,1,()),('Russian Top League',1992,1997,1,()),
('Scottish Premiership',2013,2026,0,()),('Scottish Premier League',1998,2012,0,()),('Scottish Premier Division',1975,1997,0,()),('Scottish Division One',1890,1974,0,('Scottish Football League','Scottish Division A')),
('Premier League',1992,2026,0,('FA Premier League','FA Carling Premiership','FA Premier League')),('Football League First Division',1892,1991,0,('Football League',)),('Football League',1888,1891,0,()),
('Croatian Football League',1992,2026,0,('Prva HNL','Croatian First Football League')),('Serbian SuperLiga',2006,2026,0,()),('Yugoslav First League',1946,1991,0,()),
('Super League Greece',2006,2026,0,()),('Alpha Ethniki',1959,2005,0,()),('Ukrainian Premier League',1992,2026,0,('Vyshcha Liha','Ukrainian Top League')),
('Ekstraklasa',1990,2026,0,()),('Danish Superliga',1991,2026,0,()),('Nemzeti Bajnokság I',1990,2026,0,()),('First Professional Football League (Bulgaria)',2000,2026,0,('A Group','Bulgarian A Football Group')),
('Israeli Premier League',1999,2026,0,()),('Cypriot First Division',1990,2026,0,()),('Czech First League',1993,2026,0,()),('Slovak First Football League',1993,2026,0,('Slovak Super Liga','Niké liga')),
('Slovenian PrvaLiga',1991,2026,0,()),('Veikkausliiga',1990,2026,1,()),('Belarusian Premier League',1992,2026,1,()),('Kazakhstan Premier League',1992,2026,1,()),
('League of Ireland Premier Division',1985,2026,1,()),('NIFL Premiership',2000,2026,0,('IFA Premiership','Irish Premier League','Irish League')),('Cymru Premier',1992,2026,0,('Welsh Premier League','League of Wales')),
('Besta deild karla',1990,2026,1,('Úrvalsdeild karla (football)',)),('Liga I',1990,2026,0,('Divizia A',)),('Süper Lig',1959,2026,0,('1.Lig','1. Lig')),('Primeira Liga',1934,2026,0,('Primeira Divisão',)),
('Belgian Pro League',1990,2026,0,('Belgian First Division','Belgian First Division A')),('Allsvenskan',1924,2026,1,()),('Eliteserien',1990,2026,1,('Tippeligaen',)),
('Bundesliga',1963,2026,0,()),('La Liga',1929,2026,0,()),('Serie A',1929,2026,0,()),('Ligue 1',1932,2026,0,('French Division 1',)),('Kategoria Superiore',2000,2026,0,()),
('Erovnuli Liga',1990,2026,1,('Umaglesi Liga',)),('Armenian Premier League',1992,2026,1,()),('Azerbaijan Premier League',1992,2026,0,()),('Moldovan Super Liga',1992,2026,0,('Moldovan National Division','Divizia Națională')),
('Latvian Higher League',1992,2026,1,('Virslīga',)),('A Lyga',1991,2026,1,('Toplyga',)),('Meistriliiga',1992,2026,1,()),('Montenegrin First League',2006,2026,0,()),('Macedonian First Football League',1992,2026,0,()),
('Premier League of Bosnia and Herzegovina',2000,2026,0,()),('Luxembourg National Division',1990,2026,0,()),('Maltese Premier League',1990,2026,0,()),('Faroe Islands Premier League',1990,2026,1,()),
('Andorran First Division',1995,2026,0,()),('Gibraltar Premier Division',2013,2026,0,()),('Football Superleague of Kosovo',2000,2026,0,()),('Campionato Sammarinese di Calcio',1990,2026,0,()),('Czechoslovak First League',1925,1993,0,()),('Soviet Top League',1936,1991,1,()),('DDR-Oberliga',1949,1991,0,())]
# league club categories ("La Liga clubs" = every club that has played in La Liga) for leagues whose category is complete,
# plus English/German/Italian/Spanish/Scottish lower leagues (the prompt is any European club)
CATS = ['Belgian Pro League', 'Czech First League', 'Danish Superliga', 'Premier League', 'Meistriliiga', 'Ligue 1', 'Bundesliga', 'Super League Greece', 'Serie A', 'NIFL Premiership', 'Eliteserien', 'Primeira Liga', 'League of Ireland Premier Division', 'Liga I', 'La Liga', 'Allsvenskan', 'Süper Lig', 'Ukrainian Premier League', 'Cymru Premier', 'Soviet Top League', 'Czechoslovak First League', 'Scottish Football League', 'English Football League', 'National League (English football)', '2. Bundesliga', '3. Liga', 'Serie B', 'Segunda División', 'Liga Portugal 2', 'Scottish Professional Football League', 'Former Ukrainian Premier League', 'Super League Greece 2']
# "List of football clubs in <country>" pages (every UEFA country, linked from List of top-division football clubs in
# UEFA countries): lower-league clubs. Keep only links that look like clubs (FC, SK, United, Calcio...).
CLUBLIKE = re.compile(r"(\bF\.?C\.?\b|\bA\.?F\.?C\.?\b|\bC\.?F\.?\b|\bS\.?C\.?\b|\bSV\b|\bFK\b|\bNK\b|\bSK\b|\bKS\b|\bAS\b|\bAC\b|\bUS\b|\bSS\b|\bSSD\b|\bASD\b|\bCD\b|\bUD\b|\bSD\b|\bIF\b|\bIK\b|\bBK\b|\bFF\b|\bIL\b|\bVfB\b|\bVfL\b|\bTSV\b|\bTuS\b|\bSpVgg\b|\bKV\b|\bRC\b|\bPFC\b|\bMFK\b|\bFKS\b|\bAO\b|\bPAE\b|\bGS\b|\bSpor\b|football club|United|City|Town|Rovers|Athletic|Wanderers|Albion|Sporting|Calcio|\(football club\)|\(football\)|\(soccer\))", re.I)
NOTCLUB = re.compile(r"^:?(List|Template|Category|File|Image|Wikipedia)|football clubs$|League|Division|Liga\b|Cup\b|season|Stadium|Arena|Park\b|Ground|national|Federation|Association\b|Championship|Football in |\d{4}–", re.I)
def club_lists():
    out = {}
    for pg in re.findall(r'\{\{main\|(List of football clubs in [^}|]+)', raw('List of top-division football clubs in UEFA countries')):
        t = re.sub(r'(?s)<ref.*?(</ref>|/>)', '', raw(pg) or '')
        out[pg] = sorted({a.strip() for a, b in re.findall(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', t) if CLUBLIKE.search(a) and not NOTCLUB.search(a.strip())})
    return {k: v for k, v in out.items() if v}
if __name__ == '__main__':
    from wiki_cats import members
    cats = {c: members(c + ' clubs') or members(c + ' teams') for c in CATS}
    out = {}
    for L, a, b, cal, alt in J:
        r = crawl(L, a, b, bool(cal), alt); out.setdefault(L, {}).update(r)
        print(L, len(r), len({x for v in r.values() for x in v}), file=sys.stderr, flush=True)
    json.dump({'seasons': out, 'cats': {k: v for k, v in cats.items() if v}, 'lists': club_lists()}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'clubs_wiki.json'), 'w'), ensure_ascii=False, indent=0)
