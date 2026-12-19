"""Every NFL draft 1936-1973 and AFL draft 1960-1966 from Wikipedia ("<year> NFL draft", "<year> NFL/AFL draft",
"<year> American Football League draft"). nflverse's players.csv has no draft data before 1974, so pre-1974 stars
(Terry Bradshaw, Joe Namath, Franco Harris) were counted as "undrafted". Sarah, Dec 18: NFL questions go all time.

Pages use either {{NFLDraft-row}} templates or plain wikitables (Pick / Team / Player / Position / College columns);
both are parsed. Writes data/nfl_drafts_wiki.json [[year, league, round, pick, team, player, wiki title, position, college]].
  python3 build/wiki_nfl_drafts.py"""
import html, json, os, re, urllib.parse, urllib.request
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')

def export(titles):
    out = {}
    for i in range(0, len(titles), 25):
        data = urllib.parse.urlencode({'pages': '\n'.join(titles[i:i + 25]), 'curonly': '1', 'action': 'submit'}).encode()
        req = urllib.request.Request('https://en.wikipedia.org/w/index.php?title=Special:Export', data=data, headers={'User-Agent': 'scorillion-build/1.0'})
        s = urllib.request.urlopen(req, timeout=180).read().decode()
        for t, w in re.findall(r'<title>(.*?)</title>.*?<text[^>]*>(.*?)</text>', s, re.S): out[html.unescape(t)] = html.unescape(w)
    return out

def link_text(c):
    c = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<sup>.*?</sup>|\{\{(?:efn|refn|sfn|cite)[^{}]*\}\}', '', c, flags=re.S)
    m = re.search(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', c)
    if m: return (m.group(2) or m.group(1)).strip(), m.group(1).strip()
    t = re.sub(r"\{\{[^{}]*\}\}|'''?|<[^>]+>", '', c).strip()
    return t, t

def cells_of(line):
    line = line.lstrip('|!').strip()
    parts, depth, cur, i = [], 0, '', 0
    while i < len(line):   # split on || outside [[ ]] / {{ }}
        if line.startswith('[[', i) or line.startswith('{{', i): depth += 1; cur += line[i:i + 2]; i += 2; continue
        if line.startswith(']]', i) or line.startswith('}}', i): depth -= 1; cur += line[i:i + 2]; i += 2; continue
        if depth == 0 and (line.startswith('||', i) or line.startswith('!!', i)): parts.append(cur); cur = ''; i += 2; continue
        cur += line[i]; i += 1
    parts.append(cur)
    out = []
    for p in parts:   # drop cell attributes: style="..."| value
        m = re.match(r'^\s*(?:[a-z\-]+\s*=\s*"[^"]*"\s*|[a-z\-]+\s*=\s*[^\s|\[]+\s*)+\|(?!\|)', p, re.I)
        out.append(p[m.end():] if m else p)
    return out

def template_rows(w, year, lg):
    rows = []
    for m in re.finditer(r'\{\{\s*NFLDraft-row\s*\|', w, re.I):
        i = m.end(); depth = 1; j = i
        while depth and j < len(w):
            if w.startswith('{{', j): depth += 1; j += 2
            elif w.startswith('}}', j): depth -= 1; j += 2
            else: j += 1
        body = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', w[i:j - 2], flags=re.S)
        p = {}
        for part in re.split(r'\|(?![^\[]*\]\])(?![^{]*\}\})', body):
            if '=' in part: k, v = part.split('=', 1); p[k.strip().lower()] = v.strip()
        name = f"{p.get('first', '')} {p.get('last', '')}".strip()
        if name: rows.append([year, lg, p.get('round', ''), p.get('picknum', ''), p.get('team', ''), name, p.get('dab') or name, p.get('position', ''), p.get('collegelink') or p.get('college', '')])
    return rows

def table_rows(w, year, lg):
    rows = []
    for tb in re.findall(r'\{\|(.*?)\n\|\}', w, re.S):
        lines = [l for l in tb.split('\n')]
        hdr = None; rnd = ''
        for l in lines:
            if l.startswith('!'):
                hs = [re.sub(r'<[^>]+>|\[\[|\]\]', '', h).strip().lower() for h in cells_of(l)]
                if any('player' in h or h == 'name' for h in hs): hdr = hs
                continue
            if not hdr or not l.startswith('|') or l.startswith('|-') or l.startswith('|}'): continue
            cs = cells_of(l)
            if len(cs) < len(hdr) - 1: continue
            col = lambda *ks: next((i for i, h in enumerate(hdr) if any(k in h for k in ks)), None)
            ip, it, ipos, ic, ir, ipk = col('player', 'name'), col('team', 'club'), col('position', 'pos'), col('college', 'school'), col('round', 'rnd'), col('pick', 'overall', 'choice')
            if ip is None or ip >= len(cs): continue
            name, title = link_text(cs[ip])
            if not name or name.lower() in ('player', 'forfeited', 'none') or re.search(r'\d{4}', name): continue
            g = lambda i: link_text(cs[i])[0] if i is not None and i < len(cs) else ''
            rows.append([year, lg, g(ir) or rnd, g(ipk), g(it), name, title, g(ipos), g(ic)])
    return rows

titles = {f'{y} NFL draft': (y, 'NFL') for y in range(1936, 1974)}
titles.update({f'{y} American Football League draft': (y, 'AFL') for y in range(1960, 1967)})
titles.update({f'{y} NFL/AFL draft': (y, 'NFL') for y in range(1967, 1970)})
pages = export(sorted(titles))
out = []
for t, (y, lg) in sorted(titles.items(), key=lambda x: x[1]):
    w = pages.get(t, '')
    rs = template_rows(w, y, lg)
    seen = {r[5] for r in rs}
    rs += [r for r in table_rows(w, y, lg) if r[5] not in seen]
    print(t, len(rs))
    out += rs
json.dump(out, open(os.path.join(D, 'nfl_drafts_wiki.json'), 'w'), ensure_ascii=False, indent=0)
print(len(out), 'picks')
