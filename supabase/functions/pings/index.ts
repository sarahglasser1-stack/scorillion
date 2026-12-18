// Browser pings for scorillion.io (Sarah OK'd Dec 8, 2026). Supabase Edge Function "pings", called every hour
// by pg_cron (supabase/push.sql). Sends the 10 AM ping, plus at most one 3 PM gem alert / 8 PM streak saver,
// only to people who haven't played today. Everything it needs is already inside Supabase: it reads the
// sign-ups with the project's own service key, and makes its own push keys on the first run (nobody handles them).
// POST {"test_endpoint": "<a browser's push address>"} sends that browser its 10 AM line right now, if it
// turned pings on in the last hour.
import webpush from "npm:web-push@3.6.7";

// ---------- what each ping says (Sarah's lines, Dec 8, 2026); first one that fits wins ----------
export const LAUNCH = "2026-12-04";   // game #1
export const RECAP_URL = "";          // set when the 100-day recap is out: game #101's ping mentions it

// Big sports days (dates checked Dec 8, 2026). Replaces the 10 AM line for everyone.
export const BIG_DAYS: Record<string, string> = {
  "2026-12-25": "christmas hoops day. warm up with today's 7.",
  "2027-01-25": "national title night. how well do you know college ball?",   // CFP final, Las Vegas
  "2027-02-14": "super bowl sunday. warm up with today's 7.",                  // Super Bowl LXI, SoFi
  "2027-03-14": "selection sunday. today's 7 before the bracket drops.",
  "2027-03-18": "march madness is here. 7 questions before tip-off.",           // first round, day 1
  "2027-03-19": "march madness day 2. 7 questions before tip-off.",
  "2027-04-05": "title game tonight. how well do you know ball?",              // men's final, Detroit
};

export const etDate = (t = new Date()) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(t);
export const dayNum = (d: string) => Math.round((Date.parse(d + "T12:00:00Z") - Date.parse(LAUNCH + "T12:00:00Z")) / 864e5);
const localDow = (tz: string, t: Date) => {
  try { return new Intl.DateTimeFormat("en-US", { timeZone: tz, weekday: "short" }).format(t); } catch { return ""; }
};

export type Sub = { streak?: number; last_day?: string | null; last_pct?: number | null; tz?: string };

// 10 AM
export function line(sub: Sub, today: string, now = new Date()): string {
  const num = dayNum(today) + 1;
  const away = sub.last_day ? dayNum(today) - dayNum(sub.last_day) : null;   // 1 = played yesterday
  const streak = away === 1 ? sub.streak || 1 : 0;
  const pct = away === 1 && sub.last_pct != null ? sub.last_pct : null;
  const top = pct == null ? null : Math.max(1, 100 - pct);
  if (num === 100) return "100 days of scorillion is here. game #100 is up.";
  if (num === 101 && RECAP_URL) return "the 100-day recap is out. plus game #101.";
  if (BIG_DAYS[today]) return BIG_DAYS[today];
  if ([10, 25, 50, 75, 150, 200, 250, 365].includes(num)) return `game #${num} is here. how well do you know ball?`;
  if ([7, 14, 30, 50, 100, 365].includes(streak)) return `${streak} days straight. don't break it now.`;
  if (streak >= 2) return `keep the ${streak}-day streak alive. today's 7 questions are up.`;
  if (top != null && top <= 10) return `you finished top ${top}% yesterday. run it back?`;
  if (pct != null && pct >= 75) return `you beat ${pct}% of players yesterday. run it back?`;
  if (away === 1) return "make it two in a row. today's 7 questions are up.";
  if (away === 2) return "you missed yesterday. new streak starts today.";
  if (away != null && away >= 3) return `it's been a minute. game #${num} is up.`;
  const dow = localDow(sub.tz || "America/New_York", now);
  if (dow === "Sun") return "football sunday. warm up with today's 7.";
  if (dow === "Mon") return "new week, new prompts.";
  return "today's 7 questions are up. how well do you know ball?";
}

// the one extra ping: 3 PM gem alert or 8 PM streak saver (only if you haven't played today)
export function extraLine(x: { kind: string; streak?: number; gems?: number; players?: number }): string {
  if (x.kind === "saver") return `your ${x.streak}-day streak is on the line tonight. 7 questions, 3 minutes.`;
  const g = x.gems || 0, n = x.players || 0;
  if (g === 0) return "nobody has found today's one in a scorillion yet. can you?";
  if (g === 1) return "only 1 person has found today's one in a scorillion. can you?";
  if (n && g / n <= 0.1) return `only ${g.toLocaleString("en-US")} people found today's one in a scorillion. can you?`;
  return `${g.toLocaleString("en-US")} people found today's one in a scorillion. can you?`;
}

// ---------- sending ----------
const URL_ = Deno.env.get("SUPABASE_URL") || "";
// the project's own service key, which Supabase gives every function (newer projects also list sb_secret_ keys)
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ||
  (() => { try { return Object.values(JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}"))[0] as string || ""; } catch { return ""; } })();
const H: Record<string, string> = { apikey: KEY, "Content-Type": "application/json" };
if (!KEY.startsWith("sb_")) H.Authorization = `Bearer ${KEY}`;

async function rpc(fn: string, body: unknown = {}) {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: H, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${fn}: ${r.status} ${await r.text()}`);
  const t = await r.text(); return t ? JSON.parse(t) : null;
}

async function keys(): Promise<{ pub: string; priv: string }> {
  let k = await rpc("push_vapid");
  if (!k) { const v = webpush.generateVAPIDKeys(); await rpc("push_vapid_init", { pub: v.publicKey, priv: v.privateKey }); k = await rpc("push_vapid"); }
  return k;
}

if (!(globalThis as { PINGS_TEST?: boolean }).PINGS_TEST) Deno.serve(async req => {
  try {
    const body = await req.json().catch(() => ({}));
    const k = await keys();
    webpush.setVapidDetails("https://scorillion.io", k.pub, k.priv);
    const today = etDate(), num = dayNum(today) + 1;
    type P = { endpoint: string; p256dh: string; auth: string; body: string };
    const out: P[] = [];
    if (body.test_endpoint) {
      for (const s of (await rpc("push_test", { ep: String(body.test_endpoint) })) || []) out.push({ ...s, body: line(s, today) });
    } else {
      for (const s of (await rpc("push_due")) || []) out.push({ ...s, body: line(s, today) });
      for (const x of (await rpc("push_extra")) || []) out.push({ ...x, body: extraLine(x) });
    }
    const gone: string[] = [], tally: Record<string, number> = {};
    let sent = 0, failed = 0;
    for (let i = 0; i < out.length; i += 50) {
      await Promise.all(out.slice(i, i + 50).map(async p => {
        const t = p.body.replace(/\d[\d,]*/g, "#"); tally[t] = (tally[t] || 0) + 1;
        try {
          await webpush.sendNotification({ endpoint: p.endpoint, keys: { p256dh: p.p256dh, auth: p.auth } },
            JSON.stringify({ title: `scorillion #${num}`, body: p.body, url: "/?utm_source=ping" }), { TTL: 6 * 3600 });
          sent++;
        } catch (e) {
          const c = (e as { statusCode?: number }).statusCode;
          if (c === 404 || c === 410) gone.push(p.endpoint); else { failed++; console.log("send failed", c); }
        }
      }));
    }
    if (gone.length) await rpc("push_gone", { endpoints: gone });
    const res = { game: num, sent, gone: gone.length, failed, tally };
    console.log(JSON.stringify(res));
    return Response.json(res);
  } catch (e) {
    console.log("pings error", String(e));
    return Response.json({ error: String(e) }, { status: 500 });
  }
});
