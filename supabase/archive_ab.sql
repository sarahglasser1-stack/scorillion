-- Archive price A/B/C test (Sarah, Dec 12), a third of devices each:
--   once  = $4.99 one time, forever      sub = $4.99 a month      trial = 7 days free, then $4.99 a month
-- The site sends its group on every archive_funnel row. A purchase belongs to the group of the device that paid
-- (the Payment Link carries the device id as client_reference_id -> archive_devices).
-- Safe to run while the site is live: the column is optional, so older page copies keep logging fine.
alter table public.archive_funnel add column if not exists grp text;
alter table public.archive_funnel drop constraint if exists archive_funnel_grp_check;
alter table public.archive_funnel add constraint archive_funnel_grp_check check (grp in ('once', 'sub', 'trial'));

create or replace function public.dash_funnel_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz := (select min(created_at) from archive_funnel where grp in ('sub', 'trial'));   -- test start = first non-"once" row
begin if not dash_ok(k) then return null;
end if;
return jsonb_build_object('as_of', now(), 'days', coalesce((select jsonb_agg(x order by x->>'day') from (select jsonb_build_object('day', d, 'open', count(distinct player) filter (where step='open'), 'unlock_seen', count(distinct player) filter (where step='unlock_seen'), 'unlock_tap', count(distinct player) filter (where step='unlock_tap'), 'bought', (select count(*) from archive_access a where (a.created_at at time zone 'America/New_York')::date::text = d and a.created_at > '2026-12-12 00:19:00+00')) x from (select (created_at at time zone 'America/New_York')::date::text d, player, step from archive_funnel) f group by d) q), '[]'::jsonb), 'bought_total', (select count(*) from archive_access where created_at > '2026-12-12 00:19:00+00'),
  -- the A/B/C test since it started: distinct devices per group and step; purchases by the paying device's group
  'split', case when t0 is null then null else (select jsonb_build_object('since', t0) || coalesce(jsonb_object_agg(g, jsonb_build_object(
      'unlock_seen', (select count(distinct player) from archive_funnel where grp = g and step = 'unlock_seen' and created_at >= t0),
      'unlock_tap', (select count(distinct player) from archive_funnel where grp = g and step = 'unlock_tap' and created_at >= t0),
      'bought', (select count(distinct a.email) from archive_access a join archive_devices dv on dv.email = a.email
                 where a.created_at >= t0 and dv.player in (select player from archive_funnel where grp = g and created_at >= t0)),
      'active', (select count(distinct a.email) from archive_access a join archive_devices dv on dv.email = a.email
                 where a.created_at >= t0 and (a.active_until is null or a.active_until > now()) and dv.player in (select player from archive_funnel where grp = g and created_at >= t0)),
      -- trial group: still active more than 8 days after starting = paid at least one month
      'converted', (select count(distinct a.email) from archive_access a join archive_devices dv on dv.email = a.email
                 where a.created_at >= t0 and a.kind = 'sub' and a.active_until > a.created_at + interval '8 days' and dv.player in (select player from archive_funnel where grp = g and created_at >= t0))
    )), '{}'::jsonb) from unnest(array['once', 'sub', 'trial']) g) end);
end $$;
revoke all on function public.dash_funnel_k(text) from public;
grant execute on function public.dash_funnel_k(text) to anon;
