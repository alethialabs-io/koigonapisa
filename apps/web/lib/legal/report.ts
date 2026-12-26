// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The court-ready report for a decree check (#50), as plain data: one row per cited provision with
 * its verdict on the day of the violation, the ДВ issue behind it, the Lean theorem when there is
 * one, and the links a reader needs (permalink, coverage). The printed page and the copied text
 * both render this, so they cannot say different things. Words come from the caller's messages;
 * nothing here is translated.
 */

import type { DvIssue } from "@murtvi/schema";
import { formatDate, formatDv, localePath, SITE_URL } from "../format";
import type { Lang } from "../trust";
import type { ActName } from "./citation";
import type { CheckVerdict } from "./check";
import { qualifiersOf, type CitationRole, type DecreeCheck, type DecreeLink, type LaterVerdict } from "./decree";
import { pathLabel } from "./path";
import { decreeFragment } from "./permalink";

/** How a row reads at a glance: in force, a defect we stand behind, a defect to check, or not checked at all. */
export type ReportStatus = "ok" | "defect" | "signal" | "unchecked";

export type ReportOutcome =
  | { type: "verdict"; verdict: CheckVerdict }
  | { type: "uncovered" }
  | { type: "before-seed"; knownFrom: string }
  | { type: "unknown-unit" }
  | { type: "no-act" }
  | { type: "ambiguous" };

export interface ReportRow {
  label: string;
  role?: CitationRole;
  count: number;
  status: ReportStatus;
  outcome: ReportOutcome;
  /** изр./пр. kept in the label: only the whole provision is checked. */
  qualifiers: string[];
  version?: { from: string; to?: string; partial?: boolean };
  source?: { role: "version" | "act"; dv: DvIssue; url?: string };
  /** The Lean theorem that decides the verdict, only when the kernel agrees with the site. */
  theorem?: { id: string; lemma: string; lean: string };
  /** False: neither a theorem nor a certified finding backs this verdict. */
  certified: boolean;
  findingUrl?: string;
  provisionUrl?: string;
  later: LaterVerdict[];
}

export interface DecreeReport {
  date: string;
  dateSource: DecreeCheck["dateSource"];
  decreeDate?: string;
  asOf: string;
  /** The day checked is after the data's date: later ДВ issues are not in it. */
  afterAsOf: boolean;
  lean?: string;
  counts: DecreeCheck["counts"];
  rows: ReportRow[];
  unread: string[];
  truncated: boolean;
  /** The URL fragment (without "#") that reproduces this check: citations and dates only. */
  fragment: string;
  /** The check page, re-running this check (no decree text in it). */
  permalink: string;
  /** This printable report, for the same check. */
  reportUrl: string;
  coverage: { slug: string; short: string; from?: string }[];
  coverageUrl: string;
}

/** „чл. 6, ал. 1 ЗДвП (изр. 2)“, or the citation as read when it reached no act. */
export function linkLabel(l: DecreeLink): string {
  const r = l.result;
  const q = qualifiersOf(l.citation.raw);
  if (r.type === "verdict") return q.length ? `${r.label} (${q.join(", ")})` : r.label;
  const act = l.citation.actText ? ` от ${l.citation.actText}` : "";
  return `${pathLabel(l.citation.path)}${act}`;
}

function row(l: DecreeLink, lang: Lang): ReportRow {
  const r = l.result;
  const base = {
    label: linkLabel(l),
    ...(l.citation.role ? { role: l.citation.role } : {}),
    count: l.count,
    qualifiers: qualifiersOf(l.citation.raw),
    later: l.later,
  };
  if (r.type !== "verdict") {
    const outcome: ReportOutcome =
      r.type === "before-seed"
        ? r.reason === "unknown-unit"
          ? { type: "unknown-unit" }
          : { type: "before-seed", knownFrom: r.knownFrom }
        : r.type === "uncovered" || r.type === "ambiguous"
          ? { type: r.type }
          : { type: "no-act" };
    return { ...base, status: "unchecked", outcome, certified: false, later: [] };
  }
  const theorem = r.kernel?.agrees ? { id: r.kernel.theorem, lemma: r.kernel.lemma, lean: r.kernel.lean } : undefined;
  return {
    ...base,
    status: r.verdict === "ok" ? "ok" : r.finding && r.tier !== "signal" ? "defect" : "signal",
    outcome: { type: "verdict", verdict: r.verdict },
    ...(r.version ? { version: r.version } : {}),
    ...(r.source ? { source: { role: r.source.role, dv: r.source.dv, ...(r.source.url ? { url: r.source.url } : {}) } } : {}),
    ...(theorem ? { theorem } : {}),
    certified: Boolean(theorem || r.finding),
    ...(r.finding ? { findingUrl: `${SITE_URL}${localePath(lang, `/nahodka/${r.finding.id}`)}` } : {}),
    provisionUrl: `${SITE_URL}${localePath(lang, r.href)}`,
  };
}

/** The report for a finished check. `seeds`: a seeded act's first known day, by slug (#110). */
export function decreeReport(r: DecreeCheck, { lang, acts = [], seeds = {} }: { lang: Lang; acts?: ActName[]; seeds?: Record<string, string> }): DecreeReport {
  const frag = decreeFragment(r);
  const lean = r.links.map((l) => (l.result.type === "verdict" && l.result.kernel?.agrees ? l.result.kernel.lean : undefined)).find(Boolean);
  return {
    date: r.date,
    dateSource: r.dateSource,
    ...(r.decreeDate ? { decreeDate: r.decreeDate } : {}),
    asOf: r.asOf,
    afterAsOf: r.date > r.asOf,
    ...(lean ? { lean } : {}),
    counts: r.counts,
    rows: r.links.map((l) => row(l, lang)),
    unread: r.unread.map((u) => `${u.raw}…`),
    truncated: r.truncated,
    fragment: frag,
    permalink: `${SITE_URL}${localePath(lang, "/proveri/np")}#${frag}`,
    reportUrl: `${SITE_URL}${localePath(lang, "/proveri/np/doklad")}#${frag}`,
    coverage: acts.map((a) => ({ slug: a.slug, short: a.short, ...(seeds[a.slug] ? { from: seeds[a.slug] } : {}) })),
    coverageUrl: `${SITE_URL}${localePath(lang, "/pokritie")}`,
  };
}

/** A message lookup, as next-intl's `t` (kept loose so tests can pass a stub). */
export type Words = (key: string, values?: Record<string, string | number>) => string;

/** „Приложена редакция: в сила от … до …“, with the warning when we rebuilt it only in part. */
export function versionLine(v: { from: string; to?: string; partial?: boolean }, t: Words, lang: Lang): string {
  const span = v.to ? t("versionSpan", { from: formatDate(v.from, lang), to: formatDate(v.to, lang) }) : t("versionFrom", { from: formatDate(v.from, lang) });
  return v.partial ? `${span}. ${t("versionPartial")}` : span;
}

/** A later day: the verdict changed, or the provision stayed in force with its text amended. */
export function laterLine(x: LaterVerdict, t: Words, tc: Words, lang: Lang): string {
  const at = { date: formatDate(x.date, lang), when: t(`when.${x.when}`) };
  if (x.amended) return t("laterAmended", { ...at, dv: formatDv(x.amended, lang) });
  return t("later", { ...at, verdict: tc(`verdict.${x.verdict}`) });
}

/** What a row says on the day: the verdict, or why it was not checked. */
export function outcomeLine(o: ReportOutcome, t: Words, tc: Words, lang: Lang): string {
  switch (o.type) {
    case "verdict":
      return tc(`verdict.${o.verdict}`);
    case "uncovered":
      return t("uncovered");
    case "before-seed":
      return t("beforeSeed", { from: formatDate(o.knownFrom, lang) });
    case "unknown-unit":
      return t("unknownUnit");
    case "no-act":
      return t("noAct");
    case "ambiguous":
      return t("ambiguous");
  }
}

/** „ГПК, ЗАНН (от 31.10.2025), …“: a seeded act is checked only from its seed (round np-0, W7). */
export function coverageLine(rep: DecreeReport, t: Words, lang: Lang): string {
  return rep.coverage.map((a) => (a.from ? `${a.short} (${t("seedFrom", { date: formatDate(a.from, lang) })})` : a.short)).join(", ");
}

/** The plain-text report, for pasting into an objection or a letter to a lawyer, or saving as a file. */
export function reportText(rep: DecreeReport, t: Words, tc: Words, lang: Lang, decreeNo = ""): string {
  const lines = [t("reportTitle"), ...(decreeNo ? [t("decreeNo", { no: decreeNo })] : []), t("checkedOn", { date: formatDate(rep.date, lang) }), ""];
  for (const r of rep.rows) {
    let line = `• ${r.label}: ${outcomeLine(r.outcome, t, tc, lang)}`;
    if (r.outcome.type === "verdict") {
      if (r.version) line += ` — ${versionLine(r.version, t, lang)}`;
      if (r.source) line += ` (${r.source.role === "version" ? t("versionSource") : t("actSource")} ${formatDv(r.source.dv, lang)}${r.source.url ? `, ${r.source.url}` : ""})`;
      if (r.theorem) line += ` [Lean: ${r.theorem.id}]`;
      if (r.findingUrl) line += ` ${r.findingUrl}`;
      for (const x of r.later) line += `; ${laterLine(x, t, tc, lang)}`;
      if (!r.certified) line += ` [${tc("uncertified")}]`;
    }
    lines.push(line);
  }
  if (rep.unread.length) lines.push("", `${t("unread", { count: rep.unread.length })}: ${rep.unread.join("; ")}`);
  if (rep.coverage.length) lines.push("", t("coverage", { acts: coverageLine(rep, t, lang) }), t("dataAsOf", { date: formatDate(rep.asOf, lang) }));
  lines.push("", `${t("permalink")}: ${rep.permalink}`);
  lines.push("", t("disclaimer"), t("reportFooter"));
  return lines.join("\n");
}
