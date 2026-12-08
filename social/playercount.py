#!/usr/bin/env python3
"""Refresh a player-count post with the live all-time player count, then re-render.
Usage: python3 social/playercount.py social/posts/YYYY-MM-DD
Counts all-time unique players who STARTED a game (rpc dash_total),
sets "N days of scorillion" = completed game days since LAUNCH 2026-12-04, before the post date."""
import json, re, subprocess, sys, datetime, urllib.request
RPC = "https://erpedzvregwvjrbhsdes.supabase.co/rest/v1/rpc/dash_total"
KEY = "sb_publishable_eWPAIdDAMwGxU_uIjakQEQ_2nm0jR0R"  # public key already shipped in site/index.html
d = sys.argv[1].rstrip("/")
def count():
    # Everyone who has ever started a game (Sarah, 2026-12-08: starters, not finishers; unique players).
    # dash_total() = distinct ids in guesses (every prompt played) union plays (pre-log days). See supabase/dashboard.sql.
    H = {"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
    try:
        r = urllib.request.Request(RPC, data=b"{}", headers=H, method="POST")
        with urllib.request.urlopen(r, timeout=90) as f:
            return int(json.load(f))
    except Exception as e:
        sys.exit(f"dash_total failed ({e}); do not post a finisher-only count")
n = count()
date = datetime.date.fromisoformat(d.split("/")[-1])
days = (date - datetime.date(2026, 12, 4)).days  # completed game days before the post date
p = json.load(open(f"{d}/post.json"))
s = p["slides"][0]
s["kicker"] = f"{days} days of scorillion"
s["number"] = f"{n:,}"
p["caption"] = f"{days} days of scorillion and {n:,} of you have played. thank you. now go find a 100"
json.dump(p, open(f"{d}/post.json", "w"), indent=2)
subprocess.run([sys.executable, "social/render.py", f"{d}/post.json"], check=True)
print(n, days)
