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

-- 100 days of scorillion (added 2026-12-04): one row per prompt played, every guess typed.
-- Anonymous: the same random player id as plays, no names or emails. Insert-only for the game;
-- read it from the Supabase dashboard (SQL editor) for the analysis.
create table if not exists public.guesses (
  id bigint generated always as identity primary key,
  player text not null check (length(player) between 8 and 64),
  day text not null check (day ~ '^\d{4}-\d{2}-\d{2}$'),
  num int,
  mode text not null default 'daily' check (length(mode) <= 20),
  round int check (round between 0 and 20),
  prompt text not null check (length(prompt) <= 120),
  guesses jsonb not null default '[]' check (jsonb_typeof(guesses) = 'array' and jsonb_array_length(guesses) <= 40 and pg_column_size(guesses) < 8000),
  answer text check (length(answer) <= 120),
  tier int check (tier between -1 and 5),
  ms int check (ms between 0 and 600000),
  created_at timestamptz not null default now()
);
create index if not exists guesses_day on public.guesses (day, prompt);
alter table public.guesses enable row level security;
drop policy if exists "log guesses" on public.guesses;
create policy "log guesses" on public.guesses for insert to anon with check (true);
