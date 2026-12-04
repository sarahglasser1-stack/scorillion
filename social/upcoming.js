// Print the next days' Scorillion slates, using the game's own code, so posts can be planned around them.
//   cd site && python3 -m http.server 8765 &   (from the repo root)
//   node social/upcoming.js 2026-12-05 7 > /tmp/upcoming.json
// For each prompt: the question, the most common-tier answers (tier 0) and the
// "One in a Scorillion" gems (tier 5). Gems are the deep cuts for "yesterday's deep cuts" posts.
// NEVER post a prompt's answers before or on its own game day: only after the day is over.
const { chromium } = require('playwright');
const start = process.argv[2], days = +(process.argv[3] || 7), port = process.env.PORT || 8765;
(async () => {
  let b;
  try { b = await chromium.launch(); } catch { b = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium' }); }
  const p = await b.newPage();
  await p.goto(`http://localhost:${port}/index.html`);
  await p.waitForFunction(() => typeof INDEX !== 'undefined' && INDEX, null, { timeout: 15000 });
  const out = await p.evaluate(async ({ start, days }) => {
    const res = [];
    const launch = Date.parse(LAUNCH + 'T00:00:00Z');
    for (let k = 0; k < days; k++) {
      const t = Date.parse(start + 'T00:00:00Z') + k * 864e5;
      const day = Math.round((t - launch) / 864e5) + SLATE_SHIFT;
      const slate = slateFor(day);
      const prompts = [];
      for (const pr of slate) {
        const e = await loadPrompt(pr);
        prompts.push({ id: pr.id, label: pr.label, q: pr.q, answers: e.length,
          common: e.filter(x => x.t === 0).slice(0, 8).map(x => x.n),
          gems: e.filter(x => x.t === 5).map(x => x.n) });
      }
      res.push({ date: new Date(t).toISOString().slice(0, 10), game: day + 1, prompts });
    }
    return res;
  }, { start, days });
  console.log(JSON.stringify(out, null, 1));
  await b.close();
})();
