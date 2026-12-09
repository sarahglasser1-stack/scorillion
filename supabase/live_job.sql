-- Today's numbers counted by a database job every 10 minutes (Sarah OK'd, Dec 8 1 PM ET).
-- Counting today live from the API started hitting the 10s limit at ~35k players. Now pg_cron runs
-- dash_compute_live() every 10 minutes as the owner (no API time limit). It saves today's dash_day,
-- dash_geo and dash_flow under ':live' keys, and the API calls just return those while they are under
-- 20 minutes old. Finished days are still counted once and kept forever, as before.
create extension if not exists pg_cron;

create or replace function public.dash_day(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  -- today: serve the job's saved numbers while fresh (the job itself sets dash.force to recount)
  if d = today and coalesce(current_setting('dash.force', true), '') <> '1' then
    select stats into out from dash_cache where day = d || ':live' and computed_at > now() - interval '60 minutes';
    if out is not null then return out; end if;
  end if;
  -- a finished day (counted at least an hour after its midnight ET) is served from the cache
  select stats into out from dash_cache where day = d;
  if out is not null then return out; end if;

  with r as (   -- each player's first try at each round of the daily game
    select distinct on (player, round) player, round, prompt, tier, ms, answer, tz, ref, created_at
    from guesses where day = d and mode = 'daily'
    order by player, round, created_at
  ),
  p as (        -- one row per player: score (same points as the game), rounds played, first guess time, zone
    select player, count(*) as rounds, min(created_at) as first_at, max(tz) as tz, max(ref) as ref,
           sum(case tier when 0 then 10 when 1 then 15 when 2 then 30 when 3 then 60
                         when 4 then 85 when 5 then 100 else 0 end) as score
    from r group by player
  ),
  done as (select score from p where rounds >= 7)
  select jsonb_build_object(
    'day', d,
    'players', (select count(*) from p),
    'finished', (select count(*) from done),
    'high', (select max(score) from done),
    'low', (select min(score) from done),
    'avg', (select round(avg(score)) from done),
    'median', (select percentile_disc(0.5) within group (order by score) from done),
    'p10', (select percentile_disc(0.1) within group (order by score) from done),
    'p90', (select percentile_disc(0.9) within group (order by score) from done),
    'perfect', (select count(*) from done where score >= 700),
    'scores', (select coalesce(jsonb_object_agg(b, n), '{}') from
                (select (score / 50) * 50 as b, count(*) as n from done group by 1) x)
  ) into out;

  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d, out) on conflict (day) do nothing;
  end if;
  if d = today then
    insert into dash_cache(day, stats) values (d || ':live', out)
      on conflict (day) do update set stats = excluded.stats, computed_at = now();
  end if;
  return out;
end $$;

create or replace function public.dash_geo(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  -- today: serve the job's saved numbers while fresh (the job itself sets dash.force to recount)
  if d = today and coalesce(current_setting('dash.force', true), '') <> '1' then
    select stats into out from dash_cache where day = d || ':geo:live' and computed_at > now() - interval '60 minutes';
    if out is not null then return out; end if;
  end if;
  select stats into out from dash_cache where day = d || ':geo';
  if out is not null then return out; end if;
  with r as (
    select distinct on (player, round) player, round, prompt, tier, ms, answer, tz, ref, created_at
    from guesses where day = d and mode = 'daily'
    order by player, round, created_at
  ),
  p as (select player, max(tz) as tz, max(ref) as ref, min(created_at) as first_at from r group by player)
  select jsonb_build_object(
    'answer_ms_avg', (select round(avg(ms)) from r where answer is not null),
    'answer_ms_median', (select percentile_disc(0.5) within group (order by ms) from r where answer is not null),
    'brick_pct', (select round(100.0 * count(*) filter (where answer is null) / nullif(count(*), 0), 1) from r),
    'hours_et', (select coalesce(jsonb_object_agg(h, n), '{}') from
                (select extract(hour from first_at at time zone 'America/New_York')::int as h, count(*) as n
                 from p group by 1) x),
    'ref', (select coalesce(jsonb_object_agg(z, n), '{}') from
                (select coalesce(ref, '?') as z, count(*) as n from p group by 1) x),
    'tz', (select coalesce(jsonb_object_agg(z, n), '{}') from
                (select coalesce(tz, '?') as z, count(*) as n from p group by 1) x),
    'prompts', (select coalesce(jsonb_agg(x order by x.round), '[]') from
                (select prompt, min(round) as round, count(*) as plays,
                        round(avg(ms) filter (where answer is not null)) as ms_avg,
                        round(100.0 * count(*) filter (where answer is null) / count(*), 1) as brick_pct
                 from r group by prompt) x),
    -- deepest cut per prompt: the right answer the fewest players found, never the gem (tier 5), which
    -- replayers farm. Ties go to the higher tier, then a fixed shuffle (md5) so it is not always an A name.
    'deep', (select coalesce(jsonb_agg(jsonb_build_object('prompt', prompt, 'answer', answer, 'tier', tier, 'n', n) order by prompt), '[]') from
                (select distinct on (prompt) prompt, answer, tier, n from
                   (select prompt, answer, max(tier) as tier, count(*) as n from r
                    where answer is not null and tier between 0 and 4 group by prompt, answer) a
                 order by prompt, n, tier desc, md5(answer)) x),
    -- finishers and total score by time zone, for the smartest-area board
    'tz_score', (select coalesce(jsonb_object_agg(z, jsonb_build_array(n, pts)), '{}') from
                (select coalesce(tz, '?') as z, count(*) as n, sum(score) as pts from
                   (select player, max(tz) as tz, count(*) as rounds,
                           sum(case tier when 0 then 10 when 1 then 15 when 2 then 30 when 3 then 60
                                         when 4 then 85 when 5 then 100 else 0 end) as score
                    from r group by player) q
                 where rounds >= 7 group by 1) x)
  ) into out;
  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d || ':geo', out) on conflict (day) do nothing;
  end if;
  if d = today then
    insert into dash_cache(day, stats) values (d || ':geo:live', out)
      on conflict (day) do update set stats = excluded.stats, computed_at = now();
  end if;
  return out;
end $$;

create or replace function public.dash_flow(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  prev text;
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
  -- today: serve the job's saved numbers while fresh (the job itself sets dash.force to recount)
  if d = today and coalesce(current_setting('dash.force', true), '') <> '1' then
    select stats into out from dash_cache where day = d || ':flow:live' and computed_at > now() - interval '60 minutes';
    if out is not null then return out; end if;
  end if;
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
    'prev_players', (select count(distinct player) from guesses where day = prev),
    'share_taps', (select count(*) from shares where day = d),
    'sharers', (select count(distinct player) from shares where day = d)
  ) into out;
  if d < today and now() at time zone 'America/New_York' > (d::date + 1) + interval '1 hour' then
    insert into dash_cache(day, stats) values (d || ':flow', out) on conflict (day) do nothing;
  end if;
  if d = today then
    insert into dash_cache(day, stats) values (d || ':flow:live', out)
      on conflict (day) do update set stats = excluded.stats, computed_at = now();
  end if;
  return out;
end $$;


create or replace function public.dash_compute_live()
returns void
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  yday text := to_char((now() at time zone 'America/New_York') - interval '1 day', 'YYYY-MM-DD');
begin
  perform set_config('dash.force', '1', true);
  perform dash_day(today); perform dash_geo(today); perform dash_flow(today);
  -- yesterday: saves its final numbers once they're due (an hour after midnight), then it's a cache hit
  perform dash_day(yday); perform dash_geo(yday); perform dash_flow(yday);
  perform dash_total();
end $$;
revoke all on function public.dash_compute_live() from public, anon, authenticated;

select cron.schedule('scorillion-dash-live', '*/10 * * * *', $$set statement_timeout = '10min'; select public.dash_compute_live()$$);
select public.dash_compute_live();  -- first run now
select day, computed_at from public.dash_cache where day like '%:live' order by day;
