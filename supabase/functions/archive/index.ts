// Supabase Edge Function "archive" (Dec 11, built for Sarah; not live until she releases the archive).
// The ONLY thing that decides whether someone can play the paid archive. The page sends its anonymous player id
// (and, right after a sign-in link, the sign-in token); this checks the tables that only the Stripe webhook writes
// and answers with the games this player may open. The page never keeps a "paid" flag of its own.
//
// POST {"pid": "<player id>", "token": "<access token from a sign-in link, optional>", "pass": "<friends link code, optional>"}
//   -> {"paid": true,  "who": "sa•••@gmail.com", "days": [{"num": 6, "day": "2026-12-09", "ids": [...7 prompt ids]}, ...]}
//   -> {"paid": false, "days": [<the free games only>]}
//   "sports": ["nfl", "nba", "mlb", "wom"] = the NFL-only / NBA-only archives this player may open ($1.99 each, or both with the $4.99 unlock).
//   A sport-only buyer gets paid:false (main archive still locked) with their sports listed.
// Deploy with JWT verification OFF (players call it with the public key; it checks sign-in tokens itself).
// Secrets it uses: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (Supabase sets both for every function).
import { createClient } from "npm:@supabase/supabase-js@2";

const FREE_LATEST = 0;        // no free past games: every archive game needs the unlock (Sarah, Dec 11)
const MAX_DEVICES = 10;       // devices one purchase can unlock (stops one email being passed around a group chat)
const ORIGINS = ["https://scorillion.io", "https://www.scorillion.io"];

// the project's service key (newer projects list sb_secret_ keys in SUPABASE_SECRET_KEYS), same as the pings function
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ||
  (() => { try { return Object.values(JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}"))[0] as string || ""; } catch { return ""; } })();
const db = createClient(Deno.env.get("SUPABASE_URL")!, SERVICE_KEY, {
  auth: { persistSession: false },
});

const cors = (origin: string | null) => ({
  "Access-Control-Allow-Origin": origin && (ORIGINS.includes(origin) || origin.startsWith("capacitor://") || origin === "http://localhost") ? origin : ORIGINS[0],
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Vary": "Origin",
});
const json = (body: unknown, origin: string | null, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors(origin), "Content-Type": "application/json" } });

export const mask = (e: string) => { const [u, d] = e.split("@"); return (u.length <= 2 ? u[0] : u.slice(0, 2)) + "•••@" + d; };
const live = (row: { active_until: string | null } | null) => !!row && (row.active_until === null || Date.parse(row.active_until) > Date.now());
const todayET = () => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date());

Deno.serve(async (req) => {
  const origin = req.headers.get("Origin");
  if (req.method === "OPTIONS") return new Response(null, { headers: cors(origin) });
  if (req.method !== "POST") return json({ error: "POST only" }, origin, 405);
  let body: { pid?: unknown; token?: unknown; pass?: unknown };
  try { body = await req.json(); } catch { return json({ error: "bad json" }, origin, 400); }
  const pid = typeof body.pid === "string" ? body.pid : "";
  if (pid.length < 8 || pid.length > 64) return json({ error: "bad pid" }, origin, 400);

  // 1. a sign-in link was just used on this device: link it to that email's purchase
  // sports = the NFL / NBA archives this player may open: both with the $4.99 unlock, else their $1.99 buys (Sarah, Dec 14)
  let email: string | null = null;
  let sub = false;   // a monthly/trial subscriber (the page then shows MANAGE SUBSCRIPTION)
  let paid = false;
  let sports: string[] = [];
  const access = async (e: string) => {
    const { data: acc } = await db.from("archive_access").select("email, active_until, kind").eq("email", e).maybeSingle();
    const main = live(acc);
    const { data: sp } = main ? { data: [] } : await db.from("sport_access").select("sport").eq("email", e);
    return { main, sub: main && acc!.kind === "sub", sports: main ? ["nfl", "nba", "mlb", "wom"] : (sp ?? []).map((r: { sport: string }) => r.sport).sort() };
  };
  if (typeof body.token === "string" && body.token.length > 20 && body.token.length < 4000) {
    const { data } = await db.auth.getUser(body.token);
    const e = data?.user?.email?.toLowerCase();
    if (e) {
      const a = await access(e);
      if (a.main || a.sports.length) {
        const { count } = await db.from("archive_devices").select("player", { count: "exact", head: true }).eq("email", e);
        const { data: mine } = await db.from("archive_devices").select("email").eq("player", pid).maybeSingle();
        const had = mine && mine.email !== e ? await access(mine.email) : null;
        if (had?.main && !a.main) {
          // this device already holds the $4.99 unlock through another email: keep that (it covers NFL and NBA too)
          email = mine!.email; paid = true; sub = had.sub; sports = had.sports;
        } else if (mine?.email === e || (count ?? 0) < MAX_DEVICES) {
          await db.from("archive_devices").upsert({ player: pid, email: e });
          email = e; paid = a.main; sub = a.sub; sports = a.sports;
        } else return json({ paid: false, sports: [], why: "devices", days: await freeDays() }, origin);
      } else return json({ paid: false, sports: [], why: "not_paid", days: await freeDays() }, origin);
    }
  }

  // 2. is this device unlocked? (device -> email -> purchase still active)
  if (!email) {
    const { data: dev } = await db.from("archive_devices").select("email").eq("player", pid).maybeSingle();
    if (dev) {
      const a = await access(dev.email);
      if (a.main || a.sports.length) { email = dev.email; paid = a.main; sub = a.sub; sports = a.sports; }
    }
  }
  // 3. private friends link (Sarah, Dec 15, supabase/friends_pass.sql): ?pass=<code> unlocks everything on this device.
  // Never written to archive_access / sport_access, so it stays out of sales counts. Turning the code off ends it everywhere.
  if (!email) {
    if (typeof body.pass === "string" && body.pass.length >= 6 && body.pass.length <= 64) {
      const { data: p } = await db.from("archive_passes").select("code").eq("code", body.pass).eq("active", true).maybeSingle();
      if (p) await db.from("archive_pass_devices").upsert({ player: pid, code: p.code });
    }
    const { data: pd } = await db.from("archive_pass_devices").select("code").eq("player", pid).maybeSingle();
    if (pd) {
      const { data: p } = await db.from("archive_passes").select("active").eq("code", pd.code).maybeSingle();
      if (p?.active) {
        await db.from("archive_pass_devices").update({ last_seen: new Date().toISOString() }).eq("player", pid);
        return json({ paid: true, sports: ["nfl", "nba", "mlb", "wom"], who: "FRIENDS PASS", pass: true, days: await allDays() }, origin);
      }
    }
  }
  if (!email) return json({ paid: false, sports: [], days: await freeDays() }, origin);
  if (!paid) return json({ paid: false, sports, who: mask(email), days: await freeDays() }, origin);
  return json({ paid: true, sports, who: mask(email), sub, days: await allDays() }, origin);
});

// past games only (never today's), newest first
async function allDays() {
  const { data } = await db.from("archive_days").select("num, day, ids").lt("day", todayET()).order("num", { ascending: false });
  return data ?? [];
}
async function freeDays() { return (await allDays()).slice(0, FREE_LATEST); }
