-- read only: where people who started but didn't finish stopped (Dec 7 + Dec 8, idle 30+ min)
with r as (
  select distinct on (day, player, round) day, player, round, (answer is null) as brick, created_at
  from guesses where day in ('2026-12-07','2026-12-08') and mode = 'daily'
  order by day, player, round, created_at),
p as (
  select day, player, max(round) as last_round, max(created_at) as last_at, count(*) as n,
         bool_or(brick) filter (where true) as any_brick
  from r group by day, player),
q as (select p.*, (select brick from r where r.day=p.day and r.player=p.player and r.round=p.last_round) as last_brick
      from p where last_round < 6 and last_at < now() - interval '30 minutes')
select day, last_round + 1 as rounds_done, count(*) as quit,
       round(100.0 * avg(last_brick::int), 1) as pct_last_was_brick
from q group by 1, 2
union all
select day, 99, count(*), round(100.0 * avg(brick::int), 1) from r group by 1
order by 1, 2;
