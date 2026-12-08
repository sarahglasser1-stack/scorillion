-- Stay under the free 500 MB (Sarah, Dec 8: "stay free", and toss processed guesses).
-- Each night at 1:30 AM ET, dash_trim() keeps a small summary of every finished day, then deletes that
-- day's raw guess rows. Kept per day:
--   guess_day_picks   how many players ended on each answer per prompt (rarity crowd signal, pick_counts)
--   guess_day_misses  rejected guesses that 2+ players typed per prompt (answer-gap checks, top_misses)
--   guess_day_players one row per player: rounds played, score, time zone, source (retention, 100-day analysis)
-- The dashboards' finished-day numbers are already saved in dash_cache. Scores (plays) are not touched,
-- so the game's end screen is unchanged.
create table if not exists public.guess_day_picks (day text, prompt text, answer text, tier smallint, players int, total int,
  primary key (day, prompt, answer));
create table if not exists public.guess_day_misses (day text, prompt text, guess text, how text, players int,
  primary key (day, prompt, guess, how));
create table if not exists public.guess_day_players (day text, player text, rounds smallint, score smallint, tz text, ref text,
  first_at timestamptz, primary key (day, player));
alter table public.guess_day_picks enable row level security;
alter table public.guess_day_misses enable row level security;
alter table public.guess_day_players enable row level security;

create or replace function public.dash_trim(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  n_raw bigint; n_picks bigint; n_miss bigint; n_players bigint;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' or d >= today then raise exception 'only finished days can be trimmed: %', d; end if;
  select count(*) into n_raw from guesses where day = d;
  if n_raw = 0 then return jsonb_build_object('day', d, 'raw', 0); end if;
  -- the dashboards' saved numbers must exist first (computes them now if missing)
  perform dash_day(d); perform dash_geo(d); perform dash_flow(d);
  if (select count(*) from dash_cache where day in (d, d || ':geo', d || ':flow')) < 3 then
    raise exception 'dashboard numbers for % are not saved yet; not trimming', d;
  end if;

  insert into guess_day_picks (day, prompt, answer, tier, players, total)
  select d, g.prompt, g.answer, max(g.tier), count(distinct g.player), max(t.total)
  from guesses g join (select prompt, count(distinct player) as total from guesses
                       where day = d and mode = 'daily' group by 1) t using (prompt)
  where g.day = d and g.mode = 'daily' and g.answer is not null
  group by g.prompt, g.answer
  on conflict (day, prompt, answer) do nothing;
  get diagnostics n_picks = row_count;

  insert into guess_day_misses (day, prompt, guess, how, players)
  select d, g.prompt, lower(btrim(x->>'g')), x->>'r', count(distinct g.player)
  from guesses g, jsonb_array_elements(case when jsonb_typeof(g.guesses) = 'array' then g.guesses else '[]'::jsonb end) x
  where g.day = d and g.mode = 'daily' and x->>'r' in ('miss', 'partial', 'ambiguous') and coalesce(btrim(x->>'g'), '') <> ''
  group by 2, 3, 4 having count(distinct g.player) >= 2
  on conflict do nothing;
  get diagnostics n_miss = row_count;

  insert into guess_day_players (day, player, rounds, score, tz, ref, first_at)
  select d, player, count(*), sum(case tier when 0 then 10 when 1 then 15 when 2 then 30 when 3 then 60
                                           when 4 then 85 when 5 then 100 else 0 end),
         max(tz), max(ref), min(created_at)
  from (select distinct on (player, round) player, round, tier, tz, ref, created_at
        from guesses where day = d and mode = 'daily' order by player, round, created_at) r
  group by player
  on conflict do nothing;
  get diagnostics n_players = row_count;

  insert into dash_seen select distinct player from guesses where day = d and player is not null on conflict do nothing;
  delete from guesses where day = d;
  return jsonb_build_object('day', d, 'raw', n_raw, 'picks', n_picks, 'misses', n_miss, 'players', n_players);
end $$;
revoke all on function public.dash_trim(text) from public, anon, authenticated;

-- every finished day except yesterday-until-1:30-AM: trims all days before today that still have raw rows
create or replace function public.dash_trim_all()
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare d text; out jsonb := '[]';
begin
  for d in select distinct day from guesses
           where day < to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD') order by 1 loop
    out := out || jsonb_build_array(dash_trim(d));
  end loop;
  return out;
end $$;
revoke all on function public.dash_trim_all() from public, anon, authenticated;

-- pick_counts / top_misses read the summary once a day has been trimmed (same columns as before)
create or replace function public.pick_counts(d text)
returns table(prompt text, answer text, players bigint, total bigint)
language sql stable security definer set search_path = public as $$
  select prompt, answer, players::bigint, total::bigint from public.guess_day_picks where day = d
  union all
  (with g as (select g.prompt, g.answer, g.player from public.guesses g where g.day = d and g.mode = 'daily'),
        t as (select prompt, count(distinct player) as total from g group by 1)
   select g.prompt, g.answer, count(distinct g.player), t.total
   from g join t using (prompt) where g.answer is not null
   group by g.prompt, g.answer, t.total)
  order by 1, 3 desc
  limit 20000
$$;
revoke all on function public.pick_counts(text) from public;
grant execute on function public.pick_counts(text) to anon;

create or replace function public.top_misses(d text, min_players int default 3)
returns table(prompt text, guess text, how text, players bigint)
language sql stable security definer set search_path = public as $$
  select * from (
    select prompt, guess, how, players::bigint from public.guess_day_misses
    where day = d and players >= greatest(min_players, 3)
    union all
    select g.prompt, lower(btrim(x->>'g')), x->>'r', count(distinct g.player)
    from public.guesses g, jsonb_array_elements(g.guesses) x
    where g.day = d and g.mode = 'daily' and x->>'r' in ('miss', 'partial', 'ambiguous')
    group by 1, 2, 3 having count(distinct g.player) >= greatest(min_players, 3)) z
  order by players desc
  limit 1000
$$;
revoke all on function public.top_misses(text, int) from public;
grant execute on function public.top_misses(text, int) to anon;

-- dash_flow's "came back" count reads yesterday's players from the summary once yesterday is trimmed
do $$
declare src text;
begin
  select pg_get_functiondef('public.dash_flow(text)'::regprocedure) into src;
  if position('guess_day_players' in src) = 0 then
    src := replace(src, '(select distinct player from guesses where day = prev) p using (player)',
      '(select player from guess_day_players where day = prev union select distinct player from guesses where day = prev) p using (player)');
    src := replace(src, '''prev_players'', (select count(distinct player) from guesses where day = prev)',
      '''prev_players'', (select count(*) from (select player from guess_day_players where day = prev union select player from guesses where day = prev) z)');
    if position('guess_day_players' in src) = 0 then raise exception 'dash_flow did not match'; end if;
    execute src;
  end if;
end $$;

select cron.schedule('scorillion-trim', '30 6 * * *',
  $$set statement_timeout = '30min'; select public.dash_trim_all()$$);
