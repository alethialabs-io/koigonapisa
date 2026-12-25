// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** The bounded loader (#137): light layer always in memory, full acts on demand in an LRU. */

import { cpSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import type { Act } from "@murtvi/schema";
import { afterAll, describe, expect, it } from "vitest";
import { lightOf, skeletonOf, skeletonUnit } from "@/lib/catalog";
import { createStore } from "@/lib/data";
import { scrubberStops } from "@/lib/legal/timeline";
import { Lru } from "@/lib/lru";
import { search, searchIndex } from "@/lib/search";
import { DEMO, demoDataset } from "./helpers";

const scratch = mkdtempSync(path.join(tmpdir(), "koigonapisa-store-"));
afterAll(() => rmSync(scratch, { recursive: true, force: true }));

/** A copy of the demo export, so a test can change it. */
function exportCopy(name: string): string {
  const dir = path.join(scratch, name);
  cpSync(DEMO, dir, { recursive: true });
  return dir;
}

const size = (dir: string, slug: string) => statSync(path.join(dir, "acts", `${slug}.json`)).size;

describe("Lru", () => {
  it("evicts the least recently used past the budget, and keeps the newest", () => {
    const c = new Lru<string, number>(10, (v) => v);
    c.set("a", 4);
    c.set("b", 4);
    expect(c.get("a")).toBe(4); // a is now newer than b
    c.set("c", 4);
    expect(c.keys()).toEqual(["a", "c"]);
    expect(c.weight).toBe(8);
    c.set("huge", 50);
    expect(c.keys()).toEqual(["huge"]);
    expect(c.get("a")).toBeUndefined();
  });

  it("keeps an undefined value apart from a missing key", () => {
    const c = new Lru<string, number | undefined>(2);
    c.set("x", undefined);
    expect(c.has("x")).toBe(true);
    expect(c.has("y")).toBe(false);
  });
});

describe("store", () => {
  const { index, acts } = demoDataset();
  const slugs = index.acts.map((a) => a.slug);

  it("reads no full act to start, and loads one only when asked", () => {
    const dir = exportCopy("lazy");
    const s = createStore({ dir, cacheDir: path.join(scratch, "cache-lazy") });
    expect(s.stats()).toEqual({ actLoads: 0, cached: [], cachedBytes: 0 });
    expect(s.light.map((a) => a.summary.slug)).toEqual(slugs);
    const zpp = s.act("zpp")!;
    expect(zpp.units.length).toBeGreaterThan(0);
    expect(s.act("zpp")).toBe(zpp);
    expect(s.stats().actLoads).toBe(1);
    expect(s.act("nope")).toBeUndefined();
    expect(s.stats().actLoads).toBe(1);
  });

  it("evicts the least recently used act past its byte budget", () => {
    const dir = exportCopy("lru");
    const [a, b, c] = ["zpp", "kdp", "ppzpp"];
    const s = createStore({ dir, cacheDir: path.join(scratch, "cache-lru"), actBudget: size(dir, a) + size(dir, b) });
    s.act(a);
    s.act(b);
    expect(s.stats().cached).toEqual([a, b]);
    s.act(c);
    expect(s.stats().cached).not.toContain(a);
    expect(s.stats().cachedBytes).toBeLessThanOrEqual(size(dir, a) + size(dir, b));
    s.act(a); // read again from disk
    expect(s.stats().actLoads).toBe(4);
  });

  it("keeps the light layer, unit lists and finding targets as the full acts give them", () => {
    const dir = exportCopy("light");
    const s = createStore({ dir, cacheDir: path.join(scratch, "cache-light") });
    for (const act of acts) {
      expect(s.bySlug.get(act.summary.slug)).toEqual(JSON.parse(JSON.stringify(lightOf(act))));
      expect(s.skeleton(act.summary.slug)).toEqual(JSON.parse(JSON.stringify(skeletonOf(act))));
      for (const f of act.findings) expect(s.findings.get(f.id)).toEqual(f);
      for (const f of act.findings) expect(s.refs.get(f.reference)).toEqual(act.references.find((r) => r.id === f.reference));
    }
    for (const f of acts.flatMap((a) => a.findings)) {
      const t = acts.find((a) => a.summary.slug === f.tgt.act);
      const u = t && skeletonUnit(skeletonOf(t), f.tgt.slug);
      expect(s.targets[`${f.tgt.act}/${f.tgt.slug}`]).toEqual(u ? { versions: u.versions } : undefined);
    }
    expect(s.stats().actLoads).toBe(0);
  });

  it("gives the same scrubber stops from the light layer as from the full acts", () => {
    const s = createStore({ dir: exportCopy("stops"), cacheDir: path.join(scratch, "cache-stops") });
    const light = s.light.map((a) => ({ timeline: a.timeline, findings: a.findings, units: [{ versions: a.changes }] }));
    expect(scrubberStops(light, index.asOf)).toEqual(scrubberStops(acts, index.asOf));
  });

  it("searches on disk exactly as in memory", () => {
    const s = createStore({ dir: exportCopy("search"), cacheDir: path.join(scratch, "cache-search") });
    const mem = searchIndex(acts as Act[], index.asOf);
    const disk = s.search();
    expect(disk.size).toBe(mem.size);
    const words = new Set<string>();
    for (const a of acts) for (const u of a.units) for (const v of u.versions) for (const w of (v.text ?? "").match(/[а-я]{5,}/gu) ?? []) words.add(w);
    const queries = [...words].filter((_, i) => i % 7 === 0).slice(0, 40);
    queries.push("чл. 7 от ЗПП", `${queries[0]} ${queries[1]}`, `${queries[2]} несъществуващадума`, "  ");
    for (const q of queries) expect(search(disk, q, 50), q).toEqual(search(mem, q, 50));
  });

  it("serves a copy of the export elsewhere from the cache the first copy built (the image ships it)", () => {
    const cacheDir = path.join(scratch, "cache-moved");
    createStore({ dir: exportCopy("moved-a"), cacheDir });
    const first = readdirSync(cacheDir);
    const b = exportCopy("moved-b");
    createStore({ dir: b, cacheDir });
    expect(readdirSync(cacheDir)).toEqual(first);
  });

  it("keeps how each act was rebuilt in the catalog, the step log reduced to its length", () => {
    const dir = exportCopy("consolidation");
    mkdirSync(path.join(dir, "consolidation"));
    const steps = [{ issue: 1 }, { issue: 2 }];
    writeFileSync(
      path.join(dir, "consolidation", "zpp.json"),
      JSON.stringify({ act: "zpp", asOf: "2026-01-01", seed: { publisher: "НАП" }, baseInForce: "2020-01-01", annexes: "not-modelled", steps }),
    );
    const s = createStore({ dir, cacheDir: path.join(scratch, "cache-consolidation") });
    expect(s.consolidation("zpp")).toEqual({ act: "zpp", asOf: "2026-01-01", seed: { publisher: "НАП" }, baseInForce: "2020-01-01", annexes: "not-modelled", steps: 2 });
    expect(s.consolidation("kdp")).toBeUndefined();
  });

  it("builds the cache once per export, and again when the export changes", () => {
    const dir = exportCopy("rebuild");
    const cacheDir = path.join(scratch, "cache-rebuild");
    createStore({ dir, cacheDir });
    const first = readdirSync(cacheDir);
    expect(first).toHaveLength(1);
    const stamp = statSync(path.join(cacheDir, first[0]!, "catalog.json")).mtimeMs;
    createStore({ dir, cacheDir });
    expect(readdirSync(cacheDir)).toEqual(first);
    expect(statSync(path.join(cacheDir, first[0]!, "catalog.json")).mtimeMs).toBe(stamp);
    const file = path.join(dir, "index.json");
    writeFileSync(file, readFileSync(file, "utf8").replace(/"generatedAt": "[^"]*"/, '"generatedAt": "2000-01-01T00:00:00Z"'));
    const s = createStore({ dir, cacheDir });
    expect(s.index.generatedAt).toBe("2000-01-01T00:00:00Z");
    expect(readdirSync(cacheDir).filter((n) => /^[0-9a-f]{64}$/.test(n))).toHaveLength(2);
  });
});
