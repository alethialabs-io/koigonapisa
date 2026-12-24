// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { ActSummary } from "@murtvi/schema";
import { actHeadline } from "./buckets";
import type { Lang } from "./trust";

export type ActCol =
  | "act"
  | "references"
  | "proven"
  | "probable"
  | "signal"
  | "median"
  | "p90"
  | "lastDv"
  | "consolidation";

const ALL: ActCol[] = ["act", "references", "proven", "probable", "signal", "median", "p90", "lastDv", "consolidation"];

/** The columns to show: Λ only once some act has it (a column of dashes says nothing). */
export function actColumns(rows: ActSummary[]): ActCol[] {
  const lambda = rows.some((a) => a.health.labyrinth != null);
  // „Потвърдено от юрист“ only once a lawyer has confirmed something: a column of zeros says nothing.
  const proven = rows.some((a) => a.health.findings.proven > 0);
  return ALL.filter((c) => (lambda || (c !== "median" && c !== "p90")) && (proven || c !== "proven"));
}

/** Sort key; missing values sort last whichever the direction. */
export function sortKey(a: ActSummary, c: ActCol): number | string | null {
  switch (c) {
    case "act":
      return a.short.toLocaleLowerCase("bg");
    case "references":
      return a.health.references;
    case "proven":
    case "probable":
      return a.health.findings[c];
    case "signal":
      return actHeadline(a).signals; // each range once
    case "median":
      return a.health.labyrinth?.median ?? null;
    case "p90":
      return a.health.labyrinth?.p90 ?? null;
    case "lastDv":
      return a.lastAmended.date;
    case "consolidation":
      return a.consolidation;
  }
}

export function sortActs(rows: ActSummary[], col: ActCol, dir: 1 | -1): ActSummary[] {
  return [...rows].sort((a, b) => {
    const x = sortKey(a, col);
    const y = sortKey(b, col);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
    const c = typeof x === "string" && typeof y === "string" ? x.localeCompare(y, "bg") : x < y ? -1 : x > y ? 1 : 0;
    return c * dir || a.short.localeCompare(b.short, "bg");
  });
}

/** Matches the abbreviation or the title (either language), case-insensitive. */
export function filterActs(rows: ActSummary[], q: string, lang: Lang): ActSummary[] {
  const needle = q.trim().toLocaleLowerCase("bg");
  if (!needle) return rows;
  return rows.filter((a) =>
    [a.short, a.title, lang === "en" ? a.titleEn : undefined, a.slug]
      .filter(Boolean)
      .some((s) => s!.toLocaleLowerCase("bg").includes(needle)),
  );
}

export function totals(rows: ActSummary[]) {
  return rows.reduce(
    (t, a) => ({
      references: t.references + a.health.references,
      proven: t.proven + a.health.findings.proven,
      probable: t.probable + a.health.findings.probable,
      signal: t.signal + actHeadline(a).signals,
    }),
    { references: 0, proven: 0, probable: 0, signal: 0 },
  );
}
