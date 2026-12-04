-- Run once in Supabase: SQL Editor > New query > paste > Run.
-- One row per player (anonymous browser id), overwritten each day they play.
create table if not exists public.plays (
  id text primary key check (length(id) between 8 and 64),
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  num int,
  score int not null check (score between 0 and 5000),
  picks jsonb not null default '[]',
  ids jsonb not null default '[]',
  updated_at timestamptz not null default now()
);
create index if not exists plays_day on public.plays (day);
alter table public.plays enable row level security;
-- Anyone playing on scorillion.io can read today's scores and save their own row.
create policy "read scores" on public.plays for select to anon using (true);
create policy "save score" on public.plays for insert to anon with check (true);
create policy "update score" on public.plays for update to anon using (true) with check (true);
