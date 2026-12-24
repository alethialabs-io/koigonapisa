// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, Unit } from "@murtvi/schema";
import { splitRuns } from "@/lib/legal/highlight";
import { referenceLiveAt, referenceStateAt, versionAt } from "@/lib/legal/timeline";
import { targetHrefs, targetsFor } from "@/lib/view";

/**
 * The reader's article body as one HTML string (#42). Rendered as React elements, the ~3,000
 * paragraphs of a code were serialized twice (HTML and the RSC payload, 1.68 MB of 2.89 MB for
 * ГПК) and hydrated node by node. As a string they go into the payload once, compactly, and
 * React hydrates a single element. The markup and classes are the ones the JSX produced.
 */

// Attributes are single-quoted: a `"` in the payload is escaped twice over (JSON inside a JS
// string), a `'` not at all.
const ESC: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;" };
export const esc = (s: string) => s.replace(/[&<>']/g, (c) => ESC[c]!);

const STRUCTURE = new Set(["part", "division", "chapter", "section"]);
const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

export interface ReaderLabels {
  repealed: string;
  voided: string;
  /** The status word for a reference state, as in `status.*`. */
  state: (state: string) => string;
}

/** A unit the reader shows on `day`, in document order. */
export interface Shown {
  unit: Unit;
  structure: boolean;
}

export function shownUnits(act: Act, day: string): Shown[] {
  const out: Shown[] = [];
  for (const u of act.units) {
    if (u.path.length === 0) continue;
    const v = versionAt(u, day);
    const structure = STRUCTURE.has(u.path.at(-1)!.t);
    if (structure ? !v && !u.heading : !v || v.status === "pending") continue;
    out.push({ unit: u, structure });
  }
  return out;
}

/** One page of a long act: shown units [start, end), named by its first heading and articles. */
export interface ReaderPage {
  start: number;
  end: number;
  heading?: string;
  first?: string;
  last?: string;
}

/** Provisions per page; an act at most 1.5 times this is one page. */
export const PAGE_UNITS = 600;

const zoneOf = (u: Unit) => (u.path[0] && ZONES.has(u.path[0].t) ? u.path[0].t : "");
const ZONES = new Set(["dr", "pr", "zr", "pzr", "pdr", "dzr"]);
const articleLabel = (u: Unit) => u.path.find((s) => s.t === "art" || s.t === "sec") && u.label.split(", ")[0];

/**
 * Split a long act into pages of about `limit` shown units, breaking only before a heading
 * (част, раздел, глава) or where the supplementary provisions begin, so a page never starts
 * inside an article. A short act is one page.
 */
export function readerPages(shown: Shown[], limit = PAGE_UNITS): ReaderPage[] {
  const cuts = [0];
  if (shown.length > limit * 1.5) {
    let since = 0;
    for (let i = 1; i < shown.length; i++) {
      const u = shown[i]!.unit;
      const breakable = shown[i]!.structure || zoneOf(u) !== zoneOf(shown[i - 1]!.unit);
      if (breakable && i - since >= limit && shown.length - i >= limit / 3) {
        cuts.push(i);
        since = i;
      }
    }
  }
  return cuts.map((start, k) => {
    const end = cuts[k + 1] ?? shown.length;
    const slice = shown.slice(start, end);
    const h = slice.find((x) => x.structure)?.unit;
    const arts = slice.map((x) => articleLabel(x.unit)).filter((x): x is string => Boolean(x));
    return {
      start,
      end,
      ...(h ? { heading: [h.label, h.heading].filter(Boolean).join(" ") } : {}),
      ...(arts.length ? { first: arts[0], last: arts.at(-1) } : {}),
    };
  });
}

export function readerHtml(
  act: Act,
  { day, prefix, slug, labels, units }: { day: string; prefix: string; slug: string; labels: ReaderLabels; units?: Shown[] },
  asOf: string,
): string {
  const dayQuery = day === asOf ? "" : `?den=${day}`;
  const base = `${prefix}/akt/${slug}`;
  const refsBySrc = new Map<string, typeof act.references>();
  for (const r of act.references) {
    if (!referenceLiveAt(r, day)) continue;
    const list = refsBySrc.get(r.src.slug) ?? [];
    list.push(r);
    refsBySrc.set(r.src.slug, list);
  }
  const targets = targetsFor(act.findings);
  const hrefs = targetHrefs(act.references);
  const depthOf = (u: Unit) => u.path.filter((s) => !STRUCTURE.has(s.t)).length - 1;
  // an annex that is a table: a cell (`pril/t-5/kol-6`) is labelled by its column's name, the
  // column's own unit (`pril/kol-6`), and keeps its lines (paragraphs, values of sub-rows)
  const bySlug = new Map(act.units.map((u) => [u.slug, u]));
  const columnName = (u: Unit): string | undefined => {
    const last = u.path.at(-1)!;
    if (last.t !== "col" || u.path.length < 3) return undefined;
    const col = bySlug.get(`${u.slug.split("/")[0]}/kol-${u.slug.split("/").at(-1)!.slice(4)}`);
    return col ? (versionAt(col, day)?.text ?? undefined) : undefined;
  };

  const out: string[] = [];
  for (const { unit: u, structure } of units ?? shownUnits(act, day)) {
    const v = versionAt(u, day);
    const kind = u.path.at(-1)!.t;
    const id = esc(u.slug);
    if (structure) {
      out.push(`<h2 id='${id}' class='rd-h'><span>${esc(u.label)}</span>${esc(u.heading ?? "")}</h2>`);
      continue;
    }
    if (!v) continue;
    const depth = Math.min(4, Math.max(0, depthOf(u)));
    const isArticle = kind === "art" || kind === "sec";
    const cls = `rd-u${isArticle ? " rd-a" : ""}${depth ? ` rd-${depth}` : ""}`;
    const colName = columnName(u);
    const title = colName ? ` title='${esc(colName)}'` : "";
    const label = `<a href='${esc(`${base}/${u.slug}${dayQuery}`)}'${title}>${esc(u.label.split(", ").at(-1)!)}</a>`;
    const txt = kind === "col" ? (s: string) => esc(s).replace(/\n/g, "<br>") : esc;
    if (v.status === "repealed" || v.status === "voided") {
      const word = v.status === "repealed" ? labels.repealed : labels.voided;
      out.push(`<p id='${id}' class='${cls} rd-x'>${label} (${esc(word)})</p>`);
      continue;
    }
    const refs = refsBySrc.get(u.slug) ?? [];
    const runs = splitRuns(
      v.text ?? "",
      refs.map((r) => ({
        quote: r.quote,
        hint: r.start !== undefined && r.end !== undefined ? { start: r.start, end: r.end } : undefined,
        mark: { ref: r, ...referenceStateAt(r, act.findings, targets[key(r.tgt)], day) },
      })),
    );
    let body = label;
    if (u.heading && isArticle) body += `<b>${esc(u.heading)}</b>`;
    if (v.text) body += " ";
    for (const run of runs) {
      if (!run.mark) {
        body += txt(run.text);
        continue;
      }
      const { ref, state, finding } = run.mark;
      const target = hrefs[key(ref.tgt)];
      const href = finding ? `${prefix}/nahodka/${finding.id}` : target ? `${prefix}${target}${dayQuery}` : undefined;
      const attrs = `class='mc-ref mc-ref--${state}' title='${esc(`${ref.tgt.label} — ${labels.state(state)}`)}'`;
      body += href ? `<a href='${esc(href)}' ${attrs}>${txt(run.text)}</a>` : `<span ${attrs}>${txt(run.text)}</span>`;
    }
    out.push(`<p id='${id}' class='${cls}'>${body}</p>`);
  }
  return out.join("");
}

/** Where a provision sits in the reader on `day`: its page (1 when the act is one page) and anchor. */
const layouts = new WeakMap<Act, Map<string, { shown: Shown[]; pages: ReaderPage[] }>>();

export function readerHrefOf(act: Act, day: string, slug: string): string {
  // Thousands of provision pages ask about the same act and day while prerendering.
  let byDay = layouts.get(act);
  if (!byDay) layouts.set(act, (byDay = new Map()));
  let layout = byDay.get(day);
  if (!layout) {
    const shown = shownUnits(act, day);
    byDay.set(day, (layout = { shown, pages: readerPages(shown) }));
  }
  const { shown, pages } = layout;
  let at = shown.findIndex((x) => x.unit.slug === slug);
  // not shown on its own (pending): its nearest shown ancestor
  for (let s = slug; at < 0 && s.includes("/"); ) {
    s = s.slice(0, s.lastIndexOf("/"));
    at = shown.findIndex((x) => x.unit.slug === s);
  }
  const n = at < 0 ? 1 : pages.findIndex((p) => at >= p.start && at < p.end) + 1;
  const anchor = at < 0 ? "" : `#${shown[at]!.unit.slug}`;
  return `/akt/${act.summary.slug}/tekst${n > 1 ? `?chast=${n}` : ""}${anchor}`;
}
