#!/usr/bin/env python3
"""Refresh a player-count post with the live all-time player count, then re-render.
Usage: python3 social/playercount.py social/posts/YYYY-MM-DD
Counts every row of Supabase `plays` (one row per player id = all-time unique players),
sets "N days of scorillion" = completed game days since LAUNCH 2026-12-04, before the post date."""
import json, re, subprocess, sys, datetime, urllib.request
URL = "https://erpedzvregwvjrbhsdes.supabase.co/rest/v1/plays?select=day&limit=1"
KEY = "sb_publishable_eWPAIdDAMwGxU_uIjakQEQ_2nm0jR0R"  # public key already shipped in site/index.html
d = sys.argv[1].rstrip("/")
req = urllib.request.Request(URL, headers={"apikey": KEY, "Authorization": "Bearer " + KEY, "Prefer": "count=exact"})
with urllib.request.urlopen(req) as r:
    n = int(r.headers["content-range"].split("/")[1])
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
