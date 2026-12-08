# Scorillion box score (stats dashboard)

Private dashboard page: https://claude.ai/artifact/6whLQHk5CWtPU9fYKu6rea
It reads `/mnt/project-files/dashboard/stats.json` from the project's files (files capability), so it
shows the latest numbers whenever it's opened. Nothing about the dashboard touches the game.

- `refresh.py` writes stats.json: `python3 dashboard/refresh.py` (needs the "scorillion" cloud env for Supabase).
- `supabase/dashboard.sql` (run once by Sarah in the Supabase SQL editor) adds `dash_day(d)`: per-day totals
  from the guesses log (answer times, play hours, highs/lows, time zones), cached for finished days, plus the
  empty `guesses.tz` column. Without it, only today's scores (from `plays`) are available.
- `social.json` beside stats.json holds social view counts (updated by hand or by the X scan).
- `page.html` is the page source; `map.json` (world-atlas 110m, equirectangular 1000x460) replaces `__MAP__`.
  Build: `python3 -c "s=open('dashboard/page.html').read();open('dashboard/out/index.html','w').write(s.replace('__MAP__',open('dashboard/map.json').read()))"`
- `zones.json`: time zone -> country, lat/lon, US region (from tzdata zone.tab + aliases).
