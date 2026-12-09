-- Fix for the 10-minute stats job (Dec 8 3:30 PM ET). At ~300k guesses today the job took over the
-- postgres role's 2-minute limit and was cancelled, so the API fell back to live counting and timed out.
-- 1) Give the job's own run a 10-minute limit. 2) Let the API serve the job's saved numbers for up to an
-- hour (the job refreshes them every 10 minutes), so a slow run never sends callers to live counting.
select cron.schedule('scorillion-dash-live', '*/10 * * * *',
  $$set statement_timeout = '10min'; select public.dash_compute_live()$$);

do $$
declare f text; src text;
begin
  foreach f in array array['dash_day(text)', 'dash_geo(text)', 'dash_flow(text)'] loop
    select pg_get_functiondef(('public.' || f)::regprocedure) into src;
    if position('computed_at > now() - interval ''20 minutes''' in src) = 0 then
      raise exception 'unexpected definition for %', f;
    end if;
    execute replace(src, 'computed_at > now() - interval ''20 minutes''', 'computed_at > now() - interval ''60 minutes''');
  end loop;
end $$;

-- run it once now with the longer limit
set statement_timeout = '10min';
select public.dash_compute_live();
select day, computed_at from public.dash_cache where day like '%:live' order by day;
