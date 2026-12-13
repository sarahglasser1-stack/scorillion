"""U.S. presidents' last names from Wikipedia "List of presidents of the United States" -> data/us_presidents.json.
Used by the NFL "shares a last name with a U.S. president" prompt."""
import json, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'scorillion-build/1.0 (https://scorillion.io)'
url = 'https://en.wikipedia.org/w/index.php?title=List_of_presidents_of_the_United_States&action=raw'
raw = subprocess.run(['curl', '-s', '-A', UA, url], capture_output=True, text=True).stdout
names = []
for first, last in re.findall(r'\{\{sortname\|([^|}]+)\|([^|}]+)', raw):
    pair = [first.strip(), last.strip()]
    if pair not in names: names.append(pair)
assert len(names) >= 45, names
json.dump(names, open(os.path.join(ROOT, 'data', 'us_presidents.json'), 'w'), indent=0)
print(len(names), 'presidents')
