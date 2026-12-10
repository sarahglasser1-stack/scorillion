-- Archive plays (Sarah, Dec 10): games from the ARCHIVE page log here, not to guesses, so they never
-- touch today's player counts, the dashboard, the leaderboard, the crowd curve or the nightly review.
-- Same shape as guesses: day = the day it was played, num = the old game number. Insert-only for the game.
-- Until this runs, the page's archive inserts fail quietly and nothing is logged anywhere.
create table if not exists public.archive_guesses (
  id bigint generated always as identity primary key,
  player text not null check (length(player) between 8 and 64),
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  num int,
  mode text not null default 'archive' check (length(mode) <= 20),
  round int check (round between 0 and 20),
  prompt text not null check (length(prompt) <= 120),
  guesses jsonb not null default '[]' check (jsonb_typeof(guesses) = 'array' and jsonb_array_length(guesses) <= 40 and pg_column_size(guesses) < 8000),
  answer text check (length(answer) <= 120),
  tier int check (tier between -1 and 5),
  ms int check (ms between 0 and 600000),
  tz text check (length(tz) <= 64),
  ref text check (length(ref) <= 64),
  created_at timestamptz not null default now()
);
create index if not exists archive_guesses_day on public.archive_guesses (day, num);
alter table public.archive_guesses enable row level security;
drop policy if exists "log archive guesses" on public.archive_guesses;
create policy "log archive guesses" on public.archive_guesses for insert to anon with check (true);

-- How many people played the archive each day, and which old games (read it in the SQL editor):
-- select day, num, count(distinct player) as players from archive_guesses group by 1, 2 order by 1 desc, 2 desc;
