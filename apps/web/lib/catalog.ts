// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The light layer of the dataset: what the site needs about every act at once (lists, feeds,
 * digests, committees, the sitemap, scrubber stops, citation checks across acts) without the
 * acts' units and references. Built from each act as it is read; a full act is loaded only when
 * a page or a check needs that act (lib/data.ts). Pure.
 */

import type { Act, DvIssue, Unit } from "@murtvi/schema";
import type { StopVersion } from "./legal/timeline";

/**
 * What any act-wide consumer reads: summary, ДВ timeline, findings, deliberate references, and
 * the references its findings name. A full {@link Act} is one too (with every reference).
 */
export type ActCore = Pick<Act, "summary" | "timeline" | "findings" | "references" | "deliberate">;

/** An act's light entry: {@link ActCore} with only its findings' references, plus scrubber days. */
export interface ActLight extends ActCore {
  /** Distinct (start day, ДВ issue) of every version: all {@link scrubberStops} reads of units. */
  changes: StopVersion[];
}

/** Units as listed without their text: slug and, per version, span and status. */
export interface Skeleton {
  units: { slug: string; versions: Pick<Unit["versions"][number], "span" | "status">[] }[];
  /** Index in `units` of the act's first article: a whole-act citation follows it. */
  firstArticle: number;
}

const dvKey = (dv: DvIssue | undefined) => (dv ? `${dv.year}/${dv.number}/${dv.date}` : "");

export function lightOf(act: Act): ActLight {
  const cited = new Set(act.findings.map((f) => f.reference));
  const seen = new Set<string>();
  const changes: StopVersion[] = [];
  for (const u of act.units)
    for (const v of u.versions) {
      const k = `${v.span.from}|${dvKey(v.cause.dv)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      changes.push({ span: { from: v.span.from }, cause: v.cause.dv ? { dv: v.cause.dv } : {} });
    }
  return {
    summary: act.summary,
    timeline: act.timeline,
    findings: act.findings,
    references: act.references.filter((r) => cited.has(r.id)),
    ...(act.deliberate ? { deliberate: act.deliberate } : {}),
    changes,
  };
}

export function skeletonOf(act: Act): Skeleton {
  return {
    units: act.units.map((u) => ({ slug: u.slug, versions: u.versions.map(({ span, status }) => ({ span, status }) as Skeleton["units"][number]["versions"][number]) })),
    firstArticle: act.units.findIndex((u) => u.path.at(-1)?.t === "art"),
  };
}

/** The unit a citation `act/slug` reaches: by slug, or for a whole-act citation the first article. */
export function skeletonUnit(s: Skeleton, slug: string): Skeleton["units"][number] | undefined {
  return slug ? s.units.find((u) => u.slug === slug) : s.units[s.firstArticle];
}
