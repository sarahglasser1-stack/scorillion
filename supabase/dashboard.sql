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
    select distinct on (player, round) player, round, prompt, tier, ms, answer, tz, created_at
    from guesses where day = d and mode = 'daily'
    order by player, round, created_at
  ),
  p as (        -- one row per player: score (same points as the game), rounds played, first guess time, zone
    select player, count(*) as rounds, min(created_at) as first_at, max(tz) as tz,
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
                (select (score / 50) * 50 as b, count(*) as n from done group by 1) x),
    'answer_ms_avg', (select round(avg(ms)) from r where answer is not null),
    'answer_ms_median', (select percentile_disc(0.5) within group (order by ms) from r where answer is not null),
    'brick_pct', (select round(100.0 * count(*) filter (where answer is null) / nullif(count(*), 0), 1) from r),
    'hours_et', (select coalesce(jsonb_object_agg(h, n), '{}') from
                (select extract(hour from first_at at time zone 'America/New_York')::int as h, count(*) as n
                 from p group by 1) x),
    'tz', (select coalesce(jsonb_object_agg(z, n), '{}') from
                (select coalesce(tz, '?') as z, count(*) as n from p group by 1) x),
    'prompts', (select coalesce(jsonb_agg(x order by x.round), '[]') from
                (select prompt, min(round) as round, count(*) as plays,
                        round(avg(ms) filter (where answer is not null)) as ms_avg,
                        round(100.0 * count(*) filter (where answer is null) / count(*), 1) as brick_pct
                 from r group by prompt) x)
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
