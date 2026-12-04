# Scorillion daily Instagram post — runbook

The daily scheduled task follows this file. It drafts ONE post for today (America/New_York date),
renders it, and hands it to Sarah to publish. It never posts to Instagram itself.

## 1. Pick today's post
Look at today's date and the sports calendar first (web search). Priority:
1. **Timely**: something big happening today or this week (Super Bowl week, March Madness, NBA/NHL
   trade deadline, Opening Day, the Masters, World Cup, an anniversary of a famous game *today*,
   a record just broken). During a big event, post facts about that event.
2. Otherwise alternate between a **question of the day** (open prompt with many right answers,
   Scorillion-style: "name a ...") and a **fun fact** (one striking number or story).
3. Rotate sports across the week (NFL, NBA, MLB, NHL, college, soccer, WNBA, golf, tennis, F1,
   Olympics...). Check `/mnt/project-files/instagram/` for the last 14 days and do not repeat a sport two days
   running or reuse a fact/question.

Voice: the Scorillion brand voice, the same as the game's own copy. Sentence case, short, punchy,
fan-to-fan locker-room talk with a dry wink. Borrow the game's words: ball knowers, deep cut,
shot clock, play ball, scouting report, box score, Warm-up / Layup / Glue Guy / Buzzer-beater /
Sleeper / One in a Scorillion / Brick, "Your grandma had that one.", "Certified ball knower.",
"First-ballot hall of famer.", "Seek help (respectfully)." The simpler the better: one idea per post.
Never: gambling or betting language (odds, picks, locks, parlays, spreads), rumors, injuries
or tragedies played for laughs, politics.

## 2. Fact-check (required)
- Every number, date, name and "first/only/most/record" claim must be confirmed in **two
  independent reliable sources** (league site, Pro-/Basketball-/Baseball-/Hockey-Reference,
  ESPN, AP, Olympics.com, official records). Use the whole history of the sport, not just
  recent seasons, and make sure the record still stands as of today.
- If a claim cannot be confirmed by two sources, drop it and pick another.
- A question of the day must have many valid answers, and the hint must be true.
- Write the sources into `sources.md` next to the post (not posted, for Sarah).

## 3. Write the spec and render
Create a working folder (e.g. `/tmp/ig/YYYY-MM-DD/post.json`) using one of the layouts in `social/render.py`
(see `social/examples/` and `social/posts/welcome/`). Single image unless a short carousel
(max 5 slides) clearly works better, e.g. "5 super bowl facts".
Wrap the word to highlight in `*stars*` (turns amber). Keep text short enough to fit: big
question ≤ ~60 characters, stat lines ≤ ~26 characters each.

Caption: 1–3 short lines, then `play today's scorillion at scorillion.io (link in bio)`, then
3–5 hashtags starting with `#scorillion`. Questions end with "Drop your deepest cut below 👇".

```
pip install -q playwright   # if missing; render.py falls back to /opt/pw-browsers/chromium
python3 social/render.py /tmp/ig/YYYY-MM-DD/post.json
```
Open every PNG and check that nothing overflows or overlaps. Fix and re-render if it does.

## 4. Hand it over
Copy the folder to `/mnt/project-files/instagram/YYYY-MM-DD/` (slides, caption.txt, sources.md)
and post ONE short message in the thread with the slides attached and the caption in a code
block, so Sarah can copy it. Do not open a PR for daily posts.
