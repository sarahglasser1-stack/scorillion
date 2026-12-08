
-- Drop-off and return rate for one day (kept separate from dash_day so each call stays quick).
-- quit: for each number of prompts finished (1-7), how many players stopped there and how often their
-- last prompt was a brick. returning: players that day who also played the day before.
create or replace function public.dash_flow(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  prev text;
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  select stats into out from dash_cache where day = d || ':flow';
  if out is not null then return out; end if;
  prev := to_char(d::date - 1, 'YYYY-MM-DD');
  with r as (
    select distinct on (player, round) player, round, (answer is null) as brick
    from guesses where day = d and mode = 'daily' order by player, round, created_at),
  l as (select distinct on (player) player, round, brick from r order by player, round desc),
  b as (select round, avg(brick::int) as rate from r group by 1)
  select jsonb_build_object(
    'quit', (select coalesce(jsonb_agg(x order by x.done), '[]') from
              (select l.round + 1 as done, count(*) as players,
                      round(100.0 * avg(l.brick::int), 1) as last_brick_pct,
                      round(100.0 * max(b.rate), 1) as round_brick_pct
               from l join b using (round) group by l.round) x),
    'returning', (select count(*) from (select distinct player from guesses where day = d) a
                  join (select distinct player from guesses where day = prev) p using (player)),
    'prev_players', (select count(distinct player) from guesses where day = prev)
  ) into out;
  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d || ':flow', out) on conflict (day) do nothing;
  end if;
  return out;
end $$;
revoke all on function public.dash_flow(text) from public;
grant execute on function public.dash_flow(text) to anon;
