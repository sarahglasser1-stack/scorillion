"""data/oly_nomed.json: Olympians who never won a medal, 1896 to Beijing 2022, from Olympedia.

Source: Keith Galli's Olympedia scrape on GitHub (clean-data/bios.csv for names with every accent, results.csv for
every entry and medal; athlete_id is the Olympedia id). An Olympian here is anyone with a Summer or Winter Games entry
outside the art competitions; any medal at all (1906 Intercalated Games and art competitions too) rules a person out,
so no one who ever stood on a podium is listed. Later Games come from data/oly_competitors_recent.json.
Writes {"nomed": [names], "medaled": [names]} (medaled is used to drop namesakes of medalists from later Games).
Run: python3 build/olympedia_nomed.py
"""
import csv, io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_cities import curl, D

RAW = 'https://raw.githubusercontent.com/KeithGalli/Olympics-Dataset/master/clean-data/'
if __name__ == '__main__':
    name = {r['athlete_id']: r['name'].strip() for r in csv.DictReader(io.StringIO(curl(RAW + 'bios.csv')))}
    went, won = set(), set()
    for r in csv.DictReader(io.StringIO(curl(RAW + 'results.csv'))):
        if r['medal']: won.add(r['athlete_id'])
        if r['type'] in ('Summer', 'Winter') and r['discipline'] != 'Art Competitions': went.add(r['athlete_id'])
    nomed = sorted({name[i] for i in went - won if name.get(i)})
    medaled = sorted({name[i] for i in won if name.get(i)})
    json.dump(dict(nomed=nomed, medaled=medaled), open(D + 'oly_nomed.json', 'w'), ensure_ascii=False, indent=0)
    print(len(nomed), 'never medaled,', len(medaled), 'medalists')
