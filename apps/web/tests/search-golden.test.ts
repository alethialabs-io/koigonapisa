// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The search golden set (tests/fixtures/search-golden.json, docs/SEARCH.md) on the certified export:
 * abbreviations, citations, typos, transliteration, nicknames and full text, each with what must
 * come first; and the warm-path latency. Skipped on the demo data. In CI (web.yml) the export is
 * the certified one, so this is the quality bar of every change to the engine.
 */

import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { getIndex, getSearchIndex, searchEverything } from "@/lib/data";
import { forgetResults } from "@/lib/search";
import type { EngineResult } from "@/lib/search-engine";

interface Case {
  kind: string;
  q: string;
  mode?: "instant";
  jump?: string;
  jumpAct?: string;
  near?: boolean;
  act?: string;
  hit?: string;
  in?: number;
  top?: string;
  within?: string;
  suggestion?: string;
  none?: boolean;
}

const golden = JSON.parse(readFileSync(path.join(import.meta.dirname, "fixtures/search-golden.json"), "utf8")) as { cases: Case[] };
const real = !getIndex().demo;
const have = new Set(getSearchIndex().acts.map((a) => a.slug));
const needs = (c: Case) => [c.jump?.split("/")[0], c.jumpAct, c.act, c.hit, c.within].filter((x): x is string => !!x);

/** Why a case fails, or null when it passes. */
function check(c: Case, r: EngineResult): string | null {
  if (c.jump) {
    if (!r.jump) return "no jump";
    if (`${r.jump.act}/${r.jump.slug}` !== c.jump) return `jump ${r.jump.act}/${r.jump.slug}`;
    if (!r.jump.exact && !c.near) return "jump not exact";
  }
  if (c.jumpAct && r.jump?.act !== c.jumpAct) return `jump act ${r.jump?.act}`;
  if (c.act && r.acts[0]?.slug !== c.act) return `first act ${r.acts[0]?.slug ?? "none"} (${r.acts.map((a) => a.slug).join(", ")})`;
  if (c.hit && !r.hits.slice(0, c.in ?? 5).some((h) => h.act === c.hit)) return `no ${c.hit} in the first ${c.in ?? 5} hits: ${r.hits.slice(0, c.in ?? 5).map((h) => `${h.act}/${h.slug}`).join(", ")}`;
  if (c.top && `${r.hits[0]?.act}/${r.hits[0]?.slug}` !== c.top) return `top ${r.hits[0]?.act}/${r.hits[0]?.slug}`;
  if (c.within && r.within?.act !== c.within) return `within ${r.within?.act}`;
  if (c.suggestion && r.suggestion !== c.suggestion) return `suggestion ${r.suggestion}`;
  if (c.none && r.total) return `${r.total} hits`;
  return null;
}

describe("the golden set has at least 40 queries of every kind", () => {
  it("counts", () => {
    expect(golden.cases.length).toBeGreaterThanOrEqual(40);
    for (const k of ["citation", "abbreviation", "typo", "transliteration", "fulltext", "nickname", "instant"]) expect(golden.cases.some((c) => c.kind === k), k).toBe(true);
  });
});

describe.runIf(real)("search golden set on the certified export", () => {
  const run = golden.cases.filter((c) => needs(c).every((a) => have.has(a)));
  it.each(run.map((c) => [`${c.kind}: ${c.q}`, c] as const))("%s", (_, c) => {
    const t0 = performance.now();
    const r = searchEverything(c.q, { limit: 10, prefix: c.mode === "instant" });
    const ms = performance.now() - t0;
    if (ms > 200) console.log(`slow: ${c.q} ${ms.toFixed(0)} ms`);
    expect(check(c, r)).toBeNull();
  });

  it("answers the warm path in under 100 ms at p95", () => {
    const qs = golden.cases.map((c) => c.q);
    for (const q of qs) searchEverything(`${q} `, { limit: 5, prefix: true }); // warm the vocabulary and postings
    const times: number[] = [];
    for (const prefix of [false, true])
      for (const q of qs) {
        forgetResults(getSearchIndex()); // the ranked-list cache must not answer
        const t0 = performance.now();
        searchEverything(q, { limit: 20, prefix });
        times.push(performance.now() - t0);
      }
    times.sort((a, b) => a - b);
    const p95 = times[Math.floor(times.length * 0.95)]!;
    console.log(`search p50 ${times[Math.floor(times.length / 2)]!.toFixed(1)} ms, p95 ${p95.toFixed(1)} ms over ${times.length} queries`);
    expect(p95).toBeLessThan(100);
  });
});
