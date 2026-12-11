-- Undo supabase/security.sql (only if something breaks). Puts back the old open access.
drop trigger if exists rate_guard on public.guesses;
drop trigger if exists rate_guard on public.shares;
create policy "read scores" on public.plays for select to anon using (true);
create policy "save score" on public.plays for insert to anon with check (true);
create policy "update score" on public.plays for update to anon using (true) with check (true);
grant select, insert, update on public.plays to anon;
grant execute on function public.dash_day(text), public.dash_geo(text), public.dash_flow(text) to anon;
notify pgrst, 'reload schema';
