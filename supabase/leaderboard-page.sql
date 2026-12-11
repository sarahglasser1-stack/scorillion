-- Full leaderboard page (Dec 10, Sarah: the leaderboard as its own page, opening on your row).
-- Run in Supabase: SQL Editor > New query > paste > Run. Safe to run again. Needs leaderboard.sql first.
--
-- board_page(d, me, start, lim, sc) returns one slice of today's board, ~1-3 KB:
--   {n: total on the board, start: first position returned, rows: [[rank, name, score, is_me, streak], ...]}
--   * start given: positions start .. start+lim-1 (SHOW MORE).
--   * start null: a window of lim rows centred on the caller's rank, or, if they're not on the board,
--     on where score sc would land. Never starts above position 11 (the page already shows the top 10).
--   * lim is capped at 50 so nobody can pull the whole board in one call.
create or replace function public.board_page(d text, me text default '', start int default null, lim int default 11, sc int default null)
returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  l int := greatest(1, least(coalesce(lim, 11), 50));
  c int;
  s int := start;
begin
  if s is null then
    select 1 + count(*) into c from board b
      where b.day = d and not b.hidden
        and b.score > coalesce((select m.score from board m where m.day = d and m.player = me and not m.hidden), sc, 2147483647); -- not on the board and no score: start at 11
    s := greatest(11, c - l / 2);
  end if;
  s := greatest(1, s);
  return jsonb_build_object(
    'n', (select count(*) from board where day = d and not hidden),
    'start', s,
    'rows', (select coalesce(jsonb_agg(jsonb_build_array(r, name, score, player = me, streak) order by pos), '[]'::jsonb)
             from (select name, score, streak, player,
                          rank() over (order by score desc) as r,
                          row_number() over (order by score desc, created_at) as pos
                   from board where day = d and not hidden) t
             where pos >= s and pos < s + l));
end $$;
revoke all on function public.board_page(text, text, int, int, int) from public;
grant execute on function public.board_page(text, text, int, int, int) to anon;
