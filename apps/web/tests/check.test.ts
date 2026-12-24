// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, DefectKind, Index, Unit } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { checkCitation, todayInSofia, type CheckResult, type CheckVerdictResult } from "@/lib/legal/check";
import { plainFinding } from "@/lib/plain";
import { checkTrustBoundary, trustSentence, VERDICT } from "@/lib/trust";
import { demoDataset } from "./helpers";

const ds = demoDataset();
const asOf = ds.index.asOf;
const check = (q: string, date?: string, today = asOf) => checkCitation(ds, q, date, today);

function verdict(r: CheckResult): CheckVerdictResult {
  expect(r.type).toBe("verdict");
  return r as CheckVerdictResult;
}

describe("checkCitation on the demo dataset", () => {
  it("a repealed target backed by a certified finding carries its tier, link and ДВ source", () => {
    const r = verdict(check("чл. 7 от ЗПП"));
    expect(r.verdict).toBe("repealed");
    expect(r.finding?.tier).toBe("proven");
    expect(r.tier).toBe("proven");
    expect(r.href).toMatch(/^\/nahodka\//);
    expect(r.source?.dv.year).toBe(2022);
    expect(r.label).toBe("чл. 7 от ЗПП");
  });

  it("is point-in-time: the same citation was in order before the repeal", () => {
    const r = verdict(check("чл. 7 от Закона за примерните препратки", "2021-01-01"));
    expect(r.verdict).toBe("ok");
    expect(r.finding).toBeUndefined();
    expect(r.tier).toBe("signal");
    expect(r.href).toBe("/akt/zpp/chl-7?den=2021-01-01");
    expect(r.text).toBeTruthy();
  });

  it("an empty date means today", () => {
    expect(verdict(check("чл. 7 от ЗПП", "", "2021-01-01")).date).toBe("2021-01-01");
    expect(verdict(check("чл. 7 от ЗПП", undefined, "2021-01-01")).verdict).toBe("ok");
  });

  it("a provision that never existed is dangling, linked to its finding", () => {
    const r = verdict(check("чл. 40 от ЗПП"));
    expect(r.verdict).toBe("dangling");
    expect(r.finding?.id).toBe("kdp-chl-14--r1");
    expect(r.source?.role).toBe("act");
  });

  it("a dangling citation nobody makes is still dangling, but uncertified", () => {
    const r = verdict(check("чл. 999 от ЗПП"));
    expect(r.verdict).toBe("dangling");
    expect(r.finding).toBeUndefined();
    expect(r.tier).toBe("signal");
    expect(r.href).toBe("/akt/zpp");
  });

  it("a repealed act is reported before anything else", () => {
    expect(verdict(check("чл. 2 от ЗВО")).verdict).toBe("act-repealed");
    expect(verdict(check("чл. 999 от ЗВО")).verdict).toBe("act-repealed");
  });

  it("agrees with every certified finding the checker can express", () => {
    const expressible: DefectKind[] = ["act-repealed", "dangling", "repealed", "ks-voided", "pending", "absent"];
    const findings = ds.acts.flatMap((a) => a.findings).filter((f) => expressible.includes(f.kind));
    expect(findings.length).toBeGreaterThan(3);
    for (const f of findings) {
      const r = verdict(check(f.tgt.label, f.asOf));
      expect(r.verdict, f.id).toBe(f.kind);
      expect(r.finding, f.id).toBeDefined();
    }
  });
});

describe("never 'ok' for what we do not cover", () => {
  it("an act outside the corpus says so and lists the covered acts", () => {
    const r = check("чл. 45, ал. 2 от ЗЗД");
    expect(r.type).toBe("uncovered");
    if (r.type !== "uncovered") return;
    expect(r.actText).toBe("ЗЗД");
    expect(r.label).toBe("чл. 45, ал. 2");
    expect(r.covered.map((a) => a.short).sort()).toEqual(ds.acts.map((a) => a.summary.short).sort());
  });

  it("a citation without an act asks for one", () => {
    expect(check("чл. 45, ал. 2").type).toBe("no-act");
  });

  it("text that is not a citation, an empty box and a bad date", () => {
    expect(check("здравей").type).toBe("unparsed");
    expect(check("   ").type).toBe("empty");
    expect(check("чл. 7 от ЗПП", "2026-02-31").type).toBe("bad-date");
  });
});

describe("trust boundary", () => {
  it("a backed verdict quotes the finding's boundary; an unbacked one says nothing was proved", () => {
    const backed = verdict(check("чл. 7 от ЗПП"));
    const tb = checkTrustBoundary(backed, "bg");
    expect(`${tb.proves} ${tb.doesNotProve}`).toBe(trustSentence({ kind: "repealed", tier: "proven" }, "bg"));
    const ok = verdict(check("чл. 7 от ЗПП", "2021-01-01"));
    const bg = checkTrustBoundary(ok, "bg");
    expect(bg.proves).toMatch(/^Машинно доказано: нищо/);
    expect(bg.doesNotProve).toMatch(/^Не е доказано, че разпоредбата е в сила/);
    expect(checkTrustBoundary(ok, "en").proves).toMatch(/^Lean proves: nothing/);
  });

  it("a kernel-backed verdict names its theorem; a disagreeing kernel is not quoted", () => {
    const ok = verdict(check("чл. 7 от ЗПП", "2021-01-01"));
    const kernel = { theorem: "Corpus.ZppTl0.t1", agrees: true };
    expect(checkTrustBoundary({ ...ok, kernel }, "bg").proves).toContain("теорема Corpus.ZppTl0.t1");
    expect(checkTrustBoundary({ ...ok, kernel }, "en").proves).toMatch(/^Lean proves: given the corpus facts, the rule returns “in force”/);
    expect(checkTrustBoundary({ ...ok, kernel: { ...kernel, agrees: false } }, "en").proves).toMatch(/^Lean proves: nothing/);
  });
});

// A two-act fixture for § zones and gaps in time.
const v = (from: string, to: string | undefined, status: "live" | "repealed" | "pending" = "live") => ({
  span: { from, ...(to ? { to } : {}) },
  status,
  cause: { type: "enacted" as const, dv: { year: 2020, number: 1, date: "2020-01-03", idObj: 42 } },
  text: "текст",
});
const unit = (slug: string, path: Unit["path"], versions: Unit["versions"]): Unit => ({ slug, path, label: slug, versions });
const fixture: { index: Index; acts: Act[] } = {
  index: {
    generatedAt: "2026-01-01T00:00:00Z",
    asOf: "2026-01-01",
    demo: false,
    acts: [],
    totals: { acts: 1, references: 0, proven: 0, probable: 0, signal: 0 },
  } as unknown as Index,
  acts: [
    {
      summary: {
        slug: "zx",
        kind: "zakon",
        title: "Закон за примера",
        short: "ЗХ",
        lastAmended: { year: 2024, number: 7, date: "2024-01-20" },
        consolidation: "complete",
        health: { score: 100, references: 0, findings: { proven: 0, probable: 0, signal: 0 } },
      },
      timeline: [],
      units: [
        unit("chl-1", [{ t: "art", n: 1 }], [v("2020-01-03", "2022-01-01"), v("2023-01-01", undefined)]),
        unit("par-1-pr", [{ t: "sec", n: 1, zone: "pr" }], [v("2020-01-03", undefined)]),
        unit("par-1-zr", [{ t: "sec", n: 1, zone: "zr" }], [v("2020-01-03", undefined)]),
        unit("par-2-zr", [{ t: "sec", n: 2, zone: "zr" }], [v("2020-01-03", undefined)]),
      ],
      references: [],
      findings: [],
    } as unknown as Act,
  ],
};

describe("checkCitation edge cases", () => {
  const c = (q: string, d?: string) => checkCitation(fixture, q, d, "2026-01-01");

  it("a provision missing on the day but present at other times is absent", () => {
    expect(verdict(c("чл. 1 от ЗХ", "2022-06-01")).verdict).toBe("absent");
    expect(verdict(c("чл. 1 от ЗХ", "2023-06-01")).verdict).toBe("ok");
    expect(verdict(c("чл. 1 от ЗХ", "2019-01-01")).verdict).toBe("absent");
  });

  it("a § without its zone is read in the only zone that has it, or asks", () => {
    const one = verdict(c("§ 2 от ЗХ"));
    expect(one.verdict).toBe("ok");
    expect(one.zoneAssumed).toBe("zr");
    expect(one.label).toBe("§ 2 от ЗР на ЗХ");
    const two = c("§ 1 от ЗХ");
    expect(two.type).toBe("ambiguous");
    if (two.type === "ambiguous") expect(two.candidates.map((x) => x.href).sort()).toEqual(["/akt/zx/pr/par-1", "/akt/zx/zr/par-1"]);
    expect(verdict(c("§ 1 от ПР на ЗХ")).zoneAssumed).toBeUndefined();
  });

  it("links the ДВ issue of the version in force", () => {
    expect(verdict(c("чл. 1 от ЗХ")).source?.url).toBe("https://dv.parliament.bg/DVWeb/materiali.faces?idObj=42");
  });

  it("a day after the dataset's evaluation date is still answered, with asOf to warn", () => {
    const r = verdict(c("чл. 1 от ЗХ", "2030-01-01"));
    expect(r.date > r.asOf).toBe(true);
  });
});

describe("todayInSofia", () => {
  it("uses the Sofia calendar day", () => {
    expect(todayInSofia(new Date("2026-03-01T22:30:00Z"))).toBe("2026-03-02");
    expect(todayInSofia(new Date("2026-03-01T10:00:00Z"))).toBe("2026-03-01");
  });
});

describe("plain-language findings", () => {
  it("every kind has one sentence on what is wrong and one on why it matters, in both languages", () => {
    for (const kind of Object.keys(VERDICT) as DefectKind[]) {
      for (const lang of ["bg", "en"] as const) {
        const p = plainFinding({ kind, src: { act: "a", path: [], slug: "", label: "чл. 1 от А" }, tgt: { act: "a", path: [], slug: "", label: "чл. 2 от А" } }, lang);
        expect(p.what).toContain("чл. 1 от А");
        expect(p.what.endsWith(".")).toBe(true);
        expect(p.why.endsWith(".")).toBe(true);
        expect(p.what + p.why).not.toMatch(/undefined/);
      }
    }
  });
});

describe("share card content", async () => {
  const { cardContent } = await import("@/lib/og-card");
  const findings = ds.acts.flatMap((a) => a.findings);

  it("carries the Bulgarian claim, tier, kind, blame and permalink; demo cards say demo", () => {
    for (const f of findings) {
      const c = cardContent(f, true);
      expect(c.claim.replace(/\u00a0/g, " ")).toBe(plainFinding(f, "bg").what);
      expect(c.claim).not.toMatch(/(чл|ал)\. \d/);
      expect(c.tierLabel).toMatch(/Потвърдено от юрист|Вероятно|За проверка/);
      expect(c.kind).toBeTruthy();
      expect(c.permalink).toMatch(new RegExp(`/nahodka/${f.id}$`));
      expect(c.demo).toBe(true);
      if (f.brokenSince?.cause?.dv) expect(c.blame).toMatch(/^Не работи от ДВ, бр\. \d+ от \d{4} г\.$/);
    }
    expect(cardContent(findings[0]!, false).demo).toBe(false);
  });
});

describe("an act whose earliest text is not available (#138)", () => {
  // the demo ЗПП with one unit put in by its amendments: a first version with no text
  const base = demoDataset();
  const zpp = base.acts.find((a) => a.summary.slug === "zpp")!;
  const unknownUnit: Unit = {
    slug: "chl-1",
    path: [{ t: "art", n: 1, s: 0, sup: 0 }],
    label: "чл. 1",
    versions: [{ span: { from: "1990-11-23" }, status: "live", cause: { type: "seed" }, consolidation: "partial" }],
  } as Unit;
  const acts: Act[] = base.acts.map((a) => (a === zpp ? { ...a, units: [...a.units.filter((u) => u.slug !== "chl-1"), unknownUnit] } : a));
  const ds2 = { ...base, acts, index: base.index as Index };

  it("a provision none of the amendments names is not checked, never dangling", () => {
    const r = checkCitation(ds2, "чл. 999 от ЗПП", undefined, asOf);
    expect(r.type).toBe("before-seed");
    if (r.type === "before-seed") expect(r.reason).toBe("unknown-unit");
  });

  it("a provision they name is checked, its text rebuilt in part", () => {
    const r = verdict(checkCitation(ds2, "чл. 1 от ЗПП", undefined, asOf));
    expect(r.verdict).toBe("ok");
    expect(r.version?.partial).toBe(true);
  });
});
