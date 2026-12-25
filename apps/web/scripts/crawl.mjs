// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Link check: walk the site from its main pages, follow internal links, and report every internal
 * link that does not end in 200, with a page that links to it. Provisions are sampled (a few per
 * act) and query variants of one path are capped, so a walk takes minutes, not the 290 000 pages.
 *
 *   node scripts/crawl.mjs http://localhost:3020            # CI, against a production build
 *   CONC=1 DELAY=500 node scripts/crawl.mjs https://…        # the live site, gently
 *
 * MAX (pages to fetch, default 3000), CONC (parallel requests, default 6), DELAY (ms after each
 * request, per worker, default 0), LIMIT (requests in all, default none), TIME (seconds, default none). Exits 1 if a link is broken. Prints Markdown.
 */

const site = (process.argv[2] ?? "http://localhost:3020").replace(/\/$/, "");
const MAX = Number(process.env.MAX ?? 3000);
const CONC = Number(process.env.CONC ?? 6);
const DELAY = Number(process.env.DELAY ?? 0);
/** Stop after this many requests in all (for a gentle pass over the live site). */
const LIMIT = Number(process.env.LIMIT ?? Infinity);
/** And after this many seconds. */
const DEADLINE = Date.now() + Number(process.env.TIME ?? Infinity) * 1000;
const done = () => fetched >= LIMIT || Date.now() > DEADLINE;
const UNITS_PER_ACT = 4;
const VARIANTS_PER_PATH = 4;

const SEEDS = ["/", "/aktove", "/komisii", "/pokritie", "/pokritie?izgled=znamenateli", "/pokritie?izgled=umishleni", "/metodologia", "/danni", "/popravki", "/proveri", "/proveri/np", "/tarsene?q=%D1%81%D1%80%D0%BE%D0%BA", "/za-proekta", "/pregled", "/vklyuchete-se", "/prinos", "/podkrepa", "/robots.txt", "/sitemap.xml", "/feed.xml", "/llms.txt"];

/** url → { status, location?, from } */
const seen = new Map();
const queue = [];
const perPath = new Map();
const perActUnits = new Map();
let fetched = 0;

function normal(href, base) {
  let u;
  try {
    u = new URL(href.replace(/&amp;/g, "&"), base);
  } catch {
    return undefined;
  }
  if (u.origin !== new URL(site).origin) return undefined;
  if (/^\/(_next|api\/support)\//.test(u.pathname) || u.pathname === "/mcp") return undefined; // /mcp answers POST only
  u.hash = "";
  return u.pathname + u.search;
}

/** Whether a found link is also walked (its own links followed), not only checked. */
function walkable(path) {
  const [p, q] = path.split("?");
  if (/\.(xml|txt|json|md|png|svg|ico|woff2?)$/.test(p)) return false;
  if (/opengraph-image|twitter-image/.test(p)) return false;
  const unit = /^\/akt\/([^/]+)\/(?!tekst|izmenenia)[^?]+/.exec(p);
  if (unit) {
    const n = perActUnits.get(unit[1]) ?? 0;
    if (n >= UNITS_PER_ACT) return false;
    perActUnits.set(unit[1], n + 1);
  }
  if (q) {
    const n = perPath.get(p) ?? 0;
    if (n >= VARIANTS_PER_PATH) return false;
    perPath.set(p, n + 1);
  }
  return true;
}

function add(path, from, walk) {
  if (seen.has(path)) return;
  seen.set(path, { from, walk });
  queue.push(path);
}

async function visit(path) {
  const entry = seen.get(path);
  const walk = entry.walk && fetched < MAX;
  let res;
  try {
    res = await fetch(site + path, { method: walk ? "GET" : "HEAD", redirect: "manual", headers: { "User-Agent": "koigonapisa-linkcheck" } });
  } catch (e) {
    entry.status = 0;
    entry.error = String(e);
    return;
  }
  fetched++;
  entry.status = res.status;
  if (res.status >= 300 && res.status < 400) {
    const loc = res.headers.get("location");
    entry.location = loc ?? undefined;
    const next = loc ? normal(loc, site + path) : undefined;
    if (next) add(next, path, walkable(next));
    await res.body?.cancel();
    return;
  }
  // Some handlers answer HEAD with 405; ask again with GET.
  if (res.status === 405 && !walk) {
    const again = await fetch(site + path, { headers: { "User-Agent": "koigonapisa-linkcheck" } });
    entry.status = again.status;
    await again.body?.cancel();
    return;
  }
  if (!walk || !(res.headers.get("content-type") ?? "").includes("text/html")) {
    await res.body?.cancel();
    return;
  }
  const html = await res.text();
  for (const m of html.matchAll(/\s(?:href|src)="([^"]+)"/g)) {
    const next = normal(m[1], site + path);
    if (next) add(next, path, walkable(next));
  }
}

async function worker() {
  for (;;) {
    if (done()) return;
    const path = queue.shift();
    if (path === undefined) return;
    await visit(path);
    if (DELAY) await new Promise((r) => setTimeout(r, DELAY));
  }
}

for (const s of SEEDS) add(s, "(seed)", true);
// Workers end when the queue is momentarily empty; restart them until it stays empty.
while (queue.length && !done()) await Promise.all(Array.from({ length: CONC }, worker));

const broken = [...seen].filter(([, e]) => e.status !== undefined && (e.status === 0 || e.status >= 400));
const redirected = [...seen].filter(([, e]) => e.status >= 300 && e.status < 400 && e.from !== "(seed)");
console.log(`### Link check: ${site}\n`);
console.log(`${seen.size} links found, ${fetched} requests${queue.length ? ` (stopped with ${queue.length} unchecked)` : ""}; ${broken.length} broken, ${redirected.length} internal links that redirect.\n`);
if (broken.length) {
  console.log("| status | link | linked from |\n|---|---|---|");
  for (const [p, e] of broken) console.log(`| ${e.status || e.error} | \`${p}\` | \`${e.from}\` |`);
  console.log();
}
if (redirected.length) {
  console.log("| status | link | to | linked from |\n|---|---|---|---|");
  for (const [p, e] of redirected.slice(0, 100)) console.log(`| ${e.status} | \`${p}\` | \`${e.location}\` | \`${e.from}\` |`);
}
process.exit(broken.length ? 1 : 0);
