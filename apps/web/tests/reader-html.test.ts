// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** The reader's article body as one HTML string (#42). */

import { describe, expect, it } from "vitest";
import { actSlugs, getAct, getIndex } from "@/lib/data";
import { versionAt } from "@/lib/legal/timeline";
import { esc, PAGE_UNITS, readerHrefOf, readerHtml, readerPages, shownUnits } from "@/lib/reader-html";

const labels = { repealed: "отм.", voided: "обявен за противоконституционен", state: (s: string) => `S:${s}` };

describe("reader html", () => {
  it("escapes text and attributes", () => {
    expect(esc(`a<b>&'c'"`)).toBe(`a&lt;b&gt;&amp;&#39;c&#39;"`);
  });

  for (const slug of actSlugs()) {
    it(`${slug}: one paragraph or heading per unit shown, every reference marked, well-formed`, () => {
      const act = getAct(slug)!;
      const asOf = getIndex().asOf;
      const html = readerHtml(act, { day: asOf, prefix: "", slug, labels }, asOf);
      const shown = act.units.filter((u) => {
        if (u.path.length === 0) return false;
        const v = versionAt(u, asOf);
        if (["part", "division", "chapter", "section"].includes(u.path.at(-1)!.t)) return Boolean(v || u.heading);
        return Boolean(v && v.status !== "pending");
      });
      const ids = [...html.matchAll(/<(?:p|h2) id='([^']+)'/g)].map((m) => m[1]);
      expect(ids).toEqual(shown.map((u) => u.slug));
      // no raw markup characters leak out of text
      expect(html.replace(/<\/?(?:p|h2|span|a|b)(?: [^>]*)?>|<br>/g, "")).not.toMatch(/[<>]/);
      // tags balance
      for (const tag of ["p", "h2", "a", "span", "b"]) {
        const open = html.match(new RegExp(`<${tag}[ >]`, "g"))?.length ?? 0;
        expect(html.match(new RegExp(`</${tag}>`, "g"))?.length ?? 0, tag).toBe(open);
      }
      if (act.references.length) expect(html).toMatch(/class='mc-ref mc-ref--[a-z-]+' title='[^']+ — S:/);
    });
  }

  it("labels a table's cell by its column's name and keeps its lines", () => {
    const ver = (text: string) => [{ span: { from: "2007-01-28" }, status: "live", cause: { type: "enacted" }, text }];
    const unit = (slug: string, path: { t: string; n: number }[], label: string, text: string, parent?: string) => ({
      slug,
      path,
      label,
      versions: ver(text),
      ...(parent ? { parent } : {}),
    });
    const act = {
      summary: { slug: "zuzso" },
      references: [],
      findings: [],
      units: [
        unit("pril", [{ t: "annex", n: 0 }], "Приложение", ""),
        unit("pril/kol-6", [{ t: "annex", n: 0 }, { t: "col", n: 6 }], "Приложение, колона 6", "Предназначение", "pril"),
        unit("pril/t-5", [{ t: "annex", n: 0 }, { t: "item", n: 5 }], "Приложение, т. 5", "", "pril"),
        unit(
          "pril/t-5/kol-6",
          [{ t: "annex", n: 0 }, { t: "item", n: 5 }, { t: "col", n: 6 }],
          "Приложение, т. 5, колона 6",
          "Горен ред.\nДолен ред.",
          "pril/t-5",
        ),
      ],
    } as unknown as Parameters<typeof readerHtml>[0];
    const html = readerHtml(act, { day: "2026-12-19", prefix: "", slug: "zuzso", labels }, "2026-12-19");
    expect(html).toContain(`<a href='/akt/zuzso/pril/t-5/kol-6' title='Предназначение'>колона 6</a> Горен ред.<br>Долен ред.`);
  });

  it("keeps ?den= on links for a past day, and drops it on the data day", () => {
    const act = getAct("gpk")!;
    const asOf = getIndex().asOf;
    expect(readerHtml(act, { day: asOf, prefix: "/en", slug: "gpk", labels }, asOf)).not.toContain("?den=");
    const past = readerHtml(act, { day: "2010-01-01", prefix: "/en", slug: "gpk", labels }, asOf);
    expect(past).toContain(`href='/en/akt/gpk/chl-1?den=2010-01-01'`);
  });

  for (const slug of actSlugs()) {
    it(`${slug}: pages cover the text in order, each starting at a heading or a new zone`, () => {
      const act = getAct(slug)!;
      const shown = shownUnits(act, getIndex().asOf);
      const pages = readerPages(shown);
      expect(pages[0]!.start).toBe(0);
      expect(pages.at(-1)!.end).toBe(shown.length);
      for (let i = 1; i < pages.length; i++) {
        expect(pages[i]!.start).toBe(pages[i - 1]!.end);
        const at = shown[pages[i]!.start]!;
        const prev = shown[pages[i]!.start - 1]!;
        expect(at.structure || at.unit.path[0]!.t !== prev.unit.path[0]!.t, at.unit.slug).toBe(true);
      }
      if (shown.length <= PAGE_UNITS * 1.5) expect(pages).toHaveLength(1);
      else for (const p of pages) expect(p.end - p.start, `${p.first}`).toBeLessThan(PAGE_UNITS * 3);
    });
  }

  it("ГПК reads in several pages", () => {
    const pages = readerPages(shownUnits(getAct("gpk")!, getIndex().asOf));
    expect(pages.length).toBeGreaterThan(2);
    expect(pages[0]!.first).toBe("чл. 1");
  });

  it("a provision links to its page and anchor in the reader", () => {
    const act = getAct("gpk")!;
    const asOf = getIndex().asOf;
    expect(readerHrefOf(act, asOf, "chl-1")).toBe("/akt/gpk/tekst#chl-1");
    const shown = shownUnits(act, asOf);
    const pages = readerPages(shown);
    const second = shown[pages[1]!.start + 5]!.unit.slug;
    expect(readerHrefOf(act, asOf, second)).toBe(`/akt/gpk/tekst?chast=2#${second}`);
    expect(readerHrefOf(getAct("zna")!, asOf, "chl-2")).toBe("/akt/zna/tekst#chl-2");
  });
});
