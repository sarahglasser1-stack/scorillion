// Basketball Reference career totals for every NBA/BAA player -> data/bbref_nba_career.json (Sarah, Dec 17: "let's incorporate bbref").
// {bbref id: [name, games, points, first season end year, last season end year]}; build.py turns it into career ppg for h_ppg10/15/15r/20.
// basketball-reference.com is not reachable from the cloud build, so this runs in a browser: open
// https://www.basketball-reference.com/leagues/NBA_2026_totals.html on Sarah's MacBook (built-in browser), paste this into the page,
// wait ~10 minutes (one season every ~4 s, bbref allows ~20 requests a minute), then copy JSON.stringify(window.BBREF_OUT).
// Traded players: the first row per season is bbref's combined (2TM/3TM) row, so each season counts once.
window.BBREF = { agg: {}, done: [], err: [] };
(async () => {
  for (let y = 1947; y <= new Date().getFullYear() + 1; y++) {
    const lg = y <= 1949 ? 'BAA' : 'NBA'; let ok = false;
    for (let a = 0; a < 3 && !ok; a++) {
      try {
        const r = await fetch(`/leagues/${lg}_${y}_totals.html`); if (r.status === 404) { ok = true; break }
        const d = new DOMParser().parseFromString(await r.text(), 'text/html'), t = d.querySelector('table#totals_stats'); if (!t) throw 'no table';
        const seen = new Set();
        for (const tr of t.querySelectorAll('tbody tr')) {
          const nc = tr.querySelector('[data-stat=name_display]'); if (!nc || !nc.dataset.appendCsv) continue;
          const id = nc.dataset.appendCsv; if (seen.has(id)) continue; seen.add(id);
          const g = +(tr.querySelector('[data-stat=games]') || {}).textContent || 0, p = +(tr.querySelector('[data-stat=pts]') || {}).textContent || 0;
          const o = BBREF.agg[id] || (BBREF.agg[id] = [nc.textContent.replace(/\*$/, ''), 0, 0, y, y]); o[1] += g; o[2] += p; o[4] = y;
        }
        BBREF.done.push(y); ok = true;
      } catch (e) { await new Promise(r => setTimeout(r, 15000)) }
    }
    if (!ok) BBREF.err.push(y);
    await new Promise(r => setTimeout(r, 3500));
  }
  window.BBREF_OUT = BBREF.agg; BBREF.finished = true;
})();
