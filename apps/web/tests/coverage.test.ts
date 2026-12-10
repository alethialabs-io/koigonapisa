// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { coveredRow, FINE_QUEUE } from "@/lib/coverage";
import { demoDataset } from "./helpers";

const ds = demoDataset();

describe("coverage", () => {
  it("an act rebuilt from ДВ names its promulgation; a seeded one names its publisher and last issue", () => {
    const s = ds.index.acts[0]!;
    const dv = coveredRow(s, { act: s.slug, asOf: "2026-01-01", complete: { through: "2025-12-01" }, steps: [1, 2, 3] });
    expect(dv).toMatchObject({ source: "dv", completeThrough: "2025-12-01", steps: 3 });
    const seeded = coveredRow(s, { act: s.slug, asOf: "2026-01-01", seed: { publisher: "НАП", through: { year: 2020, number: 105 }, original: "https://nra.bg/x" } });
    expect(seeded).toMatchObject({ source: "seed", seed: { publisher: "НАП", through: { year: 2020, number: 105 }, url: "https://nra.bg/x" }, steps: 0 });
  });

  it("the fine queue has no duplicates", () => {
    const shorts = FINE_QUEUE.map((q) => q.title);
    expect(new Set(shorts).size).toBe(shorts.length);
  });
});
