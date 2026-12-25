// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Списък за почистване“ per committee (#70): every open break in the acts a committee leads,
 * oldest first, with where it broke and the ДВ issue that broke it. Pure over the export.
 */

import type { Act, Finding } from "@murtvi/schema";
import { signalRanges } from "./buckets";
import { COMMITTEES, actsOfCommittee, committeeLabel } from "./committees";
import { SITE_URL, formatDate, formatDv, localePath } from "./format";
import { TIER_LABEL, type Lang } from "./trust";

export interface CommitteeList {
  id: string;
  name: string;
  url: string;
  /** A committee of the current National Assembly (#192); past ones are marked in `name` and listed last. */
  current: boolean;
  acts: { slug: string; short: string; title: string; breaks: Finding[]; signals: number }[];
  total: number;
}

const byBroken = (a: Finding, b: Finding) =>
  (a.brokenSince?.date ?? "9999").localeCompare(b.brokenSince?.date ?? "9999") || a.id.localeCompare(b.id);

/** One list per committee, in the registry's order; signals are counted (each range once), not listed. */
export function committeeLists(acts: Pick<Act, "summary" | "findings">[]): CommitteeList[] {
  const lists = Object.entries(COMMITTEES.committees).map(([id, c]) => {
    const mine = actsOfCommittee(id);
    const rows = acts
      .filter((a) => mine.has(a.summary.slug))
      .map((a) => ({
        slug: a.summary.slug,
        short: a.summary.short,
        title: a.summary.title,
        breaks: a.findings.filter((f) => f.tier !== "signal").sort(byBroken),
        signals: signalRanges(a.findings), // each range once
      }))
      .sort((x, y) => y.breaks.length - x.breaks.length || x.short.localeCompare(y.short, "bg"));
    return { id, name: committeeLabel(c), url: c.url, current: c.current, acts: rows, total: rows.reduce((n, r) => n + r.breaks.length, 0) };
  });
  return [...lists.filter((l) => l.current), ...lists.filter((l) => !l.current)];
}

/** The list as Markdown, ready to paste into a letter or a note to a committee. */
export function committeeMarkdown(list: CommitteeList, lang: Lang, asOf: string, kind: (k: Finding["kind"]) => string): string {
  const L = lang === "bg";
  const out = [
    `# ${list.name}`,
    "",
    L
      ? `Неработещи препратки в актовете, по които комисията е водеща, към ${formatDate(asOf, lang)}. Източник: ${SITE_URL}${localePath(lang, "/komisii")}?komisia=${list.id}`
      : `Broken references in the acts this committee leads, as of ${formatDate(asOf, lang)}. Source: ${SITE_URL}${localePath(lang, "/komisii")}?komisia=${list.id}`,
  ];
  for (const a of list.acts) {
    if (!a.breaks.length) continue;
    out.push("", `## ${a.short} — ${a.title} (${a.breaks.length})`, "");
    for (const f of a.breaks) {
      const when = f.brokenSince ? `${L ? "от" : "since"} ${formatDate(f.brokenSince.date, lang)}${f.brokenSince.cause?.dv ? `, ${formatDv(f.brokenSince.cause.dv, lang)}` : ""}` : "";
      out.push(`- ${f.src.label} → ${f.tgt.label}: ${kind(f.kind)} (${TIER_LABEL[f.tier][lang]}${when ? `; ${when}` : ""}) ${SITE_URL}${localePath(lang, `/nahodka/${f.id}`)}`);
    }
  }
  out.push("", L ? "Информация, не правен съвет. „Вероятно“ значи, че още не е проверено от юрист." : "Information, not legal advice. A „probable“ finding has not been checked by a lawyer.");
  return out.join("\n");
}

/** One row of /komisii: a problem with the committee and act it belongs to. */
export interface CommitteeRow {
  committee: string;
  committeeName: string;
  act: string;
  short: string;
  finding: Finding;
}

/** Every problem in every list, oldest first, as rows to filter and page (docs/DESIGN.md). */
export function committeeRows(lists: CommitteeList[]): CommitteeRow[] {
  return lists
    .flatMap((l) => l.acts.flatMap((a) => a.breaks.map((f) => ({ committee: l.id, committeeName: l.name, act: a.slug, short: a.short, finding: f }))))
    .sort((x, y) => byBroken(x.finding, y.finding));
}

export interface CommitteeRowFilter {
  komisia?: readonly string[];
  akt?: readonly string[];
  tier?: readonly Finding["tier"][];
  defekt?: readonly Finding["kind"][];
  /** The year the reference stopped working, inclusive range. */
  ot?: number;
  do?: number;
}

export type CommitteeFacet = "komisia" | "akt" | "tier" | "defekt" | "godini";

/** OR within a filter, AND across; `except` leaves one out (for its option counts). */
export function filterCommitteeRows(rows: CommitteeRow[], f: CommitteeRowFilter, except?: CommitteeFacet): CommitteeRow[] {
  const year = (r: CommitteeRow) => {
    const y = r.finding.brokenSince?.date.slice(0, 4);
    return y ? Number(y) : undefined;
  };
  return rows.filter(
    (r) =>
      (except === "komisia" || !f.komisia?.length || f.komisia.includes(r.committee)) &&
      (except === "akt" || !f.akt?.length || f.akt.includes(r.act)) &&
      (except === "tier" || !f.tier?.length || f.tier.includes(r.finding.tier)) &&
      (except === "defekt" || !f.defekt?.length || f.defekt.includes(r.finding.kind)) &&
      (except === "godini" || ((f.ot === undefined || (year(r) ?? -1) >= f.ot) && (f.do === undefined || (year(r) ?? 99999) <= f.do))),
  );
}
