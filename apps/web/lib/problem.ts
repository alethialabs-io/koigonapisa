// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * What the problem page shows above the fold (docs/DESIGN.md „Problem page“): the words that
 * point nowhere, in their provision, against the provision they point to and, after a
 * renumbering, the one they were written for. Pure over the acts it is given, so a test can feed
 * it fixtures; the page passes the real ones.
 */

import type { Act, Cause, Finding, Reference, Unit, Version } from "@murtvi/schema";
import { latinLookalikes } from "./legal/homoglyph";
import { locate, type Span } from "./legal/highlight";
import { inSpan } from "./legal/timeline";

export interface Excerpt {
  before: string;
  match: string;
  after: string;
}

/** Cut `s` to at most `n` characters at a word boundary, from the end (`tail`) or the start. */
function clip(s: string, n: number, tail: boolean): string {
  if (s.length <= n) return s;
  if (tail) {
    const cut = s.slice(s.length - n);
    const sp = cut.indexOf(" ");
    return `…${sp >= 0 && sp < n / 3 ? cut.slice(sp + 1) : cut}`;
  }
  const cut = s.slice(0, n);
  const sp = cut.lastIndexOf(" ");
  return `${sp > (n * 2) / 3 ? cut.slice(0, sp) : cut}…`;
}

/**
 * The words around `quote` in `text`, about `radius` characters each side, cut at word
 * boundaries with „…“. Without the quote in the text: the text's start, as one `before`.
 */
export function excerptAround(text: string, quote: string | undefined, radius = 140, hint?: Span): Excerpt {
  const clean = latinLookalikes(text).replace(/\s+/g, " ").trim();
  const q = quote ? latinLookalikes(quote) : "";
  const span = q ? locate(clean, q, hint && clean.slice(hint.start, hint.end) === q ? hint : undefined) : null;
  if (!span) return { before: clip(clean, radius * 2, false), match: "", after: "" };
  return {
    before: clip(clean.slice(0, span.start), radius, true),
    match: clean.slice(span.start, span.end),
    after: clip(clean.slice(span.end), radius, false),
  };
}

/** The unit whose version on `day` carries `lineage` (where a renumbered text sits that day). */
export function unitWithLineage(units: readonly Pick<Unit, "slug" | "label" | "versions">[], lineage: number, day: string) {
  return units.find((u) => u.versions.some((v) => v.lineage === lineage && inSpan(v.span, day) && v.status === "live"));
}

/** The unit at `slug` or, when there is none, its nearest ancestor. */
function nearest<U extends { slug: string }>(units: readonly U[], slug: string): U | undefined {
  const bySlug = new Map(units.map((u) => [u.slug, u]));
  const parts = slug.split("/");
  while (parts.length) {
    const u = bySlug.get(parts.join("/"));
    if (u) return u;
    parts.pop();
  }
  return undefined;
}

/** A provision's text on the day: its own, or its parts' (one line each) when it has none. */
export function textOn(units: readonly Unit[], unit: Unit, day: string): string | undefined {
  const own = unit.versions.find((v) => inSpan(v.span, day))?.text;
  if (own) return own;
  const parts = units
    .filter((u) => u.parent === unit.slug)
    .map((c) => {
      const t = c.versions.find((v) => inSpan(v.span, day))?.text;
      return t ? `${c.label}. ${t}` : undefined;
    })
    .filter(Boolean);
  return parts.length ? parts.join(" ") : undefined;
}

/**
 * The cited provision on the day: `live` (with its text), `repealed`, `voided` or `pending`
 * (with the day it changed, the cause and the last text it had), or `never` (no version of the
 * act ever had it).
 */
export type TargetState = Version["status"] | "never";

export interface ProblemView {
  citing: { label: string; href: string; excerpt?: Excerpt };
  target: {
    label: string;
    href?: string;
    state: TargetState;
    /** On the day when live; else the last text it had. */
    text?: string;
    /** When it stopped (or will start) being in force. */
    since?: string;
    cause?: Cause;
  };
  /** After a renumbering: where the text the legislator meant sits on the day. */
  intended?: { label: string; href: string; text?: string };
}

const unitHref = (act: string, slug: string) => `/akt/${act}/${slug}`;

/** Drop the act from a label when it is the act of the page („чл. 37, ал. 5 от ППЗПП (2019)“ → „чл. 37, ал. 5“). */
export function shortLabel(label: string, actShort: string): string {
  const tail = ` от ${actShort}`;
  return label.endsWith(tail) ? label.slice(0, -tail.length) : label;
}

export function problemView(
  f: Pick<Finding, "src" | "tgt" | "kind" | "asOf">,
  ref: Pick<Reference, "quote" | "start" | "end" | "intended"> | undefined,
  srcAct: Pick<Act, "units"> | undefined,
  tgtAct: Pick<Act, "units"> | undefined,
  day: string = f.asOf,
): ProblemView {
  const srcUnit = srcAct?.units.find((u) => u.slug === f.src.slug);
  const srcText = srcUnit && srcAct ? textOn(srcAct.units, srcUnit, day) : undefined;
  const hint = ref?.start !== undefined && ref.end !== undefined ? { start: ref.start, end: ref.end } : undefined;
  const citing = {
    label: f.src.label,
    href: unitHref(f.src.act, f.src.slug),
    ...(srcText ? { excerpt: excerptAround(srcText, ref?.quote, 140, hint) } : {}),
  };

  const tgtUnit = tgtAct?.units.find((u) => u.slug === f.tgt.slug);
  let target: ProblemView["target"];
  if (!tgtUnit) {
    // the act never had it; link the nearest provision that exists, so the reader can look
    const near = tgtAct ? nearest(tgtAct.units, f.tgt.slug) : undefined;
    target = { label: f.tgt.label, state: "never", ...(near && near.slug !== f.tgt.slug ? { href: unitHref(f.tgt.act, near.slug) } : {}) };
  } else {
    const v = tgtUnit.versions.find((x) => inSpan(x.span, day));
    const lastText = [...tgtUnit.versions].reverse().find((x) => x.text && x.span.from <= day)?.text;
    const text = v?.text ?? (tgtAct ? textOn(tgtAct.units, tgtUnit, day) : undefined) ?? lastText;
    target = {
      label: f.tgt.label,
      href: unitHref(f.tgt.act, f.tgt.slug),
      state: v?.status ?? "never",
      ...(text ? { text } : {}),
      ...(v && v.status !== "live" ? { since: v.span.from, cause: v.cause } : {}),
    };
  }

  let intended: ProblemView["intended"];
  if (f.kind === "misdirected" && ref?.intended !== undefined && tgtAct) {
    const u = unitWithLineage(tgtAct.units, ref.intended, day);
    if (u && u.slug !== f.tgt.slug) {
      const full = tgtAct.units.find((x) => x.slug === u.slug);
      const text = full ? textOn(tgtAct.units, full, day) : undefined;
      const at = f.tgt.label.lastIndexOf(" от ");
      intended = { label: at >= 0 ? `${u.label}${f.tgt.label.slice(at)}` : u.label, href: unitHref(f.tgt.act, u.slug), ...(text ? { text } : {}) };
    }
  }
  return { citing, target, ...(intended ? { intended } : {}) };
}

/** Problems from one provision, of one kind and tier, into one act: one row on the act page. */
export interface ProblemGroup<F> {
  key: string;
  first: F;
  items: F[];
}

/**
 * Group an act's problems for its list: one row per citing provision, kind, tier and cited act
 * (ППЗПП чл. 55, ал. 2, т. 4 cites 43 points of ЗОНПИ: one row, not 43). Order kept.
 */
export function groupProblems<F extends Pick<Finding, "src" | "tgt" | "kind" | "tier">>(findings: readonly F[]): ProblemGroup<F>[] {
  const groups = new Map<string, ProblemGroup<F>>();
  for (const f of findings) {
    const key = `${f.src.act}/${f.src.slug}|${f.kind}|${f.tier}|${f.tgt.act}`;
    const g = groups.get(key);
    if (g) g.items.push(f);
    else groups.set(key, { key, first: f, items: [f] });
  }
  return [...groups.values()];
}
