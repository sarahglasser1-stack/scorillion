-- Price test #3 (Sarah, Dec 17). Run BEFORE the site change goes live (the site sends the new groups/steps; a row that
-- breaks a check constraint is dropped, so the funnel would lose those taps).
--   group "both":  3 days free then $4.99/month  +  $14.99 one time (two buttons)
--   group "life":  $14.99 one time only
-- NFL/NBA archives move to $2.99 (new Payment Links; the webhook maps them by link id).

-- 1. new groups
alter table public.archive_funnel drop constraint if exists archive_funnel_grp_check;
alter table public.archive_funnel add constraint archive_funnel_grp_check check (grp in ('once', 'sub', 'trial', 'both', 'life'));

-- 2. new steps: life_tap (main archive $14.99 button) and <sport>_arch_life ($14.99 button on a sport archive page).
--    Added to whatever list is live now, so steps other threads added (e.g. MLB) are kept.
do $$ declare d text; begin
  select pg_get_constraintdef(oid) into d from pg_constraint where conname = 'archive_funnel_step_check' and conrelid = 'public.archive_funnel'::regclass;
  if d is not null and position('''life_tap''' in d) = 0 then
    execute 'alter table public.archive_funnel drop constraint archive_funnel_step_check';
    execute 'alter table public.archive_funnel add constraint archive_funnel_step_check '
      || replace(d, 'ARRAY[', 'ARRAY[''life_tap''::text, ''nfl_arch_life''::text, ''nba_arch_life''::text, ''mlb_arch_life''::text, ''mlb_arch_open''::text, ''mlb_arch_seen''::text, ''mlb_arch_tap''::text, ''mlb_arch_up''::text, ''mlb_arch_btn''::text, ');
  end if;
end $$;

-- 3. speeds up every funnel read (dash_funnel_k now times out on the whole table)
create index if not exists archive_funnel_created_at on public.archive_funnel (created_at);

-- 4. results for the private dashboard: per group since the test started (T0 = go-live time, set when run)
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
      'month_tap',   (select count(distinct player) from f where f.grp = g and step in ('unlock_tap', 'nfl_arch_up', 'nba_arch_up', 'mlb_arch_up')),
      'life_tap',    (select count(distinct player) from f where f.grp = g and step in ('life_tap', 'nfl_arch_life', 'nba_arch_life', 'mlb_arch_life')),
      'trials',      (select count(distinct email) from buys where buys.grp = g and kind = 'sub'),
      'trials_live', (select count(distinct email) from buys where buys.grp = g and kind = 'sub' and active_until > now()),
      'paid_monthly',(select count(distinct email) from buys where buys.grp = g and kind = 'sub' and active_until > created_at + interval '4 days'),
      'once_1499',   (select count(distinct email) from buys where buys.grp = g and kind = 'once'))), '{}'::jsonb))
    from unnest(array['both', 'life']) g);
end $$;
revoke all on function public.dash_price3_k(text) from public;
grant execute on function public.dash_price3_k(text) to anon;

-- 5. MLB archive (Sarah, Dec 17): sport_access takes 'mlb' ($2.99 MLB-only buys).
alter table public.sport_access drop constraint if exists sport_access_sport_check;
alter table public.sport_access add constraint sport_access_sport_check check (sport in ('nfl', 'nba', 'mlb'));
