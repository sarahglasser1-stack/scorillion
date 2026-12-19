"""Athletes with their own business or their own charity/foundation (Sarah, Dec 18: "athletes who have their own
business venture or nonprofit"). Writes data/athlete_ventures.json for the 6 prompts in build/more.py.

Sources (no hand-written answers):
  1. Wikidata: every organization whose "founded by" (P112) is a person with an athlete occupation (P106 subclass of
     athlete), split by the organization's type: nonprofit / foundation / charity vs business / company / brand.
     Sports clubs and teams don't count.
  2. English Wikipedia: every article that uses the main athlete infoboxes (basketball, gridiron football, baseball,
     ice hockey, tennis, golf, boxing, MMA, NASCAR, racing, wrestling, swimming, CFL; Special:WhatLinksHere) plus a
     keyword search over 30+ more sports' infoboxes. Wikitext comes from Special:Export (50 pages a call).
     A sentence must say the athlete (by name or pronoun) founded / started / launched / opened / owns a foundation,
     charity, nonprofit or a company, business, restaurant, brand, label, gym, firm... (rules in scan()).
     Not counted: sponsorships, signature shoes, "in partnership with" endorsement lines, stakes in sports teams,
     a relative's foundation or business, memorial funds others set up after a death ("founded by" someone else).
  3. Athlete check: a sports infobox, or a lead sentence that names a sport role before any other job (keeps
     Imran Khan, drops George W. Bush, Henry Ford, Jackie Chan). NFL = name in data/nfl_everyone.json, NBA = name in
     site/data/c_nba_all.json (last name + first initial with an NBA/NFL team in the infobox for spelling variants).
Rarity input: Wikipedia language count (Wikidata sitelinks) per athlete.
Usage: CACHE=/tmp/ventures python3 build/athlete_ventures.py   (needs en.wikipedia.org, query.wikidata.org; ~40 min cold)
"""
import concurrent.futures as cf, hashlib, html, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CACHE = os.environ.get('CACHE', '/tmp/ventures'); RAW = os.path.join(CACHE, 'raw'); os.makedirs(RAW, exist_ok=True)
UA = {'User-Agent': 'scorillion-build/1.0 (https://scorillion.io)'}
WQ = 'https://query.wikidata.org/sparql'
FULL = ['Infobox basketball biography', 'Infobox gridiron football biography', 'Infobox baseball biography',
        'Infobox ice hockey biography', 'Infobox tennis biography', 'Infobox swimmer', 'Infobox golfer', 'Infobox boxer',
        'Infobox martial artist', 'Infobox NASCAR driver', 'Infobox racing driver', 'Infobox professional wrestler',
        'Infobox CFL biography']
SEARCH = ['Infobox football biography', 'Infobox skier', 'Infobox figure skater', 'Infobox gymnast', 'Infobox cyclist',
          'Infobox cricketer', 'Infobox rugby biography', 'Infobox sportsperson', 'Infobox rugby league biography',
          'Infobox volleyball biography', 'Infobox bodybuilder', 'Infobox snowboarder', 'Infobox surfer',
          'Infobox skateboarder', 'Infobox speed skater', 'Infobox F1 driver', 'Infobox motorcycle rider',
          'Infobox Australian rules football biography', 'Infobox handball biography', 'Infobox lacrosse player',
          'Infobox field hockey player', 'Infobox jockey', 'Infobox darts player', 'Infobox snooker player']
SEARCH_WORDS = ['foundation', 'charity', '"non-profit"', 'nonprofit', 'company', 'business', 'brand', 'restaurant',
                '"co-founded"', 'founder', 'entrepreneur']

def http(u, data=None, hdr=None, js=False, tries=5, timeout=180):
    for i in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, data=data, headers={**UA, **(hdr or {})}), timeout=timeout).read().decode()
            return json.loads(b) if js else b
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(5 * (i + 1))
        return None

def sparql(q):
    r = http(WQ, urllib.parse.urlencode({'query': q}).encode(), {'Accept': 'application/sparql-results+json'}, js=True, timeout=300)
    if r is None: sys.exit('Wikidata query failed (try again later): ' + q[:120])
    return r['results']['bindings']

# ---------- 1. Wikidata founders ----------
FOUNDED = 'wd:Q5 ; wdt:P106 ?occ . ?occ wdt:P279* wd:Q2066131 .'
def wikidata():
    rows = sparql('SELECT ?org ?orgLabel ?p ?inst WHERE { ?org wdt:P112 ?p . ?p wdt:P31 ' + FOUNDED +
                  ' OPTIONAL { ?org wdt:P31 ?inst . } SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }')
    time.sleep(5)
    insts = sorted({r['inst']['value'].split('/')[-1] for r in rows if 'inst' in r})
    T = {'Q163740': 'np', 'Q157031': 'np', 'Q708676': 'np',                       # nonprofit, foundation, charity
         'Q4830453': 'bz', 'Q783794': 'bz', 'Q6881511': 'bz', 'Q431289': 'bz',    # business, company, enterprise, brand
         'Q847017': 'sp', 'Q12973014': 'sp'}                                      # sports club / team: not a "business" here
    kind = {}
    for i in range(0, len(insts), 400):
        q = ('SELECT ?c ?t WHERE { VALUES ?c {' + ' '.join('wd:' + x for x in insts[i:i + 400]) + '} VALUES ?t {' +
             ' '.join('wd:' + x for x in T) + '} ?c wdt:P279* ?t . }')
        for r in sparql(q): kind.setdefault(r['c']['value'].split('/')[-1], set()).add(T[r['t']['value'].split('/')[-1]])
        time.sleep(5)
    otype = {}
    for r in rows:
        if 'inst' in r: otype.setdefault(r['org']['value'], set()).update(kind.get(r['inst']['value'].split('/')[-1], ()))
    time.sleep(5)
    art = {r['p']['value']: urllib.parse.unquote(r['art']['value'].split('/wiki/')[1]).replace('_', ' ') for r in sparql(
        'SELECT DISTINCT ?p ?art WHERE { ?org wdt:P112 ?p . ?p wdt:P31 ' + FOUNDED +
        ' ?art schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> . }')}
    wd = {}
    for r in rows:
        o, t = r['org']['value'], art.get(r['p']['value']); ty = otype.get(o, set())
        if not t or 'sp' in ty: continue
        k = 'np' if 'np' in ty else 'bz' if 'bz' in ty else None
        if k and ('founded ' + r['orgLabel']['value']) not in wd.get(t, {}).get(k, []):
            wd.setdefault(t, {'np': [], 'bz': []})[k].append('founded ' + r['orgLabel']['value'])
    return wd

# ---------- 2. Wikipedia titles ----------
def wlh(tpl):
    out, nxt = [], None
    while True:
        p = {'title': 'Special:WhatLinksHere/Template:' + tpl, 'limit': 5000, 'hidelinks': 1, 'hideredirs': 1, 'namespace': 0}
        if nxt: p['offset'] = nxt; p['dir'] = 'next'
        h = http('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(p))
        if not h: break
        t = [html.unescape(x) for x in re.findall(r'<li><bdi dir="ltr"><a href="/wiki/[^"]*" title="([^"]*)"', h)]
        out += t
        m = re.search(r'<a href="([^"]*)"[^>]*>next 5,000', h); m = m and re.search(r'offset=([^"&]+)', m.group(1))
        if not m or not t: break
        nxt = urllib.parse.unquote(html.unescape(m.group(1))); time.sleep(1)
    return out

def search(q):
    out, off = [], 0
    while True:
        h = http('https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode({'search': q, 'fulltext': 1, 'ns0': 1, 'limit': 500, 'offset': off}))
        if not h: break
        t = [html.unescape(x) for x in re.findall(r'mw-search-result-heading"><a href="[^"]*" title="([^"]*)"', h)]
        tot = re.search(r'num-results-total="(\d+)"', h)
        out += t; off += 500
        if not t or off >= min(int(tot.group(1)) if tot else 0, 10000): break
        time.sleep(1)
    return out

def fname(t): return os.path.join(RAW, hashlib.md5(t.encode()).hexdigest())
KEEP = re.compile(r"[Ff]ound(?:ed|ation|er)|[Cc]harit|[Nn]on-?profit|[Bb]usiness|[Cc]ompany|[Rr]estaurant|[Bb]rand|\bowns\b|\bowner\b|[Ee]ntrepreneur|\bopened\b|\blaunched\b|\bFund\b")
def export(titles):
    """Special:Export, 50 pages a call; keeps only pages that could mention a venture (saves disk)."""
    T = [t for t in dict.fromkeys(titles) if not os.path.exists(fname(t)) and not os.path.exists(fname(t) + '.x')]
    def batch(ts):
        x = http('https://en.wikipedia.org/w/index.php?title=Special:Export',
                 urllib.parse.urlencode({'pages': '\n'.join(ts), 'curonly': 1, 'action': 'submit'}).encode(),
                 {'Content-Type': 'application/x-www-form-urlencoded'})
        if not x: return
        for pg in re.findall(r'<page>(.*?)</page>', x, re.S):
            t = html.unescape(re.search(r'<title>(.*?)</title>', pg).group(1))
            m = re.search(r'<text[^>]*>(.*?)</text>', pg, re.S); b = html.unescape(m.group(1)) if m else ''
            if KEEP.search(b): open(fname(t), 'w').write(t + '\n' + b)
            else: open(fname(t) + '.x', 'w').close()
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(batch, [T[i:i + 50] for i in range(0, len(T), 50)]))

def body(t):
    f = fname(t)
    return open(f).read().partition('\n')[2] if os.path.exists(f) else ''

# ---------- 3. sentence rules ----------
def clean(t):
    t=re.sub(r'<!--.*?-->','',t,flags=re.S)
    t=re.sub(r'<ref[^>]*/>','',t); t=re.sub(r'<ref[^>]*>.*?</ref>','',t,flags=re.S)
    for _ in range(6): t=re.sub(r'\{\{[^{}]*\}\}','',t)
    t=re.sub(r'\[\[(?:File|Image|Category):[^\]]*\]\]','',t)
    t=re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]',r'\1',t); t=re.sub(r'\[\[([^\]]*)\]\]',r'\1',t)
    t=re.sub(r"'''?",'',t); t=re.sub(r'<[^>]+>','',t); t=html.unescape(t)
    t=re.sub(r"((?:\b[A-Z][\w']*\.\s){1,4})(?=(?:[A-Z]\w*\s)?(?:Foundation|Fund|Inc|LLC)\b)",lambda m:m.group(1).replace('.',''),t)
    return t
VERB=r'(co-?founded|cofounded|founded|established|launched|started|opened|created|formed|owns|owned|co-owns|co-owned|is the owner of|was the owner of|bought|purchased|acquired|runs|ran|operates|operated)'
ADV=r'(?:(?:also|later|then|subsequently|eventually|recently|has|have|had|would|went on to|helped|together|officially|in \d{4},?)\s+)*'
NP=re.compile(r"(\b[A-Z][\w.'&-]*(?:\s+[A-Z][\w.'&-]*)*\s+(?:Family\s+)?Foundation\b(?!\s+[A-Z])|\b(?:a|an|his|her|their|own|the)\s+(?:[\w-]+\s+){0,3}(?:foundation|charity|charitable organization|non-?profit|not-for-profit|nonprofit organization)\b(?!\s+of\b)|\bnon-?profit\b|\bcharitable foundation\b|\bcharity\b|\bFund\b)")
BZ=re.compile(r"\b(company|companies|business|restaurants?|steakhouse|bar and grill|sports bar|brewery|winery|distillery|vineyard|apparel|clothing (?:line|company|brand)|fashion (?:line|brand|label)|record label|production company|media company|LLC|Inc\b|firm|agency|dealerships?|car dealership|franchises? of|startup|start-up|venture capital|investment (?:firm|company|fund)|real estate (?:company|firm|development)|construction company|insurance agency|bakery|coffee (?:shop|company)|café|tequila|vodka|whiskey|bourbon|wine (?:label|brand)|beverage|energy drink|skincare|cosmetics|sneaker|shoe company|gyms?|fitness (?:center|studio|company)|barbershop|car wash|bank|brand)\b")
NOTBZ=re.compile(r"\b(?:Foundation|charity|non-?profit)\b")

def scan(title, body):
        if not body or body.lower().startswith('#redirect'): return None
        base=re.sub(r'\s*\(.*\)$','',title); parts=base.split()
        names=[re.escape(base)]+[re.escape(parts[-1])] if len(parts)>1 else [re.escape(base)]
        subj=r'\b(?:[Hh]e|[Ss]he|[Tt]hey|'+'|'.join(names)+r')\b'
        txt=clean(body)
        ALIVE=not re.search(r'\|\s*death_date\s*=\s*[{\w]',body)
        he=len(re.findall(r'\b(?:he|his|him)\b',txt,re.I)); she=len(re.findall(r'\b(?:she|her|hers)\b',txt,re.I)); PRON='he' if he>=she else 'she'
        hits={'np':[], 'bz':[]}
        for s in re.split(r'(?<=[.!?])\s+|\n+',txt):
            if len(s)>600: continue
            for m in re.finditer(subj+r"(?:\s*\([^)]*\))?(?:,[^,]{0,80},)?\s+(?:and (?:his|her) [\w ]{2,30}\s+)?"+ADV+r"(?:"+VERB+r"|[^.]{0,70}?\bto\s+(launch|found|open|start|create|form))\b(.{0,170})",s):
                obj=m.group(3); obj=re.split(r'\b(?:after|when|where|while|because|before|but|who)\b',obj)[0]
                v=(m.group(1) or m.group(2)).lower()
                sw=m.group(0).split()[0].lower()
                if sw in ('he','she') and sw!=PRON: continue
                if re.search(r"(?:elder|younger|father|brother|sister|son|daughter|wife|husband|mother|uncle|Mrs\.?|Sr\.)\W*$",s[max(0,m.start()-20):m.start()]): continue
                if re.search(r"signature|in partnership with|endorse",obj[:120]): continue
                if v in ('started','start') and re.match(r'\s*\w+ing\b',obj): continue
                if re.match(r'\s*(?:his|her|their)?\s*(?:career|season|seasons|game|games|playing|to play|college|tenure|time|first|second|third|every|all|at|as|in|on|for|out|off|with|over|under|alongside|behind|ahead|the season|the game|\d)\b',obj): continue
                if v in ('started','opened','created','formed','established') and not re.match(r"\s*(?:(?:a|an|his|her|their|own|the|two|several|three|multiple)\s+)*(?:[\w&'.-]+\s+){0,4}(?:own\s+)?",obj): continue
                if re.match(r"\s*(?:a |an |the )?(?:new |successful |long |lengthy )?(?:partnership|campaign|working|playing|coaching|training camp|relationship|friendship|feud|tradition|trend|streak|podcast|blog|youtube|career|search|fundraiser|petition)",obj): continue
                if v in ('owns','owned','co-owns','co-owned','is the owner of','was the owner of','bought','purchased','acquired','runs','ran','operates','operated') and re.search(r"\b(team|club|franchise|stake|share|interest|NBA|NFL|MLB|NHL|MLS|WNBA|minority|majority|league|ball|clinic|camp)\b",obj[:120]): continue
                np=NP.search(obj[:140]); bz=BZ.search(obj[:70])
                if bz and re.search(r"sponsored by|owned by|\w+'s company|for (?:the|a) company|of (?:the|a) company",obj[:bz.end()]): bz=None
                if re.search(r"in (?:his|her|their) (?:memory|honou?r)|after (?:his|her) death|posthumous|memorial|his (?:widow|family)|her (?:widower|family)",s,re.I): continue
                ev=(s.strip()[:260])
                if np: hits['np'].append(ev)
                elif bz: hits['bz'].append(ev)
        first=re.escape(parts[0]) if len(parts)>1 else None
        if first:
            for m in re.finditer(r"\b"+first+r"(?:\s+(?:and|&)\s+[A-Z]\w+)?(?:\s+[A-Z][\w.'-]*){0,3}\s+"+re.escape(parts[-1])+r"(?:'s)?(?:\s+[A-Z][\w.'&-]*){0,3}\s+(?:Family\s+)?(?:Foundation|Charitable Foundation|Charity|Fund)\b",txt):
                sent=[x for x in re.split(r'(?<=[.!?])\s+|\n+',txt) if m.group(0) in x]
                sent=sent[0] if sent else ''
                if re.search(r"memorial|in (?:his|her|their) (?:memory|honou?r)|after (?:his|her) death|posthumous",sent,re.I): continue
                if (re.search(subj+r"[^.]{0,40}\b(?:co-?founded|founded|established|launched|started|created|formed|set up)\b|"+re.escape(parts[-1])+"'s (?:foundation|charity)",sent) or (ALIVE and not re.search(r"founded by|established by|created by|started by",sent))) and not re.search(r"widow|his family|her family|was (?:founded|established|created)|(?:founded|established|created|started|launched) by",sent): hits['np'].append(m.group(0)); break
        m=re.search(r"\b(?:his|her)\s+(?:own\s+)?(?:charitable\s+|non-?profit\s+)?(?:foundation|charity|non-?profit organization)(?:,\s+(?:the\s+)?[A-Z\"]|\s+(?:called|named)\s|\s+[A-Z][\w']+\s+(?:Foundation|Fund))[^.]{0,80}",txt)
        if m and not re.search(r"charity work|foundation of|charity (?:match|game|event)",m.group(0)): hits['np'].append(m.group(0))
        m=re.search(r"\b(?:his|her)\s+own\s+(?:[\w-]+\s+){0,2}(?:company|business|restaurant|brand|clothing line|(?:fashion|apparel|shoe|sneaker|skincare|beauty|wine|cosmetics|jewelry) line|record label|agency|firm|winery|brewery|gym|bar|production company|label)\b[^.]{0,80}",txt)
        if m and not re.search(r"his own (?:business|company) as a (?:coach|player)|signature",m.group(0)): hits['bz'].append(m.group(0))
        if hits['np'] or hits['bz']:
            tm=re.search(r'\{\{\s*Infobox ([^|\n]*)',body)
            return {'np':hits['np'][:3],'bz':hits['bz'][:3],'ib':tm.group(1).strip() if tm else ''}

        return None

# ---------- 4. athlete check ----------
SPORT_IB=re.compile(r"(?<!chess )(?<!religious )biography|sportsperson|martial artist|wrestler|cyclist|racing driver|f1 driver|cricketer|swimmer|ice hockey|boxer|nascar|motorcycle rider|gymnast|skater|climber|volleyball|golfer|sumo|lacrosse|judoka|badminton|skier|npb|le mans|surfer|wrc driver|skateboarder|baseball player|speedway|curler|motocross|field hockey|biathlete|^athlete|jockey|handball|mlb player|snowboarder|tennis|darts|snooker|bodybuilder|rugby|sailor|rower|fencer|diver|triathlete|canoeist|equestrian|weightlifter|archer|shooter|table tennis|softball|bobsledder|luger|footballer|player$",re.I)
NOT_IB=re.compile(r"chess|go player|religious|officeholder|royalty|noble|politician|scientist|military|artist|writer|actor|academic|engineer|criminal|astronaut|announcer|coach",re.I)
ATH=r"(?:professional |former |retired |olympic |amateur |college |american |racing |track and field )*(?:[\w-]+ )?(?:football(?:er)?|soccer|basketball|baseball|ice hockey|hockey|tennis|golf(?:er)?|boxer|wrestler|racing driver|cyclist|swimmer|athlete|sprinter|runner|skier|skater|gymnast|martial artist|fighter|jockey|cricketer|rugby|player|bodybuilder|skateboarder|surfer|snowboarder|quarterback|pitcher|linebacker|mountaineer|climber|marathoner|sailor|rower|driver)"
def infobox(body):
    x=re.search(r'\{\{\s*Infobox[ _]+([^|\n}<]*)',body,re.I); return x.group(1).strip().lower() if x else ''
def lead(body):
    body=body[:20000]
    t=re.sub(r'\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}','',body,flags=re.S)
    t=re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>','',t,flags=re.S); t=re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]',r'\1',t); t=re.sub(r'\[\[([^\]]*)\]\]',r'\1',t)
    for para in t.split('\n'):
        p=para.strip()
        if p and not p.startswith(('[[','{','|','}','<','=','!','*')) and re.search(r"\b(is|was)\b",p): return re.sub(r"'''?",'',p)[:400]
    return ''
def is_athlete(body):
    ib=infobox(body)
    if ib and SPORT_IB.search(ib) and not NOT_IB.search(ib): return True,ib
    l=lead(body)
    m=re.search(r"\b(?:is|was) (?:an?|the) ([^.;]{0,140})",l)
    if not m: return False,ib
    desc=m.group(1).lower()
    if re.search(r"professional wrestler|bodybuilder",desc): return True,ib or 'lead'   # Sarah, Dec 18: The Rock and Arnold count
    # first role named must be athletic: athlete word appears before any non-sport occupation
    a=re.search(ATH,desc); o=re.search(r"politician|businessm[ae]n|business ?(?:wo)?man|entrepreneur|industrialist|actor|actress|singer|rapper|musician|engineer|executive|lawyer|journalist|writer|author|king|prince|monarch|president|aviator|inventor|designer|producer|film|comedian|television|founder|philanthropist|investor|chess",desc)
    if a and (not o or a.start()<o.start()): return True,ib or 'lead'
    if re.search(r"\bformer (?:professional |pro |collegiate |college |american )*(?:football|basketball|baseball|hockey|soccer|tennis|wrestler|boxer|athlete|bodybuilder|player|footballer)",desc) and not re.search(r'politician|president|king|prince|governor|senator',desc): return True,ib or 'lead-former'
    return False,ib
def actor_first(body):
    l=lead(body); m=re.search(r"\b(?:is|was) (?:an?|the) ([^.;]{0,160})",l)
    if not m: return False
    desc=m.group(1).lower(); a=re.search(ATH,desc)
    o=re.search(r"politician|businessm[ae]n|actor|actress|singer|rapper|musician|film director|filmmaker|comedian|television (?:host|personality)|king|prince|monarch|president|stuntman",desc)
    if re.search(r"actor|actress|filmmaker|stunt",desc) and 'martial artist' in desc and not re.search(r"fighter|kickboxer|boxer|wrestler|champion|olympi|judoka|competitor|mixed martial",desc): return True
    if re.search(r"wrestler|bodybuilder",desc): return False   # Sarah, Dec 18: The Rock and Arnold count
    return bool(o and (not a or o.start()<a.start()))


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b([a-z])\.\s*(?=[a-z]\.)', r'\1', s)
    s = re.sub(r'[^a-z0-9 ]', '', s.replace('.', '').replace('-', ' '))
    s = re.sub(r'\s+(jr|sr|ii|iii|iv)$', '', s.strip())
    return re.sub(r'\s+', ' ', s)
NBA_TEAMS = r"Hawks|Celtics|Nets|Hornets|Bulls|Cavaliers|Mavericks|Nuggets|Pistons|Warriors|Rockets|Pacers|Clippers|Lakers|Grizzlies|Heat|Bucks|Timberwolves|Pelicans|Knicks|Thunder|Magic|76ers|Suns|Trail Blazers|Kings|Spurs|Raptors|Jazz|Wizards|SuperSonics|Bullets|Braves|Royals|Nationals|Bobcats|Packers|Zephyrs|Stags|Olympians|Capitols|Steamrollers|Ironmen|Jets|Rebels|Falcons|Huskies|Bombers|Redskins|Blackhawks"
NFL_TEAMS = r"Cardinals|Falcons|Ravens|Bills|Panthers|Bears|Bengals|Browns|Cowboys|Broncos|Lions|Packers|Texans|Colts|Jaguars|Chiefs|Raiders|Chargers|Rams|Dolphins|Vikings|Patriots|Saints|Giants|Jets|Eagles|Steelers|49ers|Seahawks|Buccaneers|Titans|Commanders|Redskins|Oilers|Yanks|Dodgers|Bulldogs|Staleys|Racers|Duluth|Yellow Jackets|Spartans|Steam Roller|Portsmouth"
def li(n): w = n.split(); return (w[-1], w[0][0]) if len(w) > 1 else None
def infobox_text(bd):
    i = bd.find('{{Infobox'); x = bd[i:i + 6000] if i >= 0 else ''
    return '\n'.join(l for l in x.split('\n') if 'draft' not in l)

def sitelinks(titles):
    out = {}
    for i in range(0, len(titles), 300):
        vals = ' '.join('<https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe="(),'!*-._~:") + '>' for t in titles[i:i + 300])
        for b in sparql('SELECT ?a ?sl WHERE { VALUES ?a {' + vals + '} ?a schema:about ?p . ?p wikibase:sitelinks ?sl . }'):
            out[urllib.parse.unquote(b['a']['value'].split('/wiki/')[1]).replace('_', ' ')] = int(b['sl']['value'])
    return out

def main():
    NFL = {norm(n) for n in json.load(open(os.path.join(ROOT, 'data', 'nfl_everyone.json')))['players']}
    NBA = {norm(e[0]) for e in json.load(open(os.path.join(ROOT, 'site', 'data', 'c_nba_all.json')))}
    NFL_LI = {li(n) for n in NFL if li(n)}; NBA_LI = {li(n) for n in NBA if li(n)}
    print('wikidata...', flush=True); wd = wikidata()
    titles = list(wd)
    for tpl in FULL:
        r = wlh(tpl); titles += r; print(' ', tpl, len(r), flush=True)
    for tpl in SEARCH:
        for w in SEARCH_WORDS:
            titles += search(f'hastemplate:"{tpl}" {w}'); time.sleep(1)
    titles = list(dict.fromkeys(titles)); print('articles', len(titles), flush=True)
    export(titles)
    A = {}
    for t in titles:
        b = body(t)
        r = scan(t, b) if b else None
        if r or t in wd:
            a = A.setdefault(t, {'np': [], 'bz': []})
            if r: a['np'] += r['np']; a['bz'] += r['bz']
            if t in wd: a['np'] += wd[t]['np']; a['bz'] += wd[t]['bz']
    out = {}
    for t, a in A.items():
        bd = body(t); ok, ib = is_athlete(bd)
        if not ok: continue
        base = re.sub(r'\s*\(.*\)$', '', t); n = norm(base)
        nf = norm(base.split()[0] + ' ' + base.split()[-1]) if len(base.split()) > 2 else n
        lg = []
        if ((n in NFL or nf in NFL) or (li(n) in NFL_LI and re.search(NFL_TEAMS, infobox_text(bd)))) and re.search(r'nfl|gridiron|american football', ib + ' ' + bd[:3000].lower()) and re.search(r'National Football League|\bNFL\b', bd): lg.append('nfl')
        if ((n in NBA or nf in NBA) or (li(n) in NBA_LI and re.search(NBA_TEAMS, infobox_text(bd)))) and re.search(r'basketball', ib + ' ' + bd[:3000].lower()) and re.search(r'National Basketball Association|\bNBA\b', bd): lg.append('nba')
        if not lg and actor_first(bd): continue
        out[t] = {'n': base, 'lg': lg, 'np': [x[:200] for x in dict.fromkeys(a['np'])][:2], 'bz': [x[:200] for x in dict.fromkeys(a['bz'])][:2]}
    sl = sitelinks(sorted(out))
    for t, v in out.items(): v['sl'] = sl.get(t, 0)
    json.dump(dict(sorted(out.items())), open(os.path.join(ROOT, 'data', 'athlete_ventures.json'), 'w'), ensure_ascii=False, indent=0)
    c = lambda f: sum(1 for v in out.values() if f(v))
    print('athletes', len(out), 'business', c(lambda v: v['bz']), 'charity', c(lambda v: v['np']))
    for L in ('nfl', 'nba'): print(' ', L, 'business', c(lambda v: L in v['lg'] and v['bz']), 'charity', c(lambda v: L in v['lg'] and v['np']))

if __name__ == '__main__':
    main()
