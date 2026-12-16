"""The "Name a sports mascot" answer list from Wikipedia (data/mascots_wiki.json, build/wiki_mascots.py), replacing the
hand-written list (Sarah, Dec 9 + Dec 16). The old hand list only supplies tiers (how well known) and spellings: an old
entry stays only when Wikipedia has it, matched by name, "X the Y" short form or containment (Goldy Gopher = Goldy the Gopher).
Used by build/more.py (full rebuilds) and build/dec16_batch.py (live patch)."""
import re
def k(s): return re.sub(r'[^a-z0-9]', '', s.lower())
def short_forms(n):
    out = []
    if n.startswith('The '): out.append(n[4:])
    m = re.match(r'^(.+?) the (.+)$', n)
    if m: out += [m.group(1) + ' ' + m.group(2), m.group(1)]
    return [x for x in out if len(k(x)) >= 3]
def old_hand(path):
    """the original hand list (build/old_cats.json 'mascot': 5 tiers, entries split by ';', aliases by '|')"""
    import json
    c = next(c for c in json.load(open(path, encoding='utf-8')) if c['id'] == 'mascot')
    return [[a[0], t] + a[1:] for t, row in enumerate(c['t']) for a in (x.split('|') for x in row.split(';') if x and not x.endswith(' dup'))]
def build(wiki, hand):
    """wiki: {league: [names]}; hand: [[name, tier, aliases...]] -> [[name, tier, aliases...]]"""
    names = sorted({n for v in wiki.values() for n in v})
    ent = {n: [n, 4] + short_forms(n) for n in names}
    keys = {k(n): n for n in names}   # full names only: short forms ("Benny") would pull Benny the Bear onto Benny the Bull
    for h in hand:
        forms = [h[0]] + h[2:]
        hit = next((keys[k(x)] for x in forms if k(x) in keys), None)
        if hit is None:
            hit = next((n for n in names for x in forms if len(k(x)) >= 5 and (k(x) in k(n) or (len(k(n)) >= 5 and k(n) in k(x)))), None)
        if hit is None: continue
        e = ent[hit]; e[1] = min(e[1], h[1])
        for x in forms:
            if x != e[0] and x not in e[2:]: e.append(x)
    return sorted(ent.values(), key=lambda e: (e[1], e[0]))
