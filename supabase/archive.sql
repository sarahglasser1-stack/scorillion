-- THE ARCHIVE behind a paywall (Sarah, Dec 10-11). Built, NOT released: run this only when she's ready to sell it.
-- Everything that decides who can play the archive lives here and in two Edge Functions (archive, stripe-webhook).
-- The page never decides on its own that someone paid: it asks the archive function, which checks these tables.
-- Nothing here is readable or writable by the public (anon) key. Run in the SQL editor as one script.

-- ---- 1. archive plays: their own log, never mixed into guesses (counts, dashboard, review) ----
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
drop trigger if exists rate_guard on public.archive_guesses;   -- same 300 rows/min/IP limit as guesses (security.sql)
create trigger rate_guard before insert on public.archive_guesses for each row execute function public.rate_guard();

-- ---- 2. which 7 prompts each past game really had (only the archive function reads this) ----
create table if not exists public.archive_days (
  num int primary key,
  day text not null,
  ids jsonb not null check (jsonb_typeof(ids) = 'array' and jsonb_array_length(ids) = 7),
  added_at timestamptz not null default now()
);
alter table public.archive_days enable row level security;
revoke all on public.archive_days from anon, authenticated;

-- games 1-7, checked by hand against the guesses log on Dec 10-11 (game 4's order differs from SLATE_EDIT[3] in the
-- page code; the log and the code that was live that night agree on this order)
insert into public.archive_days (num, day, ids) values
  (1, '2026-12-04', '["mlb_ws", "h_td", "f_td3", "wteams", "wc_tour:2002 men''s World Cup", "nfl_posdec:running back who debuted in the 2020s", "nhl_team:Florida Panthers"]'::jsonb),
  (2, '2026-12-05', '["mlb_asg", "h_a15", "s_ht", "animal", "nhl_decade:1990s", "nfl_class:2014", "epl_alltime:Middlesbrough"]'::jsonb),
  (3, '2026-12-06', '["l_hoops", "mlb_alltime:Mets", "n_dl", "h_a12", "nfl_class:2018", "oly_sport:judo", "nfl_college:Clemson"]'::jsonb),
  (4, '2026-12-07', '["mlb_decade:2020s", "h_r20", "venue", "nba_drdec:2010s", "nfl_college:Penn State", "nba_team:New York Knicks", "nfl_posdec:tight end who debuted in the 2010s"]'::jsonb),
  (5, '2026-12-08', '["nba_all", "b_c1000rbi", "nfl_posdec:linebacker who debuted in the 2010s", "h_p40", "nfl_college:Ohio State", "nba_team:Miami Heat", "nfl_class:2015"]'::jsonb),
  (6, '2026-12-09', '["vgames", "nba_alltime:Thunder (or SuperSonics)", "mlbyr_season:2010", "nba_drdec:1990s", "n_late", "wc_tour:2023 women''s World Cup", "nfl_posdec:linebacker who debuted in the 1980s"]'::jsonb),
  (7, '2026-12-10', '["clubs", "b_c150w", "oly_track", "city_lv", "nfl_posdec:wide receiver who debuted in the 2010s", "h_intl", "k_p300"]'::jsonb)
on conflict (num) do nothing;

-- adds a finished day from the guesses log: prompts with at least a fifth of the day's top player count
-- (leftover cached copies of old pages log a few hundred plays of other prompts), most-played first = play order.
-- Writes nothing unless exactly 7 are left, and never overwrites a day.
create or replace function public.archive_add_day(d text) returns text
language plpgsql volatile security definer set search_path = public as $$
declare c jsonb; n int;
begin
  if exists (select 1 from archive_days where day = d) then return 'already there'; end if;
  with p as (select prompt, count(distinct player) as k from guesses where day = d and mode = 'daily' group by prompt),
       t as (select max(k) as top from p)
  select jsonb_agg(prompt order by k desc), count(*) into c, n from p, t where p.k * 5 >= t.top;
  if n is distinct from 7 then return 'skipped: ' || coalesce(n, 0) || ' prompts'; end if;
  insert into archive_days (num, day, ids)
  values ((d::date - date '2026-12-04') + 1, d, c) on conflict (num) do nothing;
  return 'added ' || c::text;
end $$;
revoke all on function public.archive_add_day(text) from public, anon, authenticated;

do $c$ begin   -- 12:40 AM EST / 1:40 AM EDT, adds yesterday (ET)
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule('scorillion-archive-day') where exists (select 1 from cron.job where jobname = 'scorillion-archive-day');
    perform cron.schedule('scorillion-archive-day', '40 5 * * *',
      $j$select public.archive_add_day(to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD'))$j$);
  end if;
end $c$;

-- ---- 3. who paid (written only by the stripe-webhook function, with the service key) ----
create table if not exists public.archive_access (
  email text primary key check (email = lower(email) and length(email) <= 254),
  stripe_customer text,
  kind text not null check (kind in ('once', 'sub')),
  active_until timestamptz,                 -- null = forever (one-time unlock); a refund sets it to the refund time
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists archive_access_customer on public.archive_access (stripe_customer);
alter table public.archive_access enable row level security;
revoke all on public.archive_access from anon, authenticated;

-- the devices (anonymous player ids) each paid email has unlocked: the one it paid on, plus each sign-in link used
create table if not exists public.archive_devices (
  player text primary key check (length(player) between 8 and 64),
  email text not null references public.archive_access (email) on delete cascade,
  added_at timestamptz not null default now()
);
create index if not exists archive_devices_email on public.archive_devices (email);
alter table public.archive_devices enable row level security;
revoke all on public.archive_devices from anon, authenticated;

-- each Stripe event is handled once, even if Stripe sends it again
create table if not exists public.stripe_events (id text primary key, type text, at timestamptz not null default now());
alter table public.stripe_events enable row level security;
revoke all on public.stripe_events from anon, authenticated;

-- How it's going (SQL editor):
--   select kind, count(*), count(*) filter (where active_until is null or active_until > now()) as active from archive_access group by 1;
--   select day, count(distinct player) as players, count(distinct num) as games from archive_guesses group by 1 order by 1 desc;
