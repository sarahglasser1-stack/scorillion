# Scorillion daily Instagram post — runbook

The daily scheduled task follows this file. It drafts ONE post for today (America/New_York date),
renders it, and hands it to Sarah to publish. It never posts to Instagram itself.

## 0. Cadence (Sarah, 2026-12-04)
One feed post a day, published around 12:30 PM ET, no approval needed (standing consent).
Krillion posted 9 times in its first month (busy launch week, then about weekly); Buffer's
2026 data says 6–9 posts a week grows reach and followers fastest, so daily is the target.

## 1. Pick today's post (plan around the game, never spoil it)
Run `node social/upcoming.js <today> 3` (serve `site/` on port 8765 first) to see today's and the
next days' prompts with their common answers and One in a Scorillion gems. Rotate formats like
Krillion does, roughly in this order, and never the same format two days running:
- **Teaser fact** about a topic in TODAY's game (no answers named: a number, a story, a record),
  e.g. gymnastics prompt today -> the 1976 scoreboard that showed a perfect 10 as 1.00.
- Sarah's ideas: "day N of scorillion" posts, the "scorillion score breakdown" (tier by tier).
- **Yesterday's deep cuts**: 2–3 One in a Scorillion gems from YESTERDAY's prompts, with what they are.
- **Yesterday's box score**: a big number from yesterday (how many right answers a prompt had),
  plus "The obvious one: X. Your grandma had that one."
- **Question of the day** (not one of the game's prompts), **timely fact** for a big event this
  week (Super Bowl, March Madness, a record just broken), or a **score joke** like Krillion's
  "you're worth 10 points".
Never give two days in a row the same cover look (goat title, goat climb, big number, list, question): Sarah checks the grid.
Slates reshuffle whenever new prompts are added, so re-check every prompt-linked post against
`social/upcoming.js` on current main the morning it goes out.
Never name an answer to a prompt before its game day is over. Never repeat a fact or a sport two
days running; check `/mnt/project-files/instagram/` for what already ran.

Voice: Sarah's voice. EVERYTHING lowercase (slides and caption; render.py enforces it), NO
hashtags, NO emojis, NO "link in bio" / scorillion.io line. Captions are one or two short casual lines,
the way she texts ("where'd you land today", "don't say the obvious one"), nothing that sounds like AI copy. Short, punchy, fan-to-fan locker-room talk with a dry wink, using the game's own words:
ball knowers, deep cut, shot clock, play ball, scouting report, box score, the tier names, "your
grandma had that one.", "i see you.", "seek help (respectfully)." One idea per post.
Never: gambling or betting language (odds, picks, locks, parlays, spreads), rumors, injuries or
tragedies played for laughs, politics.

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

Caption: one or two short lowercase lines in Sarah's voice. No emojis, no hashtags, no link line.

```
pip install -q playwright   # if missing; render.py falls back to /opt/pw-browsers/chromium
python3 social/render.py /tmp/ig/YYYY-MM-DD/post.json
```
Open every PNG and check that nothing overflows or overlaps. Fix and re-render if it does.

## 4. Publish
Put the post in `social/posts/YYYY-MM-DD/` (post.json, slides, caption.txt, sources.md), commit and
push it so the PNGs are on raw.githubusercontent.com. Then publish on @scorillion with Claude in
Chrome (Sarah's Chrome, account @scorillion; if it shows her personal account, switch with the
saved @scorillion login, never type a password):
1. On instagram.com, inject a button whose click runs `window.open('https://example.com/','scorhelper')`
   and a `message` listener that stores `e.data.scor` (origin https://example.com). Real-click it.
2. In the example.com tab, fetch the PNGs from raw.githubusercontent.com and
   `window.opener.postMessage({scor:{s1:ArrayBuffer,...}}, 'https://www.instagram.com')`. Close it.
3. Create > set the files on the dialog's file input with DataTransfer > crop 4:5 > Next > Next >
   type the caption > check "Add AI label" and Facebook sharing are off > Share. Verify on the profile.
NEVER use Sarah's clipboard. If Chrome is unreachable, post the slides and caption in the thread
and tell Sarah it's ready for her to post.
Copy the folder to `/mnt/project-files/instagram/YYYY-MM-DD/` too.
