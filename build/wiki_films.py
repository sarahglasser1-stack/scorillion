"""data/films_wiki.json: sports movies and documentaries from Wikipedia film categories (Sarah, Dec 16: "a sports movie or
documentary based on a true story", plus NFL and NBA versions: football / basketball movie or doc).
  true:        Sports films based on actual events + Biographical films about sportspeople + Documentary films about sports (+ subcategories)
  football:    American football films + Documentary films about American football (+ subcategories)
  basketball:  Basketball films + Documentary films about basketball (+ subcategories)
Run: python3 build/wiki_films.py   (a few minutes; rerun each offseason)"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cats import page
SKIP = re.compile(r'stub|template|wikipedia|images|actors|actresses|characters|soundtrack|novel|television|video game|people|by decade|by year|by country|by language|lists|redirect', re.I)
ROOTS = {'true': [('Sports films based on actual events', 2), ('Biographical films about sportspeople', 2), ('Documentary films about sports', 3)],
         'football': [('American football films', 2), ('Documentary films about American football', 1)],
         'basketball': [('Basketball films', 2), ('Documentary films about basketball', 1)]}
def walk(roots):
    out, seen = {}, set()
    for root, depth in roots:
        q = [(root, 0)]
        while q:
            c, d = q.pop(0)
            if c in seen: continue
            seen.add(c); p, s = page(c)
            if p is None: continue
            out[c] = p; print(c, len(p), len(s), file=sys.stderr, flush=True)
            if d < depth: q += [(x, d + 1) for x in s if not SKIP.search(x)]
    return out
if __name__ == '__main__':
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    json.dump({k: walk(v) for k, v in ROOTS.items()}, open(os.path.join(D, 'films_wiki.json'), 'w'), ensure_ascii=False, indent=0)
