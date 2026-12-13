-- Security fixes (Dec 11, Sarah OK'd "build all 5 fixes"). Run in Supabase: SQL Editor > New query > paste > Run.
-- Safe to run again. Run STEP 1 on its own first (an index build can't share a query with anything else),
-- then everything under STEP 2 in one go. Before running STEP 2, replace DASH_KEY_HERE with the private
-- dashboard key (kept in the project files, never in this repo).
--
-- What it closes
--   1. plays: the public could read every row (with player ids) and edit ANY row. Now the table is closed;
--      the game saves through play_save(), and the score curve reads it through score_curve() as before.
--   2. Leaderboard: board_join used whatever score the browser had saved. Now it checks the score against
--      the 7 rounds in the guess log and uses the log's score when the saved one doesn't add up.
--   3. Spam: at most 300 rows a minute from one internet address into guesses, shares and plays.
--   4. Private dashboard numbers (dash_day, dash_geo, dash_flow): only callable with the dashboard key now,
--      through dash_day_k / dash_geo_k / dash_flow_k. The public box score (dash_public) is unchanged.
--   +  Tidy: board_clean / board_today were callable by the public (harmless); now internal only.
--
-- Undo: supabase/security-undo.sql puts the old access back.

-- ============ STEP 1 (run alone) ============
-- create index concurrently if not exists guesses_player_day on public.guesses (player, day);

-- ============ STEP 2 ============

-- ---- 3. per-address rate limit ----
create table if not exists public.rate_ip (
  ip text not null, bucket timestamptz not null, n int not null default 0, primary key (ip, bucket));
alter table public.rate_ip enable row level security;
revoke all on public.rate_ip from anon, authenticated;

-- true while this internet address has sent at most lim rows this minute. Calls that don't come through the
-- public API (SQL editor, cron jobs, the dashboard's own functions) have no address and are never limited.
create or replace function public.rate_ok(lim int) returns boolean
language plpgsql volatile security definer set search_path = public as $$
declare h json; a text; c int;
begin
  begin h := nullif(current_setting('request.headers', true), '')::json; exception when others then h := null; end;
  a := btrim(split_part(coalesce(h->>'cf-connecting-ip', h->>'x-real-ip', h->>'x-forwarded-for', ''), ',', 1));
  if a = '' then return true; end if;
  insert into rate_ip as r (ip, bucket, n) values (left(a, 64), date_trunc('minute', now()), 1)
    on conflict (ip, bucket) do update set n = r.n + 1 returning r.n into c;
  return c <= lim;
end $$;
revoke all on function public.rate_ok(int) from public, anon, authenticated;

create or replace function public.rate_guard() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not rate_ok(300) then raise exception 'too many requests, slow down' using errcode = 'P0001'; end if;
  return new;
end $$;
revoke all on function public.rate_guard() from public, anon, authenticated;
drop trigger if exists rate_guard on public.guesses;
create trigger rate_guard before insert on public.guesses for each row execute function public.rate_guard();
drop trigger if exists rate_guard on public.shares;
create trigger rate_guard before insert on public.shares for each row execute function public.rate_guard();

-- old minute counters are cleared every 10 minutes
do $c$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule('scorillion-rate-clean') where exists (select 1 from cron.job where jobname = 'scorillion-rate-clean');
    perform cron.schedule('scorillion-rate-clean', '*/10 * * * *', $j$delete from public.rate_ip where bucket < now() - interval '5 minutes'$j$);
  end if;
end $c$;

-- ---- 1. plays: closed table, save through play_save() ----
create or replace function public.play_save(id text, day text, num int default null, score int default 0,
                                            picks jsonb default '[]', ids jsonb default '[]')
returns void
language plpgsql volatile security definer set search_path = public as $$
#variable_conflict use_column
begin
  if not rate_ok(300) then raise exception 'too many requests, slow down' using errcode = 'P0001'; end if;
  if jsonb_typeof(coalesce(play_save.picks, '[]')) <> 'array' or jsonb_array_length(coalesce(play_save.picks, '[]')) > 20
     or jsonb_typeof(coalesce(play_save.ids, '[]')) <> 'array' or jsonb_array_length(coalesce(play_save.ids, '[]')) > 20
     or pg_column_size(play_save.picks) + pg_column_size(play_save.ids) > 4000 then
    raise exception 'bad picks' using errcode = 'P0001';
  end if;
  insert into plays as p (id, day, num, score, picks, ids, updated_at)
  values (play_save.id, play_save.day, play_save.num, play_save.score,
          coalesce(play_save.picks, '[]'), coalesce(play_save.ids, '[]'), now())
  on conflict (id) do update set day = excluded.day, num = excluded.num, score = excluded.score,
    picks = excluded.picks, ids = excluded.ids, updated_at = now();
end $$;
revoke all on function public.play_save(text, text, int, int, jsonb, jsonb) from public;
grant execute on function public.play_save(text, text, int, int, jsonb, jsonb) to anon;

-- score_curve now reads plays as the owner (the table is closed to the public). Same body as score_curve.sql.
create or replace function public.score_curve(d text, me text default '', pids text[] default '{}', mine text[] default '{}')
returns jsonb
language sql stable security definer set search_path = public as $$
  with p as (
    select score, picks, ids from plays
    where day = d and id is distinct from me
  ),
  h as (select score, count(*) as c from p group by score),
  k as (
    select (e.ord - 1)::int as r, e.k, count(*) as c
    from p, jsonb_array_elements_text(case when jsonb_typeof(p.picks) = 'array' then p.picks else '[]'::jsonb end)
           with ordinality as e(k, ord)
    where e.ord <= coalesce(array_length(pids, 1), 0)
      and e.k <> '' and p.ids ->> (e.ord - 1)::int = pids[e.ord]
    group by 1, 2
  ),
  ranked as (select r, k, c, row_number() over (partition by r order by c desc, k) as rn from k)
  select jsonb_build_object(
    'n', (select count(*) from p),
    'h', (select coalesce(jsonb_agg(jsonb_build_array(score, c) order by score), '[]'::jsonb) from h),
    'k', (select coalesce(jsonb_agg(jsonb_build_array(r, k, c) order by r, c desc), '[]'::jsonb)
          from ranked where rn <= 5 or k = mine[r + 1])
  );
$$;
revoke all on function public.score_curve(text, text, text[], text[]) from public;
grant execute on function public.score_curve(text, text, text[], text[]) to anon;

drop policy if exists "read scores" on public.plays;
drop policy if exists "save score" on public.plays;
drop policy if exists "update score" on public.plays;
revoke all on public.plays from anon, authenticated;

-- ---- 2. leaderboard: the score has to add up in the guess log ----
-- The daily game's 7 rounds (0-6) in the guess log give two numbers: first try per round (what the game
-- scored) and best try per round (the most a real game could have scored, e.g. after a restart).
-- The saved score is used when it's no more than the best-try total; otherwise the first-try total is.
-- Fewer than 7 rounds logged: "your game is still saving, try again in a sec".
create or replace function public.board_score(d text, me text) returns int
language sql stable security definer set search_path = public as $$
  with g as (
    select round, tier, created_at,
           case tier when 0 then 10 when 1 then 15 when 2 then 30 when 3 then 60 when 4 then 85 when 5 then 100 else 0 end as pts
    from guesses where player = me and day = d and mode = 'daily' and round between 0 and 6),
  f as (select distinct on (round) round, pts from g order by round, created_at),
  b as (select round, max(pts) as pts from g group by round),
  s as (select (select count(*) from f) as n, (select sum(pts) from f) as first_pts, (select sum(pts) from b) as best_pts,
               (select score from plays where id = me and day = d) as saved)
  select case when n < 7 then null
              when saved is not null and saved <= best_pts then saved
              else first_pts end::int
  from s;
$$;
revoke all on function public.board_score(text, text) from public, anon, authenticated;

create or replace function public.board_join(d text, me text, nm text, st int default 1)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  n text := lower(btrim(coalesce(nm, '')));
  k int := greatest(1, least(coalesce(st, 1), (d::date - date '2026-12-04') + 1, 1000));
  s int;
  cur board%rowtype;
begin
  if not rate_ok(300) then return jsonb_build_object('ok', false, 'why', 'busy'); end if;
  if d is distinct from board_today() then return jsonb_build_object('ok', false, 'why', 'day'); end if;
  if me is null or length(me) not between 8 and 64 then return jsonb_build_object('ok', false, 'why', 'score'); end if;
  if n !~ '^[a-z0-9_.]{2,15}$' then return jsonb_build_object('ok', false, 'why', 'name'); end if;
  if not board_clean(n) then return jsonb_build_object('ok', false, 'why', 'clean'); end if;
  select * into cur from board where day = d and player = me;
  if found and cur.hidden then return jsonb_build_object('ok', false, 'why', 'hidden'); end if;
  if exists (select 1 from board where day = d and name = n and player <> me) then
    return jsonb_build_object('ok', false, 'why', 'taken'); end if;
  if found then
    update board set name = n, streak = k where day = d and player = me;   -- rename keeps the locked score
  else
    s := board_score(d, me);
    if s is null then return jsonb_build_object('ok', false, 'why', 'score'); end if;
    insert into board (day, player, name, score, streak) values (d, me, n, s, k);
  end if;
  return jsonb_build_object('ok', true) || board_top(d, me);
exception when unique_violation then
  return jsonb_build_object('ok', false, 'why', 'taken');
end $$;
revoke all on function public.board_join(text, text, text, int) from public;
grant execute on function public.board_join(text, text, text, int) to anon;

-- ---- 4. private dashboard numbers need the dashboard key ----
create table if not exists public.dash_secret (k text primary key);
alter table public.dash_secret enable row level security;
revoke all on public.dash_secret from anon, authenticated;
do $k$ begin
  if 'DASH_KEY_HERE' <> 'DASH_KEY' || '_HERE' then   -- skipped until the placeholder is replaced
    delete from public.dash_secret;
    insert into public.dash_secret values ('DASH_KEY_HERE');
  end if;
end $k$;

create or replace function public.dash_ok(k text) returns boolean
language plpgsql volatile security definer set search_path = public as $$
begin
  if not rate_ok(120) then return false; end if;
  return k is not null and length(k) >= 24 and exists (select 1 from dash_secret s where s.k = dash_ok.k);
end $$;
revoke all on function public.dash_ok(text) from public, anon, authenticated;

create or replace function public.dash_day_k(k text, d text) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
begin if not dash_ok(k) then return null; end if; return dash_day(d); end $$;
create or replace function public.dash_geo_k(k text, d text) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
begin if not dash_ok(k) then return null; end if; return dash_geo(d); end $$;
create or replace function public.dash_flow_k(k text, d text) returns jsonb
language plpgsql volatile security definer set search_path = public as $$
begin if not dash_ok(k) then return null; end if; return dash_flow(d); end $$;
revoke all on function public.dash_day_k(text, text), public.dash_geo_k(text, text), public.dash_flow_k(text, text) from public;
grant execute on function public.dash_day_k(text, text), public.dash_geo_k(text, text), public.dash_flow_k(text, text) to anon;
revoke all on function public.dash_day(text), public.dash_geo(text), public.dash_flow(text) from public, anon, authenticated;

-- ---- tidy ----
revoke all on function public.board_clean(text), public.board_today() from public, anon, authenticated;

notify pgrst, 'reload schema';
