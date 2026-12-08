-- Browser pings (Sarah OK'd Dec 8, 2026). Run once in Supabase: SQL Editor > New query > paste > Run.
-- One row per browser that tapped TURN ON. No names or emails: just the browser's push address,
-- its time zone, and the few numbers the morning ping talks about (streak, last score).
-- The game can only add, update or remove its own row through the functions below; nobody can read the table
-- through the API except the hourly sender (.github/workflows/pings.yml), which has to know the sender key.
create table if not exists public.push_subs (
  endpoint   text primary key check (endpoint ~ '^https://' and length(endpoint) <= 1000),
  p256dh     text not null check (length(p256dh) <= 200),
  auth       text not null check (length(auth) <= 100),
  player     text check (length(player) <= 64),
  tz         text not null default 'America/New_York',
  hour       int  not null default 10 check (hour between 0 and 23),
  last_day   text check (last_day ~ '^\d{4}-\d{2}-\d{2}$'),   -- last daily game finished (ET game day)
  streak     int  not null default 0 check (streak between 0 and 10000),  -- streak as of last_day
  last_score int  check (last_score between 0 and 5000),
  last_pct   int  check (last_pct between 0 and 100),          -- "did better than N% of players" on last_day
  last_sent  date,                                             -- local date of the last ping
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.push_subs enable row level security;   -- no policies: no direct API access at all

create table if not exists public.push_config (name text primary key, v text not null);
alter table public.push_config enable row level security;
-- sha256 of the sender key (the key itself is only in the repo's GitHub secrets)
insert into public.push_config values ('sender', '6fc227f80bce0cf67d48d49d7092d9445eb6797373ca0dcbc25ff9bf483a7f19')
  on conflict (name) do update set v = excluded.v;

-- The game: save or refresh this browser's row (on TURN ON and after each daily game).
create or replace function public.push_save(sub jsonb, player text, tz text,
  last_day text default null, streak int default null, last_score int default null, last_pct int default null)
returns void language plpgsql security definer set search_path = public as $$
declare z text := coalesce((select name from pg_timezone_names where name = tz limit 1), 'America/New_York');
begin
  insert into push_subs as s (endpoint, p256dh, auth, player, tz, last_day, streak, last_score, last_pct)
  values (sub->>'endpoint', sub->'keys'->>'p256dh', sub->'keys'->>'auth', left(player, 64), z,
          last_day, coalesce(streak, 0), last_score, last_pct)
  on conflict (endpoint) do update set
    p256dh = excluded.p256dh, auth = excluded.auth, player = excluded.player, tz = excluded.tz,
    last_day   = coalesce(push_save.last_day, s.last_day),
    streak     = coalesce(push_save.streak, s.streak),
    last_score = case when push_save.last_day is not null then push_save.last_score else s.last_score end,
    last_pct   = case when push_save.last_day is not null then push_save.last_pct else s.last_pct end,
    updated_at = now();
end $$;

-- The game: TURN OFF.
create or replace function public.push_drop(endpoint text)
returns void language sql security definer set search_path = public as $$
  delete from push_subs where push_subs.endpoint = push_drop.endpoint;
$$;

-- The sender, once an hour: everyone whose local time is in their ping hour, who hasn't had today's ping
-- and hasn't already played today's game. Marks them sent as it hands them out.
create or replace function public.push_due(k text)
returns table (endpoint text, p256dh text, auth text, streak int, last_day text, last_score int, last_pct int, tz text)
language plpgsql security definer set search_path = public as $$
declare today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
begin
  if encode(sha256(convert_to(k, 'UTF8')), 'hex') is distinct from (select v from push_config where name = 'sender') then
    raise exception 'not allowed';
  end if;
  return query
  update push_subs s set last_sent = (now() at time zone s.tz)::date
  where extract(hour from now() at time zone s.tz) = s.hour
    and (s.last_sent is null or s.last_sent < (now() at time zone s.tz)::date)
    and s.last_day is distinct from today
  returning s.endpoint, s.p256dh, s.auth, s.streak, s.last_day, s.last_score, s.last_pct, s.tz;
end $$;

-- Test run (Actions > Browser pings > Run workflow, with "test minutes"): browsers that turned pings on or
-- played in the last N minutes (max 120) get their ping right now. Doesn't touch the 10 AM schedule.
create or replace function public.push_test(k text, minutes int)
returns table (endpoint text, p256dh text, auth text, streak int, last_day text, last_score int, last_pct int, tz text)
language plpgsql security definer set search_path = public as $$
begin
  if encode(sha256(convert_to(k, 'UTF8')), 'hex') is distinct from (select v from push_config where name = 'sender') then
    raise exception 'not allowed';
  end if;
  return query select s.endpoint, s.p256dh, s.auth, s.streak, s.last_day, s.last_score, s.last_pct, s.tz
  from push_subs s where s.updated_at > now() - make_interval(mins => least(greatest(minutes, 1), 120));
end $$;

-- The sender: forget browsers that said they're gone (unsubscribed or uninstalled).
create or replace function public.push_gone(k text, endpoints text[])
returns void language plpgsql security definer set search_path = public as $$
begin
  if encode(sha256(convert_to(k, 'UTF8')), 'hex') is distinct from (select v from push_config where name = 'sender') then
    raise exception 'not allowed';
  end if;
  delete from push_subs where endpoint = any(endpoints);
end $$;

revoke all on public.push_subs, public.push_config from anon, authenticated;
grant execute on function public.push_save(jsonb, text, text, text, int, int, int) to anon;
grant execute on function public.push_drop(text) to anon;
grant execute on function public.push_due(text) to anon;
grant execute on function public.push_gone(text, text[]) to anon;
grant execute on function public.push_test(text, int) to anon;
