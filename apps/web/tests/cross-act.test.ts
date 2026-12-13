// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getAct } from "@/lib/data";
import { targetHrefs, targetsFor } from "@/lib/view";

/** #112: a finding on ЗОП whose target is in НК links to the НК provision and its history. */
describe("cross-act findings", () => {
  it("link to the cited act's provision", () => {
    const zop = getAct("zop")!;
    const f = zop.findings.find((x) => x.tgt.act === "nk");
    expect(f, "a ЗОП → НК finding").toBeDefined();
    const key = `nk/${f!.tgt.slug}`;
    expect(targetHrefs([f!])[key]).toBe(`/akt/nk/${f!.tgt.slug}`);
    expect(Object.keys(targetsFor([f!]))).toContain(key);
  });
});
