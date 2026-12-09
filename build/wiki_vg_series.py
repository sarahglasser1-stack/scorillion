"""Every edition of the yearly sports game series, from each series' own Wikipedia article (index.php?action=raw).
Sarah, Dec 9: Madden 20-26 and other year editions were missing (the per-sport list pages skip many yearly releases).
Writes data/vgames_series.json = {series page: [title, ...]}; build/hand2.py adds them to the vgames prompt.
Rerun yearly (new editions every August-November). Usage: python3 build/wiki_vg_series.py [cache_dir]"""
import json, os, re, sys, time, unicodedata
from wiki_vgames import raw
SERIES = ['Madden NFL', 'Madden NFL Mobile', 'EA Sports College Football', 'NFL 2K', 'NFL Blitz', 'NFL Street', 'NFL GameDay',
          'FIFA (video game series)', 'EA Sports FC', 'Pro Evolution Soccer', 'EFootball', 'International Superstar Soccer',
          'Football Manager', 'Championship Manager', 'FIFA Manager', 'Sensible Soccer', 'Kick Off (series)',
          'NBA 2K', 'NBA Live', 'NBA Jam', 'NBA Street', 'NBA Inside Drive', 'NBA ShootOut', 'NCAA Basketball (series)',
          'MLB: The Show', 'MLB 2K', 'MVP Baseball (video game series)', 'All-Star Baseball', 'High Heat Major League Baseball',
          'Triple Play (video game series)', 'World Series Baseball (video game series)', 'Out of the Park Baseball',
          'Super Mega Baseball', 'Backyard Sports', 'NHL (video game series)', 'NHL 2K', 'NHL Hitz',
          'PGA Tour (video game series)', 'PGA Tour 2K', "Everybody's Golf", 'Mario Tennis', 'Virtua Tennis',
          'F1 (video game series)', 'List of NASCAR video games', 'Colin McRae Rally and Dirt', 'WWE 2K', 'List of WWE video games',
          'Fire Pro Wrestling', 'EA Sports UFC', 'EA Sports MMA', 'Fight Night (video game series)', 'Knockout Kings',
          "Tony Hawk's", 'Skate (series)', 'SSX', 'Rugby League (video game series)']
def nk(s): return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
STEMS = ['easportsufc', 'easportsmma', 'madden', 'johnmadden', 'nfl', 'ncaa', 'collegefootball', 'easportscollegefootball', 'fifa', 'easportsfc', 'fc', 'proevolution',
         'pes', 'efootball', 'winningeleven', 'worldsoccerwinningeleven', 'internationalsuperstarsoccer', 'jikkyoworldsoccer',
         'footballmanager', 'championshipmanager', 'sensible', 'kickoff', 'nba', 'mlb', 'mvp', 'allstarbaseball', 'highheat',
         'tripleplay', 'worldseriesbaseball', 'outoftheparkbaseball', 'supermegabaseball', 'backyard', 'nhl', 'pgatour',
         'tigerwoodspgatour', 'everybodysgolf', 'mariotennis', 'virtuatennis', 'f1', 'nascar', 'colinmcraerally', 'dirt', 'wwe',
         'smackdown', 'firepro', 'superfirepro', 'ufc', 'fightnight', 'knockoutkings', 'tonyhawk', 'skate', 'ssx', 'rugbyleague']
CANCELLED = {'Football Manager 25'}   # cancelled Feb 2025, never released
def editions(s):
    s = re.sub(r'(?s)<ref[^>]*/>|<ref.*?</ref>', '', s).replace('&nbsp;', ' ')
    c = [b or a for a, b in re.findall(r"''+\[\[([^\]|]+)(?:\|([^\]]+))?\]\]''+", s)]
    c += re.findall(r"''+([^'\[\]{}\n|]{3,60})''+", s)
    c += [b or a for a, b in re.findall(r"\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]", s)]
    out = []
    for t in c:
        t = re.sub(r'\s*\((?:\d{4} )?(?:video )?game\)$', '', t.strip()).strip()
        if not re.search(r"(\d{2,4}|'\d\d|\b[2-9]\b|\bII+\b)", t) or len(t) > 60: continue
        if re.search(r"season|List of|Category|File:|Image:| and |\(|''|disk|1MB", t, re.I) or re.match(r'^\d', t): continue
        if re.match(r'^Pro Skater', t): t = "Tony Hawk's " + t
        k = nk(t)
        if t in CANCELLED: continue
        if any(k.startswith(x) for x in STEMS): out.append(t)
    return list(dict.fromkeys(out))
if __name__ == '__main__':
    cache = sys.argv[1] if len(sys.argv) > 1 else None; res = {}
    for p in SERIES:
        f = cache and os.path.join(cache, re.sub(r'[/:&!]', '_', p.replace(' ', '_')) + '.txt')
        s = open(f, errors='ignore').read() if f and os.path.exists(f) and not open(f, errors='ignore').read(15).startswith(('<!DOCTYPE', '#REDIRECT')) else raw(p)
        if not f or not os.path.exists(f): time.sleep(1.5)
        res[p] = editions(s); print(p, len(res[p]), file=sys.stderr)
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    json.dump({k: v for k, v in res.items() if v}, open(os.path.join(D, 'vgames_series.json'), 'w'), ensure_ascii=False, indent=0)
