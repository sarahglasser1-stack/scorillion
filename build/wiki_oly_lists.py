"""data/oly_wiki_lists.json: every Olympic medalist on Wikipedia's "List of Olympic medalists in <sport>" pages,
as [article title, name shown in the table] (Sarah, Dec 9). oly.csv lost every accented letter (Félix Sánchez ->
"Flix Snchez") and keeps legal or married names (Grete Andersen-Waitz), so build.py uses these names to fix and add.
Run: python3 build/wiki_oly_lists.py
"""
import html, json, os, re, subprocess
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
PAGES = {'oly_track': ['List of Olympic medalists in athletics (men)', 'List of Olympic medalists in athletics (women)']}
NOT_PERSON = re.compile(r'Olympics|[Aa]thletics|metres|relay|jump|throw|marathon|walk|hurdles|decathlon|heptathlon|pentathlon|'
                        r'steeplechase|vault|put$|[Tt]eam|national|cross country|Olympic|\d{4}|mile|Unified|Mixed|Committee|Neutral')
def get(t):
    u = 'https://en.wikipedia.org/w/index.php?action=render&title=' + t.replace(' ', '_')
    return subprocess.run(['curl', '-sL', '-m', '180', '-A', 'scorillion-build/1.0 (https://scorillion.io)', u], capture_output=True, text=True).stdout
out = {}
for cid, pages in PAGES.items():
    pairs = set(); struck = set()
    for p in pages:
        h = get(p); assert len(h) > 500000, p
        for tb in re.findall(r'<table.*?</table>', h, re.S):
            tb = re.sub(r'<span[^>]*mw-reference-text.*?</span>', '', tb, flags=re.S)
            for st in re.findall(r'<s>(.*?)</s>', tb, re.S):   # struck through = medal stripped (doping)
                for t in re.findall(r'title="([^"]+)"', st):
                    if not NOT_PERSON.search(html.unescape(t)) and ' ' in t: struck.add(re.sub(r' \([^)]*\)$', '', html.unescape(t)))
            tb = re.sub(r'<s>.*?</s>', '', tb, flags=re.S)
            for t, txt in re.findall(r'<a [^>]*href="[^"]*/wiki/[^"]*"[^>]*title="([^"]+)"[^>]*>([^<]*)</a>', tb):
                t, txt = html.unescape(t), html.unescape(txt).strip()
                if NOT_PERSON.search(t) or ' ' not in t or 'flagicon' in txt: continue
                if re.search(r'/wiki/[^"]*"[^>]*title="' + re.escape(t), tb) and 'Flag of' in t: continue
                pairs.add((re.sub(r' \([^)]*\)$', '', t), txt))
    out[cid] = sorted(pairs); out[cid + ':stripped'] = sorted(struck - {t for t, _ in pairs})
    print(cid, len(pairs))
# Sarah, Dec 9: official medalists only. Everyone named on "List of stripped Olympic medals" (stripped section)
t = subprocess.run(['curl', '-sL', '-m', '180', '-A', 'scorillion-build/1.0 (https://scorillion.io)',
                    'https://en.wikipedia.org/w/index.php?action=raw&title=List_of_stripped_Olympic_medals'], capture_output=True, text=True).stdout
sec = t[t.index('==Stripped medals=='):t.index('==List of Olympic medals stripped and later returned==')]
out['stripped'] = sorted({re.sub(r' \([^)]*\)$', '', m) for m in re.findall(r'\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]', sec) if ' ' in m})
json.dump(out, open(D + 'oly_wiki_lists.json', 'w'), ensure_ascii=False, indent=0)
