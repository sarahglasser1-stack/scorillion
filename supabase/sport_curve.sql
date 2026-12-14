-- NFL / NBA end-screen crowd (Sarah, Dec 13): the "better than X%" curve and "N other players chose this", like the main game.
-- Their own table: plays holds one row per player for the MAIN game, and the leaderboard copies its score from there,
-- so NFL/NBA scores must never touch it. Run once in the Supabase SQL editor.
create table if not exists public.sport_plays (
  id text not null check (length(id) between 8 and 64),
  mode text not null check (mode in ('nfl', 'nba')),
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  num int,
  score int not null check (score between 0 and 5000),
  picks jsonb not null default '[]',
  ids jsonb not null default '[]',
  updated_at timestamptz not null default now(),
  primary key (mode, day, id));
alter table public.sport_plays enable row level security;   -- no policies: only the two functions below touch it

create or replace function public.sport_save(id text, m text, day text, num int default null, score int default 0,
                                             picks jsonb default '[]', ids jsonb default '[]')
returns void
language plpgsql volatile security definer set search_path = public as $$
#variable_conflict use_column
begin
  if not rate_ok(300) then raise exception 'too many requests, slow down' using errcode = 'P0001'; end if;
  if sport_save.m not in ('nfl', 'nba') then raise exception 'bad mode' using errcode = 'P0001'; end if;
  if jsonb_typeof(coalesce(sport_save.picks, '[]')) <> 'array' or jsonb_array_length(coalesce(sport_save.picks, '[]')) > 20
     or jsonb_typeof(coalesce(sport_save.ids, '[]')) <> 'array' or jsonb_array_length(coalesce(sport_save.ids, '[]')) > 20
     or pg_column_size(sport_save.picks) + pg_column_size(sport_save.ids) > 4000 then
    raise exception 'bad picks' using errcode = 'P0001';
  end if;
  insert into sport_plays as p (id, mode, day, num, score, picks, ids, updated_at)
  values (sport_save.id, sport_save.m, sport_save.day, sport_save.num, sport_save.score,
          coalesce(sport_save.picks, '[]'), coalesce(sport_save.ids, '[]'), now())
  on conflict (mode, day, id) do update set num = excluded.num, score = excluded.score,
    picks = excluded.picks, ids = excluded.ids, updated_at = now();
end $$;
revoke all on function public.sport_save(text, text, text, int, int, jsonb, jsonb) from public;
grant execute on function public.sport_save(text, text, text, int, int, jsonb, jsonb) to anon;

-- same math as score_curve, for one sport's day
create or replace function public.sport_curve(m text, d text, me text default '', pids text[] default '{}', mine text[] default '{}')
returns jsonb
language sql stable security definer set search_path = public as $$
  with p as (
    select score, picks, ids from sport_plays
    where mode = m and day = d and id is distinct from me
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
revoke all on function public.sport_curve(text, text, text, text[], text[]) from public;
grant execute on function public.sport_curve(text, text, text, text[], text[]) to anon;
notify pgrst, 'reload schema';
