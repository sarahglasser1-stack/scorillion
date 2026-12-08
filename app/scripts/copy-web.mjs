// Copies the game (../site) into www/, the folder the iOS and Android apps ship with.
// The app plays offline from this copy and pulls fresh data from scorillion.io when it can.
import { cpSync, rmSync } from "node:fs";
import { fileURLToPath } from "node:url";
const here = p => fileURLToPath(new URL(p, import.meta.url));
rmSync(here("../www"), { recursive: true, force: true });
cpSync(here("../../site"), here("../www"), {
  recursive: true,
  // the web-only bits: the app has its own offline copy, so it skips the service worker
  filter: src => !/[\\/](sw\.js|CNAME)$/.test(src),
});
console.log("copied site/ -> app/www/");
