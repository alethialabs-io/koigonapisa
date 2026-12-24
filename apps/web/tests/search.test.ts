// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getIndex, getSearchIndex } from "@/lib/data";
import { pathSlug } from "@/lib/legal/path";
import { search, searchIndex, snippetOf, stem } from "@/lib/search";
import { matchActs } from "@/lib/search-acts";
import { parseLooseCitation } from "@/lib/search-cite";
import { editDistance, fold, toCyrillic } from "@/lib/search-text";
import { demoDataset } from "./helpers";

describe("stem", () => {
  const same = (...ws: string[]) => expect(new Set(ws.map(stem)).size, ws.join(", ")).toBe(1);
  it("meets the forms of one noun", () => {
    same("договор", "договора", "договорът", "договори", "договорите");
    same("закон", "закона", "законът", "закони", "законите");
    same("глоба", "глоби", "глобата", "глобите");
    same("задължение", "задължения", "задълженията", "задължението");
    same("наказание", "наказания", "наказанието");
    same("съд", "съдът", "съда");
  });
  it("leaves short words and numbers alone", () => {
    expect(stem("чл")).toBe("чл");
    expect(stem("2024")).toBe("2024");
  });
});

describe("search on the demo dataset", () => {
  const ds = demoDataset();
  const idx = searchIndex(ds.acts, ds.index.asOf);

  it("a citation query jumps to the provision", () => {
    const r = search(idx, "чл. 7 от ЗПП");
    expect(r.jump).toMatchObject({ act: "zpp", slug: "chl-7" });
  });

  it("finds words in any inflection and ANDs the terms", () => {
    const word = ds.acts[0]!.units.find((u) => u.versions.some((v) => (v.text ?? "").length > 40))!.versions.find((v) => v.text)!.text!.match(/[а-я]{6,}/u)![0];
    const r = search(idx, word);
    expect(r.total).toBeGreaterThan(0);
    const fallback = search(idx, `${word} несъществуващадума`);
    expect(fallback.partial).toBe(true);
    expect(fallback.total).toBe(r.total);
  });

  it("an empty query returns nothing", () => {
    expect(search(idx, "  ").hits).toEqual([]);
  });
});

describe("text helpers", () => {
  it("folds case and accents but keeps й", () => {
    expect(fold("ЗДвП")).toBe("здвп");
    expect(fold("ѝ Йордан")).toBe("и йордан");
  });
  it("transliterates Latin words, numbers with a letter suffix and nothing Cyrillic", () => {
    expect(toCyrillic("zakon za dvizhenieto po patishtata")).toBe("закон за движението по патищата");
    expect(toCyrillic("zdvp 189z")).toBe("здвп 189з");
    expect(toCyrillic("chl 45 zzd")).toBe("чл 45 ззд");
    expect(toCyrillic("чл. 45 ЗЗД")).toBe("чл. 45 ЗЗД");
  });
  it("counts typos, transpositions one, transliteration pairs nothing", () => {
    expect(editDistance("здвп", "здпв", 2)).toBe(1);
    expect(editDistance("обжалвне", "обжалване", 2)).toBe(1);
    expect(editDistance("патищата", "пътищата", 1, true)).toBe(0);
    expect(editDistance("абвгд", "еёжзи", 1)).toBe(2);
  });
});

describe("acts and citations as people type them", () => {
  const acts = [
    { slug: "zdvp", short: "ЗДвП", title: "Закон за движението по пътищата" },
    { slug: "zzd", short: "ЗЗД", title: "Закон за задълженията и договорите" },
    { slug: "kt", short: "КТ", title: "Кодекс на труда" },
    { slug: "zppck", short: "ЗППЦК", title: "Закон за публичното предлагане на ценни книжа" },
    { slug: "zdp", short: "ЗДП", title: "Закон за държавния протокол", automatic: true },
  ];
  it("finds an act by abbreviation, typo, Latin letters, title words and nickname", () => {
    for (const [q, slug] of [["ЗДвП", "zdvp"], ["здвп", "zdvp"], ["zdvp", "zdvp"], ["ЗДПВ", "zdvp"], ["закон за движ по път", "zdvp"], ["кодекса на труда", "kt"], ["трудовия кодекс", "kt"], ["zakon za zadalzheniyata", "zzd"]] as const)
      expect(matchActs(acts, q)[0]?.act.slug, q).toBe(slug);
  });
  it("reads citations in any order and spelling", () => {
    const at = (q: string) => {
      const c = parseLooseCitation(q, acts);
      return c ? `${c.act.slug}/${pathSlug(c.path)}` : null;
    };
    expect(at("чл. 189з ЗДвП")).toBe("zdvp/chl-189z");
    expect(at("189з здвп")).toBe("zdvp/chl-189z");
    expect(at("ЗДвП 189з ал. 2")).toBe("zdvp/chl-189z/al-2");
    expect(at("здвп чл 189з, ал 2, т 1")).toBe("zdvp/chl-189z/al-2/t-1");
    expect(at("§ 5 ПЗР ЗППЦК")).toBe("zppck/pzr/par-5");
    expect(at("ЗППЦК § 5 ПЗР")).toBe("zppck/pzr/par-5");
    expect(at("chl 45 zzd")).toBe("zzd/chl-45");
    expect(at("чл. 45 от Закона за задълженията и договорите")).toBe("zzd/chl-45");
    expect(at("срок 14 дни")).toBeNull();
    expect(at("чл. 5 зд")).toBeNull();
  });
  it("marks the matched words in a snippet", () => {
    const { snippet, marks } = snippetOf("Наказателното постановление се обжалва пред районния съд.", new Set([stem("постановление"), stem("обжалва")]));
    expect(marks.map(([a, b]) => snippet.slice(a, b))).toEqual(["постановление", "обжалва"]);
  });
});

describe.runIf(!getIndex().demo)("search on the real corpus", () => {
  const idx = getSearchIndex();

  it("ignores function words and falls back to the closest matches", () => {
    const r = search(idx, "срок за обжалване на наказателно постановление");
    expect(r.total).toBeGreaterThan(0);
    expect(search(idx, "медиация несъществуващадумаху").partial).toBe(true);
  });

  it("completes the last word as you type and corrects a typo", () => {
    expect(search(idx, "наказателно постановл", 5, 0, { prefix: true }).total).toBeGreaterThan(0);
    expect(search(idx, "наказателно постановлние").total).toBeGreaterThan(0);
  });
});
