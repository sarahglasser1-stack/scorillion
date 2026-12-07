"""NBA honors + College Football Hall of Fame from Wikipedia -> data/nba_honors.json, data/cfb_hof.json.

python3 build/wiki_honors.py [cache_dir]
Run after each NBA season (All-NBA/All-Defense/All-Rookie in May, contests in February) and after each
College Football Hall of Fame class. Wikipedia rate-limits (429), so the script sleeps between pages.
Players are matched to NBA.com names (data/nba.json); a few Wikipedia names are mapped by hand in MAP.
"""
import json, os, re, sys, time, unicodedata
import requests

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
UA = {'User-Agent': 'scorillion-build/1.0 (sports trivia data build)'}
CACHE = sys.argv[1] if len(sys.argv) > 1 else None

PAGES = {  # key: (page, section start, section end)
    'allnba': ('All-NBA_Team', '==Selections==', '== Most selections'),
    'alldef': ('NBA_All-Defensive_Team', '==Selections==', '== Most selections'),
    'rookie': ('NBA_All-Rookie_Team', '==Selections==', '==See also'),
    'three': ('Three-Point_Contest', '==All-time participants', '==Records'),
}
MAP = {'Jimmy Butler': 'Jimmy Butler III', 'Penny Hardaway': 'Anfernee Hardaway', 'World B. Free': 'World Free', 'Frank Baumholtz': 'Frankie Baumholtz',
       'Chick Halbert': 'Chuck Halbert', 'Bobby Hansen': 'Bob Hansen', 'Roger Mason': 'Roger Mason Jr.', 'Lew Alcindor': 'Kareem Abdul-Jabbar',
       'Akeem Olajuwon': 'Hakeem Olajuwon', 'Tommy Burleson': 'Tom Burleson', 'Metta Sandiford-Artest': 'Metta World Peace', 'Ron Artest': 'Metta World Peace',
       'Satch Sanders': 'Thomas Sanders', 'Clarence Weatherspoon': 'Clar. Weatherspoon', 'Dino Rađa': 'Dino Radja', 'Bones McKinney': 'Horace McKinney',
       'Fred Scolari': 'Freddie Scolari', 'Ken Sailors': 'Kenny Sailors', 'Clifford R. Robinson': 'Clifford Robinson'}
NOT_PLAYER = re.compile(r'Hawks|Bullets|Nets|Braves|Bobcats|Hornets|Bulls|Stags|Royals|Cavaliers|Rebels|Mavericks|Nuggets|Falcons|Pistons|Warriors|Rockets|Pacers|'
                        r'Kings|Clippers|Grizzlies|Heat|Bucks|Timberwolves|Jazz|Pelicans|Knicks|Thunder|Magic|Suns|Blazers|Olympians|Packers|Zephyrs|SuperSonics|'
                        r'Raptors|Wizards|Spurs|76ers|Nationals|Capitols|Steamrollers|Ironmen|Huskies|Bombers|Jets|Celtics|Lakers|Blackhawks|Times|Republic|'
                        r'Factbook|Hall of Fame|File:|Image:|ESPN|Liberty|Sports|List of|Associated|Award|Sky|Fever|Mercury|Sparks|Lynx|Storm|Aces|Mystics|Dream|Sun|Wings|'
                        r'Valkyries|Contest|Weekend|Game|Arena|Center|Garden|League|Association|Basketball|Dunk|College|University')


def wikitext(page):
    fn = CACHE and os.path.join(CACHE, page + '.json')
    if fn and os.path.exists(fn): return json.load(open(fn))['parse']['wikitext']
    for i in range(6):
        r = requests.get('https://en.wikipedia.org/w/api.php', params=dict(action='parse', page=page, prop='wikitext', format='json', formatversion=2, redirects=1), headers=UA, timeout=60)
        if r.status_code == 200: time.sleep(20); return r.json()['parse']['wikitext']
        time.sleep(30 * (i + 1))
    raise RuntimeError(f'{page}: HTTP {r.status_code}')


def norm(s):
    s = s.replace('ð', 'd').replace('đ', 'd')
    return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())


def main():
    NB = json.load(open(D + 'nba.json'))
    known = {}
    for blob in (NB['pi'], NB['w']):
        for l in blob.split('\n'):
            f = l.split('|')
            if len(f) > 2: n = (f[0] + ' ' + f[1]).strip(); known[norm(n)] = n
    out = {}
    for k, (page, a, b) in PAGES.items():
        w = wikitext(page); i = w.find(a); j = w.find(b, i)
        if i < 0 or j < 0: raise RuntimeError(f'{page}: sections {a!r}/{b!r} not found')
        got = set()
        cands = [(re.sub(r'\s*\(.*\)$', '', m.group(1)).strip(), m.group(2) or '') for m in re.finditer(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', w[i:j])]
        cands += [(m.group(1).strip() + ' ' + m.group(2).strip(), '') for m in re.finditer(r'\{\{sortname\|([^|}]+)\|([^|}]+)', w[i:j])]
        for t, disp in cands:
            if re.search(r'\d', t) or NOT_PLAYER.search(t): continue
            t = MAP.get(t, t)
            if norm(t) in known: got.add(known[norm(t)])
            elif norm(disp) in known: got.add(known[norm(disp)])
            elif re.fullmatch(r"[A-Z][\w.'’-]+( [A-Z][\w.'’-]+){1,3}", t): got.add(t)  # real player Wikipedia names that NBA.com spells differently
        out[k] = sorted(got); print(k, len(got))
    json.dump(out, open(D + 'nba_honors.json', 'w'), ensure_ascii=False, indent=0)
    w = wikitext('List_of_College_Football_Hall_of_Fame_inductees_(players,_A–K)')
    hof = set()
    for row in w.split('\n|-'):
        m = re.match(r'\s*\n\|\s*\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', row)
        if m:
            n = (m.group(2) or m.group(1)).strip()
            if '"' in n: n = re.sub(r'\s*\(.*\)$', '', m.group(1)).strip()
            hof.add(n)
    print('cfb_hof', len(hof))
    json.dump(dict(players=sorted(hof)), open(D + 'cfb_hof.json', 'w'), ensure_ascii=False, indent=0)


if __name__ == '__main__': main()
