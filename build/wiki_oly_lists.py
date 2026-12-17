"""data/oly_wiki_lists.json: every Olympic medalist on Wikipedia's "List of Olympic medalists in <sport>" pages,
as [article title, name shown in the table] (Sarah, Dec 9). oly.csv lost every accented letter (Félix Sánchez ->
"Flix Snchez") and keeps legal or married names (Grete Andersen-Waitz), so build.py uses these names to fix and add.
Run: python3 build/wiki_oly_lists.py
"""
import html, json, os, re, subprocess
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
PAGES = {'oly_track': ['List of Olympic medalists in athletics (men)', 'List of Olympic medalists in athletics (women)']}
# Dec 14 (Sarah: wire every missing source in): every sport's medalist list too, as 'all'. build.py uses it to repair names
# (accents, married/legal names) and drop stripped-only medalists on EVERY Olympic prompt, not just track (oly_gold, oly_2gold,
# oly_3med, oly_5med, oly_multi, oly_swim, oly_gym, oly_winter, the by-country / by-sport / by-Games families).
# The page list is every "List of Olympic medalists in ..." link on Wikipedia's "Lists of Olympic medalists".
PAGES['all'] = ['List of Olympic medalists in Greco-Roman wrestling', 'List of Olympic medalists in Nordic combined', 'List of Olympic medalists in Rugby sevens', 'List of Olympic medalists in alpine skiing', 'List of Olympic medalists in archery', 'List of Olympic medalists in art competitions', 'List of Olympic medalists in artistic swimming', 'List of Olympic medalists in athletics (men)', 'List of Olympic medalists in athletics (women)', 'List of Olympic medalists in badminton', 'List of Olympic medalists in baseball', 'List of Olympic medalists in basketball', 'List of Olympic medalists in biathlon', 'List of Olympic medalists in bobsleigh', 'List of Olympic medalists in boxing', 'List of Olympic medalists in canoeing (men)', 'List of Olympic medalists in canoeing (women)', 'List of Olympic medalists in cricket', 'List of Olympic medalists in cross-country skiing', 'List of Olympic medalists in curling', 'List of Olympic medalists in cycling (men)', 'List of Olympic medalists in cycling (women)', 'List of Olympic medalists in diving', 'List of Olympic medalists in equestrian events', 'List of Olympic medalists in fencing (men)', 'List of Olympic medalists in fencing (women)', 'List of Olympic medalists in field hockey', 'List of Olympic medalists in figure skating', 'List of Olympic medalists in football', 'List of Olympic medalists in freestyle skiing', 'List of Olympic medalists in freestyle wrestling', 'List of Olympic medalists in golf', 'List of Olympic medalists in gymnastics (men)', 'List of Olympic medalists in gymnastics (women)', 'List of Olympic medalists in handball (men)', 'List of Olympic medalists in handball (women)', 'List of Olympic medalists in ice hockey', 'List of Olympic medalists in judo', 'List of Olympic medalists in lacrosse', 'List of Olympic medalists in luge', 'List of Olympic medalists in modern pentathlon', 'List of Olympic medalists in polo', 'List of Olympic medalists in rowing (men)', 'List of Olympic medalists in rowing (women)', 'List of Olympic medalists in rugby', 'List of Olympic medalists in sailing', 'List of Olympic medalists in shooting', 'List of Olympic medalists in short track speed skating', 'List of Olympic medalists in skateboarding', 'List of Olympic medalists in skeleton', 'List of Olympic medalists in ski jumping', 'List of Olympic medalists in ski mountaineering', 'List of Olympic medalists in snowboarding', 'List of Olympic medalists in softball', 'List of Olympic medalists in speed skating', 'List of Olympic medalists in sport climbing', 'List of Olympic medalists in surfing', 'List of Olympic medalists in swimming (men)', 'List of Olympic medalists in swimming (women)', 'List of Olympic medalists in table tennis', 'List of Olympic medalists in taekwondo', 'List of Olympic medalists in tennis', 'List of Olympic medalists in triathlon', 'List of Olympic medalists in tug of war', 'List of Olympic medalists in volleyball', 'List of Olympic medalists in water polo (men)', 'List of Olympic medalists in water polo (women)', 'List of Olympic medalists in weightlifting']
# Dec 16 (Clara Hughes miss, Sarah: "every winter sport, every athlete, every country"): oly_winter gets every Winter
# sport's medalist table too. oly.csv stops at 2016 and its romanizations ("Aleksey Yagudin") miss the usual spelling.
PAGES['oly_winter'] = ['List of Olympic medalists in ' + s_ for s_ in ('alpine skiing', 'biathlon', 'bobsleigh', 'cross-country skiing', 'curling',
    'figure skating', 'freestyle skiing', 'ice hockey', 'luge', 'Nordic combined', 'short track speed skating', 'skeleton', 'ski jumping',
    'ski mountaineering', 'snowboarding', 'speed skating')] + ['Military patrol at the 1924 Winter Olympics']
WINTER_NOT = re.compile(r'Downhill|Slalom|[Ss]uper-G|Luge|Bobsleigh|Skeleton|IBSF|FIL |Cup$|Championships?$|system$|Cortina|Stelvio|Bormio|Livigno|Predazzo|Tesero|Anterselva|Milan|:|medal count|skiing|ISU |, New York|Lake Placid|Help|Nagano|Pyeongchang|Salt Lake|St\. Moritz|Grand Slam|County|City$')
NOT_PERSON = re.compile(r'Olympics|[Aa]thletics|metres|relay|jump|throw|marathon|walk|hurdles|decathlon|heptathlon|pentathlon|'
                        r'steeplechase|vault|put$|[Tt]eam|national|cross country|Olympic|\d{4}|mile|Unified|Mixed|Committee|Neutral')
def get(t):
    u = 'https://en.wikipedia.org/w/index.php?action=render&title=' + t.replace(' ', '_')
    return subprocess.run(['curl', '-sL', '-m', '180', '-A', 'scorillion-build/1.0 (https://scorillion.io)', u], capture_output=True, text=True).stdout
import sys
ONLY = sys.argv[1:]   # e.g. "python3 build/wiki_oly_lists.py oly_winter" refreshes just that list, keeps the rest
out = json.load(open(D + 'oly_wiki_lists.json', encoding='utf-8')) if ONLY else {}
for cid, pages in PAGES.items():
    if ONLY and cid not in ONLY: continue
    pairs = set(); struck = set()
    for p in pages:
        h = get(p); assert len(h) > (500000 if cid == 'oly_track' else 20000), p
        if 'navbox-styles' in h: h = h[:h.index('navbox-styles')]   # templates at the foot of the page aren't medalists
        for tb in re.findall(r'<table.*?</table>', h, re.S):
            tb = re.sub(r'<span[^>]*mw-reference-text.*?</span>', '', tb, flags=re.S)
            for st in re.findall(r'<s>(.*?)</s>', tb, re.S):   # struck through = medal stripped (doping)
                for t in re.findall(r'title="([^"]+)"', st):
                    if not NOT_PERSON.search(html.unescape(t)) and ' ' in t: struck.add(re.sub(r' \([^)]*\)$', '', html.unescape(t)))
            tb = re.sub(r'<s>.*?</s>', '', tb, flags=re.S)
            for t, txt in re.findall(r'<a [^>]*href="[^"]*/wiki/[^"]*"[^>]*title="([^"]+)"[^>]*>([^<]*)</a>', tb):
                t, txt = html.unescape(t), html.unescape(txt).strip()
                if NOT_PERSON.search(t) or ' ' not in t or 'flagicon' in txt: continue
                if cid == 'oly_winter' and WINTER_NOT.search(t): continue
                if re.search(r'/wiki/[^"]*"[^>]*title="' + re.escape(t), tb) and 'Flag of' in t: continue
                if cid == 'oly_winter': t = re.sub(r', \d+(st|nd|rd|th) .*$', '', t)   # "Robin Dixon, 3rd Baron Glentoran"
                pairs.add((re.sub(r' \([^)]*\)$', '', t), txt))
    out[cid] = sorted(pairs); out[cid + ':stripped'] = sorted(struck - {t for t, _ in pairs})
    print(cid, len(pairs))
if ONLY: json.dump(out, open(D + 'oly_wiki_lists.json', 'w'), ensure_ascii=False, indent=0); sys.exit()
# Sarah, Dec 9: official medalists only. Everyone named on "List of stripped Olympic medals" (stripped section)
t = subprocess.run(['curl', '-sL', '-m', '180', '-A', 'scorillion-build/1.0 (https://scorillion.io)',
                    'https://en.wikipedia.org/w/index.php?action=raw&title=List_of_stripped_Olympic_medals'], capture_output=True, text=True).stdout
sec = t[t.index('==Stripped medals=='):t.index('==List of Olympic medals stripped and later returned==')]
out['stripped'] = sorted({re.sub(r' \([^)]*\)$', '', m) for m in re.findall(r'\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]', sec) if ' ' in m})
json.dump(out, open(D + 'oly_wiki_lists.json', 'w'), ensure_ascii=False, indent=0)
