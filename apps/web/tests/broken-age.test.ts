// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { brokenAge } from "@/lib/broken-age";
import { curatedFindings, getIndex } from "@/lib/data";

const f = (tier: string, date?: string) => ({ tier, brokenSince: date ? { date } : undefined }) as unknown as Finding;

describe("how long the dead references have been dead", () => {
  it("takes the median and the oldest of „Вероятно“ and confirmed findings only", () => {
    const a = brokenAge([f("probable", "2017-01-01"), f("probable", "2024-01-01"), f("proven", "2000-01-01"), f("signal", "1990-01-01")], "2026-01-01")!;
    expect(a.count).toBe(3);
    expect(a.median).toBeCloseTo(9, 1);
    expect(a.max).toBeCloseTo(26, 1);
    expect(a.overTen).toBe(1);
  });

  it("has no figure without dated findings", () => {
    expect(brokenAge([f("probable")], "2026-01-01")).toBeNull();
  });

  it("dates every headline finding in the export", () => {
    const index = getIndex();
    // the headline counts curated acts only; an automatic act's finding a review lifted to
    // „Вероятно“ is outside them
    const a = brokenAge(curatedFindings(), index.asOf)!;
    expect(a.count).toBe(index.totals.proven + index.totals.probable);
  });
});
