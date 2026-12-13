// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/** The reader's article body as one HTML string (#42). */

import { describe, expect, it } from "vitest";
import { getAct, getActs, getIndex } from "@/lib/data";
import { versionAt } from "@/lib/legal/timeline";
import { esc, readerHtml } from "@/lib/reader-html";

const labels = { repealed: "отм.", voided: "обявен за противоконституционен", state: (s: string) => `S:${s}` };

describe("reader html", () => {
  it("escapes text and attributes", () => {
    expect(esc(`a<b>&"c"`)).toBe("a&lt;b&gt;&amp;&quot;c&quot;");
  });

  for (const act of getActs()) {
    const slug = act.summary.slug;
    it(`${slug}: one paragraph or heading per unit shown, every reference marked, well-formed`, () => {
      const asOf = getIndex().asOf;
      const html = readerHtml(act, { day: asOf, prefix: "", slug, labels }, asOf);
      const shown = act.units.filter((u) => {
        if (u.path.length === 0) return false;
        const v = versionAt(u, asOf);
        if (["part", "division", "chapter", "section"].includes(u.path.at(-1)!.t)) return Boolean(v || u.heading);
        return Boolean(v && v.status !== "pending");
      });
      const ids = [...html.matchAll(/<(?:p|h2) id="([^"]+)"/g)].map((m) => m[1]);
      expect(ids).toEqual(shown.map((u) => u.slug));
      // no raw markup characters leak out of text
      expect(html.replace(/<\/?(?:p|h2|span|a|b)(?: [^>]*)?>/g, "")).not.toMatch(/[<>]/);
      // tags balance
      for (const tag of ["p", "h2", "a", "span", "b"]) {
        const open = html.match(new RegExp(`<${tag}[ >]`, "g"))?.length ?? 0;
        expect(html.match(new RegExp(`</${tag}>`, "g"))?.length ?? 0, tag).toBe(open);
      }
      if (act.references.length) expect(html).toMatch(/class="mc-ref mc-ref--[a-z-]+" title="[^"]+ — S:/);
    });
  }

  it("keeps ?den= on links for a past day, and drops it on the data day", () => {
    const act = getAct("gpk")!;
    const asOf = getIndex().asOf;
    expect(readerHtml(act, { day: asOf, prefix: "/en", slug: "gpk", labels }, asOf)).not.toContain("?den=");
    const past = readerHtml(act, { day: "2010-01-01", prefix: "/en", slug: "gpk", labels }, asOf);
    expect(past).toContain(`href="/en/akt/gpk/chl-1?den=2010-01-01"`);
  });
});
