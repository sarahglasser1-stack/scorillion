// Copies the game (../site) into www/, the folder the iOS and Android apps ship with.
// The app plays offline from this copy and pulls fresh data from scorillion.io when it can.
import { cpSync, rmSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
const here = p => fileURLToPath(new URL(p, import.meta.url));
rmSync(here("../www"), { recursive: true, force: true });
cpSync(here("../../site"), here("../www"), {
  recursive: true,
  // the web-only bits: the app has its own offline copy, so it skips the service worker
  filter: src => !/[\\/](sw\.js|CNAME)$/.test(src),
});
// AdSense and Ezoic are web-only (no web ads inside the apps): drop their scripts from the app's copy.
for (const f of readdirSync(here("../www")).filter(f => f.endsWith(".html"))) {
  const p = here("../www/" + f);
  writeFileSync(p, readFileSync(p, "utf8").replace(/<!-- Ezoic ads[^]*?<!-- \/Ezoic (head|showAds) -->\n?/g, "").replace(/<script async src="https:\/\/pagead2\.googlesyndication\.com[^>]*><\/script>\n?/g, "")
    // past-game pages (site/games/) are built only for the website by build/seo_pages.js, so the app drops the link
    .replace(/<a href="games\/">(PAST ANSWERS|past answers)<\/a> ?/g, "").replace(/ · <\/small>/g, "</small>")
    // the archive (paid, via Stripe) is website-only, so the app drops links to it (index.html hides the rest itself)
    .replace(/<a href="\.\/#archive">[^<]*<\/a>/g, ""));
}
// safety check: nothing in the app's copy may link to Stripe checkout outside index.html's hidden archive code
for (const f of readdirSync(here("../www")).filter(f => f.endsWith(".html")))
  if (/ezojs|gatekeeperconsent|ezstandalone|ezoicanalytics/.test(readFileSync(here("../www/" + f), "utf8"))) throw new Error(f + " still has Ezoic ad code");
for (const f of readdirSync(here("../www")).filter(f => f.endsWith(".html") && f !== "index.html"))
  if (/buy\.stripe\.com|#archive"/.test(readFileSync(here("../www/" + f), "utf8"))) throw new Error(f + " still links to the paid archive");
console.log("copied site/ -> app/www/");
