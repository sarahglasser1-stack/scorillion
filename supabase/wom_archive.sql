-- Women's archive pack (Sarah, Dec 18): $2.99 one time, same format as the NFL/NBA/MLB archives; the full unlock covers it.
-- Run BEFORE the site change goes live (a funnel row that breaks a check is dropped). Safe to run before or after
-- supabase/sport_wom.sql (PLAY WOMEN'S thread): each step list is added to whatever is live, never replaced.

-- 1. sport_access takes 'wom' ($2.99 women's-only buys; the webhook maps them by Payment Link id)
alter table public.sport_access drop constraint if exists sport_access_sport_check;
alter table public.sport_access add constraint sport_access_sport_check check (sport in ('nfl', 'nba', 'mlb', 'wom'));

-- 2. women's archive funnel steps (same as mlb_arch_*), added to the live list
do $$ declare d text; begin
  select pg_get_constraintdef(oid) into d from pg_constraint where conname = 'archive_funnel_step_check' and conrelid = 'public.archive_funnel'::regclass;
  if d is not null and position('''wom_arch_open''' in d) = 0 then
    execute 'alter table public.archive_funnel drop constraint archive_funnel_step_check';
    execute 'alter table public.archive_funnel add constraint archive_funnel_step_check '
      || replace(d, 'ARRAY[', 'ARRAY[''wom_arch_open''::text, ''wom_arch_seen''::text, ''wom_arch_tap''::text, ''wom_arch_up''::text, ''wom_arch_btn''::text, ''wom_arch_life''::text, ');
  end if;
end $$;

-- 3. price test results count taps on the women's archive page too
create or replace function public.dash_price3_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz := '2026-12-17 22:50:00+00';
begin
  if not dash_ok(k) then return null; end if;
  return (with f as (select grp, player, step from archive_funnel where created_at >= t0 and grp in ('both', 'life')),
    p as (select distinct grp, player from f),
    buys as (select p.grp, a.kind, a.email, a.active_until, a.created_at from archive_access a
             join archive_devices dv on dv.email = a.email join p on p.player = dv.player where a.created_at >= t0)
    select jsonb_build_object('since', t0, 'as_of', now(), 'groups', coalesce(jsonb_object_agg(g, jsonb_build_object(
      'seen',        (select count(distinct player) from f where f.grp = g and step = 'unlock_seen'),
      'month_tap',   (select count(distinct player) from f where f.grp = g and step in ('unlock_tap', 'nfl_arch_up', 'nba_arch_up', 'mlb_arch_up', 'wom_arch_up')),
      'life_tap',    (select count(distinct player) from f where f.grp = g and step in ('life_tap', 'nfl_arch_life', 'nba_arch_life', 'mlb_arch_life', 'wom_arch_life')),
      'trials',      (select count(distinct email) from buys where buys.grp = g and kind = 'sub'),
      'trials_live', (select count(distinct email) from buys where buys.grp = g and kind = 'sub' and active_until > now()),
      'paid_monthly',(select count(distinct email) from buys where buys.grp = g and kind = 'sub' and active_until > created_at + interval '4 days'),
      'once_1499',   (select count(distinct email) from buys where buys.grp = g and kind = 'once'))), '{}'::jsonb))
    from unnest(array['both', 'life']) g);
end $$;
revoke all on function public.dash_price3_k(text) from public;
grant execute on function public.dash_price3_k(text) to anon;


-- 4. checks (all should be true)
select
  (select pg_get_constraintdef(oid) like '%wom%' from pg_constraint where conname = 'sport_access_sport_check') as sport_ok,
  (select pg_get_constraintdef(oid) like '%wom_arch_open%' from pg_constraint where conname = 'archive_funnel_step_check') as steps_ok,
  (select prosrc like '%wom_arch_up%' from pg_proc where proname = 'dash_price3_k') as price3_ok;
