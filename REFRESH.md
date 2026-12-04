# Weekly data refresh

This is the runbook the weekly scheduled task follows. It runs in the
`scorillion` cloud environment, which allows only the hosts below.

Live game: https://claude.ai/artifact/X1cnEo53TMy52FWNVD1ivZ

## Sources, by raw file in `data/`

| File(s) | Source |
|---|---|
| `nhl_all.txt`, `nhl_teams_2016.json` | NHL stats API (api.nhle.com / api-web.nhle.com), as used by nhl.com pages |
| `epl_all.txt`, `epl_teams_2016.json` | Premier League API (footballapi.pulselive.com), as used by premierleague.com |
| `mlb_recent.json`, `mlb_teams_recent.json`, `mlb_years_recent.json` | MLB Stats API (statsapi.mlb.com, `playerPool=ALL`) |
| `nba.json`, `nba_teams_2016.json` | NBA.com stats (stats.nba.com with the `x-nba-stats-*` headers an nba.com page sends) |
| `nfl_feats_recent.txt` | ESPN NFL box scores (site.api.espn.com) |
| `nfl_players.csv`, `player_stats.csv` | nflverse releases on GitHub |
| `lahman/` | Lahman baseball database on GitHub |
| `awards.json` | Wikipedia award and champions lists |

Everything else in `data/` (Olympics, World Cup, F1, `reg/`) is historical
and is not refreshed weekly.

## Steps

1. `pip install -r requirements.txt`. Keep a copy of `site/data/` as the baseline.
2. Refresh each raw file above with `python3 build/refresh.py`. If that script
   does not exist yet or a source has changed shape, write or fix the fetcher
   for that source in `build/refresh.py`. Each fetcher must write exactly the
   format of the file it replaces (same keys, field order, separators, name
   spelling). Write to a temp file and replace the real file only if the
   result is at least 90% the size of the old one. If a source is unreachable
   or fails, keep the old file and note it. Never invent data.
3. `python3 build/build.py`.
4. `python3 build/check.py <baseline>/index.json site/data/index.json`. If it
   fails, restore the baseline `site/data/`, do not publish, and report why.
   The prompt list must never change during a refresh: the daily slate
   replays every day since launch from that list, so a change reshuffles
   every game, past ones included.
5. Spot-check that the game rules still hold: answers from the last ~25 years
   are present, no gambling language, a lone first or last name never
   autofills (do not touch the matching code). Leave `SLATE_SHIFT` at 0.
6. Republish `site/index.html` with every `site/data/*.json` to the artifact
   URL above. Do not pass `capabilities`, so the db and user settings and
   the players' scores carry over.
7. Commit and push to `main` (files under 100 MB each).
8. Report what changed per source, what was skipped and why.
