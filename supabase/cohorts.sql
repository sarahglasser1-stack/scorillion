-- Website retention by cohort (run once in the Supabase SQL editor; read only for the game).
-- cohort = the first day a device played (the guess log starts with game #4 on Dec 7).
-- For each cohort and each later day: how many of those devices played that day. No player ids leave the database.
-- dash_pd keeps one row per device per day, so the numbers survive the nightly trim of the guess log.
create table if not exists public.dash_pd (player text not null, day text not null, primary key (player, day));
alter table public.dash_pd enable row level security;  -- no policies: only the functions below read it

-- backfill everything in the guess log today (the SQL editor has no short timeout)
insert into public.dash_pd select distinct player, day from public.guesses
  where mode = 'daily' and player is not null on conflict do nothing;

create or replace function public.dash_cohorts_compute()
returns void language plpgsql security definer set search_path = public as $$
declare d0 text := to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD');
begin
  insert into dash_pd select distinct player, day from guesses
    where day >= d0 and mode = 'daily' and player is not null on conflict do nothing;
  insert into dash_cache(day, stats)
  select 'cohorts', coalesce(jsonb_agg(jsonb_build_object('cohort', c, 'day', day, 'players', n) order by c, day), '[]')
  from (select f.c, p.day, count(*) as n
        from dash_pd p join (select player, min(day) as c from dash_pd group by player) f using (player)
        group by 1, 2) x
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
