"""Every article in Wikipedia's "Sports video games by sport" category tree (Sarah, Dec 9: check all international
sports and all pro levels). Writes data/vgames_cats.json = {category: [title, ...]}; hand2._vg_wiki merges it.
Rerun yearly. Usage: python3 build/wiki_vg_cats.py"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
SKIP = r'Dance|Martial arts|Kung fu|Tag video|mass media|Sports video games$|by sport$'   # dance/beat-em-ups/tag aren't sports
SUBSKIP = r'stub|Template|Wikipedia|images|characters|people|players|developers|companies|soundtracks|music|cancelled|unreleased|films|television|esports|competitions|tournaments|leagues'
# Motorsports pulls in vehicle sims; tag-team/Turok/dinosaur/Muay Thai/Karate/climbing/scuba/roller-skating trees are
# mostly fighting or adventure games, and the FIFA teams category is esports clubs
BAD = (r'Tank|Vehicular combat|Flight simulation|Submarine|Space flight|Tag team|Train simulation|co-operative vehicle|Ship simulation|'
       r'Bus simulation|Vehicle simulation|Turok|dinosaur|FIFA \(video game series\) teams|Muay Thai|Karate|Climbing|Scuba|Roller skating|Parachuting')
EXTRA = ['Fantasy sports video games', 'Sports management video games', 'Association football management video games',
         'Mario sports games', 'Championship Manager', 'Football Manager', 'Premier Manager', 'F1 Manager (video game series)', 'Sports Mogul', 'Blood Bowl video games']
def run(depth=2):
    root, subs = page('Sports video games by sport')
    q = [(s, 0) for s in subs if not re.search(SKIP, s)]
    # fictional sports (Quidditch, Blood Bowl) and management games (Championship Manager, Front Office Football): Sarah, Dec 9
    q += [(c, 1) for c in EXTRA]; seen = set(); out = {}
    while q:
        c, d = q.pop(0)
        if c in seen: continue
        seen.add(c); p, s = page(c)
        if p is None: continue
        out[c] = [t for t in p if not re.match(r'(List|Lists|Index|Outline) of', t)]
        print(c, len(p), len(s), file=sys.stderr, flush=True)
        if d < depth: q += [(x, d + 1) for x in s if re.search(r'video game|games$|series$', x, re.I) and not re.search(SUBSKIP + '|' + SKIP, x, re.I)]
    return out
if __name__ == '__main__':
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    json.dump({c: v for c, v in run().items() if not re.search(BAD, c)}, open(os.path.join(D, 'vgames_cats.json'), 'w'), ensure_ascii=False, indent=0)
