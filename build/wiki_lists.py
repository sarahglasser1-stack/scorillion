"""Answer lists for prompts that used to be hand-written, each from one Wikipedia list page (index.php?action=raw).
Sarah, Dec 9: rebuild every hand-written list from a real source. Writes data/<name>_wiki.json.
  python3 build/wiki_lists.py mlb_as      MLB All-Stars 2021+ (Lahman has the rest)
  python3 build/wiki_lists.py nick        athlete nicknames (Wikipedia nickname lists)
  python3 build/wiki_lists.py golf        men's + LPGA major winners
  python3 build/wiki_lists.py tennis      Grand Slam singles champions
  python3 build/wiki_lists.py nba_as      NBA All-Stars
  python3 build/wiki_lists.py d1hoops     current Division I programs (only these count)
Rerun after each season."""
import json, os, re, sys
from wiki_vgames import raw
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
def strip_refs(t): return re.sub(r'(?s)<ref.*?(</ref>|/>)', '', t)
def sortnames(t): return [f'{a.strip()} {b.strip()}' for a, b in re.findall(r'\{\{sortname\|([^|}]+)\|([^|}]+)', t)]
SKIP = r'Championship|Open|Masters|Tour|Cup|Golf|PGA|LPGA|Association|Classic|Inspiration|Women|Senior|United|England|Scotland'
def row_first_link(t, skip=SKIP):
    """first wikilink in each table row that isn't an event/country link"""
    out = []
    for row in strip_refs(t).split('\n|-'):
        for m in re.finditer(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', row):
            a = m.group(1)
            if re.match(r'(File|Image|Category|\d{4}|List of)', a) or re.search(skip, a): continue
            out.append(re.sub(r'\s*\([^)]*\)$', '', a).strip()); break
    return out
def golf():
    return {'men': sorted(set(sortnames(raw("List of men's major championships winning golfers")))),
            'women': sorted(set(row_first_link(raw('List of LPGA major championship winning golfers'))))}
def slam_champs(t):
    """champion cells: [[Name|shown]] or plain Name, then {{small|(n/m)}} (n-th of m titles)"""
    t = re.sub(r'\{\{sortname\|([^|}]+)\|([^|}]+)[^}]*\}\}', r'[[\1 \2]]', strip_refs(t)); out = {}
    for m in re.finditer(r"(?:\[\[([^\]|]+)(?:\|([^\]]+))?\]\]|([A-ZÀ-Ž][^|{}\[\]\n]+?))\s*(?:'')?\s*(?:\{\{(?!small)[^{}]*\}\}\s*)*\{\{small\|\(\d+/\d+\)\}\}", t):
        n = re.sub(r'\s*\([^)]*\)$', '', (m.group(1) or m.group(3)).strip()).strip(" '"); d = m.group(2)
        out.setdefault(n, set())
        if d and d != n: out[n].add(d.strip())
    disp = {a for al in out.values() for a in al}
    return {n: sorted(al) for n, al in out.items() if n not in disp}
def tennis():
    return {'men': slam_champs(raw("List of Grand Slam men's singles champions")),
            'women': slam_champs(raw("List of Grand Slam women's singles champions"))}
def nba_allstars():
    return {'allstars': sorted({f'{a.strip()} {b.strip()}' for a, b in re.findall(r'\{\{sortname\|([^|}]+)\|([^|}]+)', raw('List of NBA All-Stars'))})}
def d1hoops():
    """current D1 programs: school = program article title minus the nickname ("Duke Blue Devils" - "Blue Devils")"""
    t = raw("List of NCAA Division I men's basketball programs"); t = t[t.index('==Programs=='):t.index('==Future programs==')]
    out = {}
    for full, nick in re.findall(r"\[\[([^\]|]+?) (?:men's )?basketball\|([^\]]+)\]\]", t):
        short = full[:-len(nick)].strip() if full.endswith(nick) else full
        out.setdefault(short, set()).update({full, nick} - {short})
    for r in re.split(r'\n\|-', t):   # rows whose team link is the athletics program ("[[Mercyhurst Lakers|Lakers]]")
        for a, nick in re.findall(r'\[\[([^\]|]+)\|([^\]]+)\]\]', re.sub(r'\{\{efn[^}]*\}\}', '', r)):
            full = re.sub(r"\s+(men's )?basketball$", '', a)
            if full.endswith(' ' + nick):
                short = full[:-len(nick)].strip()
                if not any(short in v or short == k for k, v in out.items()): out.setdefault(short, set()).add(full); out[short].add(nick)
                break
    for n, al in {'Grambling State': ['Grambling'], 'IU Indy': ['IUPUI']}.items():   # short/former names
        if n in out: out[n].update(al)
    return {'d1': {k: sorted(v) for k, v in out.items()}}
NICK_PAGES = ['List of sportspeople with nicknames', 'List of baseball nicknames', 'List of nicknames in basketball',
              'List of North American football nicknames', 'List of ice hockey nicknames']
def nicknames():
    """{nickname: [athletes]} from bullets ("Nick" = [[Person]] / [[Person]] - "Nick") and the hockey table (person | flag | nicks)"""
    out = {}
    def put(nk, who):
        nk = re.sub(r"'''?|\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r'\1', nk)
        nk = re.sub(r'\s*\([^)]*\)', '', nk).strip(' ,.;:"“”')
        if re.search(r'Center|Centre|Arena|Stadium|Garden|Field|Park|Dome', who): return
        if not 3 <= len(nk) <= 40 or not re.search(r'[A-Za-z]', nk) or nk.lower() in who.lower().split(): return
        out.setdefault(nk, set()).add(who)
    for pg in NICK_PAGES:
        t = strip_refs(raw(pg))
        t = re.split(r'\n==\s*(?:Teams|See also|References)\s*==', t)[0]   # team nicknames ('Niners) aren't athletes
        for line in t.split('\n'):
            if line.startswith('*'):
                m = re.search(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', line)
                if not m: continue
                who = re.sub(r'\s*\([^)]*\)$', '', m.group(1)).strip()
                for q in re.findall(r'["“]([^"“”]{2,60})["”]', line): put(q, who)
        for row in t.split('\n|-'):
            cells = [c for c in re.split(r'\n\|', '\n' + row.strip()) if c.strip()]
            if len(cells) >= 3 and 'flagicon' in cells[1]:
                m = re.search(r'\[\[([^\]|#]+)', cells[0])
                if m:
                    for q in cells[2].split(','): put(q, re.sub(r'\s*\([^)]*\)$', '', m.group(1)).strip())
    # one plain word ("Bob", "Captain", "Bjugy") gives too much away and is mostly locker-room shorthand: keep only
    # coined ones (A-Rod, CP3, CarGo, BizNasty); multi-word nicknames all stay
    out = {k: v for k, v in out.items() if len(k.split()) > 1 or re.search(r'[^A-Za-z]|[a-z][A-Z]', k)}
    return {'nick': sorted(out), 'who': {k: sorted(v) for k, v in sorted(out.items())}}
def mlb_allstars_recent():
    """All-Star rosters after Lahman's last season (2020): each year's All-Star Game article, Rosters section"""
    import datetime; out = {}
    for y in range(2021, datetime.date.today().year + 1):
        t = raw(f'{y} Major League Baseball All-Star Game'); i = t.find('==Rosters=='); j = t.find('==Game summary==')
        if i >= 0: out[str(y)] = sorted({f'{a.strip()} {b.strip()}' for a, b in re.findall(r'\{\{sortname\|([^|}]+)\|([^|}]+)', t[i:j if j > i else None])})
    return out
LISTS = {'mlb_as': mlb_allstars_recent, 'nick': nicknames, 'golf': golf, 'tennis': tennis, 'nba_as': nba_allstars, 'd1hoops': d1hoops}
if __name__ == '__main__':
    for w in sys.argv[1:]:
        r = LISTS[w](); print(w, {k: len(v) for k, v in r.items()}, file=sys.stderr)
        json.dump(r, open(os.path.join(D, w + '_wiki.json'), 'w'), ensure_ascii=False, indent=0)
