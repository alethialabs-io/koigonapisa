// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Peak memory of the data layer (#137), as one server process uses it. Runs on CI
 * (.github/workflows/web-memory.yml), never on a laptop:
 *   npx jiti bench/memory.ts before   # the old loader: every act parsed and kept, search in memory
 *   npx jiti bench/memory.ts after    # lib/data.ts: light layer, LRU of full acts, search on disk
 * MURTVI_DATA_DIR picks the export, MURTVI_CACHE_DIR the store's cache (cold on the first run,
 * warm on the next). Both modes do the same work: the light lists, ten searches, citation checks,
 * then every act once (as a crawler would). Prints one JSON line; maxRSS is the process's peak,
 * heapAfterGc what stays reachable (run with --expose-gc).
 */

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { Act as ActSchema, Index as IndexSchema, type Act } from "@murtvi/schema";
import { createStore, defaultCacheDir, resolveDataDir } from "../lib/data";
import { checkCitation, type CheckDataset } from "../lib/legal/check";
import { search, searchIndex, type SearchIndex } from "../lib/search";

const QUERIES = ["обжалване", "наказателно постановление", "срок", "съдебно решение", "данъчна ревизия", "обществена поръчка", "глоба", "чл. 78а от ГПК", "медиация", "сигнал"];
const mb = (b: number) => Math.round(b / 2 ** 20);

function work(ds: CheckDataset, idx: SearchIndex, eachAct: (slug: string) => Act | undefined) {
  let n = 0;
  for (const a of ds.acts) n += a.findings.length + a.timeline.length + (a.deliberate?.length ?? 0);
  for (const q of QUERIES) n += search(idx, q).total;
  for (const a of ds.acts.slice(0, 10)) {
    const r = checkCitation(ds, `чл. 1 от ${a.summary.short}`, undefined, ds.index.asOf);
    n += r.type.length;
  }
  for (const a of ds.acts) n += eachAct(a.summary.slug)?.units.length ?? 0;
  return n;
}

const mode = process.argv[2];
const dir = resolveDataDir();
const t0 = performance.now();
let checksum = 0;
let acts = 0;
if (mode === "before") {
  // lib/data.ts as it was: every act parsed with zod and kept; the search index built in memory.
  const index = IndexSchema.parse(JSON.parse(readFileSync(path.join(dir, "index.json"), "utf8")));
  const all: Act[] = [];
  for (const s of index.acts) {
    const file = path.join(dir, "acts", `${s.slug}.json`);
    if (existsSync(file)) all.push(ActSchema.parse(JSON.parse(readFileSync(file, "utf8"))));
  }
  acts = all.length;
  const ds: CheckDataset = { index, acts: all };
  checksum = work(ds, searchIndex(all, index.asOf), (slug) => all.find((a) => a.summary.slug === slug));
} else if (mode === "after") {
  const store = createStore({ dir, cacheDir: defaultCacheDir() });
  acts = store.light.length;
  const ds: CheckDataset = { index: store.index, acts: store.light, act: store.act };
  checksum = work(ds, store.search(), store.act);
  console.error(JSON.stringify(store.stats()));
} else {
  console.error("usage: memory.ts before|after");
  process.exit(2);
}
const usage = process.memoryUsage();
// With --expose-gc: what stays reachable, garbage collected.
(globalThis as { gc?: () => void }).gc?.();
const kept = process.memoryUsage();
console.log(
  JSON.stringify({
    mode,
    acts,
    seconds: Math.round((performance.now() - t0) / 100) / 10,
    maxRssMB: Math.round(process.resourceUsage().maxRSS / 1024),
    rssMB: mb(usage.rss),
    heapUsedMB: mb(usage.heapUsed),
    heapAfterGcMB: mb(kept.heapUsed),
    rssAfterGcMB: mb(kept.rss),
    checksum,
  }),
);
