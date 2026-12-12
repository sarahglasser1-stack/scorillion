-- Phone vs computer + "really on screen" logging for the archive funnel (Sarah, Dec 12).
-- Run this BEFORE the site change goes live: the site sends a new "dev" field and two new steps,
-- which the old table would reject (that would also drop the normal funnel rows).
alter table public.archive_funnel add column if not exists dev text;
alter table public.archive_funnel drop constraint if exists archive_funnel_dev_check;
alter table public.archive_funnel add constraint archive_funnel_dev_check check (dev in ('phone', 'tablet', 'computer'));
alter table public.archive_funnel drop constraint if exists archive_funnel_step_check;
alter table public.archive_funnel add constraint archive_funnel_step_check check (step in
  ('open', 'unlock_seen', 'unlock_tap', 'btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end', 'btn_view_home', 'btn_view_end'));
create index if not exists archive_funnel_dev_at on public.archive_funnel (created_at) where dev is not null;

-- Per device type, distinct devices per step, for the whole span since dev logging started and for today (ET).
-- bought = paying devices (archive_devices) whose funnel rows carry that device type.
create or replace function public.dash_dev_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz := (select min(created_at) from archive_funnel where dev is not null);
        d0 timestamptz := (date_trunc('day', now() at time zone 'America/New_York')) at time zone 'America/New_York';
        steps text[] := array['btn_seen_home', 'btn_view_home', 'btn_tap_home', 'btn_seen_end', 'btn_view_end', 'btn_tap_end', 'open', 'unlock_seen', 'unlock_tap'];
        res jsonb := '{}'::jsonb; span text; t timestamptz;
begin if not dash_ok(k) then return null; end if;
if t0 is null then return null; end if;
foreach span in array array['all', 'today'] loop
  t := case when span = 'all' then t0 else greatest(t0, d0) end;
  res := res || jsonb_build_object(span, (select coalesce(jsonb_object_agg(dv, (
      select jsonb_object_agg(s, (select count(distinct player) from archive_funnel where dev = dv and step = s and created_at >= t)) from unnest(steps) s)
    || jsonb_build_object('bought', (select count(distinct a.email) from archive_access a join archive_devices x on x.email = a.email
         where a.created_at >= t and x.player in (select player from archive_funnel where dev = dv and created_at >= t)))), '{}'::jsonb)
    from unnest(array['phone', 'tablet', 'computer']) dv));
end loop;
return jsonb_build_object('since', t0, 'as_of', now()) || res;
end $$;
revoke all on function public.dash_dev_k(text) from public;
grant execute on function public.dash_dev_k(text) to anon;
