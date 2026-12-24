// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { pathLabel } from "@/lib/legal/path";
import { qualifiersOf, checkDecree, checkReading, extractCitations, findDates, normaliseDecree, parseReading, readDecree, strippedReading, violationDate, type DecreeCheck, type DecreeReading } from "@/lib/legal/decree";
import { demoDataset } from "./helpers";

const ds = demoDataset();
const names = ds.index.acts.map((a) => ({ slug: a.slug, short: a.short, title: a.title }));
const cites = (s: string) => extractCitations(normaliseDecree(s), names).map((c) => `${pathLabel(c.path)} | ${c.act ?? c.actText ?? "-"}`);

describe("extractCitations", () => {
  it("reads one plain citation with an acronym", () => {
    expect(cites("в нарушение на чл. 7 от ЗПП")).toEqual(["чл. 7 | zpp"]);
  });

  it("reads an inflected full title", () => {
    expect(cites("по чл. 7 от Закона за примерните препратки.")).toEqual(["чл. 7 | zpp"]);
  });

  it("spreads the act over a chain joined by „и“, commas and „вр.“", () => {
    expect(cites("на основание чл. 5, ал. 1 и ал. 2 вр. чл. 7 от ЗПП")).toEqual(["чл. 5, ал. 1 | zpp", "чл. 5, ал. 2 | zpp", "чл. 7 | zpp"]);
  });

  it("expands bare siblings and ranges", () => {
    expect(cites("чл. 5, ал. 1 и 2 от ЗПП")).toEqual(["чл. 5, ал. 1 | zpp", "чл. 5, ал. 2 | zpp"]);
    expect(cites("чл. 5, т. 1 - 3 от ЗПП")).toEqual(["чл. 5, т. 1 | zpp", "чл. 5, т. 2 | zpp", "чл. 5, т. 3 | zpp"]);
  });

  it("does not read a year after an article as a sibling", () => {
    expect(cites("чл. 7, 2024 г. от ЗПП")).toEqual(["чл. 7 | -"]);
  });

  it("keeps an act outside the corpus as written", () => {
    expect(cites("нарушение на чл. 6, т. 1 от ЗДвП и чл. 53 от Закона за административните нарушения и наказания, като")).toEqual([
      "чл. 6, т. 1 | ЗДвП",
      "чл. 53 | Закона за административните нарушения и наказания",
    ]);
    expect(cites("чл. 183, ал. 1 ЗДвП")).toEqual(["чл. 183, ал. 1 | ЗДвП"]);
  });

  it("„от същия закон“ refers back to the act named before", () => {
    expect(cites("нарушение на чл. 7 от ЗПП, на основание чл. 5 от същия закон")).toEqual(["чл. 7 | zpp", "чл. 5 | zpp"]);
  });

  it("marks the role of a citation from the words before it", () => {
    const cs = extractCitations(normaliseDecree("е нарушил чл. 7 от ЗПП. На основание чл. 5 от ЗПП му налагам глоба"), names);
    expect(cs.map((c) => c.role)).toEqual(["violation", "basis"]);
  });

  it("reads § with its zone", () => {
    const [c] = extractCitations(normaliseDecree("§ 1, т. 2 от ДР на ЗПП"), names);
    expect(c?.path[0]).toMatchObject({ t: "sec", n: 1, zone: "dr" });
    expect(c?.act).toBe("zpp");
  });
});

describe("findDates", () => {
  const text = normaliseDecree(
    "НАКАЗАТЕЛНО ПОСТАНОВЛЕНИЕ № 23-1234-000567 от 14.03.2024 г. За това, че на 02.02.2024 г., около 14:30 ч., в гр. София, управлява МПС. АУАН от 05.02.2024 г.",
  );
  it("classifies the decree and violation dates", () => {
    const ds = findDates(text);
    expect(ds.map((d) => [d.iso, d.kind])).toEqual([
      ["2024-03-14", "decree"],
      ["2024-02-02", "violation"],
      ["2024-02-05", "other"],
    ]);
    expect(violationDate(ds)).toBe("2024-02-02");
  });
  it("reads dates written with month names and rejects impossible ones", () => {
    expect(findDates("на 5 април 2023 г. и 31.02.2023").map((d) => d.iso)).toEqual(["2023-04-05"]);
  });
  it("falls back to the earliest date before the decree", () => {
    expect(violationDate(findDates("постановление № 1 от 10.05.2023. Дата 03.03.2023, 01.04.2023"))).toBe("2023-03-03");
  });
});

describe("qualifiersOf", () => {
  it("keeps sentence and proposition qualifiers, once each", () => {
    expect(qualifiersOf("чл.185, ал.2 изр.2 във вр. с ал.1")).toEqual(["изр. 2"]);
    expect(qualifiersOf("чл. 27 пар 2 изр 1 пр.2 от РЕГЛАМЕНТ")).toEqual(["изр. 1", "пр. 2"]);
    expect(qualifiersOf("чл. 6, т. 1, предл. 2")).toEqual(["пр. 2"]);
    expect(qualifiersOf("чл. 140, ал. 1 от ЗДвП")).toEqual([]);
  });
});

describe("checkDecree on the demo dataset", () => {
  const asOf = ds.index.asOf;
  const decree = (s: string, date?: string) => checkDecree(ds, s, date, asOf) as DecreeCheck;

  it("says when the violation date is only a guess (round np-0, D5)", () => {
    const r = decree("Постановление № 1 от 01.02.2023. Дата 10.01.2021. Чл. 7 от ЗПП.");
    expect(r.date).toBe("2021-01-10");
    expect(r.dateSource).toBe("guessed");
  });

  it("checks each link on the violation date, not today", () => {
    const r = decree("Постановление № 1 от 01.02.2023. На 10.01.2021 г. е нарушил чл. 7 от ЗПП.");
    expect(r.type).toBe("decree");
    expect(r.date).toBe("2021-01-10");
    expect(r.dateSource).toBe("found");
    const [l] = r.links;
    expect(l?.result.type).toBe("verdict");
    expect(l?.result.type === "verdict" && l.result.verdict).toBe("ok");
    // чл. 7 was repealed in 2022: the decree date sees the change.
    expect(l?.later.map((x) => [x.when, x.verdict])).toEqual([["decree", "repealed"]]);
  });

  it("a given date overrides the one in the text", () => {
    const r = decree("На 10.01.2021 г. е нарушил чл. 7 от ЗПП.", "2023-06-01");
    expect(r.date).toBe("2023-06-01");
    expect(r.dateSource).toBe("given");
  });

  it("counts verdicts, uncovered acts and repeats", () => {
    const r = decree("нарушение на чл. 7 от ЗПП и чл. 6 от ЗДвП; отново чл. 7 от ЗПП", "2021-01-01");
    expect(r.counts).toMatchObject({ links: 2, ok: 1, uncovered: 1 });
    expect(r.links[0]?.count).toBe(2);
  });

  it("uses today, and says so, when the text has no date", () => {
    const r = decree("нарушение на чл. 7 от ЗПП");
    expect(r.dateSource).toBe("today");
    expect(r.date).toBe(asOf);
  });

  it("answers empty, bad date and no citations", () => {
    expect(checkDecree(ds, "  ", undefined, asOf).type).toBe("empty");
    expect(checkDecree(ds, "чл. 7 от ЗПП", "2024-13-01", asOf).type).toBe("bad-date");
    expect(checkDecree(ds, "Няма препратки тук, 01.01.2020.", undefined, asOf).type).toBe("no-citations");
  });
});

describe("reading in the browser, checking on the server", () => {
  const asOf = ds.index.asOf;
  const text = "Постановление № 1 от 01.02.2023. На 10.01.2021 г., около 10:00 ч., Иван Петров нарушил чл. 7 от ЗПП и чл. 6 от ЗДвП; по чл. от същия.";

  it("the stripped reading carries no text around the dates, and checks the same", () => {
    const reading = readDecree(text, names)!;
    const sent = JSON.parse(JSON.stringify(strippedReading(reading))) as unknown;
    expect(JSON.stringify(sent)).not.toContain("Петров");
    const parsed = parseReading(sent) as DecreeReading;
    expect(typeof parsed).toBe("object");
    const viaServer = checkReading(ds, parsed, undefined, asOf) as DecreeCheck;
    const direct = checkDecree(ds, text, undefined, asOf) as DecreeCheck;
    expect(viaServer.links.map((l) => l.result)).toEqual(direct.links.map((l) => l.result));
    expect(viaServer.date).toBe("2021-01-10");
  });

  it("lists a citation it cannot read instead of dropping it", () => {
    const r = checkDecree(ds, text, undefined, asOf) as DecreeCheck;
    expect(r.unread.map((u) => u.raw)).toEqual(["чл. от същия."]);
  });

  it("rejects malformed readings and never trusts an unknown act slug", () => {
    expect(typeof parseReading({ citations: [{ raw: "x", path: [{ t: "art", n: -1 }] }], dates: [] })).toBe("string");
    expect(typeof parseReading({ citations: "x", dates: [] })).toBe("string");
    const forged = parseReading({ citations: [{ raw: "чл. 7", path: [{ t: "art", n: 7 }], act: "no-such-act" }], dates: [] }) as DecreeReading;
    const r = checkReading(ds, forged, "2021-01-01", asOf) as DecreeCheck;
    expect(r.links[0]?.result.type).toBe("uncovered");
  });
});
