// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { COMMITTEES } from "@/lib/committees";
import { committeeLists, committeeMarkdown } from "@/lib/committee-list";
import { getActsLight } from "@/lib/data";

describe("committee cleanup lists (#70)", () => {
  const acts = getActsLight();
  const lists = committeeLists(acts);

  it("covers every committee, and every act exactly once", () => {
    expect(lists.map((l) => l.id).sort()).toEqual(Object.keys(COMMITTEES.committees).sort());
    // the current assembly's committees first, then any past one (#192)
    const firstPast = lists.findIndex((l) => !l.current);
    if (firstPast >= 0) expect(lists.slice(firstPast).every((l) => !l.current)).toBe(true);
    const listed = lists.flatMap((l) => l.acts.map((a) => a.slug)).sort();
    expect(listed).toEqual(acts.map((a) => a.summary.slug).filter((s) => s in COMMITTEES.acts).sort());
  });

  it("lists every non-signal finding, oldest break first, and counts signals", () => {
    // committees lead curated acts; an automatic act's reviewed finding is in no list
    const breaks = acts
      .filter((a) => a.summary.slug in COMMITTEES.acts)
      .reduce((n, a) => n + a.findings.filter((f) => f.tier !== "signal").length, 0);
    expect(lists.reduce((n, l) => n + l.total, 0)).toBe(breaks);
    for (const a of lists.flatMap((l) => l.acts)) {
      expect(a.breaks.every((f) => f.tier !== "signal")).toBe(true);
      const d = a.breaks.map((f) => f.brokenSince?.date ?? "9999");
      expect([...d].sort()).toEqual(d);
    }
  });

  it("writes Markdown with one line per break and a permalink each", () => {
    const l = lists.find((x) => x.total > 0)!;
    const md = committeeMarkdown(l, "bg", "2026-12-14", (k) => k);
    expect(md.startsWith(`# ${l.name}`)).toBe(true);
    expect(md.split("\n").filter((s) => s.startsWith("- "))).toHaveLength(l.total);
    expect(md.match(/\/nahodka\//g)).toHaveLength(l.total);
    expect(md).toContain("не правен съвет");
  });
});
