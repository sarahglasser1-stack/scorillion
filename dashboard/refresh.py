#!/usr/bin/env python3
"""Scorillion stats dashboard refresher.

Writes one small JSON file that the dashboard page reads:
  python3 dashboard/refresh.py [--out /mnt/project-files/dashboard/stats.json]

Data comes from Supabase with the game's public key:
  * dash_day(d) (supabase/dashboard.sql): per-day totals counted from the guesses log. No player ids leave
    the database. Finished days are cached there, so each run only recounts today.
  * plays (fallback until dash_day exists): today's finished scores. plays keeps only each player's latest
    day, so older days are kept from the previous stats.json instead of being re-read (they would shrink).
Social view counts come from social.json beside the output (written by hand or by the X scan).
"""
import argparse, datetime as dt, json, os, time, statistics, sys, urllib.error, urllib.request
from zoneinfo import ZoneInfo

URL = "https://erpedzvregwvjrbhsdes.supabase.co"
KEY = "sb_publishable_eWPAIdDAMwGxU_uIjakQEQ_2nm0jR0R"  # public anon key, same one the game ships
LAUNCH = dt.date(2026, 12, 4)  # game #1
LOG_START = dt.date(2026, 12, 7)  # the guesses log only has a handful of test rows before game #4
ET = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
H = {"apikey": KEY, "Content-Type": "application/json"}


def req(path, body=None, headers=None):
    r = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body is not None else None,
                               headers={**H, **(headers or {})}, method="POST" if body is not None else "GET")
    for attempt in range(3):  # busy days can hit the statement timeout (500 / 57014); a retry usually lands
        try:
            with urllib.request.urlopen(r, timeout=60) as f:
                return json.load(f), f.headers
        except urllib.error.HTTPError as e:
            if e.code not in (500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


# Private dashboard numbers need the dashboard key (supabase/security.sql). It is never in the repo:
# set DASH_KEY, or keep it in /mnt/project-files/dashboard/dash_key.txt (Sarah's private project files).
def _dash_key():
    k = os.environ.get("DASH_KEY", "").strip()
    if not k:
        try:
            k = open("/mnt/project-files/dashboard/dash_key.txt").read().strip()
        except OSError:
            k = ""
    return k


DASH_KEY = _dash_key()


def dash_rpc(name, day):
    """dash_day / dash_geo / dash_flow through their keyed versions; the old open ones until those exist."""
    if DASH_KEY:
        try:
            return req(f"/rest/v1/rpc/{name}_k", {"k": DASH_KEY, "d": day})
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    return req(f"/rest/v1/rpc/{name}", {"d": day})


def dash_day(day):
    try:
        out, _ = dash_rpc("dash_day", day)
        return out
    except urllib.error.HTTPError as e:
        if e.code == 404:  # function not created yet
            return None
        print(f"dash_day({day}) failed: HTTP {e.code} {e.read()[:200]!r}", file=sys.stderr)
        return {"_error": e.code}  # e.g. a statement timeout on a huge day: fall back for this day only


def plays_today(day):
    scores, off = [], 0
    while True:
        try:
            rows, _ = req(f"/rest/v1/plays?select=score&day=eq.{day}&order=id&limit=1000&offset={off}")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):  # plays is closed to the public since supabase/security.sql
                return None
            raise
        scores += [r["score"] for r in rows]
        if len(rows) < 1000:
            return scores
        off += 1000


def summarize(day, scores):
    s = sorted(scores)
    if not s:
        return {"day": day, "players": 0, "finished": 0}
    q = lambda p: s[min(len(s) - 1, int(p * len(s)))]
    buckets = {}
    for v in s:
        b = str(v // 50 * 50)
        buckets[b] = buckets.get(b, 0) + 1
    return {"day": day, "players": len(s), "finished": len(s), "high": s[-1], "low": s[0],
            "avg": round(statistics.mean(s)), "median": q(0.5), "p10": q(0.1), "p90": q(0.9),
            "perfect": sum(v >= 700 for v in s), "scores": buckets}


def prompt_names():
    idx = {}
    for src in [os.path.join(HERE, "..", "site", "data", "index.json"), "/home/user/scorillion/site/data/index.json",
                "https://raw.githubusercontent.com/sarahglasser1-stack/scorillion/main/site/data/index.json",
                "https://scorillion.io/data/index.json"]:
        try:
            if src.startswith("https://"):
                with urllib.request.urlopen(src, timeout=30) as f:
                    idx = json.load(f)
            else:
                idx = json.load(open(src))
            break
        except (OSError, ValueError):
            continue  # prompt names are nice to have; ids still show
    names = {c["id"]: c["q"] for c in idx.get("cats", [])}
    fams = {f["fam"]: f["q"] for f in idx.get("fams", [])}
    return names, fams


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/mnt/project-files/dashboard/stats.json")
    a = ap.parse_args()
    old = {}
    try:
        old = {d["day"]: d for d in json.load(open(a.out)).get("days", [])}
    except (OSError, ValueError):
        pass
    now = dt.datetime.now(ET)
    today = now.date()
    names, fams = prompt_names()
    zones = json.load(open(os.path.join(HERE, "zones.json")))
    days, rpc = [], True
    d = LOG_START
    while d <= today:
        ds = d.isoformat()
        row = dash_day(ds) if rpc else None
        if row is not None and "_error" in row:
            row = None
            prev = old.get(ds) or {}
            if ds == today.isoformat() and prev:
                # keep the last good counts; refresh only the score stats from today's saved scores
                pt = plays_today(ds)
                sc = summarize(ds, pt) if pt is not None else {}
                row = {**prev, **{k: sc[k] for k in ("high", "low", "avg", "median", "p10", "p90", "perfect", "scores") if k in sc},
                       "finished": max(prev.get("finished") or 0, sc.get("finished") or 0)}
            else:
                row = prev or None
        elif row is None:
            rpc = False
            if ds == today.isoformat():
                pt = plays_today(ds)
                prev = old.get(ds)
                if pt is None:
                    row = prev
                else:
                    row = summarize(ds, pt)
                    row["src"] = "plays"
                    if prev and prev.get("players", 0) > row["players"]:
                        row = prev  # never let a day shrink
            else:
                row = old.get(ds)
        else:
            row["src"] = "guesses"
            prev = old.get(ds)
            # keep the hand-counted final player count if the guesses log started late that day
            if prev and prev.get("players_final"):
                row["players_final"] = prev["players_final"]
        if row and ds == today.isoformat():
            # running player count each time this runs: shows when people play, even before dash_day exists
            ticks = (old.get(ds) or {}).get("ticks", [])
            ticks = ticks + [[now.strftime("%H:%M"), row.get("players", 0)]]
            row["ticks"] = ticks[-200:]
        if row and rpc:
            try:
                # Dec 7's cached dash_day already holds these (cached before the split), and it's a huge day
                geo = {} if ds < "2026-12-08" else dash_rpc("dash_geo", ds)[0]
                row.update(geo or {})
            except urllib.error.HTTPError as e:  # older functions, or a timeout: keep what we had
                prev = old.get(ds) or {}
                for k in ("tz", "ref", "prompts"):
                    if k in prev and k not in row:
                        row[k] = prev[k]
                print(f"dash_geo({ds}) failed: HTTP {e.code}", file=sys.stderr)
            try:
                flow, _ = dash_rpc("dash_flow", ds)
                row.update(flow or {})
            except urllib.error.HTTPError as e:  # keep the last good numbers if it times out
                prev = old.get(ds) or {}
                for k in ("quit", "returning", "prev_players"):
                    if k in prev:
                        row[k] = prev[k]
                print(f"dash_flow({ds}) failed: HTTP {e.code}", file=sys.stderr)
        if row:
            row["num"] = (d - LAUNCH).days + 1
            row["live"] = ds == today.isoformat()
            for p in row.get("prompts", []):
                pid = p["prompt"]
                fam, _, v = pid.partition(":")
                p["q"] = names.get(pid) or (fams[fam].replace("{v}", v) if fam in fams else pid)
            days.append(row)
        d += dt.timedelta(days=1)

    # places: every day's time zones added up, mapped to countries and US time-zone regions
    tzs = {}
    for r in days:
        for z, n in (r.get("tz") or {}).items():
            tzs[z] = tzs.get(z, 0) + n
    known = {z: n for z, n in tzs.items() if z in zones["zones"]}
    countries, us, points = {}, {}, []
    for z, n in known.items():
        cc, lat, lon, *reg = zones["zones"][z]
        countries[cc] = countries.get(cc, 0) + n
        if reg:
            us[reg[0]] = us.get(reg[0], 0) + n
        points.append({"tz": z, "cc": cc, "lat": lat, "lon": lon, "n": n})
    places = {"players": sum(known.values()), "unknown": sum(n for z, n in tzs.items() if z not in known),
              "countries": sorted(({"cc": c, "name": zones["countries"].get(c, c), "n": n} for c, n in countries.items()),
                                  key=lambda x: -x["n"]),
              "us": us, "points": sorted(points, key=lambda x: -x["n"])[:400]}

    social = {}
    try:
        social = json.load(open(os.path.join(os.path.dirname(a.out), "social.json")))
    except (OSError, ValueError):
        pass
    prev_total = 0
    try:
        prev_total = int(json.load(open(a.out)).get("all_time_players") or 0)
    except (OSError, ValueError, TypeError):
        pass
    total = None
    for _try in range(2):  # different people who ever tried it (guess log + saved scores), each counted once
        try:
            total, _ = req("/rest/v1/rpc/dash_total", {})
            break
        except urllib.error.HTTPError:
            time.sleep(2)
    if total is None:  # timed out twice: keep the last good number rather than show finishers only
        total = prev_total
    total = max(int(total or 0), prev_total)  # never shrinks
    out = {"all_time_players": total, "updated_at": now.isoformat(timespec="minutes"), "rpc": rpc, "days": days, "places": places,
           "social": social}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    tmp = a.out + ".tmp"
    json.dump(out, open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, a.out)
    t = days[-1] if days else {}
    print(f"wrote {a.out}: {len(days)} days, rpc={'yes' if rpc else 'not yet'}, today {t.get('players')} players")


if __name__ == "__main__":
    sys.exit(main())
