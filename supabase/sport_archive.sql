-- NFL-only and NBA-only past games archives (Sarah, Dec 14): $1.99 one time EACH, and the $4.99 main unlock covers both.
-- Run once in the Supabase SQL editor BEFORE the site change and the new function code go live.
-- 1. sport_access: one row per paid email per sport. Kept apart from archive_access so the main archive's sales
--    counts (dash_funnel_k bought_total, the hourly update, the private dashboard) don't change.
-- 2. archive_devices no longer has to point at an archive_access row, so a sport-only buyer's devices can be linked.
-- 3. archive_funnel takes the sport archive steps (page open, unlock card seen, $1.99 tap, upsell tap, end-screen button).
-- 4. dash_sport_buys_k(k): NFL / NBA archive buys (all-time and per ET day), key-protected like dash_funnel_k.
create table if not exists public.sport_access (
  email text not null,
  sport text not null check (sport in ('nfl', 'nba')),
  stripe_session text,
  created_at timestamptz not null default now(),
  primary key (email, sport)
);
alter table public.sport_access enable row level security;   -- no policies: only the edge functions (service key) touch it
revoke all on public.sport_access from anon, authenticated;

do $$ declare c text; begin
  for c in select conname from pg_constraint where conrelid = 'public.archive_devices'::regclass and contype = 'f' loop
    execute format('alter table public.archive_devices drop constraint %I', c);
  end loop; end $$;

alter table public.archive_funnel drop constraint if exists archive_funnel_step_check;
alter table public.archive_funnel add constraint archive_funnel_step_check check (step in
  ('open', 'unlock_seen', 'unlock_tap', 'btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end', 'btn_view_home', 'btn_view_end',
   'nfl_tap', 'nba_tap', 'nfl_menu', 'nba_menu', 'nfl_link', 'nba_link',
   'nfl_arch_open', 'nba_arch_open', 'nfl_arch_seen', 'nba_arch_seen', 'nfl_arch_tap', 'nba_arch_tap',
   'nfl_arch_up', 'nba_arch_up', 'nfl_arch_btn', 'nba_arch_btn'));

create or replace function public.dash_sport_buys_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
begin
  if not dash_ok(k) then return null; end if;
  return jsonb_build_object(
    'total', (select coalesce(jsonb_object_agg(sport, n), '{}') from (select sport, count(distinct coalesce(stripe_session, email)) n from sport_access group by sport) t),
    'days', (select coalesce(jsonb_agg(jsonb_build_object('day', d, 'sport', sport, 'bought', n) order by d, sport), '[]') from (
      select (created_at at time zone 'America/New_York')::date::text d, sport, count(distinct coalesce(stripe_session, email)) n from sport_access group by 1, 2) t),
    'funnel', (select coalesce(jsonb_object_agg(step, n), '{}') from (
      select step, count(distinct player) n from archive_funnel where step like '%\_arch\_%' group by step) t));
end $$;
revoke all on function public.dash_sport_buys_k(text) from public;
grant execute on function public.dash_sport_buys_k(text) to anon;
