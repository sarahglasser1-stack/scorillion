// Supabase Edge Function "stripe-webhook" (Dec 11, built for Sarah; not live until she releases the archive).
// Stripe calls this after a purchase, a renewal, a cancellation or a refund. It checks Stripe's signature first
// (anything unsigned is refused), then records who may play the archive in archive_access / archive_devices.
// Nothing the browser says counts: the purchase is only real once Stripe tells us here.
//
// Deploy with JWT verification OFF (Stripe has no Supabase token; the Stripe signature is the check).
// Secrets (Supabase > Edge Functions > Secrets, set by Sarah, never pasted anywhere else):
//   STRIPE_SECRET_KEY      a RESTRICTED key (read Checkout Sessions, Subscriptions, Customers is enough)
//   STRIPE_WEBHOOK_SECRET  the "whsec_..." signing secret of the webhook endpoint pointing here
// Stripe events to send: checkout.session.completed, customer.subscription.updated,
//   customer.subscription.deleted, charge.refunded
import Stripe from "npm:stripe@17.7.0";
import { createClient } from "npm:@supabase/supabase-js@2";

const stripe = new Stripe(Deno.env.get("STRIPE_SECRET_KEY")!, { httpClient: Stripe.createFetchHttpClient() });
const crypto = Stripe.createSubtleCryptoProvider();
// the project's service key (newer projects list sb_secret_ keys in SUPABASE_SECRET_KEYS), same as the pings function
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ||
  (() => { try { return Object.values(JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}"))[0] as string || ""; } catch { return ""; } })();
const db = createClient(Deno.env.get("SUPABASE_URL")!, SERVICE_KEY, {
  auth: { persistSession: false },
});

const iso = (s?: number | null) => (s ? new Date(s * 1000).toISOString() : null);
// newer Stripe API versions keep the period end on the subscription item, older ones on the subscription
// deno-lint-ignore no-explicit-any
const periodEnd = (sub: any) => sub.items?.data?.[0]?.current_period_end ?? sub.current_period_end ?? null;
const ACTIVE = new Set(["active", "trialing", "past_due"]);   // past_due: Stripe is still retrying the card
// NFL-only / NBA-only archive Payment Links ($1.99 one time each, Sarah Dec 14) -> sport_access, never archive_access.
// Matched by Payment Link id, not by amount (Adaptive Pricing can charge in the buyer's own currency).
const SPORT_LINKS: Record<string, "nfl" | "nba" | "mlb" | "wom"> = {
  "plink_1Umgg0AAgUgWgmbgl8skIp2H": "nfl",
  "plink_1Umgi1AAgUgWgmbgf1rc7nWJ": "nba",
  "plink_1UnllBAAgUgWgmbgAEtcRMZd": "nfl", // $2.99 from Dec 17
  "plink_1UnlkjAAgUgWgmbgLZCUJvd9": "nba", // $2.99 from Dec 17
  "plink_1UnlsdAAgUgWgmbg8w8L2b5u": "mlb", // $2.99 from Dec 17
  "plink_1Uo7JDAAgUgWgmbgxdaAIfQh": "wom", // women's archive $2.99 (Sarah, Dec 18)
};
const linkId = (l: unknown) => (typeof l === "string" ? l : (l as { id?: string } | null)?.id) ?? "";

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("POST only", { status: 405 });
  const sig = req.headers.get("Stripe-Signature");
  const raw = await req.text();
  let event: Stripe.Event;
  try {
    event = await stripe.webhooks.constructEventAsync(raw, sig ?? "", Deno.env.get("STRIPE_WEBHOOK_SECRET")!, undefined, crypto);
  } catch (_e) {
    return new Response("bad signature", { status: 400 });
  }
  // once per event, even when Stripe retries
  const { error: dup } = await db.from("stripe_events").insert({ id: event.id, type: event.type });
  if (dup?.code === "23505") return new Response("already handled", { status: 200 });
  if (dup) return new Response("db error", { status: 500 });   // Stripe retries later

  try {
    await handle(await full(event));
  } catch (e) {
    await db.from("stripe_events").delete().eq("id", event.id);   // let Stripe's retry run it again
    console.error(event.type, e);
    return new Response("error", { status: 500 });
  }
  return new Response("ok", { status: 200 });
});

// Stripe "thin" event destinations send type "v1.<event>" with only a related_object pointer (no data.object).
// Fetch the object from Stripe and hand it on as a normal snapshot event.
// deno-lint-ignore no-explicit-any
async function full(event: any): Promise<Stripe.Event> {
  if (typeof event.type !== "string" || !event.type.startsWith("v1.")) return event;
  const type = event.type.slice(3);
  const id = event.related_object?.id as string | undefined;
  if (!id) throw new Error("thin event without related_object " + event.id);
  // deno-lint-ignore no-explicit-any
  let object: any;
  if (type.startsWith("checkout.session.")) object = await stripe.checkout.sessions.retrieve(id);
  else if (type.startsWith("customer.subscription.")) object = await stripe.subscriptions.retrieve(id);
  else if (type.startsWith("charge.")) object = await stripe.charges.retrieve(id);
  else return { ...event, type } as Stripe.Event;
  return { ...event, type, data: { object } } as Stripe.Event;
}

async function handle(event: Stripe.Event) {
  switch (event.type) {
    case "checkout.session.completed": {
      const s = event.data.object as Stripe.Checkout.Session;
      if (s.payment_status !== "paid" && s.payment_status !== "no_payment_required") return;
      const email = (s.customer_details?.email ?? s.customer_email ?? "").toLowerCase().trim();
      if (!email) throw new Error("no email on session " + s.id);
      const customer = typeof s.customer === "string" ? s.customer : s.customer?.id ?? null;
      const pid = s.client_reference_id ?? "";
      const sport = SPORT_LINKS[linkId(s.payment_link)];
      if (sport) {
        // NFL or NBA archive only: its own table, so the main archive's counts stay as they are
        const { error } = await db.from("sport_access").upsert({ email, sport, stripe_session: s.id }, { onConflict: "email,sport", ignoreDuplicates: true });
        if (error) throw error;
        if (pid.length >= 8 && pid.length <= 64) {
          // a device already linked to another email keeps that link (it may hold the $4.99 unlock or the other sport);
          // that email gets this sport too, so the device that paid sees it right away
          const { data: dev } = await db.from("archive_devices").select("email").eq("player", pid).maybeSingle();
          if (!dev) await db.from("archive_devices").insert({ player: pid, email });
          else if (dev.email !== email) await db.from("sport_access").upsert({ email: dev.email, sport, stripe_session: s.id }, { onConflict: "email,sport", ignoreDuplicates: true });
        }
        const { error: uerr } = await db.auth.admin.createUser({ email, email_confirm: true });
        if (uerr && !/already|exists|registered/i.test(uerr.message)) console.error("createUser", uerr.message);
        return;
      }
      let row: { kind: "once" | "sub"; active_until: string | null };
      if (s.mode === "subscription" && s.subscription) {
        const sub = await stripe.subscriptions.retrieve(typeof s.subscription === "string" ? s.subscription : s.subscription.id);
        row = { kind: "sub", active_until: iso(periodEnd(sub)) };
      } else {
        row = { kind: "once", active_until: null };   // one-time unlock: forever
      }
      // keep a forever unlock if this email already has one
      const { data: had } = await db.from("archive_access").select("kind, active_until").eq("email", email).maybeSingle();
      if (had && had.kind === "once" && had.active_until === null) row = { kind: "once", active_until: null };
      const { error } = await db.from("archive_access").upsert({ email, stripe_customer: customer, ...row, updated_at: new Date().toISOString() });
      if (error) throw error;
      // the device that paid (the page puts its anonymous player id in the Payment Link as client_reference_id)
      if (pid.length >= 8 && pid.length <= 64) await db.from("archive_devices").upsert({ player: pid, email });
      // a login for this email, so a sign-in link can restore the archive on a new device (public sign-ups stay off)
      const { error: uerr } = await db.auth.admin.createUser({ email, email_confirm: true });
      if (uerr && !/already|exists|registered/i.test(uerr.message)) console.error("createUser", uerr.message);
      return;
    }
    case "customer.subscription.updated":
    case "customer.subscription.deleted": {
      const sub = event.data.object as Stripe.Subscription;
      const customer = typeof sub.customer === "string" ? sub.customer : sub.customer.id;
      const until = event.type === "customer.subscription.deleted" || !ACTIVE.has(sub.status)
        ? new Date().toISOString() : iso(periodEnd(sub));
      await db.from("archive_access").update({ active_until: until, updated_at: new Date().toISOString() })
        .eq("stripe_customer", customer).eq("kind", "sub");
      return;
    }
    case "charge.refunded": {
      const c = event.data.object as Stripe.Charge;
      if (!c.refunded) return;   // partial refund: keep access
      // a refunded NFL/NBA archive buy takes away only that sport (never the $4.99 unlock)
      const pi = typeof c.payment_intent === "string" ? c.payment_intent : c.payment_intent?.id;
      if (pi) {
        // if the key can't list sessions, fall through to the old refund handling instead of failing the event
        const ss = await stripe.checkout.sessions.list({ payment_intent: pi, limit: 1 }).catch((e) => { console.error("sessions.list", e); return { data: [] }; });
        const s = ss.data[0];
        const sport = s && SPORT_LINKS[linkId(s.payment_link)];
        if (sport) {
          await db.from("sport_access").delete().eq("stripe_session", s.id);
          return;
        }
      }
      const customer = typeof c.customer === "string" ? c.customer : c.customer?.id ?? null;
      const email = (c.billing_details?.email ?? c.receipt_email ?? "").toLowerCase();
      const q = db.from("archive_access").update({ active_until: new Date().toISOString(), updated_at: new Date().toISOString() });
      if (customer) await q.eq("stripe_customer", customer);
      else if (email) await q.eq("email", email);
      return;
    }
  }
}
