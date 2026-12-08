-- Live end-screen summary (Dec 8). The end screen used to download up to 1,000 of today's plays rows
-- (~75 KB) to draw the "better than X%" curve and the "N other players chose this" counts. This function
-- does that math inside the database at call time and returns ~1-3 KB: every distinct score with how many
-- players got it, plus, for each round, the top 5 picks and the caller's own pick count. It reads the
-- same plays table live, so the curve is exactly as current as before, and it now counts every player
-- instead of the first 1,000.
--   d     today's date (ET), e.g. '2026-12-08'
--   me    the caller's anonymous player id, left out of every count (as the page did before)
--   pids  the prompt id of each round, so a pick only counts when the other player saw the same prompt
--   mine  the caller's pick key for each round, so its count comes back even if it isn't top 5
create or replace function public.score_curve(d text, me text default '', pids text[] default '{}', mine text[] default '{}')
returns jsonb
language sql stable security invoker set search_path = public as $$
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
notify pgrst, 'reload schema';
