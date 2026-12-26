// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** The court-ready report's model (#50): what the printed page and the copied text both say. */

import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import type { Index } from "@murtvi/schema";
import { checkDecree, type DecreeCheck } from "@/lib/legal/decree";
import { readDecreeFragment } from "@/lib/legal/permalink";
import { decreeReport, reportText, type Words } from "@/lib/legal/report";
import { demoDataset, REPO, readJson } from "./helpers";

const ds = demoDataset();
const asOf = ds.index.asOf;
const acts = ds.index.acts.map((a) => ({ slug: a.slug, short: a.short, title: a.title }));
const decree = (s: string, date?: string) => checkDecree(ds, s, date, asOf) as DecreeCheck;
/** A message stub: the key, and its values when there are any. */
const w: Words = (k, v) => (v ? `${k}${JSON.stringify(v)}` : k);

describe("decreeReport", () => {
  it("has a row per cited provision, in the check's order, with its verdict on the day", () => {
    const r = decree("нарушение на чл. 7 от ЗПП и чл. 6 от ЗДвП; отново чл. 7 от ЗПП", "2021-01-01");
    const rep = decreeReport(r, { lang: "bg", acts });
    expect(rep.rows).toHaveLength(r.links.length);
    expect(rep.rows[0]).toMatchObject({ status: "ok", outcome: { type: "verdict", verdict: "ok" }, count: 2 });
    expect(rep.rows[0]!.provisionUrl).toMatch(/^https?:\/\/[^/]+\/.+/);
    expect(rep.rows[1]).toMatchObject({ status: "unchecked", outcome: { type: "uncovered" }, certified: false });
    expect(rep.counts).toEqual(r.counts);
    expect(rep.date).toBe("2021-01-01");
    expect(rep.dateSource).toBe("given");
  });

  it("marks a defect on the day as not „ok“, and keeps the later change", () => {
    const ok = decreeReport(decree("Постановление № 1 от 01.02.2023. На 10.01.2021 г. е нарушил чл. 7 от ЗПП."), { lang: "bg" });
    expect(ok.rows[0]!.status).toBe("ok");
    expect(ok.rows[0]!.later.map((x) => [x.when, x.verdict])).toEqual([["decree", "repealed"]]);
    const bad = decreeReport(decree("чл. 7 от ЗПП", "2023-06-01"), { lang: "bg" });
    expect(bad.rows[0]!.outcome).toEqual({ type: "verdict", verdict: "repealed" });
    expect(["defect", "signal"]).toContain(bad.rows[0]!.status);
  });

  it("names the ДВ issue and the Lean theorem exactly as the check does", () => {
    const r = decree("нарушение на чл. 7 от ЗПП", "2021-01-01");
    const res = r.links[0]!.result;
    expect(res.type).toBe("verdict");
    if (res.type !== "verdict") return;
    const row = decreeReport(r, { lang: "bg" }).rows[0]!;
    expect(row.source?.dv).toEqual(res.source?.dv);
    expect(row.source?.url).toBe(res.source?.url);
    expect(row.theorem?.id).toBe(res.kernel?.agrees ? res.kernel.theorem : undefined);
    expect(row.certified).toBe(Boolean(res.kernel?.agrees || res.finding));
  });

  it("never shows a theorem the site disagrees with", () => {
    const r = decree("нарушение на чл. 7 от ЗПП", "2021-01-01");
    const res = r.links[0]!.result;
    if (res.type !== "verdict") throw new Error("expected a verdict");
    const forged: DecreeCheck = {
      ...r,
      links: [{ ...r.links[0]!, result: { ...res, finding: undefined, kernel: { theorem: "t_x", lemma: "l", lean: "4.0", verdict: "repealed", agrees: false } } }],
    };
    const rep = decreeReport(forged, { lang: "bg" });
    expect(rep.rows[0]!.theorem).toBeUndefined();
    expect(rep.rows[0]!.certified).toBe(false);
    expect(rep.lean).toBeUndefined();
    expect(reportText(rep, w, w, "bg")).toContain("[uncertified]");
  });

  it("links to the check and to this report with the same fragment, which re-reads to the same citations", () => {
    const r = decree("На 10.01.2021 г. е нарушил чл. 7 от ЗПП и чл. 6 от ЗДвП.");
    const rep = decreeReport(r, { lang: "bg" });
    expect(rep.permalink.endsWith(`/proveri/np#${rep.fragment}`)).toBe(true);
    expect(rep.reportUrl.endsWith(`/proveri/np/doklad#${rep.fragment}`)).toBe(true);
    expect(readDecreeFragment(`#${rep.fragment}`)?.reading.citations.length).toBe(r.links.reduce((n, l) => n + l.count, 0));
    expect(decreeReport(r, { lang: "en" }).permalink).toContain("/en/proveri/np#");
  });

  it("gives the coverage with each seeded act's first checked day", () => {
    const r = decree("нарушение на чл. 7 от ЗПП", "2021-01-01");
    const rep = decreeReport(r, { lang: "bg", acts, seeds: { [acts[0]!.slug]: "2020-05-01" } });
    expect(rep.coverage[0]).toEqual({ slug: acts[0]!.slug, short: acts[0]!.short, from: "2020-05-01" });
    expect(rep.coverage.slice(1).every((a) => a.from === undefined)).toBe(true);
    expect(rep.coverageUrl).toMatch(/\/pokritie$/);
  });
});

describe("reportText", () => {
  const r = decree("Постановление № 1 от 01.02.2023. На 10.01.2021 г., Иван Петров нарушил чл. 7 от ЗПП и чл. 6 от ЗДвП; по чл. от същия.");
  const rep = decreeReport(r, { lang: "bg", acts });

  it("carries the verdicts, the permalink, coverage and the disclaimer", () => {
    const text = reportText(rep, w, w, "bg", "123/2023");
    expect(text.split("\n")[0]).toBe("reportTitle");
    expect(text).toContain('decreeNo{"no":"123/2023"}');
    expect(text).toContain("verdict.ok");
    expect(text).toContain("uncovered");
    expect(text).toContain(rep.permalink);
    expect(text).toContain("coverage{");
    expect(text).toContain("disclaimer");
    expect(text).toContain("unread{");
  });

  it("never carries a word of the decree beyond the citations", () => {
    expect(reportText(rep, w, w, "bg")).not.toContain("Петров");
    expect(JSON.stringify(rep)).not.toContain("Петров");
  });

  it("leaves the decree number out unless it is given", () => {
    expect(reportText(rep, w, w, "bg")).not.toContain("decreeNo");
  });
});

describe("the report on real decrees", () => {
  const DIR = path.join(REPO, "apps/web/tests/fixtures/np");
  const index = readJson(path.join(REPO, "data/export/index.json")) as Index;
  const real = { index, acts: index.acts.map((a) => readJson(path.join(REPO, "data/export/acts", `${a.slug}.json`))) } as Parameters<typeof checkDecree>[0];
  const ids = readdirSync(DIR).filter((f) => f.endsWith(".txt")).map((f) => f.slice(0, -4)).sort();

  for (const id of ids) {
    it(`${id}: every row is a verdict with its source, or says why it is not checked`, () => {
      const r = checkDecree(real, readFileSync(path.join(DIR, `${id}.txt`), "utf8"), undefined, index.asOf) as DecreeCheck;
      const rep = decreeReport(r, { lang: "bg" });
      expect(rep.rows.length).toBe(r.links.length);
      for (const row of rep.rows) {
        if (row.outcome.type === "verdict") {
          expect(row.status).not.toBe("unchecked");
          expect(row.source?.dv).toBeDefined();
          if (row.status === "ok") expect(row.outcome.verdict).toBe("ok");
        } else {
          expect(row.status).toBe("unchecked");
          expect(row.certified).toBe(false);
        }
      }
      expect(rep.rows.filter((x) => x.status === "ok").length).toBe(r.counts.ok);
    });
  }
});
