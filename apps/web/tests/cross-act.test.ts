// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getAct } from "@/lib/data";
import { targetHrefs, targetsFor } from "@/lib/view";

/** #112: a finding on ЗОП whose target is in НК links to the НК provision and its history. */
// the data layer loads acts on demand (#137): the first test reads ЗОП and НК from disk cold
describe("cross-act findings", { timeout: 30_000 }, () => {
  it("link to the cited act's provision", () => {
    const zop = getAct("zop")!;
    const f = zop.findings.find((x) => x.tgt.act === "nk");
    expect(f, "a ЗОП → НК finding").toBeDefined();
    const key = `nk/${f!.tgt.slug}`;
    expect(targetHrefs([f!])[key]).toBe(`/akt/nk/${f!.tgt.slug}`);
    expect(Object.keys(targetsFor([f!]))).toContain(key);
  });

  it("ЗДвП's citations of the Закон за пътищата resolve to ЗП's own provisions", () => {
    const zdvp = getAct("zdvp")!;
    const zp = getAct("zp")!;
    expect(zp, "ЗП is in the corpus").toBeDefined();
    const toZp = zdvp.references.filter((r) => r.tgt.act === "zp" && r.tgt.slug);
    expect(toZp.length).toBeGreaterThan(100);
    const units = new Set(zp.units.map((u) => u.slug));
    // чл. 179, ал. 3 "по чл. 10, ал. 2 от Закона за пътищата" (the vignette fee)
    expect(toZp.map((r) => r.tgt.slug)).toContain("chl-10/al-2");
    expect(units.has("chl-10/al-2")).toBe(true);
  });

  it("НПК's citation of the police authorities in ЗМВР resolves to ЗМВР's own provision", () => {
    const npk = getAct("npk")!;
    const zmvr = getAct("zmvr")!;
    expect(zmvr, "ЗМВР is in the corpus").toBeDefined();
    // чл. 194, ал. 1, т. 2 "… по чл. 142, ал. 1, т. 1 от Закона за Министерството на вътрешните работи"
    const r = npk.references.find((x) => x.tgt.act === "zmvr" && x.tgt.slug === "chl-142/al-1/t-1");
    expect(r, "НПК → ЗМВР чл. 142, ал. 1, т. 1").toBeDefined();
    expect(zmvr.units.some((u) => u.slug === "chl-142/al-1/t-1")).toBe(true);
  });

  it("КСО's citation of the grounds for ending a civil service resolves to ЗДСл's own provision", () => {
    const kso = getAct("kso")!;
    const zdsl = getAct("zdsl")!;
    expect(zdsl, "ЗДСл is in the corpus").toBeDefined();
    // чл. 54б, ал. 3 "… чл. 103, ал. 1, т. 1, 2 и 5, чл. 105, … от Закона за държавния служител"
    const r = kso.references.find((x) => x.tgt.act === "zdsl" && x.tgt.slug === "chl-105");
    expect(r, "КСО → ЗДСл чл. 105").toBeDefined();
    expect(zdsl.units.some((u) => u.slug === "chl-105")).toBe(true);
    // чл. 7, ал. 2, т. 8: voided by КС Решение № 3/2019, whose note the seed never closes
    const t8 = zdsl.units.find((u) => u.slug === "chl-7/al-2/t-8")!;
    expect(t8.versions.at(-1)!.status).toBe("voided");
  });

  it("КСО's citation of the military service act resolves to ЗОВСРБ's own provision", () => {
    const kso = getAct("kso")!;
    const zovsrb = getAct("zovsrb")!;
    expect(zovsrb, "ЗОВСРБ is in the corpus").toBeDefined();
    // чл. 26а, т. 3 "по чл. 230 и чл. 231, ал. 1 от Закона за отбраната и въоръжените сили …"
    const r = kso.references.find((x) => x.tgt.act === "zovsrb" && x.tgt.slug === "chl-230");
    expect(r, "КСО → ЗОВСРБ чл. 230").toBeDefined();
    expect(zovsrb.units.some((u) => u.slug === "chl-230")).toBe(true);
  });

  it("ЗДвП's citations of the insurance fines resolve to КЗ's own provisions", () => {
    const zdvp = getAct("zdvp")!;
    const kz = getAct("kz")!;
    expect(kz, "КЗ is in the corpus").toBeDefined();
    // "по чл. 638, ал. 4 или 6 от Кодекса за застраховането" (чл. 167а, ал. 4 and others)
    const r = zdvp.references.find((x) => x.tgt.act === "kz" && x.tgt.slug === "chl-638/al-4");
    expect(r, "ЗДвП → КЗ чл. 638, ал. 4").toBeDefined();
    expect(kz.units.some((u) => u.slug === "chl-638/al-4")).toBe(true);
  });

  it("the Labour Code's citations of child protection resolve to ЗЗДет's own provision", () => {
    const kt = getAct("kt")!;
    const zzdet = getAct("zzdet")!;
    expect(zzdet, "ЗЗДет is in the corpus").toBeDefined();
    // чл. 163, ал. 7 "… по реда на чл. 26 от Закона за закрила на детето"
    const r = kt.references.find((x) => x.tgt.act === "zzdet" && x.tgt.slug === "chl-26");
    expect(r, "КТ → ЗЗДет чл. 26").toBeDefined();
    expect(zzdet.units.some((u) => u.slug === "chl-26")).toBe(true);
  });

  it("ЗЗДет's чл. 45, ал. 7 carries the fines of 2009", () => {
    const zzdet = getAct("zzdet")!;
    // ДВ бр. 36/2003, § 29 quotes „200лв.“; it and the two steps built on it (бр. 38/2006,
    // § 33; бр. 14/2009, § 37) apply
    const al7 = zzdet.units.find((u) => u.slug === "chl-45/al-7")!;
    expect(al7.versions.at(-1)!.text ?? "").toContain("от 500 до 1000 лв.");
    expect(al7.versions.at(-1)!.text ?? "").toContain("от 1000 до 2000 лв.");
  });

  it("КЗ's citations of the supervisor's registers resolve to ЗКФН's own provision", () => {
    const kz = getAct("kz")!;
    const zkfn = getAct("zkfn")!;
    expect(zkfn, "ЗКФН is in the corpus").toBeDefined();
    // чл. 318, ал. 1 "в регистъра по чл. 30, ал. 1, т. 12 от Закона за Комисията за финансов надзор"
    const r = kz.references.find((x) => x.tgt.act === "zkfn" && x.tgt.slug === "chl-30/al-1/t-12");
    expect(r, "КЗ → ЗКФН чл. 30, ал. 1, т. 12").toBeDefined();
    expect(zkfn.units.some((u) => u.slug === "chl-30/al-1/t-12")).toBe(true);
  });

  it("ЗКФН чл. 13, ал. 1 has т. 44 – 54 after the numbering clashes of 2023 and 2025", () => {
    const zkfn = getAct("zkfn")!;
    // бр. 84 and 85/2023 both create т. 44; бр. 54/2025 and 67/2025 move the second to т. 48
    for (let n = 44; n <= 54; n++) {
      const u = zkfn.units.find((x) => x.slug === `chl-13/al-1/t-${n}`);
      expect(u?.versions.at(-1)?.status, `т. ${n}`).toBe("live");
    }
    const t48 = zkfn.units.find((x) => x.slug === "chl-13/al-1/t-48")!;
    expect(t48.versions.at(-1)!.text ?? "").toContain("Регламент (ЕС) 2020/852");
  });

  it("КСО's citations of the markets act resolve to ЗПФИ's own provisions", () => {
    const kso = getAct("kso")!;
    const zpfi = getAct("zpfi")!;
    expect(zpfi, "ЗПФИ is in the corpus").toBeDefined();
    // чл. 123г¹ "… чл. 65, ал. 1, т. 7, чл. 69, ал. 2 … от Закона за пазарите на финансови инструменти"
    const r = kso.references.find((x) => x.tgt.act === "zpfi" && x.tgt.slug === "chl-65/al-1/t-7");
    expect(r, "КСО → ЗПФИ чл. 65, ал. 1, т. 7").toBeDefined();
    expect(zpfi.units.some((u) => u.slug === "chl-65/al-1/t-7")).toBe(true);
    // its дялове nest in their части, as the promulgated text has them (ДВ бр. 64/2020 on)
    expect(zpfi.units.some((u) => u.slug === "chast-2/dyal-6")).toBe(true);
  });

  it("КЗ чл. 304, ал. 5 cites a number two ЗКФН points hold: an ambiguous finding", () => {
    const kz = getAct("kz")!;
    const zkfn = getAct("zkfn")!;
    // ДВ бр. 63/2025, § 98 creates „нова т. 11“ where т. 11 has stood since бр. 102/2015
    const t11 = zkfn.units.find((u) => u.slug === "chl-30/al-1/t-11")!;
    expect(t11.parallel?.at(-1)?.status).toBe("live");
    const f = kz.findings.find((x) => x.kind === "ambiguous" && x.tgt.slug === "chl-30/al-1/t-11");
    expect(f, "КЗ → ЗКФН чл. 30, ал. 1, т. 11").toBeDefined();
    expect(f!.tier).toBe("probable");
    expect(f!.anchors.length).toBeGreaterThanOrEqual(3);
  });

  it("ТЗ's citations of the workers' information act resolve to ЗИКРСМП's own provisions", () => {
    const tz = getAct("tz")!;
    const zik = getAct("zikrsmp")!;
    expect(zik, "ЗИКРСМП is in the corpus").toBeDefined();
    // "чл. 17, 18, 19, 29 и 30 от Закона за информиране и консултиране с работниците …"
    const r = tz.references.find((x) => x.tgt.act === "zikrsmp" && x.tgt.slug === "chl-17");
    expect(r, "ТЗ → ЗИКРСМП чл. 17").toBeDefined();
    expect(zik.units.some((u) => u.slug === "chl-17")).toBe(true);
  });

  it("КСО's citations of the credit institutions act resolve to ЗКИ's own provisions", () => {
    const kso = getAct("kso")!;
    const zki = getAct("zki")!;
    expect(zki, "ЗКИ is in the corpus").toBeDefined();
    // чл. 123а, ал. 2, т. 5 "по чл. 103, ал. 2, т. 16 или 24 от Закона за кредитните институции"
    const r = kso.references.find((x) => x.tgt.act === "zki" && x.tgt.slug === "chl-103/al-2/t-16");
    expect(r, "КСО → ЗКИ чл. 103, ал. 2, т. 16").toBeDefined();
    expect(zki.units.some((u) => u.slug === "chl-103/al-2/t-16")).toBe(true);
  });

  it("ЗКИ чл. 14, ал. 2 reads the markets act's чл. 6 since the ЗПФИ's own § 9а", () => {
    const zki = getAct("zki")!;
    // бр. 52/2007 adds § 9а ("Навсякъде в закона думите „чл. 54, ал. 2 и 3 от ЗППЦК“ …"),
    // which бр. 15/2018 then changes to "чл. 6, ал. 2 и 3"
    const u = zki.units.find((x) => x.slug === "chl-14/al-2")!;
    expect(u.versions.at(-1)!.text ?? "").toContain(
      "чл. 6, ал. 2 и 3 от Закона за пазарите на финансови инструменти",
    );
  });

  it("ЗКИ чл. 28о cites points of чл. 28н, ал. 1, which has none: a dangling finding", () => {
    const zki = getAct("zki")!;
    // бр. 67/2026: the forms of merger are in чл. 28н, ал. 2, т. 1 and 2
    const f = zki.findings.find(
      (x) =>
        x.kind === "dangling" && x.src.slug === "chl-28o/al-3" && x.tgt.slug === "chl-28n/al-1/t-2",
    );
    expect(f, "ЗКИ чл. 28о, ал. 3 → чл. 28н, ал. 1, т. 2").toBeDefined();
    expect(f!.tier).toBe("probable");
  });

  it("ЗКИ чл. 152в, ал. 1 cites чл. 50 of the PEPP Regulation, not its own: no finding", () => {
    const zki = getAct("zki")!;
    // "… глави IV и V, чл. 50 и глава VII от същия регламент" (ДВ бр. 85/2023)
    expect(zki.findings.some((x) => x.src.slug === "chl-152v/al-1")).toBe(false);
    const r = zki.references.find(
      (x) => x.src.slug === "chl-152v/al-1" && x.quote === "чл. 50",
    );
    expect(r, "ЗКИ чл. 152в, ал. 1 → чл. 50").toBeDefined();
    expect(r!.tgt.act).toBe("unresolved");
  });

  it("КСО's citations of the money laundering act resolve to ЗМИП's own provisions", () => {
    const kso = getAct("kso")!;
    const zmip = getAct("zmip")!;
    expect(zmip, "ЗМИП is in the corpus").toBeDefined();
    // чл. 344, ал. 12 "… чл. 122 от Закона за мерките срещу изпирането на пари"
    const r = kso.references.find((x) => x.tgt.act === "zmip" && x.tgt.slug === "chl-122");
    expect(r, "КСО → ЗМИП чл. 122").toBeDefined();
    expect(zmip.units.some((u) => u.slug === "chl-122")).toBe(true);
  });

  it("ЗМИП чл. 9б is the old чл. 9в since ДВ бр. 84/2023, which also brought its ал. 1 – 5 into force", () => {
    const zmip = getAct("zmip")!;
    // "Досегашният чл. 9в става чл. 9б и в него се правят следните изменения …" (§ 6); § 59
    // repeals the six-month deferral of чл. 9в, ал. 1 – 5 (бр. 60/2023, § 30, ал. 1, т. 1)
    const al1 = zmip.units.find((x) => x.slug === "chl-9b/al-1")!;
    expect(al1.versions.at(-1)!.text ?? "").toContain("по чл. 4, т. 16");
    const al8 = zmip.units.find((x) => x.slug === "chl-9b/al-8")!;
    expect(al8.versions.at(-1)!.text ?? "").toContain("наредба на министъра на правосъдието");
    expect(zmip.units.some((u) => u.slug === "chl-9g/al-7")).toBe(true);
  });

  it("ЗМИП чл. 30, ал. 1, т. 1 reads euro: „2000 лв.“ in ДВ is „2 000 лв.“ in the text", () => {
    const zmip = getAct("zmip")!;
    const u = zmip.units.find((x) => x.slug === "chl-30/al-1/t-1")!;
    const text = u.versions.at(-1)!.text ?? "";
    expect(text).toContain("1000 евро");
    expect(text).not.toContain("лв.");
  });

  it("ЗМИП чл. 46, ал. 1, т. 5 still cites ал. 5, which ДВ бр. 84/2023 put before the old one", () => {
    const zmip = getAct("zmip")!;
    const f = zmip.findings.find(
      (x) => x.kind === "misdirected" && x.src.slug === "chl-46/al-1/t-5" && x.tgt.slug === "chl-46/al-5",
    );
    expect(f, "ЗМИП чл. 46, ал. 1, т. 5 → ал. 5").toBeDefined();
    expect(f!.tier).toBe("probable");
  });

  it("ЗКПО's and ЗПФИ's citations of the accounting act resolve to ЗСч's own provisions", () => {
    const zkpo = getAct("zkpo")!;
    const zpfi = getAct("zpfi")!;
    const zsch = getAct("zsch")!;
    expect(zsch, "ЗСч is in the corpus").toBeDefined();
    const units = new Set(zsch.units.map((u) => u.slug));
    // ЗКПО чл. 92, ал. 8 "по чл. 52б, ал. 1 или 4 от Закона за счетоводството"
    const r = zkpo.references.find((x) => x.src.slug === "chl-92/al-8" && x.tgt.act === "zsch");
    expect(r, "ЗКПО чл. 92, ал. 8 → ЗСч").toBeDefined();
    expect(units.has(r!.tgt.slug)).toBe(true);
    // ЗПФИ ДР § 1, ал. 1, т. 26 "по смисъла на § 1, т. 2 от Закона за счетоводството": the ДР
    const d = zpfi.references.find((x) => x.src.slug === "dr/par-1/al-1/t-26" && x.tgt.act === "zsch");
    expect(d, "ЗПФИ ДР § 1, ал. 1, т. 26 → ЗСч").toBeDefined();
    expect(d!.tgt.slug).toBe("dr/par-1/t-2");
  });

  it("ЗСч чл. 76, ал. 1 keeps the title of the audit act whole (ДВ бр. 72/2024, § 27; бр. 79/2024, § 124)", () => {
    const zsch = getAct("zsch")!;
    const u = zsch.units.find((x) => x.slug === "chl-76/al-1")!;
    const text = u.versions.at(-1)!.text ?? "";
    expect(text).toContain("независим финансов одит или ангажимент за изразяване на сигурност");
    expect(text).toContain(
      "Закона за независимия финансов одит и изразяването на сигурност по устойчивостта, се наказва",
    );
  });

  it("ЗСч чл. 48 – 52 enter into force on 1.01.2017, a year after the act (ДВ бр. 95/2015, § 29)", () => {
    const zsch = getAct("zsch")!;
    const u = zsch.units.find((x) => x.slug === "chl-49")!;
    const first = u.versions.find((v) => v.status === "live")!;
    expect(first.span.from).toBe("2017-01-01");
  });

  it("ЗСч ПЗР § 11, ал. 2 still cites чл. 34, ал. 2, renumbered by ДВ бр. 37/2019", () => {
    const zsch = getAct("zsch")!;
    const f = zsch.findings.find((x) => x.src.slug === "pzr/par-11/al-2" && x.tgt.slug === "chl-34/al-2");
    expect(f, "ЗСч ПЗР § 11, ал. 2 → чл. 34, ал. 2").toBeDefined();
    expect(f!.kind).toBe("misdirected");
    expect(f!.tier).toBe("probable");
  });

  it("ТЗ's and ЗКИ's citations of the bank insolvency act resolve to ЗБН's own provisions", () => {
    const tz = getAct("tz")!;
    const zbn = getAct("zbn")!;
    expect(zbn, "ЗБН is in the corpus").toBeDefined();
    const units = new Set(zbn.units.map((u) => u.slug));
    // ТЗ чл. 655, ал. 1, т. 6 "по чл. 29, ал. 1, т. 6 или 7 и чл. 44, т. 3 от Закона за
    // банковата несъстоятелност"
    const r = tz.references.filter((x) => x.src.slug === "chl-655/al-1/t-6" && x.tgt.act === "zbn");
    expect(r.map((x) => x.tgt.slug)).toEqual(["chl-29/al-1/t-6", "chl-29/al-1/t-7", "chl-44/t-3"]);
    for (const x of r) expect(units.has(x.tgt.slug)).toBe(true);
  });

  it("ЗБН чл. 25, ал. 2 gets a new т. 1 and its points move down (ДВ бр. 103/2017, § 11)", () => {
    const zbn = getAct("zbn")!;
    const text = (slug: string) => zbn.units.find((u) => u.slug === slug)!.versions.at(-1)!.text;
    expect(text("chl-25/al-2/t-1")).toContain("служебно от Фонда за гарантиране на влоговете");
    expect(text("chl-25/al-2/t-3")).toContain("с писмена декларация на лицето");
    // чл. 26, ал. 2, т. 2 "по реда на чл. 25, ал. 2, т. 3", as the same § rewrote it
    expect(zbn.findings.some((f) => f.src.slug === "chl-26/al-2/t-2")).toBe(false);
  });

  it("ЗБН ДР § 1: ДВ бр. 62/2015 puts a new т. 6 and moves т. 6 and 7 down, as later laws count them", () => {
    const zbn = getAct("zbn")!;
    const text = (slug: string) => zbn.units.find((u) => u.slug === slug)!.versions.at(-1)!.text;
    expect(text("dr/par-1/t-6")).toContain("Микро-, малко и средно предприятие");
    expect(text("dr/par-1/t-7")).toContain("Произход от банката");
    expect(text("dr/par-1/t-8")).toContain("ТАРГЕТ2БНБ");
    // бр. 22/2018 creates т. 9 after them
    expect(text("dr/par-1/t-9")).toContain("Разумен срок");
  });

  it("ЗБН чл. 60а, ал. 2 and чл. 60б, ал. 4 cite алинеи the КС voided (Решение № 8/2021)", () => {
    const zbn = getAct("zbn")!;
    for (const [src, tgt] of [
      ["chl-60a/al-2", "chl-60a/al-1"],
      ["chl-60b/al-4", "chl-60b/al-3"],
    ]) {
      const f = zbn.findings.find((x) => x.src.slug === src && x.tgt.slug === tgt);
      expect(f, `ЗБН ${src} → ${tgt}`).toBeDefined();
      expect(f!.kind).toBe("ks-voided");
    }
  });

  it("ЗБН ПЗР § 6, ал. 1: „§ 46, ал. 7“ is of the Закон за банките's ЗИД it names, not of ЗБН", () => {
    const zbn = getAct("zbn")!;
    expect(zbn.findings.some((f) => f.src.slug === "pzr/par-6/al-1")).toBe(false);
  });

  it("ЗБН: amendments put in force months after their issue apply from that day (ДВ бр. 36/2004, § 63; бр. 31/2005, § 11)", () => {
    const zbn = getAct("zbn")!;
    const from = (slug: string, words: string) =>
      zbn.units.find((u) => u.slug === slug)!.versions.find((v) => (v.text ?? "").includes(words))!.span.from;
    // "влизат в сила в срок три месеца от обнародването" (ДВ бр. 36/2004, 30.04.2004)
    expect(from("chl-79/al-4", "службата по вписванията")).toBe("2004-07-31");
    // "влиза в сила 6 месеца от обнародването" (ДВ бр. 31/2005, 8.04.2005)
    expect(zbn.units.find((u) => u.slug === "chl-8/al-3")!.versions.find((v) => v.status === "live")!.span.from).toBe(
      "2005-10-09",
    );
  });

  it("ЗКФН's citations of the public offering act resolve to ЗППЦК's own provisions", () => {
    const zkfn = getAct("zkfn")!;
    const zppck = getAct("zppck")!;
    expect(zppck, "ЗППЦК is in the corpus").toBeDefined();
    const units = new Set(zppck.units.map((u) => u.slug));
    const r = zkfn.references.filter((x) => x.tgt.act === "zppck" && x.tgt.slug);
    expect(r.length).toBeGreaterThan(0);
    for (const x of r) expect(units.has(x.tgt.slug), x.tgt.slug).toBe(true);
  });

  it("ЗППЦК чл. 221, ал. 1, т. 3 cites чл. 89к, ал. 4, which ДВ бр. 64/2020 wrote with two алинеи", () => {
    const zppck = getAct("zppck")!;
    const f = zppck.findings.find((x) => x.src.slug === "chl-221/al-1/t-3" && x.tgt.slug === "chl-89k/al-4");
    expect(f).toBeDefined();
    expect(f!.kind).toBe("dangling");
    // чл. 124, ал. 3 "по ал. 1, т. 5": the balance sheet is ал. 2, т. 5 (ДВ бр. 39/2005)
    expect(zppck.findings.some((x) => x.src.slug === "chl-124/al-3" && x.tgt.slug === "chl-124/al-1/t-5")).toBe(true);
  });

  it("ЗППЦК: no finding on words the same law wrote ahead of the cited text, nor on „буква „в“ и е разкрил“", () => {
    const zppck = getAct("zppck")!;
    // чл. 120 "по чл. 115, ал. 5 и 8": бр. 26/2020 wrote both (§§ 9 and 16)
    expect(zppck.findings.some((x) => x.src.slug === "chl-120")).toBe(false);
    // чл. 221, ал. 1, т. 4 "чл. 115, ал. 13": the same law renumbered ал. 11 as ал. 13
    expect(zppck.findings.some((x) => x.src.slug === "chl-221/al-1/t-4")).toBe(false);
    expect(zppck.findings.some((x) => x.src.slug === "chl-100k/al-2/t-1/b-a/b-bb")).toBe(false);
  });

  it("ЗПФ: a word struck after its anchor (ДВ бр. 112/2026, § 40, т. 1, б. „л“)", () => {
    const zpf = getAct("zpf")!;
    expect(zpf, "ЗПФ is in the corpus").toBeDefined();
    // ДР § 1, т. 42: „след думите „разходване или“ думата „временно“ се заличава“, from 1.01.2027
    const v = zpf.units.find((u) => u.slug === "dr/par-1/t-42")!.versions;
    expect(v.find((x) => x.span.from === "2014-01-01")?.text ?? "").toContain("разходване или временно съхраняване");
    expect(v.at(-1)!.text ?? "").toContain("разходване или съхраняване");
  });

  it("ЗЛЗ чл. 101, ал. 6 cites ал. 5, which Решение № 11 на КС (ДВ бр. 51/2001) voided", () => {
    const zlz = getAct("zlz")!;
    expect(zlz, "ЗЛЗ is in the corpus").toBeDefined();
    const al5 = zlz.units.find((u) => u.slug === "chl-101/al-5")!;
    expect(al5.versions.at(-1)!.status).toBe("voided");
    expect(al5.versions.at(-1)!.span.from).toBe("2001-06-09");
    const f = zlz.findings.find((x) => x.src.slug === "chl-101/al-6" && x.tgt.slug === "chl-101/al-5");
    expect(f).toBeDefined();
    expect(f!.kind).toBe("ks-voided");
    // the same ruling struck words of чл. 109, ал. 1, т. 3, not the point
    const t3 = zlz.units.find((u) => u.slug === "chl-109/al-1/t-3")!;
    const in2001 = t3.versions.find((v) => v.span.from === "2001-06-09");
    expect(in2001?.text ?? "").not.toContain("след одобрение или по предложение на министъра");
  });

  it("ЗПУПС: the euro amounts „навсякъде“ and the regulations replaced (ДВ бр. 45/2022, 54/2025, 64/2025)", () => {
    const z = getAct("zpups")!;
    expect(z, "ЗПУПС is in the corpus").toBeDefined();
    const last = (slug: string) => z.units.find((u) => u.slug === slug)!.versions.at(-1)!.text ?? "";
    // бр. 64/2025, § 12: „300 лв.“ becomes „150 евро“ everywhere in the text before т. 1
    expect(last("chl-48")).not.toContain("300 лв.");
    // бр. 45/2022, § 7: the act prints „(OB, L266/11“; Regulation 924/2009 gives way to 2021/1230
    expect(last("chl-167/al-2")).toContain("Регламент (ЕС) 2021/1230");
    // бр. 54/2025, § 9, т. 6, б. „а“: Regulation 2015/847 gives way to 2023/1113
    expect(last("chl-69/al-3")).toMatch(/^Изискванията на Регламент \(ЕС\) 2023\/1113/);
  });

  it("ЗЛЗ: the base's amounts read as denominated, and „Кодека на труда“ is КТ (ДВ бр. 108/2000, 72/2015)", () => {
    const zlz = getAct("zlz")!;
    // чл. 111, ал. 4 "300 млн. лв." in old leva is „300 хил. лв.“, which бр. 108/2000 replaces
    const v = zlz.units.find((u) => u.slug === "chl-111/al-4")!.versions;
    expect(v.some((x) => (x.text ?? "").includes("1 млн. лв."))).toBe(true);
    // чл. 81а "съгласно чл. 137 от Кодека на труда": no dangling чл. 137 of ЗЛЗ
    expect(zlz.findings.some((x) => x.src.slug === "chl-81a")).toBe(false);
    expect(zlz.references.some((x) => x.src.slug === "chl-81a" && x.tgt.act === "kt")).toBe(true);
  });

  it("ЗЕУ: the ministries renamed „в останалите текстове на закона“ (ДВ бр. 82/2009, 15/2022)", () => {
    const zeu = getAct("zeu")!;
    expect(zeu, "ЗЕУ is in the corpus").toBeDefined();
    const text = (slug: string, from: string) =>
      zeu.units.find((u) => u.slug === slug)!.versions.find((v) => v.span.from === from)?.text ?? "";
    // бр. 82/2009, § 5, т. 1: the minister of the state administration becomes the minister of transport
    expect(text("chl-12/al-1", "2009-10-16")).toMatch(/^Министърът на транспорта, информационните технологии и съобщенията/);
    // бр. 15/2022, § 9, т. 2 before т. 1: the agency's chair becomes the minister, not „председателя на Министерство …“
    const dr2 = text("dr/par-2", "2022-02-22");
    expect(dr2).toContain("по предложение на министъра на електронното управление");
    expect(dr2).not.toContain("председателя на Министерство");
    // бр. 50/2016, § 20 quotes „самия“: чл. 34, ал. 2, т. 3 reads „самият“, and the words go
    expect(text("chl-34/al-2/t-3", "2016-07-01")).not.toContain("самият електронен документ");
  });

  it("ЗЕТ, ЗВПКИИП, ЗПУО: readings of ДВ бр. 96/2020, 37/2019 and 12/2021", () => {
    const zet = getAct("zet")!;
    expect(zet, "ЗЕТ is in the corpus").toBeDefined();
    // бр. 96/2020, § 2 prints „Глава седма „a“" with a Latin letter: глава седма „а“, not a second глава седма
    expect(zet.units.some((u) => u.slug === "glava-7a")).toBe(true);
    const z = getAct("zvpkiip")!;
    expect(z, "ЗВПКИИП is in the corpus").toBeDefined();
    // бр. 37/2019, § 42, т. 5: „на ФПБ, съответно“ and the comma after „ФПИП“ struck
    const al5 = z.units.find((u) => u.slug === "chl-136/al-5")!.versions.at(-1)!.text ?? "";
    expect(al5).toContain("средства на ФПИП могат");
    expect(getAct("zpuo"), "ЗПУО is in the corpus").toBeDefined();
  });

  it("ЗВО чл. 42, ал. 9 still cites ал. 7, which ДВ бр. 41/2007 renumbered as ал. 8", () => {
    const zvo = getAct("zvo")!;
    expect(zvo, "ЗВО is in the corpus").toBeDefined();
    for (const t of ["chl-42/al-9/t-1", "chl-42/al-9/t-5"]) {
      const f = zvo.findings.find((x) => x.src.slug === t && x.tgt.slug === "chl-42/al-7");
      expect(f, t).toBeDefined();
      expect(f!.kind).toBe("misdirected");
    }
    // ДР § 4к, ал. 8 (ДВ бр. 17/2020) cites a чл. 57а the law never had
    const d = zvo.findings.find((x) => x.src.slug === "dr/par-4k/al-8" && x.tgt.slug === "chl-57a");
    expect(d?.kind).toBe("dangling");
    expect(zvo.units.some((u) => u.slug === "chl-57a")).toBe(false);
  });

  it("ЗЗ: Решение № 14/2022 of the КС, and the readings of ДВ бр. 98/2010", () => {
    const zz = getAct("zz")!;
    expect(zz, "ЗЗ is in the corpus").toBeDefined();
    const last = (slug: string) => zz.units.find((u) => u.slug === slug)!.versions.at(-1)!.text ?? "";
    // чл. 158, ал. 5, изр. трето, voided by the КС (ДВ бр. 94/2022)
    expect(last("chl-158/al-5")).not.toContain("форсмажорни обстоятелства");
    // бр. 98/2010, § 62: „медицинска сестра“, „акушерка“ и „лекарски асистент“
    expect(last("chl-175/al-2")).toContain("„медицинска сестра“, „акушерка“ и „лекарски асистент“");
    // § 79: the end of the range „чл. 209 - 228б“ becomes 228в
    expect(last("chl-229/al-1")).toMatch(/209 [-–] 228в/);
  });

  it("ЗВО: the chapter on accreditation of ДВ бр. 60/1999 replaces the base's, and the 2004 renames reach чл. 10", () => {
    const zvo = getAct("zvo")!;
    const last = (slug: string) => zvo.units.find((u) => u.slug === slug)!.versions.at(-1)!;
    expect(zvo.units.find((u) => u.slug === "glava-10")).toBeDefined();
    // § 64 of бр. 60/1999 and § 6 of бр. 48/2004: „министърът на образованието и науката“
    expect(last("chl-10/al-1").text).toContain("министърът на образованието и науката");
    // „Алинея 2 се заличава“ (бр. 60/1999, § 40, т. 2): чл. 63, ал. 2 repealed in 1999
    const al2 = zvo.units.find((u) => u.slug === "chl-63/al-2");
    expect(al2?.versions.some((v) => v.status === "repealed" && v.span.from === "1999-07-02")).toBe(true);
  });

  it("ЗЗО: transitional provisions cite articles later repealed, and the base's fines read as denominated", () => {
    const zzo = getAct("zzo")!;
    expect(zzo, "ЗЗО is in the corpus").toBeDefined();
    // ПЗР § 19е „проектите по чл. 22, ал. 3“; ал. 3 repealed from 1.01.2008 (ДВ бр. 113/2007)
    const f = zzo.findings.find((x) => x.src.slug === "pzr/par-19e" && x.tgt.slug === "chl-22/al-3");
    expect(f?.kind).toBe("repealed");
    // чл. 104, ал. 1: „от 50 000 до 100 000 лв.“ of 1998 is „от 50 до 100 лв.“; бр. 110/1999 then
    // put „500 до 1000 лв.“, one dot after the abbreviation
    const v = zzo.units.find((u) => u.slug === "chl-104/al-1")!.versions;
    expect(v[0]!.text).toContain("от 50 до 100 лв.");
    expect(v.some((x) => (x.text ?? "").endsWith("от 500 до 1000 лв."))).toBe(true);
    // ДР § 1б: „член 1, буква „в“ от посочения регламент“ is Regulation 883/2004's
    expect(zzo.findings.some((x) => x.src.slug === "dr/par-1b/t-2/b-a")).toBe(false);
  });

  it("ЗДАНС: ДР § 1, т. 5 follows the anti-corruption law through its renames (ДВ бр. 84/2023 – 51/2026)", () => {
    const z = getAct("zdans")!;
    expect(z, "ЗДАНС is in the corpus").toBeDefined();
    const v = z.units.find((u) => u.slug === "dr/par-1/t-5")!.versions;
    // бр. 84/2023, § 23, т. 3, б. „б“: т. 15 of the old law's ДР becomes т. 9 of the new one's
    expect(v.find((x) => x.span.from === "2023-10-06")?.text ?? "").toContain("§ 1, т. 9 от допълнителните разпоредби");
    expect(v.at(-1)!.text ?? "").toContain("§ 1, т. 8 от допълнителните разпоредби на Закона за противодействие на корупцията сред лица, заемащи публични длъжности");
  });

  it("ЗППЦК: units the ДВ reads otherwise than word for word (ДВ бр. 39/2005, 52/2007, 42/2016, 64/2020)", () => {
    const zppck = getAct("zppck")!;
    const unit = (slug: string) => zppck.units.find((u) => u.slug === slug)!;
    const last = (slug: string) => unit(slug).versions.at(-1)!;
    // a раздел created among the articles of глава пета is that глава's
    expect(unit("glava-5/razdel-2a")).toBeDefined();
    // the first words of чл. 221, ал. 1, т. 4 struck leave no comma
    expect(last("chl-221/al-1/t-4").text).toMatch(/^член 100м/);
    // "Алинеи 3 – 7 се изменят така" enacts anew ал. 5, repealed in 2007
    expect(last("chl-110/al-5").status).toBe("live");
    // § 40, т. 1, б. „б“ of бр. 42/2016 rewrites ДР § 1, т. 8 and 9
    expect(last("dr/par-1/t-9").text).toContain("Емитент");
  });
});
