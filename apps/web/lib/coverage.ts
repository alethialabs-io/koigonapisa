// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Покритие“ (#52): which acts the checkers can vouch for, how each was rebuilt, and which acts
 * come next for fines. The covered list comes from the export; the queue is editorial.
 */

import type { ActSummary } from "@murtvi/schema";
import { actHeadline } from "./buckets";

/** The parts of `consolidation/<act>.json` the coverage page shows. */
export interface ConsolidationFile {
  act: string;
  asOf: string;
  complete?: { through?: string; evidence?: string };
  seed?: { publisher?: string; original?: string; url?: string; through?: { year: number; number: number } };
  baseInForce?: string;
  /** The act's earliest text is not available: rebuilt from this ДВ issue on (ЗАНН, #138). */
  unknownBase?: { from?: { year: number; number: number } };
  /** "not-modelled": the act's annexes are not consolidated (ППЗДДС, #28). */
  annexes?: string;
  steps?: unknown[];
}

export interface CoveredRow {
  slug: string;
  short: string;
  title: string;
  /**
   * "dv": rebuilt from the promulgated text in ДВ; "seed": from an official consolidated text, then
   * ДВ; "unknown": from its amendments in ДВ alone, its earliest text not available (#138).
   */
  source: "dv" | "seed" | "unknown";
  unknownFrom?: { year: number; number: number };
  promulgated?: { year: number; number: number };
  seed?: { publisher?: string; through?: { year: number; number: number }; url?: string };
  completeThrough?: string;
  /** The act's annexes (forms, tables, file layouts) are not consolidated. */
  annexesNotModelled?: boolean;
  steps: number;
  findings: number;
}

export function coveredRow(s: ActSummary, c: ConsolidationFile | undefined): CoveredRow {
  const f = s.health?.findings;
  return {
    slug: s.slug,
    short: s.short,
    title: s.title,
    source: c?.seed ? "seed" : c?.unknownBase ? "unknown" : "dv",
    ...(c?.unknownBase?.from ? { unknownFrom: { year: c.unknownBase.from.year, number: c.unknownBase.from.number } } : {}),
    ...(s.promulgated ? { promulgated: { year: s.promulgated.year, number: s.promulgated.number } } : {}),
    ...(c?.seed ? { seed: { publisher: c.seed.publisher, through: c.seed.through, url: c.seed.original ?? c.seed.url } } : {}),
    ...(c?.complete?.through ? { completeThrough: c.complete.through } : {}),
    ...(c?.annexes === "not-modelled" ? { annexesNotModelled: true } : {}),
    steps: c?.steps?.length ?? 0,
    findings: f ? f.proven + f.probable + f.signal : 0,
  };
}

/** The denominators of one act (docs/PEERS.md F): undefined where the export has none. */
export interface DenominatorRow {
  slug: string;
  short: string;
  extracted?: number;
  inScope?: number;
  /** Kernel-checked on the data date (the act's kernel summary). */
  checked?: number;
  outside?: number;
  wholeAct?: number;
  steps?: number;
  failedSteps?: number;
  /** Findings that are not signals. */
  defects: number;
  /** Ranges with a signal, each once. */
  signals: number;
  deliberate: number;
}

export const DCOLS = ["act", "extracted", "inScope", "checked", "outside", "wholeAct", "failed", "probable", "signals", "deliberate"] as const;

export function denominatorRow(s: ActSummary): DenominatorRow {
  const c = s.coverage;
  const h = actHeadline(s);
  return {
    slug: s.slug,
    short: s.short,
    ...(c ? { extracted: c.extracted, inScope: c.inScope, outside: c.outside, wholeAct: c.wholeAct, steps: c.steps, failedSteps: c.failedSteps } : {}),
    ...(s.kernel ? { checked: s.kernel.checked } : {}),
    defects: h.defects,
    signals: h.signals,
    deliberate: h.deliberate,
  };
}

export interface QueuedAct {
  short: string;
  title: string;
  /** Who issues fines under it, in Bulgarian. */
  fines: string;
}

/**
 * Next for the fine checker, roughly by how often the act appears in penalty decrees (our
 * estimate, not a measured count). Acts already covered are filtered out by the page.
 */
export const FINE_QUEUE: QueuedAct[] = [
  { short: "ЗАНН", title: "Закон за административните нарушения и наказания", fines: "процедурата на всяко наказателно постановление" },
  { short: "ЗДвП", title: "Закон за движението по пътищата", fines: "МВР (КАТ), общини, ИААА" },
  { short: "ЗДДС", title: "Закон за данък върху добавената стойност", fines: "НАП" },
  { short: "КТ", title: "Кодекс на труда", fines: "Главна инспекция по труда" },
  { short: "КСО", title: "Кодекс за социално осигуряване", fines: "НАП, НОИ" },
  { short: "ЗЗП", title: "Закон за защита на потребителите", fines: "КЗП" },
  { short: "ЗМВР", title: "Закон за Министерството на вътрешните работи", fines: "МВР" },
  { short: "ЗУТ", title: "Закон за устройство на територията", fines: "ДНСК, общини" },
  { short: "—", title: "Наредби на общинските съвети (обществен ред, паркиране, чистота)", fines: "общини" },
];
