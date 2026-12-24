// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { parseCitation, resolveActName } from "@/lib/legal/citation";
import { parsePathSlug, pathLabel, pathSlug } from "@/lib/legal/path";

const ACTS = [
  { slug: "zpp", short: "ЗПП", title: "Закон за примерните препратки" },
  { slug: "kdp", short: "КДП", title: "Кодекс за демонстрационните процедури" },
];

describe("parseCitation", () => {
  it("parses article and paragraph with an acronym", () => {
    expect(parseCitation("чл. 45, ал. 2 от ЗПП", ACTS)).toEqual({
      act: "zpp",
      actText: "ЗПП",
      path: [{ t: "art", n: 45 }, { t: "para", n: 2 }],
    });
  });

  it("parses letter suffixes, items and letters", () => {
    const p = parseCitation("чл. 12а, ал. 3, т. 2, б. „в“ от КДП", ACTS)!;
    expect(p.act).toBe("kdp");
    expect(p.path).toEqual([
      { t: "art", n: 12, s: 1 },
      { t: "para", n: 3 },
      { t: "item", n: 2 },
      { t: "letter", n: 3 },
    ]);
  });

  it("resolves inflected full titles", () => {
    expect(parseCitation("чл. 7 от Закона за примерните препратки", ACTS)?.act).toBe("zpp");
    expect(parseCitation("чл. 22 от Кодекса за демонстрационните процедури", ACTS)?.act).toBe("kdp");
  });

  it("parses § with a zone", () => {
    expect(parseCitation("§ 1 от ДР на ЗПП", ACTS)).toEqual({ act: "zpp", actText: "ЗПП", path: [{ t: "sec", n: 1, zone: "dr" }] });
    expect(parseCitation("§ 3 от преходните и заключителните разпоредби на КДП", ACTS)?.path).toEqual([{ t: "sec", n: 3, zone: "pzr" }]);
    expect(parseCitation("§ 3а от допълнителните и заключителните разпоредби на КДП", ACTS)?.path).toEqual([{ t: "sec", n: 3, s: 1, zone: "dzr" }]);
  });

  it("accepts 'член' and a missing 'от'", () => {
    expect(parseCitation("член 7 ЗПП", ACTS)).toMatchObject({ act: "zpp", path: [{ t: "art", n: 7 }] });
  });

  it("does not take the first letter of 'от' as a suffix", () => {
    expect(parseCitation("чл. 5 от ЗПП", ACTS)?.path).toEqual([{ t: "art", n: 5 }]);
  });

  it("keeps unknown acts as text and rejects non-citations", () => {
    expect(parseCitation("чл. 1 от НЗ", ACTS)).toEqual({ actText: "НЗ", path: [{ t: "art", n: 1 }] });
    expect(parseCitation("законът е хубав", ACTS)).toBeNull();
  });

  it("resolveActName handles case and quotes", () => {
    expect(resolveActName("зпп", ACTS)).toBe("zpp");
    expect(resolveActName("„Закон за примерните препратки“", ACTS)).toBe("zpp");
  });
});

describe("path slugs and labels round-trip", () => {
  const cases = [
    [{ t: "art", n: 12, s: 1 }, { t: "para", n: 3 }, { t: "item", n: 2 }, { t: "letter", n: 3 }],
    [{ t: "sec", n: 1, zone: "dr" }],
    [{ t: "chapter", n: 2 }],
  ] as const;

  it("slug ↔ path", () => {
    expect(pathSlug([...cases[0]])).toBe("chl-12a/al-3/t-2/b-v");
    for (const c of cases) expect(parsePathSlug(pathSlug([...c]))).toEqual([...c]);
    expect(parsePathSlug("chl-x")).toBeNull();
  });

  it("Bulgarian citation form", () => {
    expect(pathLabel([...cases[0]], "ЗЗД")).toBe("чл. 12а, ал. 3, т. 2, б. „в“ от ЗЗД");
    expect(pathLabel([...cases[1]], "ЗПП")).toBe("§ 1 от ДР на ЗПП");
  });

  // ЗДДС, § 1, т. 2, б. „а“, подбуква „гг“ ДР (ДВ бр. 105/2014, § 27): a подбуква sits under its
  // буква with both its letters, as the pipeline writes it (#116)
  const sub = [{ t: "sec", n: 1, zone: "dr" }, { t: "item", n: 2 }, { t: "letter", n: 1 }, { t: "letter", n: 4, s: 4 }] as const;

  it("a подбуква: slug, label and citation", () => {
    expect(pathSlug([...sub])).toBe("dr/par-1/t-2/b-a/b-gg");
    expect(parsePathSlug("dr/par-1/t-2/b-a/b-gg")).toEqual([...sub]);
    expect(parsePathSlug("b-aa")).toEqual([{ t: "letter", n: 1, s: 1 }]);
    expect(parsePathSlug("b-zhzh")).toEqual([{ t: "letter", n: 7, s: 7 }]);
    expect(pathLabel([...sub], "ЗДДС")).toBe("§ 1, т. 2, б. „а“, б. „гг“ от ДР на ЗДДС");
    expect(parseCitation("§ 1, т. 2, б. „а“, подбуква „гг“ от ДР на ЗПП", ACTS)?.path).toEqual([...sub]);
  });

  // ЗЗЛПСПОИН, ДВ бр. 88/2023, § 30, т. 1: "В приложението към закона в част I … В раздел „Б“ се
  // създава буква „ц“" — a sole annex (n 0), its част I, its раздел „Б“ (a letter alone), as the
  // pipeline writes it (#32)
  const annex = [{ t: "annex", n: 0 }, { t: "part", n: 1 }, { t: "section", n: 0, s: 2 }, { t: "letter", n: 23 }] as const;

  it("an annex: slug, label and citation", () => {
    expect(pathSlug([...annex])).toBe("pril/chast-1/razdel-b/b-ts");
    expect(parsePathSlug("pril/chast-1/razdel-b/b-ts")).toEqual([...annex]);
    expect(pathLabel([{ t: "annex", n: 0 }, { t: "section", n: 0, s: 2 }])).toBe("Приложение, раздел „Б“");
    expect(pathSlug([{ t: "annex", n: 20 }, { t: "item", n: 3 }])).toBe("pril-20/t-3");
    expect(parsePathSlug("pril-20/t-3")).toEqual([{ t: "annex", n: 20 }, { t: "item", n: 3 }]);
    expect(pathLabel([{ t: "annex", n: 20 }, { t: "item", n: 3 }], "ЗПП")).toBe("Приложение № 20, т. 3 от ЗПП");
    expect(parseCitation("приложение № 20, т. 3 от ЗПП", ACTS)?.path).toEqual([{ t: "annex", n: 20 }, { t: "item", n: 3 }]);
    expect(parseCitation("приложението към ЗПП", ACTS)?.path).toEqual([{ t: "annex", n: 0 }]);  });
});

describe("superscripts on stacked suffixes", () => {
  const seg = { t: "art", n: 143, s: 30, sup: 1 } as const;

  it("slug and label", () => {
    expect(pathSlug([seg])).toBe("chl-143ya1");
    expect(parsePathSlug("chl-143ya1")).toEqual([seg]);
    expect(parsePathSlug("chl-143ya-1")).toEqual([seg]); // older form
    expect(pathLabel([seg], "ЗЗД")).toBe("чл. 143я¹ от ЗЗД");
    expect(pathLabel([{ t: "art", n: 2, s: 1, sup: 12 }])).toBe("чл. 2а¹²");
  });

  it("rejects a superscript without a suffix, or a zero", () => {
    expect(parsePathSlug("chl-143-1")).toBeNull();
    expect(parsePathSlug("chl-143ya-0")).toBeNull();
    expect(parsePathSlug("chl-143ya0")).toBeNull();
  });

  it("keeps zones working next to superscripts", () => {
    expect(parsePathSlug("par-1-dr")).toEqual([{ t: "sec", n: 1, zone: "dr" }]);
  });

  it("parses superscripts in citations", () => {
    for (const text of ["чл. 143я¹ от ЗПП", "чл. 143я^1 от ЗПП", "чл. 143я1 от ЗПП"]) {
      expect(parseCitation(text, ACTS)?.path, text).toEqual([seg]);
    }
    expect(parseCitation("чл. 143я от ЗПП", ACTS)?.path).toEqual([{ t: "art", n: 143, s: 30 }]);
  });
});

describe("a superscript straight on the number (#94)", () => {
  const seg = { t: "art", n: 166, sup: 1 } as const;

  it("slug and label match the pipeline", () => {
    expect(pathSlug([seg])).toBe("chl-166_1");
    expect(parsePathSlug("chl-166_1/al-2")).toEqual([seg, { t: "para", n: 2 }]);
    expect(pathLabel([seg], "ЗДвП")).toBe("чл. 166¹ от ЗДвП");
    expect(parsePathSlug("chl-166_0")).toBeNull();
    expect(parsePathSlug("chl-166a_1")).toBeNull();
  });

  it("parses „чл. 143¹¹, ал. 1“", () => {
    const r = parseCitation("чл. 143¹¹, ал. 1 ДОПК");
    expect(r?.path).toEqual([{ t: "art", n: 143, sup: 11 }, { t: "para", n: 1 }]);
  });
});

describe("slugs match the pages the site serves", () => {
  it("writes a §'s zone as a step before it, as the export does", () => {
    const p = [{ t: "sec", n: 1, zone: "dr" }, { t: "item", n: 3 }] as const;
    expect(pathSlug([...p])).toBe("dr/par-1/t-3");
    expect(parsePathSlug("dr/par-1/t-3")).toEqual([...p]);
    expect(parsePathSlug("par-1-dr/t-3")).toEqual([...p]); // older form
    expect(parsePathSlug("dr/chl-1")).toBeNull();
    expect(parsePathSlug("dr")).toBeNull();
    expect(parsePathSlug("dr/par-1-pzr")).toBeNull();
  });
});
