-- Scorillion stats dashboard. Run once in Supabase: SQL Editor > New query > paste > Run.
-- Safe to run again. It changes nothing about the game:
--   1) adds an empty "tz" column to guesses (the player's time zone, e.g. America/Chicago), which the game
--      only starts filling once the location update ships. Nothing is filled until then.
--   2) adds dash_day(d): one day's totals, already counted up (no player ids, no single guesses),
--      readable with the game's public key, so the dashboard can show them.
--   3) adds dash_cache, where finished days are saved so each is only counted once.

alter table public.guesses add column if not exists tz text;
do $$ begin  -- NOT VALID: checks new rows only, so the busy guesses table isn't scanned or locked for long
  alter table public.guesses add constraint guesses_tz_len check (length(tz) <= 64) not valid;
exception when duplicate_object then null; end $$;
-- where the visit came from (x.com, instagram app, direct...) and share-button taps (added Dec 8)
alter table public.guesses add column if not exists ref text;
do $$ begin
  alter table public.guesses add constraint guesses_ref_len check (length(ref) <= 64) not valid;
exception when duplicate_object then null; end $$;
create table if not exists public.shares (
  id bigint generated always as identity primary key,
  player text not null check (length(player) between 8 and 64),
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  num int,
  created_at timestamptz not null default now()
);
create index if not exists shares_day on public.shares (day);
alter table public.shares enable row level security;
drop policy if exists "log shares" on public.shares;
create policy "log shares" on public.shares for insert to anon with check (true);

create table if not exists public.dash_cache (
  day text primary key,
  stats jsonb not null,
  computed_at timestamptz not null default now()
);
alter table public.dash_cache enable row level security;  -- no policies: only dash_day reads or writes it

create or replace function public.dash_day(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  -- a finished day (counted at least an hour after its midnight ET) is served from the cache
  select stats into out from dash_cache where day = d;
  if out is not null then return out; end if;

  with r as (   -- each player's first try at each round of the daily game
    select distinct on (player, round) player, round, prompt, tier, ms, answer, tz, ref, created_at
    from guesses where day = d and mode = 'daily'
    order by player, round, created_at
  ),
  p as (        -- one row per player: score (same points as the game), rounds played, first guess time, zone
    select player, count(*) as rounds, min(created_at) as first_at, max(tz) as tz, max(ref) as ref,
           sum(case tier when 0 then 10 when 1 then 15 when 2 then 30 when 3 then 60
                         when 4 then 85 when 5 then 100 else 0 end) as score
    from r group by player
  ),
  done as (select score from p where rounds >= 7)
  select jsonb_build_object(
    'day', d,
    'players', (select count(*) from p),
    'finished', (select count(*) from done),
    'high', (select max(score) from done),
    'low', (select min(score) from done),
    'avg', (select round(avg(score)) from done),
    'median', (select percentile_disc(0.5) within group (order by score) from done),
    'p10', (select percentile_disc(0.1) within group (order by score) from done),
    'p90', (select percentile_disc(0.9) within group (order by score) from done),
    'perfect', (select count(*) from done where score >= 700),
    'scores', (select coalesce(jsonb_object_agg(b, n), '{}') from
                (select (score / 50) * 50 as b, count(*) as n from done group by 1) x)
  ) into out;

  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d, out) on conflict (day) do nothing;
  end if;
  return out;
end $$;
revoke all on function public.dash_day(text) from public;
grant execute on function public.dash_day(text) to anon;

-- To recount a saved day (e.g. after fixing something): delete from public.dash_cache where day = '2026-12-07';

-- Everyone who has ever tried the game: any player id with a logged guess, or a saved score from before
-- the guess log started (Dec 4-6). One number, no ids.
create or replace function public.dash_total()
returns bigint
language sql stable security definer set search_path = public as $$
  select count(*) from (select player from guesses union select id from plays) x
$$;
revoke all on function public.dash_total() from public;
grant execute on function public.dash_total() to anon;

-- Drop-off and return rate for one day (kept separate from dash_day so each call stays quick).
-- quit: for each number of prompts finished (1-7), how many players stopped there and how often their
-- last prompt was a brick. returning: players that day who also played the day before.
create or replace function public.dash_flow(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  prev text;
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  select stats into out from dash_cache where day = d || ':flow';
  if out is not null then return out; end if;
  prev := to_char(d::date - 1, 'YYYY-MM-DD');
  with r as (
    select distinct on (player, round) player, round, (answer is null) as brick
    from guesses where day = d and mode = 'daily' order by player, round, created_at),
  l as (select distinct on (player) player, round, brick from r order by player, round desc),
  b as (select round, avg(brick::int) as rate from r group by 1)
  select jsonb_build_object(
    'quit', (select coalesce(jsonb_agg(x order by x.done), '[]') from
              (select l.round + 1 as done, count(*) as players,
                      round(100.0 * avg(l.brick::int), 1) as last_brick_pct,
                      round(100.0 * max(b.rate), 1) as round_brick_pct
               from l join b using (round) group by l.round) x),
    'returning', (select count(*) from (select distinct player from guesses where day = d) a
                  join (select distinct player from guesses where day = prev) p using (player)),
    'prev_players', (select count(distinct player) from guesses where day = prev),
    'share_taps', (select count(*) from shares where day = d),
    'sharers', (select count(distinct player) from shares where day = d)
  ) into out;
  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d || ':flow', out) on conflict (day) do nothing;
  end if;
  return out;
end $$;
revoke all on function public.dash_flow(text) from public;
grant execute on function public.dash_flow(text) to anon;

-- The rest of a day's totals (time zones, where players came from, per-prompt stats), split out of
-- dash_day so each call stays under the public key's 3-second limit on busy days.
create or replace function public.dash_geo(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  select stats into out from dash_cache where day = d || ':geo';
  if out is not null then return out; end if;
  with r as (
    select distinct on (player, round) player, round, prompt, ms, answer, tz, ref, created_at
    from guesses where day = d and mode = 'daily'
    order by player, round, created_at
  ),
  p as (select player, max(tz) as tz, max(ref) as ref, min(created_at) as first_at from r group by player)
  select jsonb_build_object(
    'answer_ms_avg', (select round(avg(ms)) from r where answer is not null),
    'answer_ms_median', (select percentile_disc(0.5) within group (order by ms) from r where answer is not null),
    'brick_pct', (select round(100.0 * count(*) filter (where answer is null) / nullif(count(*), 0), 1) from r),
    'hours_et', (select coalesce(jsonb_object_agg(h, n), '{}') from
                (select extract(hour from first_at at time zone 'America/New_York')::int as h, count(*) as n
                 from p group by 1) x),
    'ref', (select coalesce(jsonb_object_agg(z, n), '{}') from
                (select coalesce(ref, '?') as z, count(*) as n from p group by 1) x),
    'tz', (select coalesce(jsonb_object_agg(z, n), '{}') from
                (select coalesce(tz, '?') as z, count(*) as n from p group by 1) x),
    'prompts', (select coalesce(jsonb_agg(x order by x.round), '[]') from
                (select prompt, min(round) as round, count(*) as plays,
                        round(avg(ms) filter (where answer is not null)) as ms_avg,
                        round(100.0 * count(*) filter (where answer is null) / count(*), 1) as brick_pct
                 from r group by prompt) x)
  ) into out;
  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d || ':geo', out) on conflict (day) do nothing;
  end if;
  return out;
end $$;
revoke all on function public.dash_geo(text) from public;
grant execute on function public.dash_geo(text) to anon;
