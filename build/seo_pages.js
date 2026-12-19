// Writes one public page per FINISHED daily game (site/games/<n>.html), a list of them (site/games/index.html),
// and a fresh site/sitemap.xml, so Google has a new page to index every day ("scorillion game #9 answers").
// Sarah, Dec 13: free Google search growth. Never today's or tomorrow's game: only days that ended (ET).
// Each page: the 7 questions, how many right answers, how many played/bricked, the warm-ups (what everybody says)
// and the rarest answers real players landed. The one in a scorillion (100) is NOT shown, so the archive stays worth playing.
//
// Usage (repo root, after build/lineup.js): node build/seo_pages.js
// Reads site/data/lineup.json (if there), site/data/archive.json, and the public box score (rpc dash_public).
const http = require('http'), fs = require('fs'), path = require('path'); const { chromium } = require('playwright');
const root = path.join(__dirname, '..', 'site'), out = path.join(root, 'games'), SITE = 'https://scorillion.io';
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const readJSON = f => { try { return JSON.parse(fs.readFileSync(f, 'utf8')) } catch (e) { return null } };

function etToday() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date()).map(x => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day}`;
}
const longDate = iso => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' }).toLowerCase();
const shortDate = iso => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric' }).toLowerCase();

const srv = http.createServer((q, r) => {
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end() }
  r.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : 'application/json' }); fs.createReadStream(f).pipe(r);
});

srv.listen(0, async () => {
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  const url = (/https:\/\/[a-z0-9]+\.supabase\.co/.exec(html) || [])[0], key = (/sb_publishable_[A-Za-z0-9_-]+/.exec(html) || [])[0];
  let box = { days: [], deep: [] };
  try { const r = await fetch(url + '/rest/v1/rpc/dash_public', { method: 'POST', headers: { apikey: key, 'Content-Type': 'application/json' }, body: '{}' }); if (r.ok) box = await r.json(); else console.log('box score HTTP', r.status) }
  catch (e) { console.log('box score unreachable, pages without play counts') }

  const b = await chromium.launch(); const p = await b.newPage();
  await p.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => r.abort());
  await p.goto(`http://127.0.0.1:${srv.address().port}/`);
  const launch = await p.evaluate(() => LAUNCH), today = etToday();
  const todayNum = Math.round((Date.parse(today + 'T00:00:00Z') - Date.parse(launch + 'T00:00:00Z')) / 864e5) + 1;
  const dateOf = n => new Date(Date.parse(launch + 'T00:00:00Z') + (n - 1) * 864e5).toISOString().slice(0, 10);

  // which 7 prompts each finished game had: the archive file (checked against the guesses log), then the published
  // lineup (0-based days), then the box score's most-played prompt per round, then the game's own rotation
  const arch = (readJSON(path.join(root, 'data', 'archive.json')) || {}).days || {}, lineup = (readJSON(path.join(root, 'data', 'lineup.json')) || {}).days || {};
  const boxDay = {}; for (const d of box.days || []) boxDay[d.day] = d;
  const games = [];
  for (let n = 1; n < todayNum; n++) {
    const day = dateOf(n), bd = boxDay[day]; let ids = null;
    ids = arch[String(n)] || lineup[String(n - 1)] || null;
    // the box score keeps only a day's most-played prompts, so trust it only when every round's top prompt is a real one
    if (!ids && bd && bd.prompts && !bd.live) { const top = []; for (const pr of bd.prompts) if (!top[pr.round] || pr.plays > top[pr.round].plays) top[pr.round] = pr;
      const max = Math.max(...bd.prompts.map(x => x.plays)); if (top.filter(Boolean).length === 7 && top.every(x => x.plays >= max / 5)) ids = top.map(x => x.prompt) }
    games.push({ n, day, ids, players: bd && !bd.live ? bd.players : null, box: bd || null });
  }
  const need = games.filter(g => !g.ids).map(g => g.n - 1);
  const info = await p.evaluate(async ({ games, need }) => {
    await loadIndex(); const all = allPrompts(), byId = {}; for (const x of all) byId[x.id] = x;
    const rot = {}; if (need.length) for (const d of need) rot[d] = slateFor(d).map(x => x.id);
    const res = {};
    for (const g of games) for (const id of g.ids || rot[g.n - 1]) {
      if (res[id]) continue; const pr = byId[id]; if (!pr) { res[id] = null; continue }
      let e = []; try { e = await loadPrompt(pr) } catch (err) {}
      const s = ((pr.kind === 'cat' ? INDEX.cats.find(c => c.id === pr.id) : (INDEX.fams || []).find(f => f.fam === pr.fam)) || {}).s;
      res[id] = { q: pr.q, n: e.length, s, warm: e.filter(x => x.t === 0).map(x => x.n).slice(0, 5) };
    }
    return { res, rot };
  }, { games, need });
  await b.close(); srv.close();

  fs.mkdirSync(out, { recursive: true });
  for (const f of fs.readdirSync(out)) if (/^\d+\.html$/.test(f)) fs.unlinkSync(path.join(out, f));
  const deep = box.deep || [], list = [];
  for (const g of games) {
    const ids = g.ids || info.rot[g.n - 1]; if (!ids) continue;
    const rounds = ids.map((id, i) => {
      const q = info.res[id]; if (!q) return '';
      const bp = g.box && (g.box.prompts || []).find(x => x.prompt === id && x.round === i);
      const rare = deep.filter(x => x.day === g.day && x.prompt === id && x.tier >= 3 && x.tier < 5).sort((a, b) => a.n - b.n || b.tier - a.tier).slice(0, 3);
      const stats = [q.n ? `${q.n.toLocaleString()} right answers` : '', bp ? `${bp.plays.toLocaleString()} played it` : '', bp && bp.brick_pct != null ? `${bp.brick_pct}% bricked` : ''].filter(Boolean).join(' · ');
      return `<section class="round"><div class="rn">prompt ${i + 1}</div><h2>${esc(q.q)}</h2>${stats ? `<p class="dim">${stats}</p>` : ''}` +
        (q.warm.length ? `<p><b>the warm-ups</b> (what everybody says): ${q.warm.map(esc).join(', ')}</p>` : '') +
        (rare.length ? `<p><b>deep cuts players landed</b>: ${rare.map(x => `${esc(x.answer)}${x.n === 1 ? ' (only 1 player)' : ` (${x.n} players)`}`).join(', ')}</p>` : '') + `</section>`;
    }).join('\n');
    const title = `scorillion game #${g.n} answers (${shortDate(g.day)})`;
    const desc = `all 7 prompts from scorillion game #${g.n}, the free daily sports trivia game: the warm-ups everybody said and the deep cuts real fans landed. play it free in the archive.`;
    fs.writeFileSync(path.join(out, `${g.n}.html`), page({ title, desc, canon: `${SITE}/games/${g.n}.html`, body:
      `<h1>game #${g.n} answers</h1><p class="dim">${longDate(g.day)}${g.players ? ` · ${g.players.toLocaleString()} players` : ''}</p>
<p>every prompt had hundreds of right answers. here's what everybody said, and the deep cuts that sent people into orbit. the 🐐 one in a scorillion for each one is still out there.</p>
${rounds}
<p class="cta"><a class="btn" href="../#archive">▲ PLAY GAME #${g.n} IN THE ARCHIVE</a> <a class="btn alt" href="../">▲ PLAY TODAY'S GAME</a></p>
<p class="nav">${g.n > 1 ? `<a href="${g.n - 1}.html">◄ game #${g.n - 1}</a>` : ''} <a href="./">every game</a> ${g.n + 1 < todayNum ? `<a href="${g.n + 1}.html">game #${g.n + 1} ►</a>` : ''}</p>` }));
    list.push(`<li><a href="${g.n}.html">game #${g.n}</a> <span class="dim">· ${shortDate(g.day)}</span></li>`);
  }
  fs.writeFileSync(path.join(out, 'index.html'), page({ title: 'every scorillion game · past daily sports trivia answers', canon: `${SITE}/games/`,
    desc: 'every past scorillion game: 7 sports trivia prompts a day across the nfl, nba, college football, mlb and more, with the warm-ups and the deep cuts players found.',
    body: `<h1>every game</h1><p>scorillion is a free daily sports trivia game. 7 prompts a day, 25 seconds each, and the rarer your answer, the higher you climb. here's every past game.</p><ul class="games">${list.reverse().join('')}</ul><p class="cta"><a class="btn" href="../">▲ PLAY TODAY'S GAME</a></p>` }));

  // topic hubs (Sarah, Dec 18): one evergreen page per sport listing every past question with its answer count, how many
  // played/bricked, the warm-ups and a link to its game page. No full answer lists and never the 100 (archive stays worth playing).
  const HUBS = [['football', 'football trivia questions', 'nfl and college football'], ['basketball', 'basketball trivia questions', 'nba, wnba and college basketball'],
    ['baseball', 'baseball trivia questions', 'mlb'], ['hockey', 'hockey trivia questions', 'nhl'], ['soccer', 'soccer trivia questions', 'soccer'],
    ['olympics', 'olympics trivia questions', 'the olympics'], ['more', 'more sports trivia questions', 'golf, tennis, racing and mixed sports']];
  const hubOf = s => HUBS.some(h => h[0] === s) ? s : 'more', hubRows = {}, tdir = path.join(root, 'trivia');
  for (const g of games) { const ids = g.ids || info.rot[g.n - 1]; if (!ids) continue;
    ids.forEach((id, i) => { const q = info.res[id]; if (!q) return; const bp = g.box && (g.box.prompts || []).find(x => x.prompt === id && x.round === i);
      (hubRows[hubOf(q.s)] = hubRows[hubOf(q.s)] || []).push({ g, q, bp }) }) }
  fs.mkdirSync(tdir, { recursive: true }); for (const f of fs.readdirSync(tdir)) if (f.endsWith('.html')) fs.unlinkSync(path.join(tdir, f));
  const hubLinks = [];
  for (const [slug, title, what] of HUBS) {
    const rows = (hubRows[slug] || []).slice().reverse(); if (!rows.length) continue;
    hubLinks.push(`<li><a href="${slug}.html">${title}</a> <span class="dim">· ${rows.length} questions</span></li>`);
    const items = rows.map(({ g, q, bp }) => `<section class="round"><div class="rn">game #${g.n} · ${shortDate(g.day)}</div><h2>${esc(q.q)}</h2>` +
      `<p class="dim">${[q.n ? `${q.n.toLocaleString()} right answers` : '', bp ? `${bp.plays.toLocaleString()} played it` : '', bp && bp.brick_pct != null ? `${bp.brick_pct}% bricked` : ''].filter(Boolean).join(' · ')}</p>` +
      (q.warm.length ? `<p><b>the warm-ups</b>: ${q.warm.slice(0, 3).map(esc).join(', ')}</p>` : '') + `<p><a href="../games/${g.n}.html">see game #${g.n} ►</a></p></section>`).join('\n');
    fs.writeFileSync(path.join(tdir, `${slug}.html`), page({ title: `${title} · scorillion`, canon: `${SITE}/trivia/${slug}.html`,
      desc: `${rows.length} ${what} trivia questions from scorillion, the free daily sports trivia game: how many right answers each had, how many fans bricked, and what everybody said.`,
      body: `<h1>${title}</h1><p>every ${what} question scorillion has asked so far. each one has hundreds of right answers, and the rarer yours, the higher you climb. newest first.</p>
${items}
<p class="cta"><a class="btn" href="../">▲ PLAY TODAY'S GAME</a> <a class="btn alt" href="../#archive">▲ PLAY PAST GAMES</a></p>
<p class="nav"><a href="./">every topic</a> <a href="../games/">every game</a></p>` }).replace(/href="\.\/">past answers/, 'href="../games/">past answers'));
  }
  fs.writeFileSync(path.join(tdir, 'index.html'), page({ title: 'sports trivia questions by sport · scorillion', canon: `${SITE}/trivia/`,
    desc: 'every scorillion sports trivia question, by sport: nfl, college football, nba, wnba, mlb, nhl, soccer, olympics and more.',
    body: `<h1>sports trivia questions</h1><p>scorillion is a free daily sports trivia game. 7 questions a day. here's every question so far, by sport.</p><ul class="games">${hubLinks.join('')}</ul><p class="cta"><a class="btn" href="../">▲ PLAY TODAY'S GAME</a></p>` }).replace(/href="\.\/">past answers/, 'href="../games/">past answers'));

  const urls = [['/', 'daily'], ['/games/', 'daily'], ['/trivia/', 'daily']].concat(HUBS.filter(h => hubRows[h[0]]).map(h => [`/trivia/${h[0]}.html`, 'daily'])).concat([
 ['/about.html'], ['/faq.html'], ['/box.html', 'daily'], ['/contact.html'], ['/privacy.html']])
    .concat(games.map(g => [`/games/${g.n}.html`, null, g.day]));
  fs.writeFileSync(path.join(root, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
    urls.map(([u, cf, lm]) => `  <url><loc>${SITE}${u}</loc>${lm ? `<lastmod>${lm}</lastmod>` : ''}${cf ? `<changefreq>${cf}</changefreq>` : ''}</url>`).join('\n') + `\n</urlset>\n`);
  console.log(`wrote ${hubLinks.length} topic hubs, ${list.length} game pages (games 1-${todayNum - 1}; today is #${todayNum}, never published) + sitemap`);
});

function page({ title, desc, canon, body }) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<!-- Ezoic ads (from Kyle at Ezoic, Dec 15; live on scorillion.io from Dec 16). Privacy (consent) script must stay first, then the header script. The app build strips this block (app/scripts/copy-web.mjs). -->
<script data-cfasync="false" src="https://cmp.gatekeeperconsent.com/min.js"></script>
<script data-cfasync="false" src="https://the.gatekeeperconsent.com/cmp.min.js"></script>
<script async src="//www.ezojs.com/ezoic/sa.min.js"></script>
<script>
    window.ezstandalone = window.ezstandalone || {};
    ezstandalone.cmd = ezstandalone.cmd || [];
</script>
<script src="//ezoicanalytics.com/analytics.js"></script>
<!-- /Ezoic head -->
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#060a16">
<script>if(location.hostname==="scorillion.io"||location.hostname==="www.scorillion.io"){var s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtag/js?id=G-YKTSP0E1SE";document.head.appendChild(s);window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};gtag("js",new Date());gtag("config","G-YKTSP0E1SE",{allow_google_signals:false,allow_ad_personalization_signals:false})}</script>
<meta name="google-adsense-account" content="ca-pub-2286962100888578">
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2286962100888578" crossorigin="anonymous"></script>
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${canon}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:image" content="${SITE}/og.png"><meta property="og:url" content="${canon}">
<link rel="icon" href="../icon-192.png">
<link rel="stylesheet" href="../pages.css">
<style>.round{border-top:1px solid #1c2540;padding:14px 0 4px}.round h2{margin:2px 0 6px;font-size:19px;text-transform:none;letter-spacing:0}.rn{font-size:12px;letter-spacing:.14em;color:#7be0fb;text-transform:uppercase}
.cta{margin:26px 0 10px;display:flex;flex-wrap:wrap;gap:10px}.btn{display:inline-block;padding:12px 16px;border-radius:10px;background:#f8d377;color:#060a16!important;font-weight:700;text-decoration:none;letter-spacing:.06em}.btn.alt{background:#1c2540;color:#fff!important}
.nav{display:flex;gap:16px;justify-content:space-between}.games{list-style:none;padding:0}.games li{padding:8px 0;border-top:1px solid #1c2540}</style>
</head>
<body>
<header class="top"><a class="logo" href="../">SCORILLION</a><a class="play" href="../">▲ PLAY</a></header>
<main>
${body}
</main>
<footer class="foot"><a href="./">past answers</a> <a href="../trivia/">by sport</a> <a href="../about.html">about</a> <a href="../faq.html">faq</a> <a href="../privacy.html">privacy</a> <a href="../contact.html">contact</a><small>© 2026 scorillion · not affiliated with any league, team or player</small></footer>
<!-- Ezoic ads (from Kyle, Dec 15): show the ads -->
<script>
  ezstandalone.cmd.push(function () {
    ezstandalone.showAds();
  });
</script>
<!-- /Ezoic showAds -->
</body>
</html>
`;
}
