"""NCAA Division III football programs (Wikipedia list) -> data/d3_football.json.

python3 build/d3_schools.py [cached wikitext json]
Each school: its Wikipedia name, short name, the NFL-database spellings (nflverse college_name)
that mean that school, and the seasons it was in Division III (current stint plus earlier ones
from the list's footnotes). more.py counts an NFL player only if his last college season falls
inside one of those stints. Ambiguous spellings (Carroll, Concordia, Monmouth, Union, Benedictine
without a state) are left out on purpose.
"""
import json, os, re, sys, time
import requests

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'
# extra nflverse spellings, each checked by hand against the school (Dec 2026)
ALIAS = {'Augustana (IL)': ['Augustana College (Ill.)'], 'Brockport': ['Brockport State'], 'Cortland': ['Cortland State', 'Cortland State Of New York'],
         'Franklin': ['Franklin College of Indiana'], 'Benedictine': ['Illinois Benedictine College'], 'Central (IA)': ['Iowa, Central University of'],
         'Merchant Marine': ['Merchant Marine Academy'], 'Pacific (OR)': ['Pacific University (Or)'], 'Rhodes': ['Rhodes College aka SW Memphis'],
         'Salisbury': ['Salisbury State University'], 'Trinity (CT)': ['Trinity College Conn.'], 'Washington (St. Louis)': ['Washington Missouri'],
         'Westminster (MO)': ['Westminster College (MO)'], 'Wheaton (IL)': ['Wheaton', 'Wheaton College Illinois'], 'William Paterson': ['William Paterson Coll. of NJ'],
         'Wisconsin-Stout': ['Wisconsin-Stout Menomonie'], 'Wooster': ['Wooster, College Of'], 'Northwestern (MN)': ['Northwestern College (MN)'],
         'Anderson (IN)': ['Anderson University, In'], 'Morrisville': ['State University of NY Coll-Morrisville'], 'Trinity (TX)': ['Trinity University Texas'],
         "Saint John's (MN)": ["St. John's (MN)"], 'St. Olaf': ['Saint Olaf College'], 'St. Lawrence': ['Saint Lawrence University']}
NEVER = {'Benedictine College', 'Benedictine, Kan.', 'Union College (KY)', 'Carroll College', 'Monmouth', 'Concordia College', 'Washington', 'Illinois'}


def wikitext():
    if len(sys.argv) > 1: return json.load(open(sys.argv[1]))['parse']['wikitext']
    for i in range(6):
        r = requests.get('https://en.wikipedia.org/w/api.php', params=dict(action='parse', page='List of NCAA Division III football programs', prop='wikitext',
                         format='json', formatversion=2, redirects=1), headers={'User-Agent': 'scorillion-build/1.0 (sports trivia data build)'}, timeout=60)
        if r.status_code == 200: return r.json()['parse']['wikitext']
        time.sleep(30 * (i + 1))
    raise RuntimeError(f'HTTP {r.status_code}')


def main():
    w = wikitext(); t = w[w.find('{| class="wikitable sortable"'):]; t = t[:t.find('\n|}')]
    out = []
    for r in t.split('\n|-')[1:]:
        m = re.search(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', r)
        if not m: continue
        full, short = m.group(1).strip(), (m.group(2) or m.group(1)).strip()
        last = r.strip().split('\n')[-1]
        yrs = [int(y) for y in re.findall(r'\[\[(\d{4}) NCAA Division III football season', last)]
        if not yrs: continue
        stints = [[yrs[0], 9999]]
        for a, b in re.findall(r'between \[\[(\d{4})[^\]]*\]\] and \[\[(\d{4})', last): stints.append([int(a), int(b)])
        for a in re.findall(r'member in \[\[(\d{4})', last): stints.append([int(a), int(a)])
        names = {full, short, short + ' College', short + ' University', full.replace('University of ', '')}
        if 'Wisconsin' in full:
            city = re.split(r'[-–]', full)[-1].strip()
            names |= {f'Wisconsin-{city}', f'Wisconsin {city}', f'Wisconsin–{city}'}
        names |= set(ALIAS.get(short, []))
        out.append(dict(school=full, short=short, names=sorted(n for n in names if n not in NEVER), stints=stints))
    print(len(out), 'D3 programs')
    json.dump(dict(schools=out), open(D + 'd3_football.json', 'w'), ensure_ascii=False, indent=0)


if __name__ == '__main__': main()
