// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * URL state for the list pages (/aktove, /komisii, /pokritie; docs/DESIGN.md „Filters and query
 * parameters“): parse the query once, filter acts with it, page any list, and write links that keep
 * the rest of the query. A filter may hold several values: written comma-separated, read
 * comma-separated or repeated, and an old single-value URL is a one-value list. Pure, so the pages
 * stay plain server components.
 */

import type { ActSummary, DefectKind } from "@murtvi/schema";

type ActKind = ActSummary["kind"];
import { actHeadline } from "./buckets";
import { COMMITTEES, committeeLabel } from "./committees";

export type RawQuery = Record<string, string | string[] | undefined>;
/** A query as the site writes it: a list is joined with commas, an empty value is left out. */
export type QueryValue = string | number | readonly string[] | undefined;
export type Query = Record<string, QueryValue>;

export const PAGE_SIZE = 50;

export const CURATION = { kurirani: "curated", avtomatichni: "automatic" } as const;
export type CurationParam = keyof typeof CURATION;

export const PROBLEMS = ["da", "yurist", "veroyatno", "za-proverka", "ne"] as const;
export type ProblemsParam = (typeof PROBLEMS)[number];

export const ACT_KINDS = ["konstitutsiya", "kodeks", "zakon", "zid", "pravilnik", "naredba", "postanovlenie", "reshenie-ks", "other"] as const satisfies readonly ActKind[];

export const DEFECT_KINDS = [
  "dangling", "absent", "repealed", "act-repealed", "pending", "ks-voided", "ks-partial",
  "misdirected", "ambiguous", "orphan-delegation", "expired-deadline", "cycle",
] as const satisfies readonly DefectKind[];

/** Where an act's base text comes from (lib/coverage.ts `CoveredRow.source`). */
export const SOURCES = ["dv", "seed", "unknown"] as const;
export type Source = (typeof SOURCES)[number];

export interface ActFilter {
  q: string;
  vid: CurationParam[];
  problemi: ProblemsParam[];
  komisia: string[];
  tip: ActKind[];
  izvor: Source[];
  defekt: DefectKind[];
  /** Year range, inclusive; either end may be open. */
  ot?: number;
  do?: number;
}

/** Facts about an act that are not in its summary; the page supplies them (lib/act-facets.ts). */
export interface ActFacts {
  sourceOf(slug: string): Source;
  kindsOf(slug: string): ReadonlySet<DefectKind>;
}

/** The first value of a parameter, trimmed and bounded. */
export function one(v: string | string[] | undefined, max = 200): string {
  return ((Array.isArray(v) ? v[0] : v) ?? "").trim().slice(0, max);
}

/**
 * Every value of a parameter, repeated (`?a=x&a=y`) or comma-separated (`?a=x,y`), that `known`
 * accepts, each once, in the order of `order` when given (so a URL and its reordering list the
 * same way).
 */
export function many<T extends string>(v: string | string[] | undefined, known: readonly T[] | ((s: string) => boolean), max = 40): T[] {
  const raw = (Array.isArray(v) ? v : v === undefined ? [] : [v]).flatMap((s) => s.split(",")).map((s) => s.trim().slice(0, 120)).filter(Boolean);
  const ok = typeof known === "function" ? known : (s: string) => (known as readonly string[]).includes(s);
  const seen = [...new Set(raw)].filter(ok).slice(0, max) as T[];
  if (typeof known === "function") return seen;
  return (known as readonly T[]).filter((k) => seen.includes(k));
}

/** `?str=` (or `?page=`, as other sites write it) → a page number from 1; anything else is page 1. */
export function pageParam(raw: RawQuery): number {
  const s = one(raw.str ?? raw.page, 7);
  const n = /^\d{1,6}$/.test(s) ? Number(s) : 1;
  return n > 1 ? n : 1;
}

/**
 * The page numbers a pager shows (Geist's pagination): the first, the last, the current one and
 * one on each side; a gap where at least two pages are skipped (a single skipped page is shown,
 * so „…“ never hides just one number).
 */
export function pageItems(page: number, pages: number): (number | "gap")[] {
  if (pages <= 1) return [1];
  const p = Math.min(Math.max(1, page), pages);
  const keep = new Set([1, pages, p - 1, p, p + 1].filter((n) => n >= 1 && n <= pages));
  const shown = [...keep].sort((a, b) => a - b);
  const out: (number | "gap")[] = [];
  for (const n of shown) {
    const last = out.at(-1);
    if (typeof last === "number" && n - last === 2) out.push(last + 1);
    else if (typeof last === "number" && n - last > 2) out.push("gap");
    out.push(n);
  }
  return out;
}

/**
 * A list page's canonical URL: the bare path for page 1 and for any filtered view (filters make
 * near-copies of the list), `?str=N` for a later page of the whole list, so each page is its own.
 */
export function listCanonical(path: string, raw: RawQuery): string {
  const others = Object.keys(raw).filter((k) => k !== "str" && k !== "page" && raw[k] !== undefined && raw[k] !== "");
  const page = pageParam(raw);
  return others.length || page === 1 ? path : `${path}?str=${page}`;
}

function year(s: string): number | undefined {
  return /^\d{4}$/.test(s) ? Number(s) : undefined;
}

/** `?ot=&do=`, or the single `?godina=` of the URLs from before the redo (read as both ends). */
export function yearRange(raw: RawQuery): { ot?: number; do?: number } {
  let ot = year(one(raw.ot, 4));
  let to = year(one(raw.do, 4));
  if (ot === undefined && to === undefined) {
    const g = year(one(raw.godina, 4));
    if (g !== undefined) ot = to = g;
  }
  if (ot !== undefined && to !== undefined && ot > to) [ot, to] = [to, ot];
  return { ...(ot !== undefined ? { ot } : {}), ...(to !== undefined ? { do: to } : {}) };
}

export function inRange(y: number | undefined, r: { ot?: number; do?: number }): boolean {
  if (r.ot === undefined && r.do === undefined) return true;
  if (y === undefined) return false;
  return (r.ot === undefined || y >= r.ot) && (r.do === undefined || y <= r.do);
}

const isCommittee = (s: string) => Object.hasOwn(COMMITTEES.committees, s);

/** Only values the page knows; an unknown value is as if it were not there. */
export function parseActFilter(raw: RawQuery): ActFilter {
  return {
    q: one(raw.q),
    vid: many(raw.vid, Object.keys(CURATION) as CurationParam[]),
    problemi: many(raw.problemi, PROBLEMS),
    komisia: many(raw.komisia, Object.keys(COMMITTEES.committees)).filter(isCommittee),
    tip: many(raw.tip, ACT_KINDS),
    izvor: many(raw.izvor, SOURCES),
    defekt: many(raw.defekt, DEFECT_KINDS),
    ...yearRange(raw),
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

export type ActFacet = "vid" | "problemi" | "komisia" | "tip" | "izvor" | "defekt" | "godini";

/** Whether an act passes one facet of the filter (an empty facet lets everything through). */
function passes(a: ActSummary, f: ActFilter, facet: ActFacet, facts?: ActFacts): boolean {
  switch (facet) {
    case "vid":
      return !f.vid.length || f.vid.some((v) => (a.curation ?? "curated") === CURATION[v]);
    case "problemi":
      return !f.problemi.length || f.problemi.some((p) => hasProblems(a, p));
    case "komisia":
      return !f.komisia.length || f.komisia.includes(committeeOf(a.slug) ?? "");
    case "tip":
      return !f.tip.length || f.tip.includes(a.kind);
    case "izvor":
      return !f.izvor.length || !facts || f.izvor.includes(facts.sourceOf(a.slug));
    case "defekt": {
      if (!f.defekt.length || !facts) return true;
      const kinds = facts.kindsOf(a.slug);
      return f.defekt.some((k) => kinds.has(k));
    }
    case "godini":
      return inRange(a.promulgated?.year, f);
  }
}

const FACETS: ActFacet[] = ["vid", "problemi", "komisia", "tip", "izvor", "defekt", "godini"];

/** OR within a facet, AND across facets. `except` leaves one facet out (for its option counts). */
export function filterActsBy(rows: ActSummary[], f: ActFilter, facts?: ActFacts, except?: ActFacet): ActSummary[] {
  return rows.filter((a) => matchesName(a, f.q) && FACETS.every((k) => k === except || passes(a, f, k, facts)));
}

/**
 * How many acts each value of a facet would list, given every other filter (Geist's faceted
 * counts): the number beside each option of a multi-select.
 */
export function facetCounts<T extends string>(rows: ActSummary[], f: ActFilter, facet: Exclude<ActFacet, "godini">, values: readonly T[], facts?: ActFacts): Record<T, number> {
  const base = filterActsBy(rows, f, facts, facet);
  const out = Object.fromEntries(values.map((v) => [v, 0])) as Record<T, number>;
  for (const v of values) {
    const one: ActFilter = { ...f, [facet]: [v] };
    out[v] = base.filter((a) => passes(a, one, facet, facts)).length;
  }
  return out;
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
    .map(([id, c]) => ({ id, name: committeeLabel(c) }));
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

function written(v: QueryValue): string | undefined {
  if (v === undefined) return undefined;
  if (typeof v === "number") return String(v);
  if (typeof v === "string") return v || undefined;
  return v.length ? v.join(",") : undefined;
}

/** The query string of `q`, empties left out, lists comma-separated; "" when nothing is set. */
export function queryString(q: Query): string {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    const w = written(v);
    if (w !== undefined) s.set(k, w);
  }
  return s.toString().replace(/%2C/g, ",");
}

/**
 * A link to the same page with some parameters changed. Empty values are dropped; changing anything
 * but the page returns to page 1, so a filter never lands on a page that no longer exists.
 */
export function hrefWith(path: string, current: Query, change: Query): string {
  const next: Query = { ...current, ...change };
  if (!("str" in change)) delete next.str;
  if (next.str === 1 || next.str === "1") delete next.str;
  const s = queryString(next);
  return s ? `${path}?${s}` : path;
}

/** A link to the same page with one value taken out of a list parameter (a chip's ×). */
export function hrefWithout(path: string, current: Query, key: string, value?: string): string {
  const v = current[key];
  const rest = value !== undefined && Array.isArray(v) ? (v as readonly string[]).filter((x) => x !== value) : undefined;
  return hrefWith(path, current, { [key]: rest });
}

/** The query as the page understood it, for hrefWith. */
export function actFilterQuery(f: ActFilter): Query {
  return { q: f.q || undefined, vid: f.vid, problemi: f.problemi, komisia: f.komisia, tip: f.tip, izvor: f.izvor, defekt: f.defekt, ot: f.ot, do: f.do };
}

export function isFiltered(q: Query, ignore: string[] = []): boolean {
  return Object.entries(q).some(([k, v]) => !ignore.includes(k) && written(v) !== undefined);
}
