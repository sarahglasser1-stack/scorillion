"""Merge data/movies_wiki.json (build/wiki_films.py) into site/data/c_movies.json (Sarah, Dec 18: Bhaag Milkha Bhaag check).
A Wikipedia title that matches an existing answer (same name or alias, ignoring "(2013 film)" and a leading "The") adds aliases
and keeps that answer's tier; anything new joins at tier 4. Hand answers with no Wikipedia backing are printed (and dropped
with --drop, Sarah's sourced-only rule). Safe to re-run. Usage: python3 build/movies_merge.py [--drop]"""
import json, re, sys, html, unicodedata
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_films_names import film_names, norm
C = 'site/data/c_movies.json'
E = [list(e) for e in json.load(open(C))]
names = lambda e: [e[0]] + [a for a in e[2:] if isinstance(a, str)]
A = {}
for e in E:
    for x in names(e): A.setdefault(norm(x), e)
src = film_names('data/movies_wiki.json')
backed = set(); added = merged = 0
for n, al in src:
    e = next((A[norm(x)] for x in [n] + sorted(al) if norm(x) in A), None)
    if e is None: e = [n, 4]; E.append(e); added += 1
    else: merged += 1
    backed.add(id(e))
    for x in [n] + sorted(al):
        if norm(x) != norm(e[0]) and x not in e: e.append(x)
        A.setdefault(norm(x), e)
hand_only = [e[0] for e in E if id(e) not in backed]
print('wikipedia titles', len(src), 'merged into existing', merged, 'added', added, 'total', len(E))
print('hand-only (no Wikipedia sports-film backing):', len(hand_only), hand_only)
if '--drop' in sys.argv: E = [e for e in E if id(e) in backed]
json.dump(E, open(C, 'w'), ensure_ascii=False, separators=(',', ':'))
print('written', len(E))
