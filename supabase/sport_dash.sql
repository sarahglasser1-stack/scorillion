-- NFL / NBA game tracking for Sarah's hourly update (Dec 13). Run once in the Supabase SQL editor.
-- 1. archive_funnel also takes PLAY NFL / PLAY NBA taps: home button (nfl_tap), menu (nfl_menu), shared link (nfl_link), same for nba.
-- 2. sport_hours keeps, per ET day / mode / hour, how many players started (hour of their first guess) and how many of
--    those finished all 7. The nightly trim (1:30 AM ET) deletes raw guesses, so a 1:20 AM ET job saves yesterday here first.
-- 3. dash_sport_k(k, day): hourly starts + finishes for the main, NFL and NBA games, plus the taps. Key-protected like dash_day_k.
alter table public.archive_funnel drop constraint if exists archive_funnel_step_check;
alter table public.archive_funnel add constraint archive_funnel_step_check check (step in
  ('open', 'unlock_seen', 'unlock_tap', 'btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end', 'btn_view_home', 'btn_view_end',
   'nfl_tap', 'nba_tap', 'nfl_menu', 'nba_menu', 'nfl_link', 'nba_link'));

create table if not exists public.sport_hours (
  day text not null, mode text not null, hour int not null, starts int not null, finished int not null,
  primary key (day, mode, hour));
alter table public.sport_hours enable row level security;   -- no policies: only the functions below read it

-- per-hour starts/finishes from the raw guesses of day d
create or replace function public.sport_hours_of(d text) returns table (mode text, hour int, starts int, finished int)
language sql stable security definer set search_path = public as $$
  select mode, extract(hour from first_at at time zone 'America/New_York')::int, count(*)::int, count(*) filter (where rounds >= 7)::int
  from (select player, mode, min(created_at) first_at, count(distinct round) rounds
        from guesses where day = d and mode in ('daily', 'nfl', 'nba') group by 1, 2) p
  group by 1, 2;
$$;
revoke all on function public.sport_hours_of(text) from public, anon, authenticated;

create or replace function public.sport_keep(d text) returns int
language plpgsql volatile security definer set search_path = public as $$
declare n int;
begin
  insert into sport_hours (day, mode, hour, starts, finished) select d, s.mode, s.hour, s.starts, s.finished from sport_hours_of(d) s
  on conflict (day, mode, hour) do update set starts = excluded.starts, finished = excluded.finished;
  get diagnostics n = row_count; return n;
end $$;
revoke all on function public.sport_keep(text) from public, anon, authenticated;

select cron.unschedule('scorillion-sport-keep') where exists (select 1 from cron.job where jobname = 'scorillion-sport-keep');
select cron.schedule('scorillion-sport-keep', '20 6 * * *',
  $$select public.sport_keep(to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD'))$$);

create or replace function public.dash_sport_k(k text, d text) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz; t1 timestamptz; h jsonb;
begin
  if not dash_ok(k) then return null; end if;
  t0 := (d::date)::timestamp at time zone 'America/New_York'; t1 := t0 + interval '1 day';
  if exists (select 1 from guesses where day = d limit 1) then
    select jsonb_agg(jsonb_build_object('mode', mode, 'hour', hour, 'starts', starts, 'finished', finished) order by hour, mode) into h from sport_hours_of(d);
  else
    select jsonb_agg(jsonb_build_object('mode', mode, 'hour', hour, 'starts', starts, 'finished', finished) order by hour, mode) into h from sport_hours where day = d;
  end if;
  return jsonb_build_object('day', d, 'as_of', now(), 'hours', coalesce(h, '[]'::jsonb),
    'totals', (select coalesce(jsonb_object_agg(m, jsonb_build_object('starts', s, 'finished', f)), '{}'::jsonb) from (
        select x->>'mode' m, sum((x->>'starts')::int) s, sum((x->>'finished')::int) f from jsonb_array_elements(coalesce(h, '[]'::jsonb)) x group by 1) t),
    'taps', coalesce((select jsonb_agg(jsonb_build_object('hour', hr, 'step', step, 'players', n) order by hr, step) from (
        select extract(hour from created_at at time zone 'America/New_York')::int hr, step, count(distinct player) n
        from archive_funnel where created_at >= t0 and created_at < t1 and step in ('nfl_tap', 'nba_tap', 'nfl_menu', 'nba_menu', 'nfl_link', 'nba_link')
        group by 1, 2) t), '[]'::jsonb));
end $$;
revoke all on function public.dash_sport_k(text, text) from public;
grant execute on function public.dash_sport_k(text, text) to anon;

-- save today and yesterday right away
select public.sport_keep(to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD'));
select public.sport_keep(to_char((now() at time zone 'America/New_York')::date, 'YYYY-MM-DD'));
