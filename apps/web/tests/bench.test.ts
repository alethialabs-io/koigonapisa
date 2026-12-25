// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { checkCitation } from "@/lib/legal/check";
import { buildItems } from "../bench/items";
import { parseStatus, score } from "../bench/score";
import { demoDataset } from "./helpers";

const ds = demoDataset();

describe("citation benchmark", () => {
  const items = buildItems(ds, { perClass: 5, seed: 1969 });

  it("is deterministic and the checker agrees with every item's truth", () => {
    expect(buildItems(ds, { perClass: 5, seed: 1969 })).toEqual(items);
    expect(items.length).toBeGreaterThan(0);
    expect(new Set(items.map((i) => i.id)).size).toBe(items.length);
    const map = { ok: "in_force", repealed: "repealed", "ks-voided": "voided", dangling: "never_existed" } as Record<string, string>;
    for (const i of items) {
      const r = checkCitation(ds, i.citation, i.date, ds.index.asOf);
      expect(r.type === "verdict" ? map[r.verdict] : r.type, i.citation).toBe(i.truth);
    }
  });

  it("includes provisions that never existed", () => {
    expect(items.some((i) => i.truth === "never_existed")).toBe(true);
  });

  it("reads the last STATUS line", () => {
    expect(parseStatus("…\nSTATUS: in_force\nПоправка:\nSTATUS: never_existed")).toBe("never_existed");
    expect(parseStatus("STATUS: maybe")).toBeNull();
  });

  it("counts invented provisions called real and stale ones called in force", () => {
    const its = [
      { id: "a", act: "x", citation: "", date: "", question: "", truth: "never_existed" as const },
      { id: "b", act: "x", citation: "", date: "", question: "", truth: "repealed" as const },
    ];
    const [s] = score(its, [
      { id: "a", condition: "bare", model: "m", status: "in_force" },
      { id: "b", condition: "bare", model: "m", status: "in_force" },
    ]);
    expect(s).toMatchObject({ n: 2, accuracy: 0, hallucinated: 1, staleInForce: 1 });
  });
});
