-- Archive button copy test (Sarah, Dec 12): "PLAY THE ARCHIVE" vs "PLAY PAST GAMES", 50/50 per device, sticky,
-- its own coin flip (independent of the price group "grp"). Run this BEFORE the site change goes live:
-- the site sends a new "cpy" field and new step names, which the old table would reject (that would also drop the normal funnel rows).
alter table public.archive_funnel add column if not exists cpy text;
alter table public.archive_funnel drop constraint if exists archive_funnel_cpy_check;
alter table public.archive_funnel add constraint archive_funnel_cpy_check check (cpy in ('archive', 'past'));
alter table public.archive_funnel drop constraint if exists archive_funnel_step_check;
alter table public.archive_funnel add constraint archive_funnel_step_check check (step in
  ('open', 'unlock_seen', 'unlock_tap', 'btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end'));

-- Per copy arm since the test started: distinct devices that saw / tapped the button on home and on results,
-- then opened the archive, saw the unlock card, tapped unlock, and bought (by the paying device's arm).
create or replace function public.dash_copy_k(k text) returns jsonb language plpgsql volatile security definer set search_path = public as $$
declare t0 timestamptz := (select min(created_at) from archive_funnel where cpy is not null);
begin if not dash_ok(k) then return null;
end if;
if t0 is null then return null; end if;
return (select jsonb_build_object('since', t0) || coalesce(jsonb_object_agg(c, (
    select jsonb_object_agg(s, (select count(distinct player) from archive_funnel where cpy = c and step = s and created_at >= t0))
    from unnest(array['btn_seen_home', 'btn_seen_end', 'btn_tap_home', 'btn_tap_end', 'open', 'unlock_seen', 'unlock_tap']) s)
  || jsonb_build_object('bought', (select count(distinct a.email) from archive_access a join archive_devices dv on dv.email = a.email
       where a.created_at >= t0 and dv.player in (select player from archive_funnel where cpy = c and created_at >= t0)))), '{}'::jsonb)
  from unnest(array['archive', 'past']) c);
end $$;
revoke all on function public.dash_copy_k(text) from public;
grant execute on function public.dash_copy_k(text) to anon;
