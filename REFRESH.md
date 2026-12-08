# Weekly data refresh

This is the runbook the weekly scheduled task follows. It runs in the
`scorillion` cloud environment, which allows only the hosts below.

Live game: https://claude.ai/artifact/X1cnEo53TMy52FWNVD1ivZ and
https://scorillion.io (GitHub Pages, deployed from `site/` on every push to `main`)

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

Olympics: `oly.csv` (1896-2016) plus `oly_recent.json` (2018-2026, every medal event
including team rosters, parsed from Wikipedia's "List of 20XX Olympics medal winners"
pages; breakers keep their stage names). `oly.csv` lost every non-ASCII letter, so
`oly_names_fix.json` maps those names back (Ireen Wst -> Ireen Wüst) from Olympedia.
Bjørn Dæhlie was missing from `oly.csv`; his 12 medals are appended at the end (ID 900001).
After a new Games, add its medal list to `oly_recent.json` and its key to `RG` in build.py.

## Steps

1. `pip install -r requirements.txt`. Keep a copy of `site/data/` as the baseline.
2. Refresh each raw file above with `python3 build/refresh.py`. If that script
   does not exist yet or a source has changed shape, write or fix the fetcher
   for that source in `build/refresh.py`. Each fetcher must write exactly the
   format of the file it replaces (same keys, field order, separators, name
   spelling). Write to a temp file and replace the real file only if the
   result is at least 90% the size of the old one. If a source is unreachable
   or fails, keep the old file and note it. Never invent data.
3. `python3 build/build.py`, then rarity (see "Rarity" below):
   `node build/slates.js && python3 build/fame.py --minutes=90 && python3 build/build.py`.
   fame.py only looks up answers it hasn't seen, in the order prompts come up,
   and stops cleanly at the time budget; commit `data/fame.json` with the rest.
   If Wikipedia is unreachable, skip it: build.py keeps the stat-based tiers.
4. `python3 build/check.py <baseline>/index.json site/data/index.json`. If it
   fails, restore the baseline `site/data/`, do not publish, and report why.
   Never remove a prompt: the daily slate replays every day since launch
   from the prompt list, so a removal reshuffles every game, past ones
   included. A refresh does not add prompts either.

## Adding prompts (separate from the weekly refresh)

Prompts are only ever added, never replaced. To add one:

1. Add it in `build/build.py` (a new category, or a new variant of a
   template family).
2. List its id in `build/added.json` with the first game day it may appear
   (game 1 on 2026-12-04 is day 0, so use tomorrow's day or later). The
   game skips it on every earlier day, so days already played never change.
3. Rebuild, then run `check.py` against the previous `index.json`: it
   allows new prompts only when they start after today.
4. Keep every rule: 150+ answers (80-100 for "played for since 2016"
   prompts) with plenty from the last ~25 years, fact-checked answers, no
   gambling language. The game itself keeps sports from going back to back
   and allows at most two "played for / drafted by" prompts a game, only
   one of them "since 2016".
5. Fact-check like a sports fanatic who plays Krillion-style games every day
   (krillion.io is the style reference for difficulty and feel; Scorillion
   stays its own game). For every sport touched, check new and changed
   answers against the official source or Wikipedia: no false answers, no
   wrong team, year, award or stat threshold, no misspelled or duplicate
   people. Cover each sport's entire history: a refresh adds recent seasons
   and must never drop older eras. Remove a wrong answer rather than keep it,
   and list every removal in the report.
   Guiding principle: the simpler, the more engaging, the better. Keep
   answers to names a fan would actually type, keep the report short, and
   don't add complexity to the game or the scripts.
6. Spot-check that the game rules still hold: answers from the last ~25 years
   are present, no gambling language, a lone first or last name never
   autofills (do not touch the matching code). Leave `SLATE_SHIFT` at 0.
7. Republish `site/index.html` with every `site/data/*.json` to the artifact
   URL above. Do not pass `capabilities`, so the db and user settings and
   the players' scores carry over.
8. Commit and push to `main` (files under 100 MB each). The push also
   republishes https://scorillion.io through the "Publish site" GitHub
   Action; check that its run passed.
9. Report what changed per source, what was skipped and why.

## Rarity (how tiers and the 100 are set)

Like Krillion, rarity comes from familiarity, not from what players typed.
`build/fame.py` records how often each answer's English Wikipedia article was
read over the last 60 days (`data/fame.json`). `build/build.py` ranks each
prompt about people by that number: a handful of Warm-ups, a few dozen Layups
and Glue Guys, then Buzzer-Beaters, and most of the list as Sleepers. Each
prompt gets exactly one One in a Scorillion: a deep cut about a tenth of the
way into the Sleepers, so it's rare but real fans can land it. Prompts about
teams, places and things keep their hand tiers; their gems are hand-picked in
`build/gems.json` (any prompt id can be listed there to override its gem).
Only `site/data/c_*.json` / `f_*.json` tiers change: `index.json` stays as it
was, so past daily slates never move.

Wikipedia rate-limits cloud clients hard, so one big prompt (1,000+ names) can
take longer than a run. `--minutes` is checked after every batch of 50, and the
lookups for an unfinished prompt are saved in `data/.fame_partial.json`, which
is committed alongside `data/fame.json` so the next run carries on from there.

### Batch 7 data (Dec 2026)
- `nfl_feats` also writes `nfl_season_recent.json` (2025+ season totals from ESPN box scores) and the 100/200-yard, 300/400-yard and 4/5-TD game feats.
- `nfl_pen` writes `nfl_pen.json`: every flagged player by penalty type from nflverse play-by-play, 1999 on (last two seasons re-pulled each run).
- `nba_disc` writes `nba_disc.json`: technicals, flagrants and ejections per player from ESPN play-by-play, 2002-03 on (last two seasons re-pulled). ESPN only logs ejections as plays from 2020-21 on, so the ejection prompt says "since 2020".
- `nfl_coaches.json` and `mlb_managers_recent.json` are from Wikipedia lists and are updated by hand when coaches or managers are hired.
