// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Point-in-time selection: which version of a provision, which reference and which finding
 * apply on a given day. This is the web app's mirror of the kernel's `Timeline.at`: pure,
 * total, and tested (tests/timeline.test.ts). Dates are ISO calendar strings, which compare
 * correctly as strings.
 */

import type { Act, DvIssue, Finding, Interval, Reference, Unit, Version } from "@murtvi/schema";

export const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** True for a real calendar date in ISO form (rejects 2026-02-31). */
export function isIsoDate(value: string | null | undefined): value is string {
  if (!value || !ISO_DATE.test(value)) return false;
  const d = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === value;
}

/** Half-open [from, to) containment; a missing `to` is open-ended. */
export function inSpan(span: Interval, day: string): boolean {
  return span.from <= day && (span.to === undefined || day < span.to);
}

/** The version whose span contains `day`, or undefined when the unit has no version then. */
export function versionAt(unit: Pick<Unit, "versions">, day: string): Version | undefined {
  return unit.versions.find((v) => inSpan(v.span, day));
}

export function referenceLiveAt(ref: Pick<Reference, "live">, day: string): boolean {
  return inSpan(ref.live, day);
}

/** Kinds that heal when the target comes (back) into force: they hold only while it is not live. */
const TARGET_STATUS_KINDS = new Set(["repealed", "ks-voided", "pending", "act-repealed", "orphan-delegation"]);

/**
 * Does `finding` apply on `day`? It must have broken by then, its citing text must be in force,
 * and — for defects that depend on the target's status — the target must not be live that day.
 * `target` is the cited unit when it is part of the dataset.
 */
export function findingActiveAt(
  finding: Pick<Finding, "kind" | "brokenSince">,
  ref: Pick<Reference, "live"> | undefined,
  target: Pick<Unit, "versions"> | undefined,
  day: string,
): boolean {
  if (finding.brokenSince && day < finding.brokenSince.date) return false;
  if (ref && !referenceLiveAt(ref, day)) return false;
  if (target && TARGET_STATUS_KINDS.has(finding.kind)) {
    const v = versionAt(target, day);
    if (!v || v.status === "live") return false;
  }
  return true;
}

export type RefState = "ok" | "defect" | "signal";

/** Status of a reference on `day`, given the findings recorded against it. */
export function referenceStateAt(
  ref: Reference,
  findings: Finding[],
  target: Pick<Unit, "versions"> | undefined,
  day: string,
): { state: RefState; finding?: Finding } {
  for (const f of findings) {
    if (f.reference !== ref.id) continue;
    if (findingActiveAt(f, ref, target, day)) return { state: f.tier === "signal" ? "signal" : "defect", finding: f };
  }
  return { state: "ok" };
}

// ---------------------------------------------------------------------------------------------
// Scrubber stops
// ---------------------------------------------------------------------------------------------

export interface Stop {
  /** The day the scrubber lands on: when the issue's changes take effect. */
  day: string;
  /** The ДВ issue behind the stop, when there is one. */
  dv?: DvIssue;
  /** Set on the dataset's evaluation date. */
  asOf?: boolean;
}

const sameIssue = (a: DvIssue, b: DvIssue) => a.year === b.year && a.number === b.number;

/**
 * Every day on which something changes for the given acts, snapped to ДВ issues: each issue
 * becomes one stop on the day its earliest change takes effect (promulgation is not entry into
 * force), plus in-force dates no issue covers (deferred provisions), plus the dates findings
 * broke, plus the evaluation date.
 */
/** What {@link scrubberStops} reads of a version: its start day and the ДВ issue behind it. */
export interface StopVersion {
  span: { from: string };
  cause: { dv?: DvIssue };
}

/** What {@link scrubberStops} reads of an act; a full act is one. */
export interface StopSource {
  timeline: Pick<Act["timeline"][number], "dv">[];
  units: { versions: StopVersion[] }[];
  findings: Pick<Act["findings"][number], "brokenSince">[];
}

export function scrubberStops(acts: StopSource[], asOf: string): Stop[] {
  const versions = acts.flatMap((a) => a.units.flatMap((u) => u.versions));
  const byDay = new Map<string, Stop>();
  const put = (stop: Stop) => {
    const prev = byDay.get(stop.day);
    byDay.set(stop.day, { ...stop, ...prev, asOf: prev?.asOf || stop.asOf || undefined });
  };
  const issues: DvIssue[] = [];
  for (const a of acts) for (const t of a.timeline) if (!issues.some((i) => sameIssue(i, t.dv))) issues.push(t.dv);
  for (const a of acts) for (const f of a.findings) {
    const dv = f.brokenSince?.cause?.dv;
    if (dv && !issues.some((i) => sameIssue(i, dv))) issues.push(dv);
  }
  for (const dv of issues) {
    const effective = [
      ...new Set(versions.filter((v) => v.cause.dv && sameIssue(v.cause.dv, dv) && v.span.from >= dv.date).map((v) => v.span.from)),
    ].sort();
    // One stop per distinct effective date: an issue with a deferred provision yields two.
    if (effective.length === 0) put({ day: dv.date, dv });
    for (const d of effective) put({ day: d, dv });
  }
  for (const v of versions) if (!byDay.has(v.span.from)) put({ day: v.span.from });
  for (const a of acts) for (const f of a.findings) if (f.brokenSince && !byDay.has(f.brokenSince.date)) put({ day: f.brokenSince.date });
  put({ day: asOf, asOf: true });
  return [...byDay.values()].sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0));
}

/** Index of the stop in force on `day`: the last stop at or before it (0 when `day` precedes all). */
export function stopIndexAt(stops: Stop[], day: string): number {
  let idx = 0;
  for (let i = 0; i < stops.length; i++) if (stops[i]!.day <= day) idx = i;
  return idx;
}

function addYears(day: string, years: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCFullYear(d.getUTCFullYear() + years);
  return d.toISOString().slice(0, 10);
}

/**
 * The stop one step from `day`: the next/previous stop, or with `year` the first stop at least a
 * year away (clamped to the ends). ←/→ call this with dir -1/+1; Shift sets `year`.
 */
export function stepStop(stops: Stop[], day: string, dir: 1 | -1, year = false): Stop {
  if (stops.length === 0) throw new Error("no stops");
  if (year) {
    const target = addYears(day, dir);
    if (dir > 0) return stops.find((s) => s.day >= target) ?? stops[stops.length - 1]!;
    return [...stops].reverse().find((s) => s.day <= target) ?? stops[0]!;
  }
  if (dir > 0) return stops.find((s) => s.day > day) ?? stops[stops.length - 1]!;
  return [...stops].reverse().find((s) => s.day < day) ?? stops[0]!;
}

/** The day a `?den=` value selects: a valid ISO date, else the dataset's evaluation date. */
export function resolveDay(param: string | null | undefined, asOf: string): string {
  return isIsoDate(param) ? param : asOf;
}
