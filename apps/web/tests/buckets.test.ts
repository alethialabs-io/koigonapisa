// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { actHeadline, allDeliberate, indexHeadline, onePerRange, signalRanges, timingText } from "@/lib/buckets";
import { eachAct, getActsLight, getIndex } from "@/lib/data";

const base: Omit<Finding, "id" | "tier"> = {
  act: "zpp",
  reference: "r",
  src: { act: "zpp", path: [], label: "чл. 1", slug: "chl-1" },
  tgt: { act: "zpp", path: [], label: "чл. 2", slug: "chl-2" },
  kind: "repealed",
  asOf: "2026-12-14",
  anchors: [],
  explanation: { bg: "", en: "" },
};
const f = (id: string, tier: Finding["tier"], range?: string): Finding => ({ ...base, id, tier, ...(range ? { range } : {}) });

describe("headline counts (docs/PEERS.md C)", () => {
  it("counts a range of signals once, and a signal outside a range alone", () => {
    const fs = [f("a", "signal", "chl-1@3-20"), f("b", "signal", "chl-1@3-20"), f("c", "signal"), f("d", "probable")];
    expect(signalRanges(fs)).toBe(2);
    expect(onePerRange(fs).map((x) => x.id)).toEqual(["a", "c"]);
  });

  it("states the export's ranges and deliberate references apart from the findings", () => {
    const index = getIndex();
    const head = indexHeadline(index);
    expect(head.defects).toBe(index.totals.proven + index.totals.probable);
    for (const a of eachAct()) {
      const h = actHeadline(a.summary);
      if (!a.summary.coverage) continue;
      expect(h.signals).toBe(signalRanges(a.findings));
      expect(h.deliberate).toBe(a.deliberate?.length ?? 0);
      const c = a.summary.coverage;
      expect(c.extracted).toBe(a.references.length);
      expect(c.inScope + c.outside + c.wholeAct + (c.spent ?? 0)).toBe(c.extracted);
      // a deliberate reference is never a finding, and keeps its kernel verdict
      const found = new Set(a.findings.map((x) => x.reference));
      for (const d of a.deliberate ?? []) {
        expect(found.has(d.reference)).toBe(false);
        const v = a.references.find((r) => r.id === d.reference)?.kernel?.verdict;
        if (v) expect(v.startsWith("defect:")).toBe(true);
      }
    }
    // the headline counts the curated acts only (docs/SCALE.md)
    const curated = getActsLight().filter((a) => a.summary.curation !== "automatic");
    if (index.totals.deliberate !== undefined) expect(allDeliberate(curated)).toHaveLength(index.totals.deliberate);
  });
});

describe("timing in plain words (docs/PEERS.md B)", () => {
  it("says when the target broke against the citing words", () => {
    const born = { ...f("x", "probable"), timing: { case: "born-broken" as const, enacted: "2011-08-05" } };
    expect(timingText(born, "bg")).toContain("когато разпоредбата, към която води, вече не е действала");
    expect(timingText(born, "bg")).toContain("05.08.2011");
    expect(timingText(born, "en")).toContain("drafting slip");
    expect(timingText({ ...f("y", "probable"), timing: { case: "undetermined" } }, "bg")).not.toContain("{since}");
    expect(timingText(f("z", "probable"), "bg")).toBeNull();
  });

  it("gives every finding of a certified export a timing case, a basis and a Lexifina kind", () => {
    const all = getActsLight().flatMap((a) => a.findings);
    if (!all.some((x) => x.timing)) return; // an export from before these fields
    for (const x of all) {
      expect(x.timing).toBeDefined();
      expect(x.lexifinaKind).toBeDefined();
      if (x.proof) expect(x.basis).toBe("proved");
    }
  });
});
