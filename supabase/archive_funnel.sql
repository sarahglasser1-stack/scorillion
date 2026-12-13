-- Archive paywall funnel (Sarah, Dec 11). RAN in prod Dec 12 00:34 UTC. Insert-only log + private read for her dashboard.
-- Purchases before 2026-12-12 00:19 UTC (Sarah's own test) are left out.
create table if not exists public.archive_funnel (id bigint generated always as identity primary key, player text not null check (length(player) between 8 and 64), step text not null check (step in ('open','unlock_seen','unlock_tap')), created_at timestamptz not null default now());
create index if not exists archive_funnel_at on public.archive_funnel (created_at);
alter table public.archive_funnel enable row level security;
drop policy if exists "log archive funnel" on public.archive_funnel;
create policy "log archive funnel" on public.archive_funnel for insert to anon with check (true);
drop trigger if exists rate_guard on public.archive_funnel;
create trigger rate_guard before insert on public.archive_funnel for each row execute function public.rate_guard();
create or replace function public.dash_funnel_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$ begin if not dash_ok(k) then return null;
end if;
return jsonb_build_object('as_of', now(), 'days', coalesce((select jsonb_agg(x order by x->>'day') from (select jsonb_build_object('day', d, 'open', count(distinct player) filter (where step='open'), 'unlock_seen', count(distinct player) filter (where step='unlock_seen'), 'unlock_tap', count(distinct player) filter (where step='unlock_tap'), 'bought', (select count(*) from archive_access a where (a.created_at at time zone 'America/New_York')::date::text = d and a.created_at > '2026-12-12 00:19:00+00')) x from (select (created_at at time zone 'America/New_York')::date::text d, player, step from archive_funnel) f group by d) q), '[]'::jsonb), 'bought_total', (select count(*) from archive_access where created_at > '2026-12-12 00:19:00+00'));
end $$;
revoke all on function public.dash_funnel_k(text) from public;
grant execute on function public.dash_funnel_k(text) to anon;
