-- Private friends link for the archive (Sarah, Dec 15): scorillion.io/?pass=<code> unlocks every past game
-- (main + NFL + NBA) on that device, for free. Nothing on the site shows it; only people Sarah sends the link to know it.
-- Checked ONLY by the Edge Function "archive" (service key). Anon can't read or write these tables (RLS on, no policies),
-- so the code can't be read from the page or the API. Pass unlocks never touch archive_access / sport_access /
-- stripe_events, so they stay out of every sales count and the purchase health check.
--
-- The real code is NOT in this repo (the repo is public). Run this, then add the code by hand:
--   insert into archive_passes (code, note) values ('<code>', 'friends link');
-- Turn a link off (every device it unlocked loses access on its next visit):
--   update archive_passes set active = false where code = '<code>';
-- How many devices used it:
--   select code, active, (select count(*) from archive_pass_devices d where d.code = p.code) as devices from archive_passes p;

create table if not exists archive_passes (
  code       text primary key,
  note       text,
  active     boolean not null default true,
  created_at timestamptz not null default now()
);
create table if not exists archive_pass_devices (
  player text primary key,
  code   text not null references archive_passes(code) on update cascade on delete cascade,
  at     timestamptz not null default now()
);
alter table archive_passes enable row level security;
alter table archive_pass_devices enable row level security;
revoke all on archive_passes, archive_pass_devices from anon, authenticated;
