// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * What the act's front page sends to its client components (#42). Sending the whole act
 * made ЗДвП's page 7.5 MB. The tree shows the act down to its articles (and §§): their
 * paragraphs and points are on the article's own page, and a finding in one of them still
 * marks its article (the tree matches by slug prefix). A version keeps its span, its
 * status and a one-character stand-in for its text (no cause), so "has text" reads as before; the
 * timeline gets, per ДВ issue, the day its changes took effect, computed here.
 */

import type { Act, Unit } from "@murtvi/schema";

const BELOW_ARTICLE = new Set(["para", "item", "letter"]);

export type SlimAct = Pick<Act, "summary" | "units" | "findings" | "references" | "timeline">;

/** Kept per parsed act, like the scrubber stops (lib/view.ts): it changes only with the export. */
const slims = new WeakMap<Act, SlimAct>();
const effective = new WeakMap<Act, Record<string, string>>();

export function slimAct(act: Act): SlimAct {
  let slim = slims.get(act);
  if (!slim) slims.set(act, (slim = slimOf(act)));
  return slim;
}

function slimOf(act: Act): SlimAct {
  const units = act.units
    .filter((u) => !u.path.some((s) => BELOW_ARTICLE.has(s.t)))
    .map(
      (u): Unit => ({
        slug: u.slug,
        path: u.path.slice(-1),
        label: u.label,
        ...(u.heading ? { heading: u.heading } : {}),
        ...(u.parent ? { parent: u.parent } : {}),
        // No cause: the tree reads only span, status and whether there is text (the stops and
        // the effective days are computed on the server).
        versions: u.versions.map(
          (v) =>
            ({
              span: v.span,
              status: v.status,
              ...(v.text ? { text: "·" } : {}),
            }) as Unit["versions"][number],
        ),
      }),
    );
  const cited = new Set(act.findings.map((f) => f.reference));
  return {
    summary: act.summary,
    units,
    findings: act.findings,
    references: act.references.filter((r) => cited.has(r.id)),
    timeline: act.timeline,
  };
}

/** Per ДВ issue ("year-number"), the first day one of its changes took effect. */
export function effectiveDays(act: Act): Record<string, string> {
  let days = effective.get(act);
  if (!days) effective.set(act, (days = effectiveDaysOf(act)));
  return days;
}

function effectiveDaysOf(act: Act): Record<string, string> {
  const out: Record<string, string> = {};
  for (const u of act.units)
    for (const v of u.versions) {
      const dv = v.cause.dv;
      if (!dv || v.span.from < dv.date) continue;
      const k = `${dv.year}-${dv.number}`;
      if (!out[k] || v.span.from < out[k]) out[k] = v.span.from;
    }
  return out;
}
