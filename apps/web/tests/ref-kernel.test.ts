// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only
import { Reference } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { refKernelNote } from "@/lib/markdown";
import { kernelOkOn, refKernel, theoremRef } from "@/lib/legal/ref-kernel";
import { kernelVerdictWord, refTrustBoundary } from "@/lib/trust";

const base: Reference = {
  id: "zzd-chl-112-al-2--r1",
  src: { act: "zzd", path: [{ t: "art", n: 112, s: 0, sup: 0 }], label: "чл. 112 от ЗЗД", slug: "chl-112" },
  tgt: { act: "zzd", path: [{ t: "art", n: 110, s: 0, sup: 0 }], label: "чл. 110 от ЗЗД", slug: "chl-110" },
  kind: "explicit",
  quote: "по чл. 110",
  live: { from: "2021-06-02" },
};
const ASOF = "2026-12-14";
const checked = (verdict: string): Reference => ({ ...base, kernel: { theorem: "Corpus.ZzdRefs0.v1_2_0", index: 3, verdict } });

describe("a reference's kernel state", () => {
  it("parses as part of the data contract", () => {
    expect(Reference.safeParse(checked("ok")).success).toBe(true);
    expect(Reference.safeParse({ ...base, kernel: { scope: "outside" } }).success).toBe(true);
    expect(Reference.safeParse({ ...base, kernel: { verdict: "в ред" } }).success).toBe(false);
    expect(Reference.safeParse({ ...base, kernel: { scope: "elsewhere" } }).success).toBe(false);
  });

  it("is in order by Lean only on the day the kernel judged it", () => {
    const k = refKernel(checked("ok"), ASOF);
    expect(k.kind).toBe("checked");
    expect(kernelOkOn(k, ASOF)).toBe(true);
    expect(kernelOkOn(k, "2020-01-01")).toBe(false);
    expect(kernelOkOn(refKernel(checked("defect:repealed"), ASOF), ASOF)).toBe(false);
    if (k.kind === "checked") expect(theoremRef(k)).toBe("Corpus.ZzdRefs0.v1_2_0 [3]");
  });

  it("is out of scope when nothing judges it, never in order", () => {
    expect(refKernel({ ...base, kernel: { scope: "outside" } }, ASOF)).toEqual({ kind: "out-of-scope", scope: "outside" });
    // without a certified export, scope still follows from the target
    expect(refKernel({ ...base, tgt: { ...base.tgt, path: [] } }, ASOF)).toEqual({ kind: "out-of-scope", scope: "act" });
    expect(refKernel({ ...base, tgt: { ...base.tgt, act: "nk" } }, ASOF, new Set(["zzd"]))).toEqual({ kind: "out-of-scope", scope: "outside" });
    expect(refKernel(base, ASOF).kind).toBe("unchecked");
    expect(refKernel({ ...base, kernel: { unchecked: "module did not build" } }, ASOF)).toEqual({ kind: "unchecked", reason: "module did not build" });
  });
});

describe("the trust boundary of a reference", () => {
  it("names the theorem and the boundary when Lean checked it in order", () => {
    const tb = refTrustBoundary(refKernel(checked("ok"), ASOF), "bg");
    expect(tb.proves).toContain("„наред“");
    expect(tb.proves).toContain("Corpus.ZzdRefs0.v1_2_0 [3]");
    expect(tb.proves).toContain("Murtvi.ok_of_map");
    expect(tb.doesNotProve).toContain("разчели препратката вярно");
    expect(refTrustBoundary(refKernel(checked("ok"), ASOF), "en").proves).toContain("“in order”");
  });
  it("says Lean proves nothing about a reference out of scope", () => {
    const tb = refTrustBoundary({ kind: "out-of-scope", scope: "outside" }, "bg");
    expect(tb.proves).toContain("нищо");
    expect(tb.proves).toContain("не е сред проверените");
    expect(tb.doesNotProve).toContain("препратката е наред");
  });
  it("words kernel verdicts", () => {
    expect(kernelVerdictWord("defect:voided", "bg")).toBe("противоконституционна (КС)");
    expect(kernelVerdictWord("defect:actRepealed", "en")).toBe("act repealed");
    expect(kernelVerdictWord("inactive", "en")).toContain("not in force");
  });
  it("is carried into the Markdown twin", () => {
    expect(refKernelNote(checked("ok"), "bg", ASOF)).toBe(" · Lean 2026-12-14: наред (`Corpus.ZzdRefs0.v1_2_0` [3])");
    expect(refKernelNote({ ...base, kernel: { scope: "act" } }, "en", ASOF)).toBe(" · out of scope, not checked");
    expect(refKernelNote(base, "bg", ASOF)).toBe("");
  });
});
