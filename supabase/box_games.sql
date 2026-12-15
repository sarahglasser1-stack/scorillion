-- Box score "games played so far" (Sarah, Dec 15): count every Scorillion game, not just the main daily one.
-- dash_games() adds PLAY NFL / PLAY NBA games and past-game (archive) replays, for the public box score.
-- Read-only on game data. Answers from a 10-minute cache row in dash_cache ('box_games') so page views stay cheap.
-- Cache key 'box_games' (not '...:live', which dash_public's updated_at reads). Run in prod Dec 15 2026 ~3:03 PM ET.
create or replace function public.dash_games()
returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare
  today text := to_char(now() at time zone 'America/New_York', 'YYYY-MM-DD');
  yday  text := to_char((now() at time zone 'America/New_York')::date - 1, 'YYYY-MM-DD');
  c jsonb; sport bigint; arch bigint;
begin
  select stats into c from dash_cache where day = 'box_games' and computed_at > now() - interval '10 minutes';
  if c is not null then return c; end if;
  -- NFL/NBA: one game per player per mode per day. Older days come from sport_hours (saved 1:20 AM ET before the
  -- nightly trim); today and yesterday are counted from raw guesses while they still exist.
  select coalesce(sum(n), 0) into sport from (
    select day, greatest(coalesce(sum(starts), 0), 0) n from sport_hours where day < yday and mode in ('nfl', 'nba') group by day
    union all
    select d.day, greatest(
             (select count(*) from (select distinct player, mode from guesses where day = d.day and mode in ('nfl', 'nba')) g),
             (select coalesce(sum(starts), 0) from sport_hours where day = d.day and mode in ('nfl', 'nba')))
    from (values (yday), (today)) d(day)) t;
  -- past games: one per player per replayed game (game day + daily/nfl/nba version)
  select count(*) into arch from (select distinct player, mode, day from archive_guesses) a;
  c := jsonb_build_object('sport', sport, 'archive', arch, 'as_of', now());
  insert into dash_cache(day, stats) values ('box_games', c)
    on conflict (day) do update set stats = excluded.stats, computed_at = now();
  return c;
end $$;
revoke all on function public.dash_games() from public;
grant execute on function public.dash_games() to anon;

-- check: select public.dash_games();
