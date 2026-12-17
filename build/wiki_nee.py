"""Married / maiden names for every athlete whose Wikipedia lead says "née" (Sarah, Dec 9: "update married names like sophia wilson").
Step 1 searches Wikipedia (index.php full-text search, insource:"née" + a sport word) and keeps each result snippet;
step 2 reads "'''Full Name''' (née X" from the lead. Writes data/married.json = [[name in our data, other name], ...];
the pairs go into the AKA map in site/index.html. Rerun every few months. Usage: python3 build/wiki_nee.py"""
UA={'User-Agent':'scorillion-build/1.0 (data refresh)'}
Q=['WNBA','NWSL','"Women\'s Super League"','footballer "women\'s national team"','"women\'s soccer"','"tennis player"','golfer LPGA','"Olympic" basketball','"Olympic" gold medal','swimmer','gymnast','"track and field"','sprinter','softball','volleyball','"figure skater"','skier','"ice hockey" PWHL','rower','cyclist','biathlete','"basketball player"','footballer','"long-distance runner"','heptathlete','fencer','"beach volleyball"','"water polo"','handball','"field hockey"','curler','snowboarder','"speed skater"','triathlete','weightlifter','wrestler','judoka','boxer','"mixed martial artist"','surfer','skateboarder','"jockey"','"racing driver"','darts','"rugby union"','cricketer']
res={}
for q in Q:
  for off in (0,500):
    u='https://en.wikipedia.org/w/index.php?'+urllib.parse.urlencode(dict(search='insource:"née" '+q,fulltext=1,ns0=1,limit=500,offset=off))
    for i in range(5):
        try: h=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode(); break
        except Exception as e: time.sleep(5*(i+1)); h=''
    items=re.findall(r'<li class="mw-search-result.*?</li>',h,re.S); n=0
    for m in items:
        t=html.unescape(re.search(r'title="([^"]+)"',m).group(1)); sn=re.search(r'searchresult">(.*?)</div>',m,re.S)
        if sn and t not in res: res[t]=html.unescape(re.sub('<[^>]+>','',sn.group(1))); n+=1
    print(q,off,len(items),n,file=sys.stderr,flush=True); time.sleep(2)
    if len(items)<500: break
def pairs(title,sn):
    t=re.sub(r'\s*\(.*?\)$','',title).strip()
    if t.startswith('List of') or len(t.split())<2: return None
    s=re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]',r'\1',sn)
    s=re.sub(r'\{\{\s*n[ée]e\s*\}\}','née',s,flags=re.I)
    m=re.search(r"'''([^']{3,80})'''[^'\n]{0,40}?\(\s*(?:''|'''?)?n[ée]e(?:''|'''?)?\s*:?\s*'*([A-ZÀ-Ž][\w\-'’À-ž]+(?:[ -][A-ZÀ-Ž][\w\-À-ž]+)?)'*",s)
    if not m: return None
    full=m.group(1).strip(); maiden=m.group(2).strip(" '’")
    first=t.split()[0]
    if maiden.lower() in t.lower().split()[-1:] and len(full.split())<=len(t.split()): pass
    names={t}
    names.add(f'{first} {maiden}')
    fl=full.split()
    tl=t.split()[-1].lower()
    if len(fl)>=2 and maiden.lower()==tl and fl[-1].lower() not in t.lower(): names.add(f'{first} {fl[-1]}')
    names={n for n in names if len(n.split())>=2}
    return sorted(names) if len(names)>1 else None
import glob, os, unicodedata
def key(s):
    s = unicodedata.normalize('NFKD', s.lower()); s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', s)
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
NP = set('teams clubs mascot leagues sports venue brands d1hoops rivalry trophy horse vgames movies moment worldclubs wteams f1_teams f1_tracks nick animal nbateams nhlteams minors songs_drop songs_nba balls'.split())
names = {}
for f in glob.glob(R + '/site/data/c_*.json') + glob.glob(R + '/site/data/f_*.json'):
    if os.path.basename(f)[2:-5] in NP: continue
    for x in json.load(open(f)):
        if isinstance(x, list) and x and isinstance(x[0], str):
            for n in [x[0]] + [a for a in x[2:] if isinstance(a, str)]: names.setdefault(key(n), n)
out = []
for t, sn in res.items():
    forms = pairs(t, sn)
    if not forms: continue
    have = [f for f in forms if key(f) in names]
    if len(have) != 1: continue        # neither form is an answer, or both are (possible namesakes)
    for f in forms:
        w = f.split()
        if f != have[0] and len(w) <= 3 and len({x.lower() for x in w}) == len(w): out.append([have[0], f])
json.dump(out, open(R + '/data/married.json', 'w'), ensure_ascii=False, indent=0)
print(len(out))
