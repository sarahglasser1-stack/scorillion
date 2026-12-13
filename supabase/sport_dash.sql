-- NFL / NBA game tracking for Sarah's hourly update (Dec 13). Run once in the Supabase SQL editor.
-- 1. archive_funnel also takes PLAY NFL / PLAY NBA taps: home button (nfl_tap), menu (nfl_menu), shared link (nfl_link), same for nba.
-- 2. dash_sport_k(k, day): per ET hour, new players who started the main game / NFL game / NBA game that day
--    (hour of each player's first guess, from guesses.mode) and the taps above. Read-only, key-protected like dash_day_k.
alter table public.archive_funnel drop constraint if exists archive_funnel_step_check;
alter table public.archive_funnel add constraint archive_funnel_step_check check (step in
  ('open', 'unlock_seen', 'unlock_tap', 'btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end', 'btn_view_home', 'btn_view_end',
   'nfl_tap', 'nba_tap', 'nfl_menu', 'nba_menu', 'nfl_link', 'nba_link'));

create or replace function public.dash_sport_k(k text, d text) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz; t1 timestamptz;
begin
  if not dash_ok(k) then return null; end if;
  t0 := (d::date)::timestamp at time zone 'America/New_York'; t1 := t0 + interval '1 day';
  return jsonb_build_object('day', d, 'as_of', now(),
    'starts', coalesce((select jsonb_agg(jsonb_build_object('hour', h, 'daily', dly, 'nfl', nfl, 'nba', nba) order by h) from (
        select extract(hour from first_at at time zone 'America/New_York')::int h,
               count(*) filter (where mode = 'daily') dly, count(*) filter (where mode = 'nfl') nfl, count(*) filter (where mode = 'nba') nba
        from (select player, mode, min(created_at) first_at from guesses where day = d and mode in ('daily', 'nfl', 'nba') group by 1, 2) f
        group by 1) s), '[]'::jsonb),
    'taps', coalesce((select jsonb_agg(jsonb_build_object('hour', h, 'step', step, 'players', n) order by h, step) from (
        select extract(hour from created_at at time zone 'America/New_York')::int h, step, count(distinct player) n
        from archive_funnel where created_at >= t0 and created_at < t1 and step in ('nfl_tap', 'nba_tap', 'nfl_menu', 'nba_menu', 'nfl_link', 'nba_link')
        group by 1, 2) t), '[]'::jsonb),
    'totals', (select jsonb_build_object('daily', count(distinct player) filter (where mode = 'daily'),
        'nfl', count(distinct player) filter (where mode = 'nfl'), 'nba', count(distinct player) filter (where mode = 'nba'))
        from guesses where day = d and mode in ('daily', 'nfl', 'nba')));
end $$;
revoke all on function public.dash_sport_k(text, text) from public;
grant execute on function public.dash_sport_k(text, text) to anon;
