"""Sports video games from Wikipedia's per-sport lists (index.php?action=raw: the api.php route is rate-limited
from the cloud). Writes data/vgames_wiki.json = {sport: [title, ...]}. Sarah, Dec 9: the hand list of ~220 games
missed cricket/rugby/AFL titles, mobile games and cult console games (MLB 2K, The Bigs). Rerun yearly.
Usage: python3 build/wiki_vgames.py"""
import json, os, re, sys, time, urllib.request, urllib.parse
PAGES = {s: 'List of %s video games' % s for s in ['association football', 'cricket', 'basketball', 'American football', 'baseball',
         'ice hockey', 'golf', 'tennis', 'professional wrestling', 'rugby union', 'Australian rules football', 'skateboarding',
         'snowboarding', 'NASCAR', 'Olympic', 'volleyball']}
PAGES.update({'Formula One': 'Formula One video games', 'boxing': 'List of boxing video games', 'rugby league': 'Rugby league video games',
              'mixed martial arts': 'List of mixed martial arts video games', 'Gaelic games': 'Gaelic games video games',
              'bowling': 'List of bowling video games', 'lacrosse': 'Lacrosse video games', 'cycling': 'Cycling video games',
              'darts': 'Darts video games', 'snooker': 'Snooker video games', 'horse racing': 'Horse racing video games',
              'fishing': 'Fishing video games', 'surfing': 'Surfing video games', 'table tennis': 'Table tennis video games',
              'racing': 'List of racing video games'})   # hint: racing games count (MotoGP, ATV Offroad Fury missed Dec 9)
# one-word racing titles that are plain English words: a guess like "racing" or "batman" must not count
VG_GENERIC = ['180', 'Angler', 'Arms', 'Badlands', 'Ballistics', 'Batman', 'Bigfoot', 'Bowling', 'Boxing', 'Breakaway', 'Buggy', 'Cars', 'Carve', 'Chill', 'Clutch', 'Corvette', 'Cricket', 'Crosscountry', 'Distance', 'Downforce', 'Dragster', 'Dredge', 'Driven', 'Dyad', 'Enduro', 'Fancade', 'Fast', 'Firebugs', 'Fireburst', 'Fonz', 'Fore!', 'Fuel', 'Glacier', 'Gravel', 'Gridiron!', 'Handball', 'Hummer', 'Hyperdrive', 'Ignition', 'Incidence', 'Insane', 'Juiced', 'Kangaroo', 'Lamborghini', 'Leadfoot', 'Locus', 'Lotus', 'Mashed', 'Mayhem', 'Motocross', 'Motorhead', 'NHL', 'Nitro', 'Onrush', 'Overdrive', 'Overpass', 'Pacer', 'Paperboy', 'Parachute', 'Pigskin', 'Pilotwings', 'Pitstop', 'Pool', 'Powerslide', 'Quarantine', 'Qwak!', 'Racer', 'Racing', 'Redline', 'Revs', 'Roadsters', 'Rocky', 'Roundabout', 'Runabout', 'Rushdown', 'Scorcher', 'Screamer', 'Shox', 'Skiing', 'Skydive!', 'Slalom', 'Snooker', 'Speed', 'Spinout', 'Splashdown', 'Steeplechase', 'Stuntman', 'Supercross', 'Surf', 'Swypeout', 'Totaled!', 'Trailmakers', 'Trials', 'Vroom', 'Wheelspin', 'Whiteout', 'Xeno', 'Yaris']
def raw(t):
    for i in range(5):
        try:
            u = 'https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode(dict(title=t, action='raw', redirect='yes'))
            s = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'scorillion-build/1.0 (data refresh)'}), timeout=30).read().decode()
            m = re.match(r'#REDIRECT\s*\[\[([^\]#|]+)', s, re.I)
            if m: t = m.group(1); continue
            return s
        except urllib.error.HTTPError as e:
            if e.code == 404: return ''
            time.sleep(5 * (i + 1))
    return ''
def clean(x):
    x = re.sub(r'<ref.*?(</ref>|/>)', '', x); x = re.sub(r'\{\{[^{}]*\}\}', '', x)
    x = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', x); x = re.sub(r"'''?", '', x)
    x = re.sub(r'<[^>]+>', '', x).strip(' *#|"†‡')
    return re.sub(r'\s+', ' ', x).strip()
def titles(s):
    """the italic title in each table row's first cell, or in each bullet line (other cells hold developers/publishers)"""
    s = re.sub(r'(?s)<ref.*?(</ref>|/>)', '', s); out = []; first = False
    for line in s.split('\n'):
        if line.startswith('|-') or line.startswith('{|'): first = True; continue
        if line.startswith(('|}', '|+')): continue
        if line.startswith(('|', '!')):
            if not first: continue
            first = False; line = re.split(r'\|\||!!', line)[0]
            line = re.sub(r'^[|!]\s*(?:[a-z]+\s*=\s*"[^"]*"\s*)*\|?', '', line)   # cell attributes (style=..., scope=row |)
        elif not line.startswith(('*', '#')): continue
        m = re.search(r"''(?!')(.+?)''(?!')", line)
        if not m: continue
        t = clean(m.group(1))
        t = re.sub(r'^(.*), (The|A)$', r'\2 \1', t)   # 'Need for Speed, The'
        if 2 < len(t) <= 80 and not re.match(r'^(tba|tbd|n/a|none|unreleased|cancelled)$', t, re.I): out.append(t)
    return list(dict.fromkeys(out))
if __name__ == '__main__':
    res = {}
    for sport, page in PAGES.items():
        ts = [x for x in titles(raw(page)) if x not in VG_GENERIC]; res[sport] = ts; print(sport, len(ts), ts[:5], flush=True); time.sleep(1)
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    json.dump({k: v for k, v in res.items() if v}, open(os.path.join(D, 'vgames_wiki.json'), 'w'), ensure_ascii=False, indent=0)
