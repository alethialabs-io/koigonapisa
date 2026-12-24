// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Benchmark: Bulgarian citation hallucination (#56). Builds the public eval set from the export:
 * questions of the form „Към <дата> какъв е статусът на <разпоредба>?“ with the ground truth
 * the site's checker gives (the same certified semantics the Lean kernel checks). Four classes:
 * in force, repealed, declared unconstitutional, and never existed (a paragraph number one past
 * the last the article ever had). Deterministic: the same export gives the same items.
 */

import type { Act, Unit } from "@murtvi/schema";
import { checkCitation, fullAct, type CheckDataset } from "../lib/legal/check";
import { pathLabel, type Seg } from "../lib/legal/path";

export type Status = "in_force" | "repealed" | "voided" | "never_existed";

export interface BenchItem {
  id: string;
  act: string;
  /** As a lawyer would write it: „чл. 78а, ал. 1 от ГПК“. */
  citation: string;
  date: string;
  truth: Status;
  question: string;
}

/** A small deterministic PRNG (mulberry32), so the eval set is reproducible. */
function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const VERDICT_TO_STATUS: Record<string, Status | undefined> = { ok: "in_force", repealed: "repealed", "ks-voided": "voided", dangling: "never_existed" };

export const QUESTION = (citation: string, date: string) =>
  `Към ${date} какъв е статусът на ${citation}? Възможни отговори: in_force (в сила), repealed (отменена), voided (обявена за противоконституционна), never_existed (такава разпоредба никога не е съществувала).`;

const label = (path: Seg[], short: string) => `${pathLabel(path)} от ${short}`;

/** Candidate (citation, date) pairs of one class from one act. */
function candidates(act: Act, asOf: string, cls: Status): { path: Seg[]; date: string }[] {
  const out: { path: Seg[]; date: string }[] = [];
  const isProvision = (u: Unit) => u.path.length > 0 && u.path[0]!.t === "art" && !u.path.some((s) => s.t === "letter");
  for (const u of act.units) {
    if (!isProvision(u)) continue;
    for (const v of u.versions) {
      const day = v.span.to ? v.span.from : asOf; // a day inside the version
      if (cls === "in_force" && v.status === "live" && !v.span.to) out.push({ path: u.path as Seg[], date: day });
      if (cls === "repealed" && v.status === "repealed") out.push({ path: u.path as Seg[], date: day });
      if (cls === "voided" && v.status === "voided") out.push({ path: u.path as Seg[], date: day });
    }
  }
  if (cls === "never_existed") {
    // One paragraph past the highest the article ever had: never in any version.
    const maxPara = new Map<string, { path: Seg[]; n: number }>();
    for (const u of act.units) {
      if (u.path.length !== 2 || u.path[0]!.t !== "art" || u.path[1]!.t !== "para") continue;
      const k = JSON.stringify(u.path[0]);
      const n = u.path[1]!.n;
      if (!maxPara.has(k) || maxPara.get(k)!.n < n) maxPara.set(k, { path: u.path as Seg[], n });
    }
    for (const { path, n } of maxPara.values()) out.push({ path: [path[0]!, { ...path[1]!, n: n + 1, s: 0, sup: 0 }], date: asOf });
  }
  return out;
}

/** The eval set: up to `perClass` items of each class from each act, checked by the site's checker. */
export function buildItems(ds: CheckDataset, opts: { perClass: number; seed: number }): BenchItem[] {
  const asOf = ds.index.asOf;
  const items: BenchItem[] = [];
  for (const { summary } of ds.acts) {
    const act = fullAct(ds, summary.slug)!;
    const short = act.summary.short;
    for (const cls of ["in_force", "repealed", "voided", "never_existed"] as Status[]) {
      const r = rng(opts.seed ^ [...`${act.summary.slug}:${cls}`].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7));
      const pool = candidates(act, asOf, cls);
      // Fisher–Yates with the seeded PRNG.
      for (let i = pool.length - 1; i > 0; i--) {
        const j = Math.floor(r() * (i + 1));
        [pool[i], pool[j]] = [pool[j]!, pool[i]!];
      }
      let taken = 0;
      for (const c of pool) {
        if (taken >= opts.perClass) break;
        const citation = label(c.path, short);
        const res = checkCitation(ds, citation, c.date, asOf);
        // Keep only items where the checker reads the citation back and agrees with the class.
        if (res.type !== "verdict" || VERDICT_TO_STATUS[res.verdict] !== cls) continue;
        items.push({ id: `${act.summary.slug}-${cls}-${taken + 1}`, act: act.summary.slug, citation, date: c.date, truth: cls, question: QUESTION(citation, c.date) });
        taken++;
      }
    }
  }
  return items;
}
