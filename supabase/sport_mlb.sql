-- PLAY MLB (Sarah, Dec 17): let the NFL/NBA game tables and functions take mode 'mlb' too. Run once in the Supabase SQL editor.
-- It edits what is in prod in place (adds 'mlb' next to 'nfl', 'nba'), so any later prod-only changes to these functions are kept.
-- Safe to run twice: each step skips itself once 'mlb' is there.
do $m$
declare def text; c text;
begin
  -- 1. end-screen crowd table: mode check
  select conname, pg_get_constraintdef(oid) into c, def from pg_constraint
   where conrelid = 'public.sport_plays'::regclass and contype = 'c' and pg_get_constraintdef(oid) like '%''nba''%';
  if c is not null and def not like '%''mlb''%' then
    execute format('alter table public.sport_plays drop constraint %I', c);
    execute format('alter table public.sport_plays add constraint %I %s', c, replace(def, '''nba''::text', '''nba''::text, ''mlb''::text'));
  end if;

  -- 2. tap tracking: PLAY MLB home button, menu, shared link, kickoff (only if the NFL one is tracked)
  select conname, pg_get_constraintdef(oid) into c, def from pg_constraint
   where conrelid = 'public.archive_funnel'::regclass and conname = 'archive_funnel_step_check';
  if c is not null and def not like '%mlb_tap%' then
    def := replace(def, '''nfl_tap''::text', '''nfl_tap''::text, ''mlb_tap''::text, ''mlb_menu''::text, ''mlb_link''::text'
                   || case when def like '%nfl_kick%' then ', ''mlb_kick''::text' else '' end);
    execute 'alter table public.archive_funnel drop constraint archive_funnel_step_check';
    execute 'alter table public.archive_funnel add constraint archive_funnel_step_check ' || def;
  end if;

  -- 3. functions: sport_save (accepts the mode), sport_hours_of + dash_sport_k (her NFL/NBA counts), dash_games (box score total)
  def := pg_get_functiondef('public.sport_save(text, text, text, int, int, jsonb, jsonb)'::regprocedure);
  if def not like '%''mlb''%' then execute replace(def, '(''nfl'', ''nba'')', '(''nfl'', ''nba'', ''mlb'')'); end if;
  def := pg_get_functiondef('public.sport_hours_of(text)'::regprocedure);
  if def not like '%''mlb''%' then execute replace(def, '''nfl'', ''nba'')', '''nfl'', ''nba'', ''mlb'')'); end if;
  def := pg_get_functiondef('public.dash_sport_k(text, text)'::regprocedure);
  if def not like '%''mlb_tap''%' then execute replace(def, '''nfl_link'', ''nba_link'')', '''nfl_link'', ''nba_link'', ''mlb_tap'', ''mlb_menu'', ''mlb_link'')'); end if;
  def := pg_get_functiondef('public.dash_games()'::regprocedure);
  if def not like '%''mlb''%' then execute replace(def, 'mode in (''nfl'', ''nba'')', 'mode in (''nfl'', ''nba'', ''mlb'')'); end if;
end $m$;
notify pgrst, 'reload schema';

-- check (each should say true):
-- select pg_get_constraintdef(oid) like '%mlb%' from pg_constraint where conrelid = 'public.sport_plays'::regclass and contype = 'c';
-- select pg_get_constraintdef(oid) like '%mlb_tap%' from pg_constraint where conname = 'archive_funnel_step_check';
-- select p.proname, pg_get_functiondef(p.oid) like '%mlb%' from pg_proc p where p.proname in ('sport_save', 'sport_hours_of', 'dash_sport_k', 'dash_games');
