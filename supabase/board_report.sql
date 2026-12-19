-- Leaderboard reports (Sarah, Dec 18, 2026). The iOS app's ⚑ next to a username calls board_report.
-- One report per device per name per day. A name with 3+ reports from different devices is hidden
-- from the board automatically (same "hidden" flag you can tick by hand in the board table).
-- Reports are kept in board_report so you can see who was reported and when.

create table if not exists public.board_report (
  day text not null,
  name text not null,
  reporter text not null,
  created_at timestamptz not null default now(),
  primary key (day, name, reporter)
);
alter table public.board_report enable row level security; -- no direct access; only the function below writes here

create or replace function public.board_report(d text, me text, nm text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if me is null or length(me) < 8 or nm is null or length(nm) > 15 then
    return jsonb_build_object('ok', false);
  end if;
  insert into board_report (day, name, reporter) values (d, lower(nm), me) on conflict do nothing;
  select count(*) into n from board_report where day = d and name = lower(nm);
  if n >= 3 then
    update board set hidden = true where day = d and name = lower(nm);
  end if;
  return jsonb_build_object('ok', true);
end $$;

revoke all on function public.board_report(text, text, text) from public;
grant execute on function public.board_report(text, text, text) to anon, authenticated;
