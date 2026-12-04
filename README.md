# Scorillion build kit

- site/            the playable game: index.html + data/*.json (publish this folder as-is)
- build/build.py   rebuilds site/data from the raw data (python3 build/build.py; paths at top: D = raw data folder, output = site/data)
- data/            raw league data pulled Dec 4 2026 (NHL.com, premierleague.com, MLB Stats API, NBA.com, ESPN, nflverse, Lahman, Wikipedia award lists)

Before launch: set SLATE_SHIFT to 0 in site/index.html.

## Rebuilding

    pip install -r requirements.txt
    python3 build/build.py

Paths are relative to the repo: raw data is read from `data/` and the game data is written to `site/data/`. Override with the `SCORILLION_DATA` and `SCORILLION_OUT` environment variables. `data/f1db.zip` is unzipped to `data/f1/` on first run.
