// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Full-text search over every version of every provision (#43). Bulgarian words are reduced
 * with a light suffix-stripping stemmer in the manner of Savoy's light stemmer for Bulgarian
 * (articles, plurals, final vowels), so „договорите“, „договора“ and „договор“ meet. A query that
 * reads as a citation („чл. 45 ЗЗД“) jumps straight to the provision.
 *
 * The index is built once per dataset: in memory here (tests, small datasets), or on disk by
 * lib/search-disk.ts for the site. Pure apart from the in-memory cache.
 */

import type { Act, Unit } from "@murtvi/schema";
import { parseCitation, type ActName } from "./legal/citation";
import { pathLabel, pathSlug, samePath } from "./legal/path";
import { latinLookalikes } from "./legal/homoglyph";
import { versionAt } from "./legal/timeline";

/** Light Bulgarian stemmer: strips the definite article, plural endings and a final vowel. */
export function stem(word: string): string {
  let w = word.toLowerCase().replace(/ѝ/g, "и");
  if (w.length < 4 || !/^[а-я]+$/u.test(w)) return w;
  const ends = (s: string) => w.endsWith(s);
  const cut = (n: number) => (w = w.slice(0, -n));
  // Definite article.
  if (w.length > 6 && ends("ият")) cut(3);
  else if (w.length > 5 && (ends("то") || ends("те") || ends("та"))) cut(2);
  else if (w.length > 4 && (ends("ът") || ends("ят"))) cut(2);
  // Plural.
  if (w.length > 6 && (ends("овци") || ends("евци"))) cut(3);
  else if (w.length > 6 && (ends("ове") || ends("еве"))) cut(3);
  else if (w.length > 5 && ends("ища")) cut(3);
  else if (w.length > 4 && (ends("ци") || ends("зи"))) w = w.slice(0, -2) + (ends("ци") ? "к" : "г");
  else if (w.length > 4 && (ends("и") || ends("е"))) cut(1);
  // Final vowel and the mobile ъ / е („договор“ ~ „договорът“ handled above).
  if (w.length > 3 && /[аяо]$/u.test(w)) cut(1);
  if (w.length > 4 && ends("ен")) w = w.slice(0, -2) + "н";
  if (w.length > 5 && w[w.length - 2] === "ъ") w = w.slice(0, -2) + w[w.length - 1];
  return w;
}

const WORD = /[\p{L}\d]+/gu;

export function terms(text: string): string[] {
  return (text.match(WORD) ?? []).filter((t) => t.length > 1 || /\d/.test(t)).map(stem);
}

/** Function words a query may contain but should not be required to match. */
const STOP = new Set(
  "и или на за в във с със от до по при към като че се да не е са съм сме сте ако след преди без между чрез този тази тези това той тя то те му им ги го ѝ си ли нито но а когато който която които което кой коя кое".split(" "),
);

/** The content terms of a query, stemmed, without function words. */
export function queryTerms(q: string): string[] {
  const words = (q.match(WORD) ?? []).filter((w) => !STOP.has(w.toLowerCase()));
  return [...new Set(words.filter((t) => t.length > 1 || /\d/.test(t)).map(stem))];
}

/** One provision as the index keeps it: what a hit shows, and every text it ever had. */
export interface SearchDoc {
  act: string;
  short: string;
  slug: string;
  label: string;
  heading?: string;
  /** Text in force on the dataset's date, if any. */
  current?: string;
  /** Every distinct text the provision ever had. */
  texts: string[];
}

/**
 * What {@link search} reads: postings per stemmed term (doc id → weight, ids ascending), the
 * documents, the covered acts and, for a citation jump, an act's units. Built in memory by
 * {@link searchIndex}, or read from disk by lib/search-disk.ts so the texts stay out of memory.
 */
export interface SearchIndex {
  /** Number of documents. */
  size: number;
  postings(term: string): Map<number, number> | undefined;
  doc(id: number): SearchDoc;
  acts: ActName[];
  units(act: string): Pick<Unit, "slug" | "label" | "path">[] | undefined;
}

/** A provision's document and its term weights (heading words count three times). */
export function searchDoc(a: Pick<Act, "summary">, u: Unit, asOf: string): { doc: SearchDoc; weights: Map<string, number> } {
  const texts = [...new Set(u.versions.map((v) => v.text).filter((t): t is string => !!t).map(latinLookalikes))];
  const now = versionAt(u, asOf)?.text;
  const current = now ? latinLookalikes(now) : undefined;
  const doc: SearchDoc = { act: a.summary.slug, short: a.summary.short, slug: u.slug, label: u.label, ...(u.heading ? { heading: u.heading } : {}), ...(current ? { current } : {}), texts };
  const weights = new Map<string, number>();
  for (const t of terms(texts.join(" "))) weights.set(t, (weights.get(t) ?? 0) + 1);
  for (const t of terms(u.heading ?? "")) weights.set(t, (weights.get(t) ?? 0) + 3);
  return { doc, weights };
}

/** Whether a unit is a document of the index (the act's root is not). */
export const searchable = (u: Pick<Unit, "path">) => u.path.length > 0;

let cached: { key: object; index: SearchIndex } | undefined;

/** Build (or reuse) an in-memory index for a dataset; `key` identifies the dataset (its acts array). */
export function searchIndex(acts: Act[], asOf: string): SearchIndex {
  if (cached && cached.key === acts) return cached.index;
  const docs: SearchDoc[] = [];
  const postings = new Map<string, Map<number, number>>();
  for (const a of acts) {
    for (const u of a.units) {
      if (!searchable(u)) continue;
      const id = docs.length;
      const { doc, weights } = searchDoc(a, u, asOf);
      docs.push(doc);
      for (const [t, w] of weights) {
        let p = postings.get(t);
        if (!p) postings.set(t, (p = new Map()));
        p.set(id, w);
      }
    }
  }
  const index: SearchIndex = {
    size: docs.length,
    postings: (t) => postings.get(t),
    doc: (id) => docs[id]!,
    acts: acts.map((a) => ({ slug: a.summary.slug, short: a.summary.short, title: a.summary.title })),
    units: (slug) => acts.find((a) => a.summary.slug === slug)?.units,
  };
  cached = { key: acts, index };
  return index;
}

export interface SearchHit {
  act: string;
  short: string;
  slug: string;
  label: string;
  heading?: string;
  /** A window of text around the first match, from the text in force when it matches. */
  snippet: string;
  /** True when the words occur only in an earlier (or later) version, not the current one. */
  historic: boolean;
  score: number;
}

export interface SearchResult {
  query: string;
  /** Set when the query reads as a citation of a covered act. */
  jump?: { act: string; slug: string; label: string };
  hits: SearchHit[];
  total: number;
  /** True when no provision has every word and the hits are the closest matches. */
  partial?: boolean;
}

function snippet(text: string, qterms: Set<string>, width = 220): string {
  let at = -1;
  for (const m of text.matchAll(WORD)) {
    if (qterms.has(stem(m[0]))) {
      at = m.index!;
      break;
    }
  }
  if (at < 0) return text.slice(0, width);
  const start = Math.max(0, at - 70);
  const s = text.slice(start, start + width);
  return `${start > 0 ? "…" : ""}${s}${start + width < text.length ? "…" : ""}`;
}

/** Search; every query term must match (AND). Results ranked by summed term weight × idf. */
export function search(index: SearchIndex, query: string, limit = 20, offset = 0): SearchResult {
  const q = query.trim().slice(0, 200);
  const out: SearchResult = { query: q, hits: [], total: 0 };
  if (!q) return out;

  const cited = parseCitation(q, index.acts);
  if (cited?.act) {
    const short = index.acts.find((a) => a.slug === cited.act)?.short ?? cited.act.toUpperCase();
    const unit = index.units(cited.act)?.find((u) => u.path.length > 0 && samePath(u.path, cited.path));
    out.jump = unit
      ? { act: cited.act, slug: unit.slug, label: `${unit.label} от ${short}` }
      : { act: cited.act, slug: pathSlug(cited.path), label: pathLabel(cited.path, short) };
  }

  // A citation is answered by the jump; its numbers would only match noise in the text.
  if (cited?.act) return out;
  const qterms = queryTerms(q);
  if (qterms.length === 0) return out;
  const n = index.size;
  const lists = qterms.map((t) => index.postings(t)).filter((l): l is Map<number, number> => !!l);
  const idf = (l: Map<number, number>) => Math.log(1 + n / l.size);
  let scores: [number, number][] = [];
  if (lists.length === qterms.length) {
    // Every term must match.
    const sorted = lists.slice().sort((a, b) => a.size - b.size);
    for (const [id] of sorted[0]!) {
      let score = 0;
      let ok = true;
      for (const l of sorted) {
        const w = l.get(id);
        if (w === undefined) {
          ok = false;
          break;
        }
        score += w * idf(l);
      }
      if (ok) scores.push([id, score]);
    }
  }
  if (scores.length === 0 && qterms.length > 1 && lists.length > 0) {
    // Nothing has every word: rank by how many words match, then by weight.
    out.partial = true;
    const acc = new Map<number, number>();
    for (const l of lists) for (const [id, w] of l) acc.set(id, (acc.get(id) ?? 0) + 1000 + w * idf(l));
    const need = Math.min(lists.length, Math.max(1, Math.ceil(qterms.length / 2)));
    scores = [...acc].filter(([, sc]) => Math.floor(sc / 1000) >= need);
  }
  scores.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  out.total = scores.length;
  const set = new Set(qterms);
  for (const [id, score] of scores.slice(offset, offset + limit)) {
    const d = index.doc(id);
    const curTerms = new Set(terms(`${d.current ?? ""} ${d.heading ?? ""}`));
    const inCurrent = !!d.current && qterms.some((t) => curTerms.has(t)) && (out.partial || qterms.every((t) => curTerms.has(t)));
    const text = inCurrent ? d.current! : (d.texts.find((x) => terms(x).some((t) => set.has(t))) ?? d.current ?? "");
    out.hits.push({ act: d.act, short: d.short, slug: d.slug, label: d.label, ...(d.heading ? { heading: d.heading } : {}), snippet: snippet(text, set), historic: !inCurrent, score: Math.round(score * 100) / 100 });
  }
  return out;
}
