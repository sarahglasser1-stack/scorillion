#!/usr/bin/env python3
"""data/pros.json: {"soccer_m": [...], "soccer_w": [...], "hockey_m": [...], "hockey_w": [...]} for the "Name a professional
men's/women's soccer/hockey player" prompts. Every article in Wikipedia's player categories for the leagues below (team
subcategories followed two levels down), read the same way as build/wiki_hoops_pro.py. Rerun each offseason."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wiki_hoops_pro import crawl, clean, flush

ROOTS = {
    'soccer_m': ['Premier League players', 'English Football League players', 'La Liga players', 'Serie A players', 'Bundesliga players',
                 'Ligue 1 players', 'Major League Soccer players', 'USL Championship players', 'Eredivisie players', 'Primeira Liga players',
                 'Liga MX players', 'Campeonato Brasileiro Série A players', 'Argentine Primera División players', 'Süper Lig players',
                 'Scottish Football League players', 'Saudi Pro League players', 'J1 League players', 'K League 1 players', 'A-League Men players',
                 'Belgian Pro League players', 'Chinese Super League players', 'FIFA World Cup players'],
    'soccer_w': ["National Women's Soccer League players", "Women's Super League players", 'Liga F players', 'Frauen-Bundesliga players',
                 'A-League Women players', 'Damallsvenskan players', "FIFA Women's World Cup players", "Serie A (women's football) players",
                 "Women's Professional Soccer players", "Women's United Soccer Association players"],
    'hockey_m': ['National Hockey League players', 'World Hockey Association players', 'American Hockey League players', 'ECHL players',
                 'Kontinental Hockey League players', 'Liiga players', 'National League (ice hockey) players', 'Deutsche Eishockey Liga players',
                 'Czech Extraliga players', 'Elite Ice Hockey League players'],
    'hockey_w': ["Professional Women's Hockey League players", 'Premier Hockey Federation players', "Canadian Women's Hockey League players",
                 "Swedish Women's Hockey League players", 'Zhenskaya Hockey League players'],
}
NOT_MEN = r"women|Women's|ladies|female|\(women\)|girls|Féminine|Femenin|Frauen|Damallsvenskan|NWSL"

if __name__ == '__main__':
    want = sys.argv[1:] or list(ROOTS)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'pros.json')
    out = json.load(open(path)) if os.path.exists(path) else {}
    try:
        for k in want:
            p, _ = crawl(ROOTS[k], extra_bad=NOT_MEN if k.endswith('_m') else None)
            out[k] = clean(p); print(k, len(out[k]), flush=True)
            open(path, 'w').write(json.dumps(out, ensure_ascii=False))
    finally: flush()
    for sp in ('soccer', 'hockey'):   # a woman filed under a men's club category stays only in the women's list
        if sp + '_w' in out and sp + '_m' in out:
            w = set(out[sp + '_w']); out[sp + '_m'] = [n for n in out[sp + '_m'] if n not in w]
    open(path, 'w').write(json.dumps(out, ensure_ascii=False))
    print({k: len(v) for k, v in out.items()})
