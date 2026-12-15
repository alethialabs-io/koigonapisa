// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import type { Act, Index } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { getSearchIndex } from "@/lib/data";
import { search, searchIndex, stem } from "@/lib/search";
import { demoDataset, REPO } from "./helpers";

describe("stem", () => {
  const same = (...ws: string[]) => expect(new Set(ws.map(stem)).size, ws.join(", ")).toBe(1);
  it("meets the forms of one noun", () => {
    same("договор", "договора", "договорът", "договори", "договорите");
    same("закон", "закона", "законът", "закони", "законите");
    same("глоба", "глоби", "глобата", "глобите");
    same("задължение", "задължения", "задълженията", "задължението");
    same("наказание", "наказания", "наказанието");
    same("съд", "съдът", "съда");
  });
  it("leaves short words and numbers alone", () => {
    expect(stem("чл")).toBe("чл");
    expect(stem("2024")).toBe("2024");
  });
});

describe("search on the demo dataset", () => {
  const ds = demoDataset();
  const idx = searchIndex(ds.acts, ds.index.asOf);

  it("a citation query jumps to the provision", () => {
    const r = search(idx, "чл. 7 от ЗПП");
    expect(r.jump).toMatchObject({ act: "zpp", slug: "chl-7" });
  });

  it("finds words in any inflection and ANDs the terms", () => {
    const word = ds.acts[0]!.units.find((u) => u.versions.some((v) => (v.text ?? "").length > 40))!.versions.find((v) => v.text)!.text!.match(/[а-я]{6,}/u)![0];
    const r = search(idx, word);
    expect(r.total).toBeGreaterThan(0);
    const fallback = search(idx, `${word} несъществуващадума`);
    expect(fallback.partial).toBe(true);
    expect(fallback.total).toBe(r.total);
  });

  it("an empty query returns nothing", () => {
    expect(search(idx, "  ").hits).toEqual([]);
  });
});

const real = path.join(REPO, "data/export/index.json");
describe.skipIf(!existsSync(real))("search on the real corpus", () => {
  const index = JSON.parse(readFileSync(real, "utf8")) as Index;
  const acts = index.acts.map((a) => JSON.parse(readFileSync(path.join(REPO, "data/export/acts", `${a.slug}.json`), "utf8")) as Act);
  const idx = searchIndex(acts, index.asOf);

  it("answers in under 100 ms at p95", () => {
    const queries = ["обжалване", "наказателно постановление", "срок", "съдебно решение", "данъчна ревизия", "обществена поръчка", "глоба", "чл. 78а от ГПК", "медиация", "сигнал"];
    const times: number[] = [];
    for (let k = 0; k < 5; k++) {
      for (const q of queries) {
        const t0 = performance.now();
        search(idx, q);
        times.push(performance.now() - t0);
      }
    }
    times.sort((a, b) => a - b);
    expect(times[Math.floor(times.length * 0.95)]!).toBeLessThan(100);
  });

  it("ignores function words and falls back to the closest matches", () => {
    const r = search(idx, "срок за обжалване на наказателно постановление");
    expect(r.total).toBeGreaterThan(0);
    expect(search(idx, "медиация несъществуващадумаху").partial).toBe(true);
  });

  it("the site's index on disk answers exactly as the one in memory", () => {
    const disk = getSearchIndex();
    expect(disk.size).toBe(idx.size);
    for (const q of ["обжалване", "наказателно постановление", "срок за обжалване на наказателно постановление", "медиация несъществуващадумаху", "чл. 78а от ГПК", "данъчна ревизия"])
      expect(search(disk, q, 50, 10), q).toEqual(search(idx, q, 50, 10));
  });

  it("finds a term across inflections in the real ГПК", () => {
    const r = search(idx, "медиацията");
    expect(r.hits.some((h) => h.act === "gpk")).toBe(true);
  });
});
