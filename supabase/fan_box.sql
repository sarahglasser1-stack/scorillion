-- Fan box score (Dec 8). The public page on scorillion.io calls dash_public(), which only reads saved
-- results, so fans never trigger the heavy counting. dash_day and dash_geo now also save today's running
-- numbers (keys 'YYYY-MM-DD:live' and ':geo:live') each time the dashboard refresher calls them (~15 min).
-- No player ids, high scores or perfect counts are exposed (every 700 so far was a replay).

create or replace function public.dash_day(d text)
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  out jsonb;
begin
  if d !~ '^\d{4}-\d{2}-\d{2}$' then return null; end if;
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


create or replace function public.dash_public()
returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  ds text; s jsonb; g jsonb; days jsonb := '[]'; tz jsonb := '{}'; tzs jsonb := '{}'; deep jsonb := '[]';
begin
  for ds in select to_char(x, 'YYYY-MM-DD') from generate_series('2026-12-07'::date, today::date, interval '1 day') x loop
    s := coalesce((select stats from dash_cache where day = ds and ds < today), (select stats from dash_cache where day = ds || ':live'));
    g := coalesce((select stats from dash_cache where day = ds || ':geo' and ds < today), (select stats from dash_cache where day = ds || ':geo:live'));
    continue when s is null;
    days := days || jsonb_build_array(jsonb_build_object(
      'day', ds, 'live', ds = today,
      'players', s->'players', 'finished', s->'finished', 'median', s->'median', 'p90', s->'p90',
      'answer_ms_avg', g->'answer_ms_avg', 'brick_pct', g->'brick_pct',
      'prompts', coalesce((select jsonb_agg(jsonb_build_object('prompt', p->'prompt', 'round', p->'round', 'plays', p->'plays', 'brick_pct', p->'brick_pct'))
                           from jsonb_array_elements(g->'prompts') p), '[]')));
    deep := deep || coalesce((select jsonb_agg(x || jsonb_build_object('day', ds)) from jsonb_array_elements(g->'deep') x where ds < today), '[]');
    if g ? 'tz_score' then
      select coalesce(jsonb_object_agg(k, jsonb_build_array(n, pts)), '{}') into tzs from (
        select k, sum((v->>0)::bigint) as n, sum((v->>1)::bigint) as pts
        from (select * from jsonb_each(tzs) union all select * from jsonb_each(g->'tz_score')) e(k, v) group by k) z;
    end if;
    if g ? 'tz' then
      select coalesce(jsonb_object_agg(k, n), '{}') into tz from (
        select k, sum(v::bigint) as n from (select * from jsonb_each_text(tz) union all select * from jsonb_each_text(g->'tz')) e(k, v)
        group by k) z;
    end if;
  end loop;
  return jsonb_build_object('updated_at', (select max(computed_at) from dash_cache where day like '%:live'), 'days', days, 'tz', tz, 'tz_score', tzs, 'deep', deep,
    'all_time', (select count(*) from dash_seen));  -- unique people since game #1 (see dash_total_fast.sql)
end $$;
revoke all on function public.dash_public() from public;
grant execute on function public.dash_public() to anon;

-- Save Dec 7's prompt stats once (it timed out under the old 3s limit); run as the owner.
select public.dash_geo('2026-12-07') is not null as dec7_geo_saved;
