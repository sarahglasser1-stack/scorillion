// deno run test.ts  -> prints sample lines
(globalThis as { PINGS_TEST?: boolean }).PINGS_TEST = true;
const { line, extraLine } = await import("./index.ts");
const T = "2026-12-09";
for (const c of [{ last_day: "2026-12-08", streak: 4, last_pct: 97 }, { last_day: "2026-12-08", streak: 1, last_pct: 97 },
  { last_day: "2026-12-08", streak: 1, last_pct: 80 }, { last_day: "2026-12-08", streak: 1, last_pct: 40 },
  { last_day: "2026-12-07", streak: 3 }, { last_day: "2026-12-01", streak: 3 }, {}]) console.log(line(c, T));
console.log(line({}, "2026-12-13"), "|", line({}, "2027-02-14"), "|", line({}, "2027-03-13"));
for (const x of [{ kind: "saver", streak: 5 }, { kind: "gem", gems: 0, players: 9 }, { kind: "gem", gems: 3, players: 900 }, { kind: "gem", gems: 3000, players: 9000 }]) console.log(extraLine(x));
