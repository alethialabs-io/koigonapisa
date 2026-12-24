// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { yearTicks } from "@/lib/year-ticks";

describe("scrubber year labels", () => {
  it("never crowd and always show the latest year", () => {
    const days = ["1998-01-01", "1999-01-01", "2000-01-01", "2001-01-01", ...Array.from({ length: 96 }, (_, k) => `${2002 + Math.floor(k / 4)}-0${(k % 4) + 1}-01`)];
    const ticks = yearTicks(days);
    for (let k = 1; k < ticks.length; k++) expect((ticks[k]!.i - ticks[k - 1]!.i) / (days.length - 1)).toBeGreaterThanOrEqual(0.05);
    expect(ticks.at(-1)!.y).toBe(days.at(-1)!.slice(0, 4));
  });
});
