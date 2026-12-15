-- Private friends links for the archive (Sarah, Dec 15): scorillion.io/?pass=<code> unlocks every past game
-- (main + NFL + NBA) on that device, for free. Nothing on the site shows it; only people Sarah sends a link to know it.
-- ONE LINK PER FRIEND (Sarah): each code is labelled with that friend's name, so the device count shows if a link got
-- shared, and each link can be turned off on its own.
-- Checked ONLY by the Edge Function "archive" (service key). Anon can't read or write these tables (RLS on, no policies),
-- so codes can't be read from the page or the API. Pass unlocks never touch archive_access / sport_access /
-- stripe_events, so they stay out of every sales count and the purchase health check.
--
-- The real codes are NOT in this repo (the repo is public). Add a friend's link by hand:
--   insert into archive_passes (code, note) values ('sgfriends-<8 random hex>', '<friend name>');
-- Turn one link off (every device it unlocked loses access on its next visit):
--   update archive_passes set active = false where code = '<code>';
-- Who used what: select dash_passes_k('<dash key>');

create table if not exists archive_passes (
  code       text primary key,
  note       text,                                   -- the friend's name
  active     boolean not null default true,
  created_at timestamptz not null default now()
);
create table if not exists archive_pass_devices (
  player    text primary key,
  code      text not null references archive_passes(code) on update cascade on delete cascade,
  at        timestamptz not null default now(),       -- first time this device opened the link
  last_seen timestamptz not null default now()        -- last time this device opened the archive
);
alter table archive_pass_devices add column if not exists last_seen timestamptz not null default now();
alter table archive_passes enable row level security;
alter table archive_pass_devices enable row level security;
revoke all on archive_passes, archive_pass_devices from anon, authenticated;

-- Per link: friend, on/off, devices (more than ~2-3 = probably shared), first + last use, archive games started.
create or replace function public.dash_passes_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
begin
  if not dash_ok(k) then return null; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object(
      'friend', p.note, 'code', p.code, 'active', p.active, 'created', p.created_at,
      'devices', (select count(*) from archive_pass_devices d where d.code = p.code),
      'first_use', (select min(d.at) from archive_pass_devices d where d.code = p.code),
      'last_use', (select max(d.last_seen) from archive_pass_devices d where d.code = p.code),
      'games', (select count(distinct (g.player, g.mode, g.num)) from archive_guesses g join archive_pass_devices d on d.player = g.player where d.code = p.code)
    ) order by p.created_at), '[]') from archive_passes p);
end $$;
revoke all on function public.dash_passes_k(text) from public;
grant execute on function public.dash_passes_k(text) to anon;
