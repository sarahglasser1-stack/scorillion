"""All NFL players, 1920 to now, as nflverse players.csv rows: data/nfl_players.csv (1974 on) merged with
data/nfl_players_pre74.csv (build/nfl_pre74.py: 1920-73 rosters + Wikipedia drafts). 'fix' rows give 1974-cut
veterans (Joe Namath, Franco Harris) their real first season and draft. Sarah, Dec 18: NFL questions go all time."""
import csv, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data') + '/'

def nfl_rows():
    rows = list(csv.DictReader(open(D + 'nfl_players.csv')))
    if not os.path.exists(D + 'nfl_players_pre74.csv'): return rows
    by_id = {r['gsis_id']: r for r in rows if r['gsis_id']}
    by_name = {}
    for r in rows: by_name.setdefault(r['display_name'], []).append(r)
    for r in csv.DictReader(open(D + 'nfl_players_pre74.csv')):
        if r['status'] != 'fix': rows.append(r); continue
        old = by_id.get(r['gsis_id']) or (by_name.get(r['display_name']) or [None])[0]
        if old is None: continue
        for f in ('rookie_season', 'draft_year', 'draft_round', 'draft_pick', 'draft_team'):
            if r[f] and (f == 'rookie_season' or not old[f]): old[f] = r[f]
    return rows
