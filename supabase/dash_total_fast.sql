-- Faster all-time player count (Dec 8). dash_total() used to union every guesses and plays row on each
-- call and started hitting the 3s anon timeout. Now each player id is kept once in dash_seen, and each
-- call only adds ids from the last two days of guesses and from plays rows created since the last run.
create table if not exists public.dash_seen (player text primary key);
alter table public.dash_seen enable row level security;  -- no policies: only the functions below read it

-- One-time fill (run once, as the owner, in the SQL editor).
insert into public.dash_seen select player from public.guesses where player is not null on conflict do nothing;
insert into public.dash_seen select id from public.plays where id is not null on conflict do nothing;
insert into public.dash_cache (day, stats) values ('seen_at', to_jsonb(now()::text))
  on conflict (day) do update set stats = excluded.stats, computed_at = now();

create or replace function public.dash_total()
returns bigint
language plpgsql volatile security definer set search_path = public as $$
declare
  since timestamptz := coalesce((select (stats #>> '{}')::timestamptz from dash_cache where day = 'seen_at'), now() - interval '2 days');
  stamp timestamptz := now();
  d0 text := to_char((now() at time zone 'America/New_York') - interval '1 day', 'YYYY-MM-DD');
begin
  insert into dash_seen select distinct player from guesses where day >= d0 and player is not null on conflict do nothing;
  insert into dash_seen select id from plays where updated_at >= since - interval '5 minutes' and id is not null on conflict do nothing;
  insert into dash_cache (day, stats) values ('seen_at', to_jsonb(stamp::text)) on conflict (day) do update set stats = excluded.stats, computed_at = now();
  return (select count(*) from dash_seen);
end $$;
revoke all on function public.dash_total() from public;
grant execute on function public.dash_total() to anon;

-- Today's dash_day / dash_flow scan the whole day's guesses and now pass 3s at ~22k players.
-- Give the security-definer dashboard functions their own longer limit (only these functions, not anon).
alter function public.dash_day(text) set statement_timeout = '15s';
alter function public.dash_flow(text) set statement_timeout = '15s';
alter function public.dash_geo(text) set statement_timeout = '15s';
alter function public.dash_total() set statement_timeout = '15s';
