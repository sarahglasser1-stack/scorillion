// Writes site/data/lineup.json: the 7 prompt ids of every daily game, from launch through tomorrow (no further, so the file is no spoiler).
// The game fetches this file fresh before every daily game and plays exactly these ids (Sarah, Dec 13), so a page
// running old code or a saved copy still gets the right questions.
//
// Pinning (the hard rule): a day that has started (ET), and tomorrow once it is 9 PM ET or later, keeps the ids
// the live site already published, whatever the new code computes. A real emergency change needs Sarah's OK and
// "[lineup-override]" in the commit message (pages.yml passes it as LINEUP_OVERRIDE=1).
//
// Usage (repo root): node build/lineup.js [live-lineup.json]   (pages.yml downloads the live file first)
const http = require('http'), fs = require('fs'), path = require('path'); const { chromium } = require('playwright');
const root = path.join(__dirname, '..', 'site'), AHEAD = 1, CUTOFF_HOUR = 21;
const live = (() => { try { return JSON.parse(fs.readFileSync(process.argv[2] || '', 'utf8')).days || {} } catch (e) { return {} } })();
const override = process.env.LINEUP_OVERRIDE === '1';

function etNow() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' })
    .formatToParts(new Date()).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hour: +p.hour };
}

const srv = http.createServer((q, r) => {
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end() }
  r.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : 'application/json' }); fs.createReadStream(f).pipe(r);
});
srv.listen(0, async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => r.abort());
  await p.goto(`http://127.0.0.1:${srv.address().port}/`);
  const { launch } = await p.evaluate(() => ({ launch: LAUNCH }));
  const now = etNow(), today = Math.round((Date.parse(now.date + 'T00:00:00Z') - Date.parse(launch + 'T00:00:00Z')) / 864e5);
  const last = today + AHEAD;
  // NFL-only / NBA-only games (Sarah, Dec 13): same lock rule, by each game's own day number (0 = SPORT_LAUNCH)
  const liveSports = (() => { try { return JSON.parse(fs.readFileSync(process.argv[2] || '', 'utf8')).sports || {} } catch (e) { return {} } })();
  // one-week rule (Sarah, Dec 16): the main game checks the NFL/NBA days already published
  const computed = await p.evaluate(async ([n, ls]) => { await loadIndex(); LINEUP = { days: {}, sports: ls }; const o = []; for (let d = 0; d <= n; d++) o.push(slateFor(d).map(x => x.id)); return o }, [last, liveSports]);
  // each sport game has its own day 0 (PLAY MLB launched Dec 17, after NFL/NBA)
  const sportInfo = await p.evaluate(() => ({ list: Object.keys(SPORT), off: Object.fromEntries(Object.keys(SPORT).map(sp => [sp, sportOff(sp)])), launch: Object.fromEntries(Object.keys(SPORT).map(sp => [sp, sportLaunch(sp)])) }));
  await b.close();

  const frozenUpTo = now.hour >= CUTOFF_HOUR ? today + 1 : today;
  const days = {}; let held = 0, problems = [];
  for (let d = 0; d <= last; d++) {
    const k = String(d), c = computed[d];
    if (c.length !== 7) problems.push(`day ${d} has ${c.length} prompts`);
    if (d <= frozenUpTo && live[k] && live[k].length === 7) {
      if (live[k].join('|') !== c.join('|')) {
        if (override) console.log(`::warning::lineup-override: day ${d} changes from ${live[k].join(', ')} to ${c.join(', ')}`);
        else { held++; console.log(`::warning::day ${d} is locked (${d <= today ? 'already started' : 'after 9 PM ET'}): keeping the published lineup, not ${c.join(', ')}`) }
      }
      days[k] = override ? c : live[k];
    } else days[k] = c;
  }
  if (problems.length) { console.error('::error::' + problems.join('; ')); process.exit(1) }
  const sports = {}, spIn = {};
  for (const sp of sportInfo.list) {
    const sLast = last - sportInfo.off[sp], sFrozen = frozenUpTo - sportInfo.off[sp], liveDays = (liveSports[sp] && liveSports[sp].days) || {};
    if (sLast < 0) continue;
    const pinned = {};
    for (const [k, ids] of Object.entries(liveDays)) if (+k <= sFrozen && !override && ids.length === 7) pinned[k] = ids;
    spIn[sp] = { sLast, sFrozen, pinned };
  }
  // all sport games in one page, day by day, so each one sees the other's days (one-week rule, Sarah Dec 16)
  const b2 = await chromium.launch(); const p2 = await b2.newPage(); await p2.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => r.abort());
  await p2.goto(`http://127.0.0.1:${srv.address().port}/`);
  const sdAll = await p2.evaluate(async ([spIn, mainDays]) => { await loadIndex(); const pm = {}, o = {};
    for (const sp of Object.keys(spIn)) { pm[sp] = Object.assign({}, spIn[sp].pinned); o[sp] = {} }
    LINEUP = { days: mainDays, sports: Object.fromEntries(Object.keys(pm).map(sp => [sp, { days: pm[sp] }])) };
    const n = Math.max(...Object.values(spIn).map(x => x.sLast));
    for (let k = 0; k <= n; k++) for (const sp of Object.keys(spIn)) { if (k > spIn[sp].sLast) continue;
      const ids = sportSlateFor(sp, k, pm[sp]).map(x => x.id); pm[sp][k] = ids; o[sp][k] = ids }
    return o }, [spIn, days]);
  await b2.close();
  for (const [sp, x] of Object.entries(spIn)) {
    const sd = sdAll[sp];
    for (const [k, ids] of Object.entries(sd)) if (ids.length !== 7) problems.push(`${sp} day ${k} has ${ids.length} prompts`);
    sports[sp] = { launch: sportInfo.launch[sp], locked_through: x.sFrozen, days: sd };
  }
  if (problems.length) { console.error('::error::' + problems.join('; ')); process.exit(1) }
  const out = { v: 1, launch, made: new Date().toISOString(), locked_through: frozenUpTo, days, sports };
  fs.writeFileSync(path.join(root, 'data', 'lineup.json'), JSON.stringify(out)); srv.close();
  console.log(`wrote lineup.json: days 0-${last}, locked through day ${frozenUpTo} (ET ${now.date} ${now.hour}:00), ${held} change(s) held back`);
});
