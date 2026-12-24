// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { findingMarkdown, llmsTxt } from "@/lib/markdown";
import { markdownRewrite } from "@/lib/md-route";
import { toolCheckDecree, toolGetFinding, toolGetProvision, toolListFindings, toolResolveCitation, toolSearch, toolValidateCitations } from "@/lib/mcp-tools";
import { splitRuns } from "@/lib/legal/highlight";
import { demoDataset } from "./helpers";

const ds = demoDataset();
const findings = ds.acts.flatMap((a) => a.findings);

describe("markdown twins", () => {
  it("maps public .md URLs to the handler", () => {
    expect(markdownRewrite("/akt/zpp.md")).toBe("/md/bg/akt/zpp");
    expect(markdownRewrite("/en/akt/zpp/chl-5/al-1.md")).toBe("/md/en/akt/zpp/chl-5/al-1");
    expect(markdownRewrite("/nahodka/kdp-chl-14--r1.md")).toBe("/md/bg/nahodka/kdp-chl-14--r1");
    expect(markdownRewrite("/akt/zpp")).toBeNull();
    expect(markdownRewrite("/akt/../x.md")).toBeNull();
  });

  it("every finding block is self-contained", () => {
    for (const f of findings) {
      const md = findingMarkdown(f, "bg", { demo: true });
      expect(md).toContain(f.explanation.bg);
      expect(md).toMatch(/Машинно доказано/);
      expect(md).toMatch(/Не е доказано/);
      expect(md).toContain(`/nahodka/${f.id}`);
      expect(md).toMatch(/Потвърдено от юрист|Вероятно|За проверка/);
      expect(md).toContain(f.anchors[0]!.url);
      expect(md).toMatch(/Демонстрационни данни/);
    }
  });

  it("llms.txt flags demo data and lists every act", () => {
    const txt = llmsTxt(ds.index, ds.acts);
    expect(txt).toMatch(/synthetic demo data/);
    for (const a of ds.acts) expect(txt).toContain(`/akt/${a.summary.slug}.md`);
    expect(llmsTxt(ds.index, ds.acts, { full: true })).toContain("kdp-chl-14--r1");
  });
});

describe("MCP tools", () => {
  it("resolve_citation finds a repealed target and a dangling one", () => {
    const r = toolResolveCitation(ds, "чл. 7 от Закона за примерните препратки") as Record<string, unknown>;
    expect(r.status).toBe("repealed");
    expect(r.demo).toBe(true);
    const d = toolResolveCitation(ds, "чл. 40 от ЗПП") as Record<string, unknown>;
    expect(d.resolved).toBe(false);
    expect(d.leadsTo).toBe("nothing");
  });

  it("resolve_citation is point-in-time", () => {
    const before = toolResolveCitation(ds, "чл. 7 от ЗПП", "2021-01-01") as Record<string, unknown>;
    expect(before.status).toBe("live");
  });

  it("get_provision accepts slugs and citation words", () => {
    const a = toolGetProvision(ds, "zpp", "chl-5/al-1", "2020-01-01") as Record<string, unknown>;
    const b = toolGetProvision(ds, "ЗПП", "чл. 5, ал. 1", "2020-01-01") as Record<string, unknown>;
    expect(a.text).toBe(b.text);
    expect(String(a.text)).toMatch(/органите/);
  });

  it("every result that contains a finding carries tier and trust boundary", () => {
    const list = toolListFindings(ds) as { findings: Record<string, unknown>[] };
    expect(list.findings.length).toBe(findings.length);
    for (const f of list.findings) {
      expect(f.tier).toBeTruthy();
      expect(String(f.trustBoundary)).toMatch(/Lean/);
    }
    const one = toolGetFinding(ds, "kdp-chl-14--r1") as { finding: Record<string, unknown> };
    expect(String(one.finding.trustBoundary)).toMatch(/Lean does not prove/);
    expect(one.finding.proof).toBeTruthy();
    const s = toolSearch(ds, "отменен") as { results: { type: string; trustBoundary?: string }[] };
    for (const r of s.results.filter((x) => x.type === "finding")) expect(r.trustBoundary).toMatch(/Lean/);
  });

  it("list_findings filters by tier and date", () => {
    const signals = toolListFindings(ds, { tier: "signal" }) as { findings: unknown[] };
    expect(signals.findings.length).toBe(findings.filter((f) => f.tier === "signal").length);
    const early = toolListFindings(ds, { date: "2021-01-01" }) as { findings: { id: string }[] };
    expect(early.findings.map((f) => f.id)).not.toContain("zpp-chl-9--r1");
  });
});

describe("reference highlighting", () => {
  it("splits text into runs around located quotes", () => {
    const runs = splitRuns("Срокът по чл. 7 се удължава", [{ quote: "чл. 7", mark: "x" }]);
    expect(runs).toEqual([{ text: "Срокът по " }, { text: "чл. 7", mark: "x" }, { text: " се удължава" }]);
  });
});

describe("validate_citations and check_decree", () => {
  it("flags invented, repealed and uncovered citations in model output", () => {
    const r = toolValidateCitations(ds, "Според чл. 7 от ЗПП и чл. 40 от ЗПП, а също чл. 45 от ЗЗД, договорът е нищожен.") as {
      citations: { citation: string; flag: string }[];
      problems: number;
      demo: boolean;
    };
    expect(r.demo).toBe(true);
    expect(r.citations.map((c) => [c.citation, c.flag])).toEqual([
      ["чл. 7 от ЗПП", "repealed"],
      ["чл. 40 от ЗПП", "invented"],
      ["чл. 45 от ЗЗД", "uncovered"],
    ]);
    expect(r.problems).toBe(2);
  });

  it("is point-in-time and ignores dates in the text", () => {
    const r = toolValidateCitations(ds, "На 01.01.2021 г. чл. 7 от ЗПП беше в сила.", "2021-01-01") as { citations: { flag: string }[] };
    expect(r.citations[0]?.flag).toBe("ok");
    const now = toolValidateCitations(ds, "На 01.01.2021 г. чл. 7 от ЗПП беше в сила.") as { citations: { flag: string }[] };
    expect(now.citations[0]?.flag).toBe("repealed");
  });

  it("check_decree reads the violation date from the text", () => {
    const r = toolCheckDecree(ds, "На 10.01.2021 г. е нарушил чл. 7 от ЗПП.", undefined, ds.index.asOf) as { result: { type: string; date: string } };
    expect(r.result).toMatchObject({ type: "decree", date: "2021-01-10" });
  });
});
