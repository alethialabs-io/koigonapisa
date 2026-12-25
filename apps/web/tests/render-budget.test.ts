// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { actSlugs, getAllFindings } from "@/lib/data";
import { PRERENDER_FINDINGS, prerenderedFindings, prerenderedRoutes, ROUTE_BUDGET } from "@/lib/render-budget";
import type { Finding } from "@murtvi/schema";

const f = (id: string, tier: Finding["tier"], since?: string) => ({ id, tier, ...(since ? { brokenSince: { date: since } } : {}) }) as Finding;

describe("render budget", () => {
  it("prerenders proven before probable before signal, newest break first", () => {
    const got = prerenderedFindings([f("s", "signal", "2026-01-01"), f("p1", "proven", "2020-01-01"), f("q", "probable"), f("p2", "proven", "2025-01-01")], 3);
    expect(got.map((x) => x.id)).toEqual(["p2", "p1", "q"]);
  });

  it("the current corpus is within the route budget", () => {
    expect(prerenderedRoutes(actSlugs().length, getAllFindings().length)).toBeLessThanOrEqual(ROUTE_BUDGET);
  });

  it("a corpus of 400 laws with 10 000 findings is too (the build grows with acts, not findings)", () => {
    expect(prerenderedRoutes(400, 10_000)).toBeLessThanOrEqual(ROUTE_BUDGET);
    expect(prerenderedRoutes(400, 10_000)).toBe(prerenderedRoutes(400, PRERENDER_FINDINGS));
  });
});
