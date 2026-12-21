// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * URL state for the list pages (/aktove, /komisii, /pokritie; docs/DESIGN.md „Query parameters“):
 * parse the query once, filter acts with it, page any list, and write links that keep the rest of
 * the query. Pure, so the pages stay plain server components.
 */

import type { ActSummary } from "@murtvi/schema";
import { actHeadline } from "./buckets";
import { COMMITTEES } from "./committees";

export type RawQuery = Record<string, string | string[] | undefined>;

export const PAGE_SIZE = 50;

export const CURATION = { kurirani: "curated", avtomatichni: "automatic" } as const;
export type CurationParam = keyof typeof CURATION;

export const PROBLEMS = ["da", "yurist", "veroyatno", "za-proverka", "ne"] as const;
export type ProblemsParam = (typeof PROBLEMS)[number];

export interface ActFilter {
  q: string;
  vid?: CurationParam;
  problemi?: ProblemsParam;
  komisia?: string;
  godina?: number;
}

/** The first value of a parameter, trimmed and bounded. */
export function one(v: string | string[] | undefined, max = 200): string {
  return ((Array.isArray(v) ? v[0] : v) ?? "").trim().slice(0, max);
}

/** `?str=` → a page number from 1; anything else is page 1. */
export function pageParam(raw: RawQuery): number {
  const n = Number(one(raw.str, 6));
  return Number.isInteger(n) && n > 1 ? n : 1;
}

export function yearParam(raw: RawQuery): number | undefined {
  const s = one(raw.godina, 4);
  return /^\d{4}$/.test(s) ? Number(s) : undefined;
}

/** Only values the page knows; an unknown value is as if the parameter were not there. */
export function parseActFilter(raw: RawQuery): ActFilter {
  const vid = one(raw.vid);
  const problemi = one(raw.problemi);
  const komisia = one(raw.komisia, 80);
  return {
    q: one(raw.q),
    vid: Object.hasOwn(CURATION, vid) ? (vid as CurationParam) : undefined,
    problemi: (PROBLEMS as readonly string[]).includes(problemi) ? (problemi as ProblemsParam) : undefined,
    komisia: Object.hasOwn(COMMITTEES.committees, komisia) ? komisia : undefined,
    godina: yearParam(raw),
  };
}

export function committeeOf(slug: string): string | undefined {
  return COMMITTEES.acts[slug]?.committee;
}

function hasProblems(a: ActSummary, p: ProblemsParam): boolean {
  const f = a.health.findings;
  const signals = actHeadline(a).signals;
  switch (p) {
    case "da":
      return f.proven + f.probable + signals > 0;
    case "yurist":
      return f.proven > 0;
    case "veroyatno":
      return f.probable > 0;
    case "za-proverka":
      return signals > 0;
    case "ne":
      return f.proven + f.probable + signals === 0;
  }
}

/** Matches the abbreviation, the title or the slug, case-insensitive. */
export function matchesName(a: Pick<ActSummary, "short" | "title" | "slug">, q: string): boolean {
  const needle = q.toLocaleLowerCase("bg");
  if (!needle) return true;
  return [a.short, a.title, a.slug].some((s) => s.toLocaleLowerCase("bg").includes(needle));
}

export function filterActsBy(rows: ActSummary[], f: ActFilter): ActSummary[] {
  return rows.filter(
    (a) =>
      matchesName(a, f.q) &&
      (!f.vid || (a.curation ?? "curated") === CURATION[f.vid]) &&
      (!f.problemi || hasProblems(a, f.problemi)) &&
      (!f.komisia || committeeOf(a.slug) === f.komisia) &&
      (!f.godina || a.promulgated?.year === f.godina),
  );
}

/** Promulgation years present, newest first: the options of the year filter. */
export function promulgationYears(rows: Pick<ActSummary, "promulgated">[]): number[] {
  return [...new Set(rows.map((a) => a.promulgated?.year).filter((y): y is number => typeof y === "number"))].sort((a, b) => b - a);
}

/** Committees that lead at least one listed act, in the registry's order. */
export function committeeOptions(slugs: Iterable<string>): { id: string; name: string }[] {
  const have = new Set([...slugs].map(committeeOf).filter(Boolean));
  return Object.entries(COMMITTEES.committees)
    .filter(([id]) => have.has(id))
    .map(([id, c]) => ({ id, name: c.name }));
}

export interface Paged<T> {
  rows: T[];
  page: number;
  pages: number;
  total: number;
  /** 1-based index of the first and last row shown; 0 when nothing is listed. */
  from: number;
  to: number;
}

/** One page of a list; a page past the end shows the last page. */
export function paginate<T>(all: T[], page: number, size = PAGE_SIZE): Paged<T> {
  const pages = Math.max(1, Math.ceil(all.length / size));
  const p = Math.min(Math.max(1, page), pages);
  const rows = all.slice((p - 1) * size, p * size);
  return { rows, page: p, pages, total: all.length, from: rows.length ? (p - 1) * size + 1 : 0, to: (p - 1) * size + rows.length };
}

/**
 * A link to the same page with some parameters changed. Empty values are dropped; changing anything
 * but the page returns to page 1, so a filter never lands on a page that no longer exists.
 */
export function hrefWith(path: string, current: Record<string, string | number | undefined>, change: Record<string, string | number | undefined>): string {
  const next: Record<string, string | number | undefined> = { ...current, ...change };
  if (!("str" in change)) delete next.str;
  if (next.str === 1 || next.str === "1") delete next.str;
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(next)) if (v !== undefined && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `${path}?${s}` : path;
}

/** The query as the page understood it, for hrefWith. */
export function actFilterQuery(f: ActFilter): Record<string, string | number | undefined> {
  return { q: f.q || undefined, vid: f.vid, problemi: f.problemi, komisia: f.komisia, godina: f.godina };
}

export function isFiltered(q: Record<string, string | number | undefined>, ignore: string[] = []): boolean {
  return Object.entries(q).some(([k, v]) => !ignore.includes(k) && v !== undefined && v !== "");
}
