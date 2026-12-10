-- Website retention by cohort (run once in the Supabase SQL editor; read only for the game).
-- cohort = the first day a device played (the guess log starts with game #4 on Dec 7).
-- Two views, both counted per device:
--   players   = everyone who started (played at least one prompt): how many came back on each later day
--   finishers = only devices that finished all 7 rounds on their first day: how many of them came back
--               (finishers_finished: how many of them came back and finished that day's game too)
-- Plus a day-to-day line: of each day's finishers, how many played the next day, and how many finished it too.
-- dash_pd keeps one row per device per day, so the numbers survive the nightly trim of the guess log.
-- No player ids leave the database.
create table if not exists public.dash_pd (player text not null, day text not null, done boolean not null default false,
  primary key (player, day));
alter table public.dash_pd enable row level security;  -- no policies: only the functions below read it

-- backfill everything in the guess log today (the SQL editor has no short timeout)
insert into public.dash_pd
  select player, day, bool_or(round = 6) from public.guesses
  where mode = 'daily' and player is not null group by 1, 2
on conflict (player, day) do update set done = dash_pd.done or excluded.done;

create or replace function public.dash_cohorts_compute()
returns void language plpgsql security definer set search_path = public as $$
declare d0 text := to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD');
begin
  insert into dash_pd
    select player, day, bool_or(round = 6) from guesses
    where day >= d0 and mode = 'daily' and player is not null group by 1, 2
  on conflict (player, day) do update set done = dash_pd.done or excluded.done;
  insert into dash_cache(day, stats)
  select 'cohorts', jsonb_build_object(
    'cohorts', (select coalesce(jsonb_agg(jsonb_build_object('cohort', c, 'day', day, 'players', n, 'finishers', nf, 'finishers_finished', nff) order by c, day), '[]')
      from (select f.c, p.day, count(*) as n, count(*) filter (where f.fin) as nf, count(*) filter (where f.fin and p.done) as nff
            from dash_pd p
            join (select distinct on (player) player, day as c, done as fin from dash_pd order by player, day) f using (player)
            group by 1, 2) x),
    'flow', (select coalesce(jsonb_agg(jsonb_build_object('day', day, 'finishers', pf, 'back_next_day', rf, 'finished_next_day', ff) order by day), '[]')
      from (select t.day, count(*) as pf, count(p.player) as rf, count(*) filter (where p.done) as ff
            from dash_pd t
            left join dash_pd p on p.player = t.player and p.day = to_char(t.day::date + 1, 'YYYY-MM-DD')
            where t.done group by 1) y))
  on conflict (day) do update set stats = excluded.stats, computed_at = now();
end $$;
revoke all on function public.dash_cohorts_compute() from public;

-- the dashboard reads the saved table (fast, well under the anon timeout)
create or replace function public.dash_cohorts()
returns jsonb language sql stable security definer set search_path = public as $$
  select stats from dash_cache where day = 'cohorts' $$;
revoke all on function public.dash_cohorts() from public;
grant execute on function public.dash_cohorts() to anon;

select public.dash_cohorts_compute();
select cron.unschedule('scorillion-cohorts') where exists (select 1 from cron.job where jobname = 'scorillion-cohorts');
select cron.schedule('scorillion-cohorts', '7,37 * * * *', 'select public.dash_cohorts_compute()');
