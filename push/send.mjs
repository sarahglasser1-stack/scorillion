// Hourly browser pings (run by .github/workflows/pings.yml). Asks the database who is due right now
// (10 AM their time, not played today, not pinged today), picks each person's line, and sends it.
// Needs two repo secrets: PUSH_KEY (the sender key, its hash is in supabase/push.sql) and VAPID_PRIVATE.
import webpush from "web-push";

const SUPA = "https://erpedzvregwvjrbhsdes.supabase.co";
const ANON = "sb_publishable_eWPAIdDAMwGxU_uIjakQEQ_2nm0jR0R";   // the game's public key (also in site/index.html)
const VAPID_PUBLIC = "BEXIGQoaBOe_AHTX6evdPua_DMbZISUD1XG3N7xcSKYsoBxTKhChT2iLmQvoq9Gec_huFG61SH83Qu7LwkZ6tZU";
const LAUNCH = "2026-12-04";   // game #1

const etDate = (t = new Date()) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(t);
const dayNum = d => Math.round((Date.parse(d + "T12:00:00Z") - Date.parse(LAUNCH + "T12:00:00Z")) / 864e5);
const localDow = (tz, t = new Date()) => {
  try { return new Intl.DateTimeFormat("en-US", { timeZone: tz, weekday: "short" }).format(t); } catch { return ""; }
};

// Sarah's lines (Dec 8, 2026). First one that fits wins.
export function line(sub, today, now = new Date()) {
  const num = dayNum(today) + 1;
  const yesterday = etDate(new Date(Date.parse(today + "T12:00:00Z") - 864e5));
  const away = sub.last_day ? dayNum(today) - dayNum(sub.last_day) : null;   // 1 = played yesterday
  const streak = away === 1 ? sub.streak || 1 : 0;
  if (num === 100) return "game #100. the big one.";
  if ([10, 25, 50, 75, 150, 200, 250, 365].includes(num)) return `game #${num} is here. how well do you know ball?`;
  if ([7, 14, 30, 50, 100, 365].includes(streak)) return `${streak} days straight. don't break it now.`;
  if (streak >= 2) return `keep the ${streak}-day streak alive. today's 7 prompts are up.`;
  if (away === 1 && sub.last_pct >= 75 && sub.last_day === yesterday) return `you beat ${sub.last_pct}% of players yesterday. run it back?`;
  if (away === 1) return "make it two in a row. today's 7 prompts are up.";
  if (away === 2) return "you missed yesterday. new streak starts today.";
  if (away >= 3) return `it's been a minute. game #${num} is up.`;
  const dow = localDow(sub.tz, now);
  if (dow === "Sun") return "football sunday. warm up with today's 7.";
  if (dow === "Mon") return "new week, new prompts.";
  return "today's 7 prompts are up. how well do you know ball?";
}

async function rpc(fn, body) {
  const r = await fetch(`${SUPA}/rest/v1/rpc/${fn}`, {
    method: "POST", headers: { apikey: ANON, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${fn}: ${r.status} ${await r.text()}`);
  const t = await r.text(); return t ? JSON.parse(t) : null;
}

async function main() {
  const key = process.env.PUSH_KEY, priv = process.env.VAPID_PRIVATE;
  if (!key || !priv) { console.log("pings aren't set up yet (PUSH_KEY / VAPID_PRIVATE secrets missing)"); return; }
  webpush.setVapidDetails("https://scorillion.io", VAPID_PUBLIC, priv);
  const today = etDate(), num = dayNum(today) + 1;
  const test = parseInt(process.env.TEST_MINUTES || "0", 10);
  let due;
  try { due = test > 0 ? await rpc("push_test", { k: key, minutes: test }) : await rpc("push_due", { k: key }); }
  catch (e) { if (/PGRST202|404/.test(e.message)) { console.log("pings aren't set up yet (run supabase/push.sql)"); return; } throw e; }
  if (test > 0) console.log(`test run: browsers active in the last ${test} minutes`);
  console.log(`${due.length} due for game #${num}`);
  const gone = [], tally = {};
  let ok = 0, failed = 0;
  for (let i = 0; i < due.length; i += 50) {   // 50 at a time
    await Promise.all(due.slice(i, i + 50).map(async s => {
      const body = line(s, today);
      tally[body.replace(/\d+/g, "#")] = (tally[body.replace(/\d+/g, "#")] || 0) + 1;
      try {
        await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } },
          JSON.stringify({ title: `scorillion #${num}`, body, url: "/?utm_source=ping" }), { TTL: 6 * 3600, urgency: "normal" });
        ok++;
      } catch (e) {
        if (e.statusCode === 404 || e.statusCode === 410) gone.push(s.endpoint); else { failed++; console.log("send failed:", e.statusCode || e.message); }
      }
    }));
  }
  if (gone.length) await rpc("push_gone", { k: key, endpoints: gone });
  console.log(`sent ${ok}, gone ${gone.length}, failed ${failed}`);
  console.log(tally);
}

if (import.meta.url === `file://${process.argv[1]}`) main().catch(e => { console.error(e.message); process.exit(1); });
