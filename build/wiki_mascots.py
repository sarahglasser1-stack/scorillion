"""data/mascots_wiki.json: sports mascots from Wikipedia's mascot lists (Sarah, Dec 9: rebuild the hand-written mascot list from a
real source; Dec 16: pro, minor, college, all levels). {league: [names]}.
Pages: List of NFL / NBA / NHL / Major League Baseball (current + former) / WNBA / Nippon Professional Baseball / association
football / college (US) mascots, List of Olympic mascots, List of FIFA World Cup official mascots, plus the Wikipedia mascot
categories (Basketball / Ice hockey / Minor League Baseball / Association football / College mascots in the United States /
Olympic / Paralympic / FIFA World Cup mascots).
Minor-league teams have no Wikipedia list, so only the minor-league mascots with their own article are in.
Run: python3 build/wiki_mascots.py   (rerun each offseason)"""
import io, json, os, re, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import get, members
raw = lambda t: get('https://en.wikipedia.org/w/index.php?title=' + t.replace(' ', '_') + '&action=raw') or ''

def plain(c):
    c = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', c, flags=re.S)
    c = re.sub(r'\{\{(?:Anchor|anchor)\|[^}]*\}\}', '', c)
    c = re.sub(r'\{\{[^{}]*\}\}', '', c)
    c = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', c)
    c = re.sub(r"'''?|<[^>]+>", '', c)
    return re.sub(r'\s+', ' ', c).strip(' |!-–:;,.')

def split(s):
    s = re.sub(r'\([^)]*\)', '', plain(re.sub(r'\[(?:\d+|[a-z])\]', '', s)))
    s = re.split(r' [–—] ', s)[0]   # "Bowser – Boomer's counterpart"
    out = []
    for p in re.split(r',|;|\band\b|&|/|\bor\b', re.sub(r'\[\d+\]|\[\[|\]\]', '', s)):
        p = plain(p).strip(' "()')
        if 1 < len(p) < 40 and not re.search(r'^(none|n/a|no mascot|vacant|tba|the|human figures|animals|monsters and other)$', p, re.I): out.append(p)
    return out

def table_col(txt, col_names):
    """cells under a header named like col_names, from every wikitable"""
    out = []
    for tb in re.findall(r'\{\|.*?\n\|\}', txt, re.S):
        hdr = [plain(h) for h in re.findall(r'^!\s*(?:[^|\n]*\|)?([^\n]*)', tb, re.M)]
        hdr = [x for h in hdr for x in re.split(r'\s*!!\s*', h)]
        idx = next((i for i, h in enumerate(hdr) if re.search(col_names, h, re.I)), None)
        rows = tb.split('\n|-')[1:]
        for r in rows:
            cells = [c for c in re.split(r'\n\||\|\|', '\n' + r.strip()) if c.strip() and not c.strip().startswith('!')]
            cells = [re.sub(r'^\s*(?:align|style|scope|rowspan|colspan)[^|]*\|', '', c) for c in cells]
            if idx is None and len(cells) >= 2: out += split(cells[1])
            elif idx is not None and len(cells) > idx - (1 if hdr and len(cells) < len(hdr) else 0):
                k = idx if len(cells) >= len(hdr) else max(0, idx - (len(hdr) - len(cells)))
                out += split(cells[k])
    return out

def bold_after_heading(txt):
    out = []
    for sec in re.split(r'\n===?[^=\n]+===?\n', txt)[1:]:
        m = re.search(r"'''(.+?)'''", sec)
        if m: out += split(m.group(1))
        out += [a for x in re.findall(r'\{\{[Aa]nchor\|([^}]*)\}\}', sec) for a in x.split('|')]
    return out

def html_col(title, pat=r'^mascot|^name$|^mascot name', nth=None):
    """values of the mascot column in every table of the rendered page (pandas.read_html)"""
    h = re.sub(r'<br[^>]*>', ', ', get('https://en.wikipedia.org/wiki/' + title.replace(' ', '_')) or '')   # Jazz Bear<br/>Lil Bear
    out = []
    try: tabs = pd.read_html(io.StringIO(h))
    except ValueError: return out
    for t in tabs:
        t = t.fillna("").astype(str)
        cols = [str(c) for c in t.columns]
        j = next((i for i, c in enumerate(cols) if re.search(pat, c, re.I)), None)
        start = 0
        if j is None:   # header sits in a body row (NFL tables open with a conference row)
            for r in range(min(3, len(t))):
                j = next((i for i, v in enumerate(t.iloc[r]) if re.search(pat, str(v), re.I)), None)
                if j is not None: start = r + 1; break
        if j is None and nth is not None and t.shape[1] == 3: j = nth
        if j is None: continue
        for v in map(str, t.iloc[start:, j]):
            if v in ('nan', '') or re.search(pat, v, re.I) or 'Conference' in v: continue
            out += split(v)
    return out

res = {}
res['nfl'] = html_col('List of NFL mascots')
res['nba'] = html_col('List of NBA mascots')
res['nhl'] = bold_after_heading(raw('List of NHL mascots'))
mlb = raw('List of Major League Baseball mascots')
res['mlb'] = [n for h in re.findall(r'\n===\s*(.+?)\s*===', mlb) for n in split(re.sub(r'\s*\([^)]*\)\s*$', '', h))]
res['wnba'] = [n for b in re.findall(r"'''(.+?)'''", raw('List of WNBA Mascots')) for n in split(b)]
res['npb'] = html_col('List of Nippon Professional Baseball mascots')
res['soccer'] = html_col('List of association football mascots', nth=1)
res['olympics'] = html_col('List of Olympic mascots')
res['world_cup'] = html_col('List of FIFA World Cup official mascots')
col = raw('List of college mascots in the United States')
res['college'] = [n for b in re.findall(r"^\*\s*'''(.+?)'''", col, re.M) for n in split(b.rstrip(' –-'))]
res['categories'] = [n for c in ('Basketball mascots', 'Ice hockey mascots', 'Minor League Baseball mascots', 'Association football mascots',
                     'College mascots in the United States', 'Baseball mascots', 'Olympic mascots', 'Paralympic mascots', 'FIFA World Cup mascots')
                     for t in (members(c) or ()) for n in split(re.sub(r'\s*\([^)]*\)$', '', t)) if not t.startswith(('List', 'File:', 'Mascot race', 'Ken Baily', 'Jay Beatty', 'Robbie Savage', 'Sports teams named', 'SCAA')) and not re.search(r'mascots$|mascot decision|controversy|Grand National|^\\d{4} ', t)]
res = {k: sorted(set(v)) for k, v in res.items()}
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
json.dump(res, open(os.path.join(D, 'mascots_wiki.json'), 'w'), ensure_ascii=False, indent=0)
print({k: len(v) for k, v in res.items()}, len({n for v in res.values() for n in v}))
