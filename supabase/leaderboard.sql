-- Daily leaderboard (Dec 9, Sarah: "type in a username to get added to the leaderboard" at the end).
-- Run in Supabase: SQL Editor > New query > paste > Run. Safe to run again.
--
-- How it works
--   * After a daily game the end screen offers "add me to today's board". The name goes to board_join(),
--     which copies that player's score from plays (the score saved by their first daily game on that device)
--     and locks it. The page never sends a score, so it can't be typed in.
--   * One entry per player per day, and each name once per day. The board resets at midnight ET (new day).
--   * Each name shows its day streak (🔥 N), sent by the page and capped at the game's age.
--   * board_top() returns the top 10 plus the caller's own rank, ~1 KB.
--   * The table is closed to the public: anon can only call the two functions.
--
-- Sarah's controls (Supabase > Table Editor)
--   * board: tick "hidden" on a row to take a name off the board. It stays hidden and that player can't
--     re-join today. (Deleting the row instead lets them pick a new name.)
--   * board_ban: add a word (lowercase) and any name containing it is refused from then on.

create table if not exists public.board (
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  player text not null check (length(player) between 8 and 64),
  name text not null check (name ~ '^[a-z0-9_.]{2,15}$'),
  score int not null check (score between 0 and 5000),
  streak int not null default 1 check (streak between 1 and 1000),
  hidden boolean not null default false,
  created_at timestamptz not null default now(),
  primary key (day, player)
);
create unique index if not exists board_name on public.board (day, name);
create index if not exists board_rank on public.board (day, score desc, created_at) where not hidden;
alter table public.board add column if not exists streak int not null default 1 check (streak between 1 and 1000);
alter table public.board enable row level security;
revoke all on public.board from anon, authenticated;

create table if not exists public.board_ban (word text primary key check (word = lower(word) and length(word) between 2 and 30));
alter table public.board_ban enable row level security;
revoke all on public.board_ban from anon, authenticated;

-- true when a name is clean. Number spellings are folded first, two ways (1 as i and as l, 8 as b, 9 as g,
-- 0 o, 3 e, 4 a, 5 s, 6 b, 7 t, 2 z; dots/underscores dropped), so "8008", "5318008", "f.u_c_k", "sh1t", "s1ut" are caught. Words in list a are refused anywhere in the
-- name; short words in list b only when the whole name is that word (so "dickerson", "bass", "cassidy" pass).
create or replace function public.board_clean(nm text) returns boolean
language plpgsql stable security definer set search_path = public as $$
declare
  raw text := lower(coalesce(nm,''));
  fs text[];
  f text;
  a text[] := array['fuck','fck','phuck','shit','cunt','nigg','nigga','niga','fag','bitch','whore','slut',
    'rapist','nazi','hitler','kike','chink','gook','wetback','tranny','retard','penis','vagina','pussy',
    'dildo','jizz','porn','twat','wank','asshole','arsehole','bastard','molest','paedo','kkk','isis','incest',
    'beaner','raghead','towelhead','queer','homo','boob','titty','tits','blowjob','handjob',
    'cumshot','orgasm','hooker','clit','scrotum','testicle','masturb','bukkake','milf','hentai','skank','killyourself'];
  b text[] := array['ass','cum','dick','dicks','sex','sexy','hoe','hoes','jew','jews','gay','tit','anal','nut','nuts','poop','pee',
    'butt','cuck','simp','thot','damn','hell','crap','piss','nipple','nude','nudes','naked','admin','scorillion','mod','official','rape','spic','cock','cocks','pedo','dyke','coon','anus','semen','negro','fuk','kys'];
  w text;
begin
  fs := array[translate(raw, '0123456789$@._-', 'oizeasbtbgsa'), translate(raw, '0123456789$@._-', 'olzeasbtbgsa'),
              regexp_replace(raw, '[^a-z]', '', 'g')];
  if fs[1] = '' then return false; end if;
  fs := fs || array[regexp_replace(fs[1], '(.)\1+', '\1', 'g'), regexp_replace(fs[2], '(.)\1+', '\1', 'g')]; -- "fuuuck" -> "fuck"
  foreach f in array fs loop
    foreach w in array a loop
      if position(w in f) > 0 then return false; end if;
    end loop;
    if f = any(b) then return false; end if;
    if exists (select 1 from board_ban x where position(x.word in f) > 0) then return false; end if;
  end loop;
  return true;
end $$;
revoke all on function public.board_clean(text) from public;

-- today's date in ET, the game's day
create or replace function public.board_today() returns text
language sql stable set search_path = public as $$ select to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD') $$;

-- top 10 (hidden names left out) + the caller's own entry and rank. Ties share a rank; the earlier entry is listed first.
create or replace function public.board_top(d text, me text default '')
returns jsonb
language sql stable security definer set search_path = public as $$
  with mine as (select name, score, streak from board where day = d and player = me and not hidden)
  select jsonb_build_object(
    'n', (select count(*) from board where day = d and not hidden),
    'top', (select coalesce(jsonb_agg(jsonb_build_array(r, name, score, player = me, streak) order by score desc, created_at), '[]'::jsonb)
            from (select name, score, streak, created_at, player,
                         rank() over (order by score desc) as r
                  from board where day = d and not hidden
                  order by score desc, created_at limit 10) t),
    'me', (select jsonb_build_object('name', m.name, 'score', m.score, 'streak', m.streak,
                  'rank', 1 + (select count(*) from board where day = d and not hidden and score > m.score))
           from mine m)
  );
$$;
revoke all on function public.board_top(text, text) from public;
grant execute on function public.board_top(text, text) to anon;

-- add the caller to today's board. Returns {ok:true, ...board_top} or {ok:false, why:'...'}.
--   why: day (not today's game), name (2-15 letters/numbers/_/.), clean (filtered), score (no saved game today),
--        taken (someone has that name today), hidden (taken off the board)
create or replace function public.board_join(d text, me text, nm text, st int default 1)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  n text := lower(btrim(coalesce(nm, '')));
  -- the page sends its own day streak; it can't be longer than the days the game has existed
  k int := greatest(1, least(coalesce(st, 1), (d::date - date '2026-12-04') + 1, 1000));
  s int;
  cur board%rowtype;
begin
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
    select score into s from plays where id = me and day = d;
    if s is null then return jsonb_build_object('ok', false, 'why', 'score'); end if;
    insert into board (day, player, name, score, streak) values (d, me, n, s, k);
  end if;
  return jsonb_build_object('ok', true) || board_top(d, me);
exception when unique_violation then
  return jsonb_build_object('ok', false, 'why', 'taken');
end $$;
revoke all on function public.board_join(text, text, text, int) from public;
grant execute on function public.board_join(text, text, text, int) to anon;

notify pgrst, 'reload schema';
