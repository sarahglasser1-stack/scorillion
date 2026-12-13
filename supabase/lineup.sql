-- Daily lineup on the server (Sarah, Dec 13). Run once in the Supabase SQL editor.
-- 1. public.lineup keeps each day's 7 prompt ids, copied from https://scorillion.io/data/lineup.json
--    (the file every deploy writes; days already started are locked there) by a pg_cron job every 10 minutes.
-- 2. Every guess logged for a daily game on a prompt that is NOT in that day's lineup is marked off_lineup = true
--    (a page running old code). Those rows stay for the analysis but can be left out of counts and the leaderboard.
-- Nothing here changes what players see or how a game scores.

create extension if not exists pg_net;
create extension if not exists pg_cron;

create table if not exists public.lineup (
  day text primary key check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  prompts text[] not null check (array_length(prompts, 1) = 7),
  updated_at timestamptz not null default now()
);
alter table public.lineup enable row level security;   -- no policies: the public key can't read or write it

-- ask for the live file (the answer lands in net._http_response a few seconds later)
create or replace function public.lineup_fetch() returns bigint
language sql volatile security definer set search_path = public as $$
  select net.http_get('https://scorillion.io/data/lineup.json?t=' || extract(epoch from now())::bigint::text);
$$;

-- copy the newest good answer into public.lineup: yesterday through tomorrow
create or replace function public.lineup_pull() returns int
language plpgsql volatile security definer set search_path = public as $$
declare
  j jsonb; launch date; k text; n int := 0; today date := (now() at time zone 'America/New_York')::date;
begin
  select content::jsonb into j from net._http_response
   where status_code = 200 and content like '{%"days"%' order by created desc limit 1;
  if j is null then return 0; end if;
  launch := (j->>'launch')::date;
  for k in select jsonb_object_keys(j->'days') loop
    if launch + k::int between today - 1 and today + 1 and jsonb_array_length(j->'days'->k) = 7 then
      insert into lineup (day, prompts, updated_at)
      values (to_char(launch + k::int, 'YYYY-MM-DD'), array(select jsonb_array_elements_text(j->'days'->k)), now())
      on conflict (day) do update set prompts = excluded.prompts, updated_at = now()
      where lineup.prompts is distinct from excluded.prompts;
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.lineup_fetch() from public, anon, authenticated;
revoke all on function public.lineup_pull() from public, anon, authenticated;

do $c$ begin
  perform cron.unschedule('scorillion-lineup-fetch') where exists (select 1 from cron.job where jobname = 'scorillion-lineup-fetch');
  perform cron.unschedule('scorillion-lineup-pull') where exists (select 1 from cron.job where jobname = 'scorillion-lineup-pull');
  perform cron.schedule('scorillion-lineup-fetch', '*/10 * * * *', $j$select public.lineup_fetch()$j$);
  perform cron.schedule('scorillion-lineup-pull', '2-59/10 * * * *', $j$select public.lineup_pull()$j$);
end $c$;

-- mark guesses on prompts outside the day's lineup (instant: a constant default doesn't rewrite the table)
alter table public.guesses add column if not exists off_lineup boolean not null default false;
create or replace function public.lineup_mark() returns trigger
language plpgsql security definer set search_path = public as $$
declare p text[];
begin
  if new.mode = 'daily' then
    select prompts into p from lineup where day = new.day;
    if p is not null and not (new.prompt = any(p)) then new.off_lineup := true; end if;
  end if;
  return new;
end $$;
revoke all on function public.lineup_mark() from public, anon, authenticated;
drop trigger if exists lineup_mark on public.guesses;
create trigger lineup_mark before insert on public.guesses for each row execute function public.lineup_mark();

-- first fill right away (run the next line, wait ~5 seconds, then run the last one)
select public.lineup_fetch();
-- select public.lineup_pull(), (select count(*) from public.lineup);
-- How many players got a wrong lineup today:
-- select count(distinct player) from guesses where day = to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD') and off_lineup;
