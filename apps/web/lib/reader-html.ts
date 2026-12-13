// SPDX-FileCopyrightText: 2026 Alethia Labs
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

export function readerHtml(
  act: Act,
  { day, prefix, slug, labels }: { day: string; prefix: string; slug: string; labels: ReaderLabels },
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

  const out: string[] = [];
  for (const u of act.units) {
    if (u.path.length === 0) continue;
    const v = versionAt(u, day);
    const kind = u.path.at(-1)!.t;
    const id = esc(u.slug);
    if (STRUCTURE.has(kind)) {
      if (!v && !u.heading) continue;
      out.push(`<h2 id='${id}' class='rd-h'><span>${esc(u.label)}</span>${esc(u.heading ?? "")}</h2>`);
      continue;
    }
    if (!v || v.status === "pending") continue;
    const depth = Math.min(4, Math.max(0, depthOf(u)));
    const isArticle = kind === "art" || kind === "sec";
    const cls = `rd-u${isArticle ? " rd-a" : ""}${depth ? ` rd-${depth}` : ""}`;
    const label = `<a href='${esc(`${base}/${u.slug}${dayQuery}`)}'>${esc(u.label.split(", ").at(-1)!)}</a>`;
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
        body += esc(run.text);
        continue;
      }
      const { ref, state, finding } = run.mark;
      const target = hrefs[key(ref.tgt)];
      const href = finding ? `${prefix}/nahodka/${finding.id}` : target ? `${prefix}${target}${dayQuery}` : undefined;
      const attrs = `class='mc-ref mc-ref--${state}' title='${esc(`${ref.tgt.label} — ${labels.state(state)}`)}'`;
      body += href ? `<a href='${esc(href)}' ${attrs}>${esc(run.text)}</a>` : `<span ${attrs}>${esc(run.text)}</span>`;
    }
    out.push(`<p id='${id}' class='${cls}'>${body}</p>`);
  }
  return out.join("");
}
