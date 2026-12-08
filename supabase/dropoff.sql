-- read only: where people who started but didn't finish stopped. One pass, no per-row lookups.
-- rounds_done = how many prompts they got through (7 = finished). last_was_brick = their last prompt
-- before leaving ran out the clock. brick_rate_that_round = everyone's brick rate on that prompt, to compare.
with r as (
  select distinct on (day, player, round) day, player, round, (answer is null) as brick, created_at
  from guesses where day in ('2026-12-07','2026-12-08') and mode = 'daily'
  order by day, player, round, created_at),
l as (
  select distinct on (day, player) day, player, round as last_round, brick as last_brick, created_at
  from r order by day, player, round desc),
b as (select day, round, avg(brick::int) as rate from r group by 1, 2)
select l.day, l.last_round + 1 as rounds_done, count(*) as players,
       round(100.0 * avg(l.last_brick::int), 1) as last_was_brick_pct,
       round(100.0 * max(b.rate), 1) as brick_rate_that_round
from l join b on b.day = l.day and b.round = l.last_round
where l.created_at < now() - interval '30 minutes'
group by 1, 2 order by 1, 2;
