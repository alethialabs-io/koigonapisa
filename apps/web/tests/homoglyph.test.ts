// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** Cyrillic look-alikes inside Latin words, for display only (#117). */

import { describe, expect, it } from "vitest";
import { eachAct } from "@/lib/data";
import { latinLookalikes } from "@/lib/legal/homoglyph";
import { splitRuns } from "@/lib/legal/highlight";

describe("latinLookalikes", () => {
  it.each([
    ["категория D1Е", "категория D1E"],
    ["ВUS", "BUS"],
    ["Т1b, Т2b и Т3b", "T1b, T2b и T3b"],
    ["ХХV", "XXV"],
    ["L7е", "L7e"],
    ["50 кm/h", "50 km/h"],
    ["ССN", "CCN"],
    ["ВIC", "BIC"],
    ["е-Сertis", "e-Certis"],
  ])("%s → %s", (a, b) => expect(latinLookalikes(a)).toBe(b));

  it.each(["IIIа", "IVб", "раздел IIа", "VIES-декларация", "VНES-декларацията", "VIN-код", "no-нисък", "WEB-базирано", "чл. 5, ал. 1", "OB и ОВ"])(
    "leaves %s alone",
    (s) => expect(latinLookalikes(s)).toBe(s),
  );

  // every text of the corpus (30 acts): past vitest's 5 s default on CI
  it("keeps every text's length, so reference offsets hold", { timeout: 30_000 }, () => {
    for (const act of eachAct())
      for (const u of act.units)
        for (const v of u.versions) if (v.text) expect(latinLookalikes(v.text).length).toBe(v.text.length);
  });

  it("a reference quote with a mixed word is still found", () => {
    const runs = splitRuns("пътни превозни средства ВUS по чл. 5", [{ quote: "ВUS по чл. 5", mark: 1 }]);
    expect(runs.map((r) => r.text)).toEqual(["пътни превозни средства ", "BUS по чл. 5"]);
  });
});
