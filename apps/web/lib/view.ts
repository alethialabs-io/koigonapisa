// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, Finding, Reference, Unit, UnitRef } from "@murtvi/schema";
import { getAct, getActs, getAllFindings, getIndex, hasAct } from "./data";
import { scrubberStops, type Stop } from "./legal/timeline";
import type { Lang } from "./trust";

const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

/** Versions of every cited unit in the dataset, keyed `act/slug`, for client-side day logic. */
/**
 * The target units that decide whether findings hold on a day, keyed `act/slug`. Only what
 * {@link findingActiveAt} reads (span and status of each version) goes to the client: a
 * target's full versions (ДВ data, lineage, text) would multiply the page's payload.
 * Pass findings: a reference without a finding is "ok" whatever its target says.
 */
export function targetsFor(items: { tgt: UnitRef }[]): Record<string, Pick<Unit, "versions">> {
  const out: Record<string, Pick<Unit, "versions">> = {};
  const bySlug = new Map<string, Map<string, Unit>>();
  for (const { tgt } of items) {
    const k = key(tgt);
    if (k in out) continue;
    const act = getAct(tgt.act);
    if (!act) continue;
    let units = bySlug.get(tgt.act);
    if (!units) bySlug.set(tgt.act, (units = new Map(act.units.map((x) => [x.slug, x]))));
    // A whole-act reference (slug "") follows the act's first provision; act-level repeal repeals all.
    const u = tgt.slug ? units.get(tgt.slug) : act.units.find((x) => x.path.at(-1)?.t === "art");
    if (u) out[k] = { versions: u.versions.map(({ span, status }) => ({ span, status }) as Unit["versions"][number]) };
  }
  return out;
}

/** Page paths of cited units we publish, keyed `act/slug`. */
export function targetHrefs(items: { tgt: UnitRef }[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const { tgt } of items) {
    if (!hasAct(tgt.act)) continue;
    const exists = !tgt.slug || getAct(tgt.act)!.units.some((u) => u.slug === tgt.slug);
    if (exists) out[key(tgt)] = tgt.slug ? `/akt/${tgt.act}/${tgt.slug}` : `/akt/${tgt.act}`;
  }
  return out;
}

/** Stops for an act page: its own timeline plus the issues that broke its references. */
export function stopsForActs(acts: Act[]): Stop[] {
  return scrubberStops(acts, getIndex().asOf);
}

export function allStops(): Stop[] {
  return scrubberStops(getActs(), getIndex().asOf);
}

/** Acts whose units a set of references and findings cite, so their changes become stops too. */
export function relatedActs(act: Act): Act[] {
  const slugs = new Set([act.summary.slug, ...act.references.map((r) => r.tgt.act)]);
  return [...slugs].map((s) => getAct(s)).filter((a): a is Act => Boolean(a));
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
  const f = getAllFindings().find((x) => hasAct(x.tgt.act) && x.tgt.path.length > 0);
  if (f) return f.tgt.label;
  const a = getActs()[0];
  const art = a?.units.find((u) => u.path.length === 1 && u.path[0]!.t === "art");
  return a && art ? `${art.label} от ${a.summary.short}` : undefined;
}
