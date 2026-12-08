-- Run once in Supabase: SQL Editor > New query > paste all of this > Run. Safe to run again.
-- Lets the game's public key read COUNTED-UP picks from the guess log, never single rows or player ids.
-- Sarah, Dec 8: refine rarity with what players really pick (the "familiarity database" Krillion talks about).

-- 1) pick_counts: for each daily prompt on day d, how many different players ended on each answer,
--    plus how many played that prompt. build/crowd.py reads it every night to keep rarity honest:
--    a name lots of people picked on a bigger list can't be a sleeper on a later, smaller one.
create or replace function public.pick_counts(d text)
returns table(prompt text, answer text, players bigint, total bigint)
language sql stable security definer set search_path = public as $$
  with g as (
    select g.prompt, g.answer, g.player from public.guesses g
    where g.day = d and g.mode = 'daily'
  ), t as (
    select prompt, count(distinct player) as total from g group by 1
  )
  select g.prompt, g.answer, count(distinct g.player) as players, t.total
  from g join t using (prompt)
  where g.answer is not null
  group by g.prompt, g.answer, t.total
  order by g.prompt, players desc
  limit 20000
$$;
revoke all on function public.pick_counts(text) from public;
grant execute on function public.pick_counts(text) to anon;

-- 2) top_misses (same as supabase/top-misses.sql, repeated here so one paste does both): the most common
--    REJECTED guesses per prompt for a day, only ones 3+ different players typed. Finds real answers missing from a list.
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
