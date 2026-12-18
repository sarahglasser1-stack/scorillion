"""Sources for PLAY WOMEN'S (Sarah, Dec 18: "maybe we just do women's sports as a whole?", card: PLAY WOMEN'S, WNBA-led).
Writes data/womens_wiki.json:
  cats:  {key: [article titles]}  Wikipedia category members (api.php list=categorymembers), one per women's list
  oly:   {games: [[name, sport, country, medal]]}  women's medalists 2018-2026 from Wikipedia's "List of <Games> medal winners"
         (rendered tables: a "Women's events" table, or an event named "Women's ...", or an all-women sport)
  wnba:  {WNBA.com name: {t: title, ht: inches, bp: birth place, col: [colleges]}}  from each WNBA player's Wikipedia infobox
Rerun each offseason:  python3 build/wiki_womens.py"""
import json, os, re, sys, time, html, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
H = {'User-Agent': 'scorillion-build/1.0 (daily sports trivia; data build)'}
OUT = D + 'womens_wiki.json'

CATS = {
  # soccer
  'nwsl': ["National Women's Soccer League players"],
  'nwsl_Portland Thorns': ['Portland Thorns FC players'], 'nwsl_Chicago Stars': ['Chicago Red Stars players', 'Chicago Stars FC players'],
  'nwsl_North Carolina Courage': ['North Carolina Courage players'], 'nwsl_Seattle Reign': ['Seattle Reign FC players'],
  'nwsl_Washington Spirit': ['Washington Spirit players'], 'nwsl_Orlando Pride': ['Orlando Pride players'],
  'nwsl_Houston Dash': ['Houston Dash players'], 'nwsl_Gotham FC': ['Gotham FC players'], 'nwsl_Kansas City Current': ['Kansas City Current players'],
  'nt_the USA': ["United States women's international soccer players"], 'nt_England': ["England women's international footballers"],
  'nt_Canada': ["Canada women's international soccer players"], 'nt_Germany': ["Germany women's international footballers"],
  'nt_Brazil': ["Brazil women's international footballers"], 'nt_Japan': ["Japan women's international footballers"],
  'nt_Australia': ["Australia women's international soccer players"], 'nt_France': ["France women's international footballers"],
  'nt_Spain': ["Spain women's international footballers"], 'nt_Sweden': ["Sweden women's international footballers"],
  'nt_Norway': ["Norway women's international footballers"], 'nt_Mexico': ["Mexico women's international footballers"],
  'wwc': ["%d FIFA Women's World Cup players" % y for y in (1991, 1995, 1999, 2003, 2007, 2011, 2015, 2019, 2023)],
  # tennis
  'slam_dbl': ["Grand Slam (tennis) champions in women's doubles"],
  'ten_the USA': ['American female tennis players'], 'ten_Australia': ['Australian female tennis players'],
  'ten_Great Britain': ['British female tennis players', 'English female tennis players', 'Scottish female tennis players', 'Welsh female tennis players'],
  'ten_Germany': ['German female tennis players'], 'ten_France': ['French female tennis players'], 'ten_Russia': ['Russian female tennis players'],
  'ten_the Czech Republic': ['Czech female tennis players'], 'ten_Spain': ['Spanish female tennis players'], 'ten_Italy': ['Italian female tennis players'],
  'ten_Japan': ['Japanese female tennis players'], 'ten_Canada': ['Canadian female tennis players'], 'ten_China': ['Chinese female tennis players'],
  # golf
  'lpga': ['LPGA Tour golfers'], 'golf_the USA': ['American female golfers'], 'golf_Sweden': ['Swedish female golfers'],
  'golf_England': ['English female golfers'], 'golf_Australia': ['Australian female golfers'], 'golf_Japan': ['Japanese female golfers'],
  'golf_South Korea': ['South Korean female golfers'], 'golf_Scotland': ['Scottish female golfers'],
  # other pro / national teams
  'vb_usa': ["American women's volleyball players"], 'gym_usa': ['American female artistic gymnasts'],
  'swim_usa': ['American female swimmers'], 'sprint_usa': ['American female sprinters'], 'fig_usa': ['American female single skaters'],
  'ski_usa': ['American female alpine skiers'], 'soft_usa': ['American softball players'],
  'nt_hockey_Canada': ["Canada women's national ice hockey team players"], 'nt_hockey_the USA': ["United States women's national ice hockey team players"],
  'pwhl': ['Professional Women\'s Hockey League players', 'PWHL Boston players', 'PWHL Minnesota players', 'PWHL Montreal players',
           'PWHL New York players', 'PWHL Ottawa players', 'PWHL Toronto players', 'Boston Fleet players', 'Minnesota Frost players',
           'Montreal Victoire players', 'New York Sirens players', 'Ottawa Charge players', 'Toronto Sceptres players'],
  'ncaa_wbb_aa': ["NCAA Division I women's basketball All-Americans"],
}
OLY = {'2018 Winter': 'List_of_2018_Winter_Olympics_medal_winners', '2020 Summer': 'List_of_2020_Summer_Olympics_medal_winners',
       '2022 Winter': 'List_of_2022_Winter_Olympics_medal_winners', '2024 Summer': 'List_of_2024_Summer_Olympics_medal_winners',
       '2026 Winter': 'List_of_2026_Winter_Olympics_medal_winners'}
WOMEN_ONLY = {'Artistic swimming', 'Synchronized swimming', 'Rhythmic gymnastics', 'Softball'}

def get(url, tries=8):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60).read()
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(4 * (i + 1))

def members(cat):
    out, cont = [], {}
    while True:
        q = dict(action='query', list='categorymembers', cmtitle='Category:' + cat, cmlimit='500', format='json', cmtype='page', **cont)
        d = json.loads(get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(q)))
        out += [m['title'] for m in d.get('query', {}).get('categorymembers', [])]
        if 'continue' not in d: return out
        cont = {'cmcontinue': d['continue']['cmcontinue']}; time.sleep(.4)

def oly_women(page):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(get(f'https://en.wikipedia.org/w/index.php?title={page}&action=render'), 'html.parser')
    rows = []
    for t in s.find_all('table'):
        hdr = [c.get_text(' ', strip=True) for c in (t.find('tr') or t).find_all(['th', 'td'])]
        if not hdr or hdr[0] not in ('Event', 'Games', 'Discipline', 'Events') or 'Gold' not in hdr: continue
        sport = t.find_previous('h2'); sport = sport.get_text(' ', strip=True).replace('[edit]', '').strip() if sport else ''
        tabw = False
        cap = t.caption.get_text(' ', strip=True).lower() if t.caption else ''
        if cap:
            tabw = cap.startswith('women')
            if not tabw and not re.match(r'men|mixed|open', cap): cap = ''
        for h in ([] if cap else  t.find_all_previous(['h2', 'h3', 'h4', 'h5'])):
            if h.name == 'h2': break
            x = h.get_text(' ', strip=True).lower()
            if 'women' in x and 'mixed' not in x: tabw = True; break
            if re.search(r"\bmen|mixed|open", x): break
        for r in t.find_all('tr')[1:]:
            cells = r.find_all(['th', 'td'])
            if not cells: continue
            ev = cells[0].get_text(' ', strip=True)
            w = tabw or ev.lower().startswith("women") or sport in WOMEN_ONLY
            if not w or ev.lower().startswith(("men", "mixed", "open")) and not tabw: continue
            if tabw and ev.lower().startswith(('men', 'mixed')): continue
            medals = [c for c in cells[1:] if c.find('a')]
            for med, c in zip(('G', 'S', 'B', 'B'), medals[:4]):
                ctry, ppl = '', []
                for a in c.find_all('a'):
                    href = urllib.parse.unquote(a.get('href', '').split('/wiki/')[-1]); tx = a.get_text(' ', strip=True)
                    if not tx or not href or href.startswith(('File:', 'Special:')): continue
                    if '_at_the_' in href or 'Olympics' in href: ctry = ctry or tx; continue
                    if re.search(r'national|team', href, re.I): continue
                    ppl.append((tx, href.replace('_', ' ')))
                rows += [[tx, sport, ctry, med, h] for tx, h in ppl]
    return rows

INFO = re.compile(r'\|[ \t]*(height_ft|height_in|birth_place|college|highschool|high_school)[ \t]*=[ \t]*([^\n|]*(?:\|[^\n]*\]\][^\n]*)?)')
def export(titles):
    body = urllib.parse.urlencode(dict(pages='\n'.join(titles), curonly=1, action='submit')).encode()
    for i in range(8):
        try:
            x = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/index.php?title=Special:Export', data=body, headers=H), timeout=120).read().decode()
            return {html.unescape(m.group(1)): html.unescape(m.group(2)) for m in re.finditer(r'<title>(.*?)</title>.*?<text[^>]*>(.*?)</text>', x, re.S)}
        except Exception: time.sleep(5 * (i + 1))
    return {}
def links(v): return [re.sub(r'\s*\(.*?\)$', '', a.split('|')[0]).strip() for a in re.findall(r'\[\[([^\]]+)\]\]', v)]
def wnba_bios():
    NB = json.load(open(D + 'nba.json'))
    names = [' '.join(f[:2]).strip() for f in (l.split('|') for l in NB['w'].strip().split('\n'))]
    inf = json.load(open(D + 'hoops_pos_infobox.json'))
    titles = {n: (inf.get(n) or {}).get('t') or n for n in names}
    out = {}; tl = list(dict.fromkeys(titles.values()))
    for i in range(0, len(tl), 50):
        got = export(tl[i:i + 50]); time.sleep(1)
        for n in names:
            t = titles[n]
            if t not in got: continue
            tx = got[t]
            if '#REDIRECT' in tx[:20].upper():
                continue
            if 'WNBA' not in tx: continue   # namesake guard
            f = {}
            for k, v in INFO.findall(tx):
                if v.strip(): f.setdefault(k, v)
            r = {'t': t}
            try:
                ft = int(re.sub(r'\D', '', f.get('height_ft', '')) or 0); inch = int(re.sub(r'[^\d]', '', f.get('height_in', '').split('.')[0]) or 0)
                if 4 <= ft <= 7: r['ht'] = ft * 12 + inch
            except ValueError: pass
            if f.get('birth_place'): r['bp'] = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', f['birth_place']).strip()
            if f.get('college'): r['col'] = links(f['college']) or [x.strip() for x in re.split(r'\(|<br|,', f['college'])[:1] if x.strip()]
            out[n] = r
        print('wnba bios', i + 50, len(out), flush=True)
    return out

if __name__ == '__main__':
    have = json.load(open(OUT)) if os.path.exists(OUT) else {}
    what = sys.argv[1:] or ['cats', 'oly', 'wnba']
    if 'cats' in what:
        cats = have.get('cats', {})
        for k, cs in CATS.items():
            if k in cats and cats[k]: continue
            got = []
            for c in cs:
                try: got += members(c)
                except Exception as e: print('fail', c, e)
            cats[k] = sorted(set(x for x in got if not x.startswith(('List of', 'Category:'))))
            print(k, len(cats[k]), flush=True)
        have['cats'] = cats; json.dump(have, open(OUT, 'w'), ensure_ascii=False)
    if 'oly' in what:
        have['oly'] = {g: oly_women(p) for g, p in OLY.items()}
        print({g: len(v) for g, v in have['oly'].items()}); json.dump(have, open(OUT, 'w'), ensure_ascii=False)
    if 'wnba' in what:
        have['wnba'] = wnba_bios(); json.dump(have, open(OUT, 'w'), ensure_ascii=False)
