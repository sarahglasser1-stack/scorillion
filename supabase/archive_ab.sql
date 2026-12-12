-- Archive price split test (Sarah, Dec 12): half of devices see a $4.99/month subscription, half the $4.99 one-time unlock.
-- The site sends its group ('once' or 'sub') on every archive_funnel row. Purchases split by archive_access.kind.
-- Safe to run while the site is live: the new column is optional, so older page copies keep logging fine.
alter table public.archive_funnel add column if not exists grp text check (grp in ('once', 'sub'));

create or replace function public.dash_funnel_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz := (select min(created_at) from archive_funnel where grp = 'sub');   -- split test start = first subscription-group row
begin if not dash_ok(k) then return null;
end if;
return jsonb_build_object('as_of', now(), 'days', coalesce((select jsonb_agg(x order by x->>'day') from (select jsonb_build_object('day', d, 'open', count(distinct player) filter (where step='open'), 'unlock_seen', count(distinct player) filter (where step='unlock_seen'), 'unlock_tap', count(distinct player) filter (where step='unlock_tap'), 'bought', (select count(*) from archive_access a where (a.created_at at time zone 'America/New_York')::date::text = d and a.created_at > '2026-12-12 00:19:00+00')) x from (select (created_at at time zone 'America/New_York')::date::text d, player, step from archive_funnel) f group by d) q), '[]'::jsonb), 'bought_total', (select count(*) from archive_access where created_at > '2026-12-12 00:19:00+00'),
  -- the split test, since it started: distinct devices per group and step, and purchases by kind
  'split', case when t0 is null then null else jsonb_build_object('since', t0,
    'once', jsonb_build_object('unlock_seen', (select count(distinct player) from archive_funnel where grp = 'once' and step = 'unlock_seen' and created_at >= t0), 'unlock_tap', (select count(distinct player) from archive_funnel where grp = 'once' and step = 'unlock_tap' and created_at >= t0), 'bought', (select count(*) from archive_access where kind = 'once' and created_at >= t0)),
    'sub', jsonb_build_object('unlock_seen', (select count(distinct player) from archive_funnel where grp = 'sub' and step = 'unlock_seen' and created_at >= t0), 'unlock_tap', (select count(distinct player) from archive_funnel where grp = 'sub' and step = 'unlock_tap' and created_at >= t0), 'bought', (select count(*) from archive_access where kind = 'sub' and created_at >= t0), 'active', (select count(*) from archive_access where kind = 'sub' and active_until > now()), 'canceled', (select count(*) from archive_access where kind = 'sub' and active_until <= now()))) end);
end $$;
revoke all on function public.dash_funnel_k(text) from public;
grant execute on function public.dash_funnel_k(text) to anon;
