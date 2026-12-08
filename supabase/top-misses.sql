-- Run once in Supabase: SQL Editor > New query > paste > Run.
-- Lets the game's public key read the most common REJECTED guesses per prompt for a day, already
-- counted up: no player ids, no single rows, and only guesses that 3+ different players typed.
-- Used by the daily gap check to find real answers missing from a list (Sarah, Dec 7: Jokic, Wilt, arenas).
create or replace function public.top_misses(d text, min_players int default 3)
returns table(prompt text, guess text, how text, players bigint)
language sql stable security definer set search_path = public as $$
  select g.prompt, lower(btrim(x->>'g')) as guess, x->>'r' as how, count(distinct g.player) as players
  from public.guesses g, jsonb_array_elements(g.guesses) x
  where g.day = d and g.mode = 'daily' and x->>'r' in ('miss', 'partial', 'ambiguous')
  group by 1, 2, 3
  having count(distinct g.player) >= greatest(min_players, 3)
  order by players desc
  limit 1000
$$;
revoke all on function public.top_misses(text, int) from public;
grant execute on function public.top_misses(text, int) to anon;
