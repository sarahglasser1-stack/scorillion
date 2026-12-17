"""Basketball positions from each NBA/WNBA player's own Wikipedia article -> data/hoops_pos_infobox.json
{roster name: {"t": article title, "p": "GF"}}.

Why (Sarah, Dec 16): Marcelo Huertas (Lakers PG 2015-17) missed "Lakers guard" because NBA.com calls him "Marcelo Huertas" while
Wikipedia's position categories list "Marcelinho Huertas", so the name never matched. Same for Anfernee/Penny Hardaway, Flip Murray,
Al Attles..., and some current players (Brandin Podziemski) have an infobox position but no position category at all.
This reads every roster player's article (NBA.com name -> data/fame.json's Wikipedia title, else the name itself, else
"<name> (basketball)"), takes the infobox position / career_position fields plus the page's own position categories, and keeps
the page only if it is a basketball biography that names one of the player's NBA/WNBA teams (namesake guard).
more.py unions this with data/hoops_pos_wiki.json for the team x position prompts. Rerun each offseason.
  python3 build/wiki_hoops_infobox.py"""
import html, json, os, re, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data') + '/'
EXPORT = 'https://en.wikipedia.org/w/index.php?title=Special:Export'   # bulk wikitext; api.php answers 429 from the cloud


def export(titles):
    """{title: wikitext} for one batch via Special:Export (no redirect following)"""
    body = urllib.parse.urlencode(dict(pages='\n'.join(titles), curonly=1, action='submit')).encode()
    for i in range(8):
        try:
            x = urllib.request.urlopen(urllib.request.Request(EXPORT, data=body, headers={'User-Agent': 'scorillion-build/1.0 (data refresh)'}),
                                       timeout=120).read().decode()
            break
        except Exception as e:
            print('  wiki export', type(e).__name__, getattr(e, 'code', ''), 'retry', i + 1, flush=True)
            time.sleep(30 * (i + 1))
    else:
        raise RuntimeError('wikipedia export unreachable')
    out = {}
    for pg in re.findall(r'<page>(.*?)</page>', x, re.S):
        t = html.unescape(re.search(r'<title>(.*?)</title>', pg).group(1))
        m = re.search(r'<text[^>]*>(.*?)</text>', pg, re.S)
        out[t] = html.unescape(m.group(1)) if m else ''
    return out


def fetch(titles):
    """{asked title: (final title, wikitext)} for titles that exist (one redirect hop followed)"""
    norm_t = lambda t: (t[:1].upper() + t[1:]).replace('_', ' ')
    raw = {}
    for i in range(0, len(titles), 50):
        raw.update(export([norm_t(t) for t in titles[i:i + 50]])); time.sleep(1)
    redir = {}
    for t, txt in raw.items():
        m = re.match(r'\s*#REDIRECT\s*\[\[([^\]|#]+)', txt, re.I)
        if m: redir[t] = norm_t(m.group(1).strip())
    need = sorted({v for v in redir.values() if v not in raw})
    for i in range(0, len(need), 50):
        raw.update(export(need[i:i + 50])); time.sleep(1)
    out = {}
    for t in titles:
        f = redir.get(norm_t(t), norm_t(t))
        if raw.get(f) and not f in redir: out[t] = (f, raw[f])
    return out


# earlier names of franchises NBA.com files under today's name (namesake guard for un-mapped names)
OLD = {'Thunder': ['SuperSonics', 'Sonics'], 'Kings': ['Royals'], 'Hawks': ['Blackhawks'], 'Pistons': ['Pistons'], 'Wizards': ['Bullets', 'Packers', 'Zephyrs'],
       '76ers': ['Nationals'], 'Grizzlies': ['Grizzlies'], 'Pelicans': ['Hornets'], 'Hornets': ['Bobcats'], 'Jazz': ['Jazz'], 'Nets': ['Americans'],
       'Clippers': ['Braves'], 'Rockets': ['Rockets'], 'Warriors': ['Warriors'], 'Sparks': [], 'Aces': ['Stars', 'Silver Stars'], 'Wings': ['Shock', 'Shock'],
       'Sun': ['Miracle']}
WORD = {'G': r'guard', 'F': r'forward', 'C': r'center|centre'}


def positions(txt):
    p = set()
    fields = ' '.join(re.findall(r'\|\s*(?:career_position|position)\s*=([^\n]*)', txt))
    cats = ' '.join(re.findall(r'\[\[Category:\s*((?:Point|Shooting) guards|(?:Small|Power) forwards|Guards \(basketball\)|Forwards \(basketball\)|Centers \(basketball\))', txt))
    for s in (fields, cats):
        s = re.sub(r'<!--.*?-->', '', s).lower()
        for k, w in WORD.items():
            if re.search(r'\b(?:' + w + r')s?\b', s): p.add(k)
    return ''.join(sorted(p, key='GFC'.index))


def main():
    NB = json.load(open(D + 'nba.json')); F = json.load(open(D + 'fame.json'))
    teams = {}
    for blob in (NB['fp'], NB['wfp']):
        for team, names in blob.items():
            nick = team.split('#')[0].split()[-1]
            for n in names.split(';'):
                if n: teams.setdefault(n, set()).add(nick)
    names = sorted(teams)

    def ok(n, txt, attempt):
        if not re.search(r'\{\{\s*Infobox basketball biography', txt, re.I): return False
        if attempt == 'fame': return True   # fame.json already tied this NBA.com name to this article
        nicks = set(teams[n]) | {o for t in teams[n] for o in OLD.get(t, ())}
        return any(re.search(r'\b' + re.escape(t) + r'\b', txt) for t in nicks)
    res = {}
    for attempt in ('fame', 'plain', 'basketball'):
        todo = [n for n in names if n not in res]
        ask = {}
        for n in todo:
            if attempt == 'fame':
                t = (F.get(n + '|basketball') or [None])[0] or (F.get(n + '|any') or [None])[0]
                if t: ask[n] = t
            elif attempt == 'plain': ask[n] = n
            else: ask[n] = n + ' (basketball)'
        got = fetch(sorted(set(ask.values())))
        for n, t in ask.items():
            if t in got and ok(n, got[t][1], attempt):
                p = positions(got[t][1])
                if p: res[n] = dict(t=got[t][0], p=p)
        print(attempt, len(ask), '->', len(res), flush=True)
    json.dump(dict(sorted(res.items())), open(D + 'hoops_pos_infobox.json', 'w'), ensure_ascii=False, indent=0)
    print('players', len(names), 'with a position', len(res))


if __name__ == '__main__':
    main()
