// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Покритие“ (#52): which acts the checkers can vouch for, how each was rebuilt, and which acts
 * come next for fines. The covered list comes from the export; the queue is editorial.
 */

import type { ActSummary, HeldBack, StepLogEntry } from "@murtvi/schema";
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
  /** The step log; `by: "ai"` and `superseded` mark provenance (docs/AI-STEPS.md). */
  steps?: (StepLogEntry | unknown)[];
}

/**
 * What the site reads of `consolidation/<act>.json`, the step log reduced to its length: kept in
 * the store's catalog (lib/data.ts), so no page reads a whole step log per request.
 */
export interface ConsolidationSummary extends Omit<ConsolidationFile, "steps"> {
  steps: number;
}

export function summarizeConsolidation(c: ConsolidationFile): ConsolidationSummary {
  return {
    act: c.act,
    asOf: c.asOf,
    ...(c.complete ? { complete: c.complete } : {}),
    ...(c.seed ? { seed: c.seed } : {}),
    ...(c.baseInForce ? { baseInForce: c.baseInForce } : {}),
    ...(c.unknownBase ? { unknownBase: c.unknownBase } : {}),
    ...(c.annexes ? { annexes: c.annexes } : {}),
    steps: c.steps?.length ?? 0,
  };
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

export function coveredRow(s: ActSummary, c: ConsolidationSummary | undefined): CoveredRow {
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
    steps: c?.steps ?? 0,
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

/** A law built but not published, with why (docs/SCALE.md). */
export interface HeldBackRow {
  short: string;
  title: string;
  reason: { bg: string; en: string };
}

/** Comma decimal for Bulgarian, one place: 55,7. */
const pct = (failed: number, steps: number, lang: "bg" | "en") => {
  const v = ((100 * failed) / steps).toFixed(1);
  return lang === "bg" ? v.replace(".", ",") : v;
};

/**
 * What the share leaves out (docs/AI-STEPS.md): failed steps a later step superseded (not counted),
 * and steps applied from gated AI proposals (counted as applied).
 */
function heldNotes(h: HeldBack, lang: "bg" | "en"): string {
  const out: string[] = [];
  if (h.supersededSteps) out.push(lang === "bg" ? `още ${h.supersededSteps} заменени изцяло по-късно` : `${h.supersededSteps} more superseded later`);
  if (h.aiSteps) out.push(lang === "bg" ? `${h.aiSteps} приложени с ИИ` : `${h.aiSteps} applied with AI`);
  return out.length ? ` (${out.join("; ")})` : "";
}

/**
 * The laws built and held back (`index.heldBack` entries with a slug): more than 10 % of their
 * amendments not applied, or a text that did not build. Laws never built (no ДВ HTML base, no
 * promulgation found) are counted by the page, not listed.
 */
export function heldBackRows(held: HeldBack[] | undefined): HeldBackRow[] {
  const rows: HeldBackRow[] = [];
  for (const h of held ?? []) {
    if (h.reason === "failed-steps" && h.steps) {
      rows.push({
        short: h.short,
        title: h.title,
        reason: {
          bg: `неприложени изменения: ${pct(h.failedSteps ?? 0, h.steps, "bg")} %${heldNotes(h, "bg")}`,
          en: `amendments not applied: ${pct(h.failedSteps ?? 0, h.steps, "en")} %${heldNotes(h, "en")}`,
        },
      });
    } else if (h.reason === "build-error") {
      const zone = /outside any zone/.test(h.detail ?? "");
      rows.push({
        short: h.short,
        title: h.title,
        reason: zone
          ? { bg: "параграфи извън ДР, ПР и ЗР", en: "§§ outside the supplementary, transitional and final provisions" }
          : { bg: "текстът не се сглобява", en: "the text does not build" },
      });
    }
  }
  return rows.sort((x, y) => x.short.localeCompare(y.short, "bg"));
}

/** Laws in force never built: promulgated before ДВ was in HTML (2003), or promulgation not found. */
export function notBuilt(held: HeldBack[] | undefined): { beforeHtml: number; noBase: number } {
  const all = held ?? [];
  return { beforeHtml: all.filter((h) => h.reason === "no-html-base").length, noBase: all.filter((h) => h.reason === "no-base").length };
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
