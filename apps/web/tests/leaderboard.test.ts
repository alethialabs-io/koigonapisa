// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { indexHeadline } from "@/lib/buckets";
import { describe, expect, it } from "vitest";
import { getIndex } from "@/lib/data";
import { actColumns, filterActs, sortActs, totals } from "@/lib/leaderboard";

const acts = getIndex().acts;

describe("act table", () => {
  it("filters by abbreviation or title, case-insensitive", () => {
    expect(filterActs(acts, "гпк", "bg").map((a) => a.slug)).toContain("gpk");
    expect(filterActs(acts, "процесуален", "bg").length).toBeGreaterThan(1);
    expect(filterActs(acts, "  ", "bg")).toHaveLength(acts.length);
    expect(filterActs(acts, "няма такъв акт", "bg")).toHaveLength(0);
  });

  it("sorts every column both ways, ties by abbreviation", () => {
    for (const col of actColumns(acts)) {
      const up = sortActs(acts, col, 1).map((a) => a.slug);
      const down = sortActs(acts, col, -1).map((a) => a.slug);
      expect(new Set(up)).toEqual(new Set(acts.map((a) => a.slug)));
      expect(up.length).toBe(down.length);
    }
    const byProbable = sortActs(acts, "probable", -1);
    expect(byProbable[0]!.health.findings.probable).toBe(Math.max(...acts.map((a) => a.health.findings.probable)));
  });

  it("totals match the index", () => {
    // the index's totals count the curated acts; automatic acts have their own (docs/SCALE.md)
    const t = totals(acts.filter((a) => a.curation !== "automatic"));
    expect(t.probable).toBe(getIndex().totals.probable);
    expect(t.signal).toBe(indexHeadline(getIndex()).signals); // each range once
    const auto = getIndex().totalsAutomatic;
    if (auto) expect(totals(acts.filter((a) => a.curation === "automatic")).probable).toBe(auto.probable);
  });

  it("leaves out Λ columns when no act has them", () => {
    const bare = acts.map((a) => ({ ...a, health: { ...a.health, labyrinth: undefined } }));
    expect(actColumns(bare)).not.toContain("median");
  });
});
