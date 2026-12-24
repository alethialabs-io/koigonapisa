// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, Finding, Reference, Unit, UnitRef } from "@murtvi/schema";
import { skeletonUnit } from "./catalog";
import { actSlugs, curatedFindings, getAct, getActLight, getActsLight, getFindingTarget, getIndex, getSkeleton, hasAct, type ActLight } from "./data";
import { scrubberStops, type Stop, type StopSource } from "./legal/timeline";
import type { Lang } from "./trust";

const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

/**
 * The target units that decide whether findings hold on a day, keyed `act/slug`. Only what
 * {@link findingActiveAt} reads (span and status of each version) goes to the client: a
 * target's full versions (ДВ data, lineage, text) would multiply the page's payload.
 * Pass findings: a reference without a finding is "ok" whatever its target says. The targets of
 * findings are kept in memory (lib/data.ts); any other unit is read from its act's unit list.
 */
export function targetsFor(items: { tgt: UnitRef }[]): Record<string, Pick<Unit, "versions">> {
  const out: Record<string, Pick<Unit, "versions">> = {};
  for (const { tgt } of items) {
    const k = key(tgt);
    if (k in out) continue;
    const known = getFindingTarget(k);
    if (known) {
      out[k] = known;
      continue;
    }
    const sk = getSkeleton(tgt.act);
    // A whole-act reference (slug "") follows the act's first provision; act-level repeal repeals all.
    const u = sk && skeletonUnit(sk, tgt.slug);
    if (u) out[k] = { versions: u.versions as Unit["versions"] };
  }
  return out;
}

/** Page paths of cited units we publish, keyed `act/slug`. */
export function targetHrefs(items: { tgt: UnitRef }[]): Record<string, string> {
  const out: Record<string, string> = {};
  const slugs = new Map<string, Set<string>>();
  for (const { tgt } of items) {
    if (!hasAct(tgt.act)) continue;
    let units = slugs.get(tgt.act);
    if (tgt.slug && !units) slugs.set(tgt.act, (units = new Set(getSkeleton(tgt.act)!.units.map((u) => u.slug))));
    const exists = !tgt.slug || units!.has(tgt.slug);
    if (exists) out[key(tgt)] = tgt.slug ? `/akt/${tgt.act}/${tgt.slug}` : `/akt/${tgt.act}`;
  }
  return out;
}

/** An act's light entry as the scrubber reads it. */
const stopSource = (a: ActLight): StopSource => ({ timeline: a.timeline, findings: a.findings, units: [{ versions: a.changes }] });

/** Stops for an act page: its own timeline plus the issues that broke its references. */
export function stopsForActs(acts: StopSource[]): Stop[] {
  return scrubberStops(acts, getIndex().asOf);
}

export function allStops(): Stop[] {
  return scrubberStops(getActsLight().map(stopSource), getIndex().asOf);
}

/**
 * The scrubber stops of an act's pages (its own and its related acts' changes). One pass over every
 * version of the act, so kept per parsed act: the act's pages render per request, and the stops
 * change only with the export.
 */
const actStops = new WeakMap<Act, Stop[]>();
export function stopsForAct(act: Act): Stop[] {
  let stops = actStops.get(act);
  if (!stops) actStops.set(act, (stops = stopsForActs(relatedActs(act))));
  return stops;
}

/** Acts whose units a set of references and findings cite, so their changes become stops too. */
export function relatedActs(act: Act): StopSource[] {
  const slugs = new Set([act.summary.slug, ...act.references.map((r) => r.tgt.act)]);
  return [...slugs].map((s) => (s === act.summary.slug ? act : getActLight(s) && stopSource(getActLight(s)!))).filter((a): a is StopSource => Boolean(a));
}

export function unitsUnder(act: Act, slug: string): Unit[] {
  const self = act.units.find((u) => u.slug === slug);
  if (!self) return [];
  const desc = act.units.filter((u) => u.slug.startsWith(`${slug}/`) || u.parent === slug);
  return [self, ...desc.filter((u, i, a) => a.indexOf(u) === i)];
}

export function refsUnder(act: Act, units: Unit[]): Reference[] {
  const slugs = new Set(units.map((u) => u.slug));
  return act.references.filter((r) => slugs.has(r.src.slug));
}

export function findingsUnder(act: Act, units: Unit[]): Finding[] {
  const slugs = new Set(units.map((u) => u.slug));
  return act.findings.filter((f) => slugs.has(f.src.slug));
}

export function actTitle(act: Pick<Act, "summary">, lang: Lang): string {
  return lang === "en" ? (act.summary.titleEn ?? act.summary.title) : act.summary.title;
}

export function scrubberLabels(t: ((k: string) => string) & { raw: (k: string) => unknown }) {
  return {
    label: t("label"),
    prev: t("prev"),
    next: t("next"),
    today: t("today"),
    hint: t("hint"),
    asOf: t("asOf"),
    noIssue: t("noIssue"),
    inForce: String(t.raw("inForce")),
    open: t("open"),
    close: t("close"),
  };
}

/** A citation to offer as the „Провери препратка“ example: a finding's target, else an article. */
export function checkExample(): string | undefined {
  const f = curatedFindings().find((x) => hasAct(x.tgt.act) && x.tgt.path.length > 0);
  if (f) return f.tgt.label;
  const first = actSlugs()[0];
  const a = first ? getAct(first) : undefined;
  const art = a?.units.find((u) => u.path.length === 1 && u.path[0]!.t === "art");
  return a && art ? `${art.label} от ${a.summary.short}` : undefined;
}
