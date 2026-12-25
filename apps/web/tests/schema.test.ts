// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { Act, Graph, Index } from "@murtvi/schema";
import Ajv2020 from "ajv/dist/2020.js";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { REPO, demoDataset, demoFiles, readJson } from "./helpers";

const jsonSchema = readJson(path.join(REPO, "packages/schema/murtvi.schema.json")) as { $id: string };
const ajv = new Ajv2020({ allErrors: true, strict: false });
ajv.addSchema(jsonSchema);
const zod = { Index, Act, Graph };

describe("demo export validates against the data contract", () => {
  for (const { file, def } of demoFiles()) {
    const name = path.relative(REPO, file);
    const data = readJson(file);

    it(`${name} — JSON Schema (ajv, draft 2020-12) #/$defs/${def}`, () => {
      const validate = ajv.getSchema(`${jsonSchema.$id}#/$defs/${def}`)!;
      const ok = validate(data);
      expect(validate.errors ?? [], JSON.stringify(validate.errors, null, 2)).toEqual([]);
      expect(ok).toBe(true);
    });

    it(`${name} — zod mirror ${def}`, () => {
      const res = zod[def].safeParse(data);
      expect(res.success, res.success ? "" : JSON.stringify(res.error.issues, null, 2)).toBe(true);
    });
  }
});

describe("zod mirror stays as strict as the JSON Schema", () => {
  it("rejects unknown properties, like additionalProperties: false", () => {
    const { index } = demoDataset();
    expect(Index.safeParse({ ...index, extra: 1 }).success).toBe(false);
    const validate = ajv.getSchema(`${jsonSchema.$id}#/$defs/Index`)!;
    expect(validate({ ...index, extra: 1 })).toBe(false);
  });

  it("rejects bad dates and slugs in both", () => {
    const { acts } = demoDataset();
    const bad = structuredClone(acts[0]!);
    bad.summary.slug = "Not A Slug";
    expect(Act.safeParse(bad).success).toBe(false);
    expect(ajv.getSchema(`${jsonSchema.$id}#/$defs/Act`)!(bad)).toBe(false);
  });
});

describe("demo dataset is internally consistent", () => {
  const { index, acts } = demoDataset();

  it("is flagged as demo", () => {
    expect(index.demo).toBe(true);
  });

  it("totals match the act files", () => {
    const findings = acts.flatMap((a) => a.findings);
    expect(index.totals.acts).toBe(acts.length);
    expect(index.totals.references).toBe(acts.reduce((n, a) => n + a.references.length, 0));
    for (const tier of ["proven", "probable", "signal"] as const) {
      expect(index.totals[tier]).toBe(findings.filter((f) => f.tier === tier).length);
    }
  });

  it("covers every required defect kind and all three tiers", () => {
    const findings = acts.flatMap((a) => a.findings);
    for (const k of ["repealed", "dangling", "pending", "ks-voided", "ks-partial", "act-repealed", "misdirected", "cycle"]) {
      expect(findings.some((f) => f.kind === k), k).toBe(true);
    }
    for (const t of ["proven", "probable", "signal"]) expect(findings.some((f) => f.tier === t), t).toBe(true);
  });

  it("every finding names an existing reference; every non-signal finding has a proof", () => {
    const refs = new Set(acts.flatMap((a) => a.references.map((r) => r.id)));
    for (const f of acts.flatMap((a) => a.findings)) {
      expect(refs.has(f.reference), f.id).toBe(true);
      if (f.tier !== "signal") {
        // Written by `murtvi certify`: a kernel-checked `check … = .defect …` theorem.
        expect(f.proof?.statement, f.id).toMatch(/^check corpus r_\S+ .+ = \.defect \.\w+/);
        expect(f.proof?.source, f.id).toMatch(/theorem f_\S+ : check corpus .+ := by decide/);
        expect(f.proof?.axioms ?? [], f.id).not.toContain("sorryAx");
      }
      expect(f.anchors.length, f.id).toBeGreaterThan(0);
    }
  });

  it("reference offsets point at the quoted words in the citing text", () => {
    for (const a of acts) {
      for (const r of a.references) {
        const unit = a.units.find((u) => u.slug === r.src.slug)!;
        const v = unit.versions.find((x) => x.span.from <= r.live.from && (!x.span.to || r.live.from < x.span.to))!;
        expect(v.text!.slice(r.start!, r.end!), r.id).toBe(r.quote);
      }
    }
  });
});

describe("lineage and intended (renumbering)", () => {
  const { acts } = demoDataset();
  const units = new Map(acts.flatMap((a) => a.units.map((u) => [`${a.summary.slug}/${u.slug}`, u] as const)));

  it("every version carries a lineage", () => {
    for (const u of units.values()) for (const v of u.versions) expect(v.lineage, u.slug).toBeTypeOf("number");
  });

  it("a renumbered paragraph keeps its lineage at the new path; the inserted one gets a new lineage", () => {
    const al3 = units.get("kdp/chl-26/al-3")!.versions;
    const al4 = units.get("kdp/chl-26/al-4")!.versions;
    expect(al4[0]!.lineage).toBe(al3[0]!.lineage);
    expect(al3[1]!.lineage).not.toBe(al3[0]!.lineage);
  });

  it("each misdirected finding cites a lineage that has moved away", () => {
    const refs = new Map(acts.flatMap((a) => a.references).map((r) => [r.id, r]));
    const mis = acts.flatMap((a) => a.findings).filter((f) => f.kind === "misdirected");
    expect(mis.length).toBeGreaterThanOrEqual(2);
    for (const f of mis) {
      const r = refs.get(f.reference)!;
      const now = units.get(`${r.tgt.act}/${r.tgt.slug}`)!.versions.at(-1)!;
      expect(r.intended, f.id).toBeTypeOf("number");
      expect(now.lineage, f.id).not.toBe(r.intended);
    }
  });
});
