-- Rarity floor (Sarah, Dec 13): an answer (almost) nobody else has picked today scores at least SLEEPER.
-- Players kept emailing "0 other players chose this, yet it was only a buzzer-beater".
--
-- How it counts: a pg_cron job runs every 5 minutes. It reads only the guess-log rows that came in since its
-- last run, keeps each player's FIRST answer per prompt (restarts and replays don't add), and adds them to
-- running counts. At answer time the game asks pick_rate() for one number pair: how many players ended on
-- this answer, and how many played this prompt. One primary-key read, no scans, no player ids.
--
-- Run in Supabase: SQL Editor > New query. STEP 1 alone first (it can't share a run with other statements),
-- then STEP 2. Safe to run again.

-- ===== STEP 1 (run alone) =====
create index concurrently if not exists guesses_created on public.guesses (created_at);

-- ===== STEP 2 =====
create extension if not exists pg_cron;

create table if not exists public.pick_seen (      -- each player's first answer per prompt per day
  day text not null, prompt text not null, player text not null, answer text not null default '',
  primary key (day, prompt, player));
create table if not exists public.pick_live (      -- running counts; answer '' = brick / clock expired
  day text not null, prompt text not null, answer text not null, players int not null default 0,
  primary key (day, prompt, answer));
create table if not exists public.pick_mark (id int primary key default 1 check (id = 1),
  upto timestamptz not null, computed_at timestamptz not null default now());
alter table public.pick_seen enable row level security;
alter table public.pick_live enable row level security;
alter table public.pick_mark enable row level security;
revoke all on public.pick_seen, public.pick_live, public.pick_mark from anon, authenticated;

-- start counting from today's midnight ET (so today's earlier plays are counted on the first run)
insert into public.pick_mark (id, upto)
values (1, (date_trunc('day', now() at time zone 'America/New_York')) at time zone 'America/New_York')
on conflict (id) do nothing;

create or replace function public.pick_live_compute() returns int
language plpgsql volatile security definer set search_path = public as $$
declare
  frm timestamptz; til timestamptz := now() - interval '20 seconds'; added int;
begin
  select upto into frm from pick_mark where id = 1 for update;
  with fresh as (
    select distinct on (day, prompt, player) day, prompt, player, coalesce(answer, '') as answer
    from guesses
    where created_at > frm and created_at <= til and mode = 'daily'
    order by day, prompt, player, created_at
  ), ins as (
    insert into pick_seen (day, prompt, player, answer)
    select day, prompt, player, answer from fresh
    on conflict do nothing
    returning day, prompt, answer
  ), agg as (select day, prompt, answer, count(*)::int as c from ins group by 1, 2, 3)
  insert into pick_live as l (day, prompt, answer, players)
  select day, prompt, answer, c from agg
  on conflict (day, prompt, answer) do update set players = l.players + excluded.players;
  get diagnostics added = row_count;
  update pick_mark set upto = til, computed_at = now() where id = 1;
  -- keep only the last 3 days
  delete from pick_seen where day < to_char((now() at time zone 'America/New_York') - interval '3 days', 'YYYY-MM-DD');
  delete from pick_live where day < to_char((now() at time zone 'America/New_York') - interval '3 days', 'YYYY-MM-DD');
  return added;
end $$;
revoke all on function public.pick_live_compute() from public, anon, authenticated;

-- what the game asks at answer time: {"n": players on this answer, "t": players on this prompt}
-- null when the counts are stale (job stopped) so the game just scores the normal tier.
create or replace function public.pick_rate(d text, p text, a text) returns jsonb
language sql stable security definer set search_path = public as $$
  select case when (select computed_at from pick_mark where id = 1) < now() - interval '20 minutes' then null
    else jsonb_build_object(
      'n', coalesce((select players from pick_live where day = d and prompt = p and answer = a), 0),
      't', coalesce((select sum(players) from pick_live where day = d and prompt = p), 0)) end;
$$;
revoke all on function public.pick_rate(text, text, text) from public;
grant execute on function public.pick_rate(text, text, text) to anon;

select cron.unschedule('scorillion-pick-live') where exists (select 1 from cron.job where jobname = 'scorillion-pick-live');
select cron.schedule('scorillion-pick-live', '*/5 * * * *',
  $$set statement_timeout = '4min'; select public.pick_live_compute()$$);

-- run it once now (catches up on today)
set statement_timeout = '10min';
select public.pick_live_compute();
select prompt, sum(players) as players from public.pick_live
where day = to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD') group by 1 order by 1;
