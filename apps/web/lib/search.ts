// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Full-text search over every version of every provision (#43, docs/SEARCH.md). Bulgarian words
 * are reduced with a light suffix-stripping stemmer in the manner of Savoy's light stemmer for
 * Bulgarian (articles, plurals, final vowels), so „договорите“, „договора“ и „договор“ meet.
 * Ranking is BM25 over stemmed terms; each word typed may also match by prefix (as you type), by
 * its transliteration („dogovor“) and, when nothing matches it exactly, with one or two typos.
 * The top of the list is re-ranked on the text itself: the words in force today and next to each
 * other first. A query that reads as a citation („чл. 45 ЗЗД“, „189з здвп“) jumps to the provision.
 *
 * The index is built once per dataset: in memory here (tests, small datasets), or on disk by
 * lib/search-disk.ts for the site. Pure apart from the caches.
 */

import type { Act, Unit } from "@murtvi/schema";
import type { ActEntry } from "./search-acts";
import { pathLabel, pathSlug, type Seg } from "./legal/path";
import { latinLookalikes } from "./legal/homoglyph";
import { versionAt } from "./legal/timeline";
import { Lru } from "./lru";
import { parseLooseCitation } from "./search-cite";
import { editDistance, fold, hasLatin, stem, toCyrillic, typoBudget } from "./search-text";

export { stem };

const WORD = /[\p{L}\d]+/gu;

export function terms(text: string): string[] {
  return (fold(text).match(WORD) ?? []).filter((t) => t.length > 1 || /\d/.test(t)).map(stem);
}

/** Function words, and the words of a citation („чл.“, „ал.“), a query may contain but should not be required to match. */
const STOP = new Set(
  "и или на за в във с със от до по при към като че се да не е са съм сме сте ако след преди без между чрез този тази тези това той тя то те му им ги го ѝ си ли нито но а когато който която които което кой коя кое чл член ал алинея т точка б буква пар параграф".split(" "),
);

/** The content words of a query, folded, without function words (in order, once each). */
function queryWords(q: string): string[] {
  const words = (fold(q).match(WORD) ?? []).filter((w) => !STOP.has(w) && (w.length > 1 || /\d/.test(w)));
  return [...new Set(words)];
}

/** The content terms of a query, stemmed, without function words. */
export function queryTerms(q: string): string[] {
  return [...new Set(queryWords(q).map(stem))];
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

/** A term's postings: document ids ascending, and the term's weight in each. */
export interface Postings {
  ids: Uint32Array;
  tf: Uint32Array;
}

/** An act's searchable units in document order: ids `first`, `first + 1`, … */
export interface ActUnits {
  first: number;
  /** `[slug, label, heading?]` per unit. */
  list: [string, string, string?][];
}

/**
 * What {@link search} reads. Built in memory by {@link searchIndex}, or read from disk by
 * lib/search-disk.ts so the texts and postings stay out of memory.
 */
export interface SearchIndex {
  /** Number of documents. */
  size: number;
  /** Mean document length in terms (BM25). */
  avgLength: number;
  /** A document's length in terms. */
  length(id: number): number;
  postings(term: string): Postings | undefined;
  /** In how many documents a term occurs (0 when it does not): no disk read. */
  df(term: string): number;
  /** Every term, sorted (prefix and typo lookups). */
  vocabulary(): readonly string[];
  /** The commonest written forms of a term (up to three, commonest first), for „did you mean“; empty when there is no such term. */
  forms(term: string): string[];
  doc(id: number): SearchDoc;
  acts: ActEntry[];
  units(act: string): ActUnits | undefined;
}

/** A provision's document and its term weights (heading words count three times). */
export function searchDoc(a: Pick<Act, "summary">, u: Unit, asOf: string): { doc: SearchDoc; weights: Map<string, number>; surfaces: Map<string, Set<string>> } {
  const texts = [...new Set(u.versions.map((v) => v.text).filter((t): t is string => !!t).map(latinLookalikes))];
  const now = versionAt(u, asOf)?.text;
  const current = now ? latinLookalikes(now) : undefined;
  const doc: SearchDoc = { act: a.summary.slug, short: a.summary.short, slug: u.slug, label: u.label, ...(u.heading ? { heading: u.heading } : {}), ...(current ? { current } : {}), texts };
  const weights = new Map<string, number>();
  // The written forms of each term (one count per document for „did you mean“).
  const surfaces = new Map<string, Set<string>>();
  const add = (text: string, w: number) => {
    for (const word of fold(text).match(WORD) ?? []) {
      if (word.length < 2 && !/\d/.test(word)) continue;
      const t = stem(word);
      weights.set(t, (weights.get(t) ?? 0) + w);
      const s = surfaces.get(t);
      if (s) s.add(word);
      else surfaces.set(t, new Set([word]));
    }
  };
  add(texts.join(" "), 1);
  add(u.heading ?? "", 3);
  return { doc, weights, surfaces };
}

/** Whether a unit is a document of the index (the act's root is not). */
export const searchable = (u: Pick<Unit, "path">) => u.path.length > 0;

/** Sum of a document's weights: its length for BM25. */
export const docLength = (weights: Map<string, number>) => {
  let n = 0;
  for (const w of weights.values()) n += w;
  return n;
};

/** Count, per term, the documents each written form occurs in. */
export function countForms(counts: Map<string, Map<string, number>>, term: string, forms: Iterable<string>): void {
  let c = counts.get(term);
  if (!c) counts.set(term, (c = new Map()));
  // The first few forms met are enough to know the common one; more would only cost memory.
  for (const f of forms) if (c.has(f) || c.size < 4) c.set(f, (c.get(f) ?? 0) + 1);
}

/** The commonest written forms of each term (up to three, shorter first on a tie), space-separated. */
export function commonestForms(counts: Map<string, Map<string, number>>): Map<string, string> {
  const out = new Map<string, string>();
  for (const [t, c] of counts)
    out.set(
      t,
      [...c]
        .sort((x, y) => y[1] - x[1] || x[0].length - y[0].length)
        .slice(0, 3)
        .map(([f]) => f)
        .join(" "),
    );
  return out;
}

let cached: { key: object; index: SearchIndex } | undefined;

/** Build (or reuse) an in-memory index for a dataset; `key` identifies the dataset (its acts array). */
export function searchIndex(acts: Act[], asOf: string): SearchIndex {
  if (cached && cached.key === acts) return cached.index;
  const docs: SearchDoc[] = [];
  const lengths: number[] = [];
  const postings = new Map<string, [number[], number[]]>();
  const formCounts = new Map<string, Map<string, number>>();
  const units = new Map<string, ActUnits>();
  for (const a of acts) {
    const mine: ActUnits = { first: docs.length, list: [] };
    units.set(a.summary.slug, mine);
    for (const u of a.units) {
      if (!searchable(u)) continue;
      const id = docs.length;
      const { doc, weights, surfaces: s } = searchDoc(a, u, asOf);
      docs.push(doc);
      mine.list.push(u.heading ? [u.slug, u.label, u.heading] : [u.slug, u.label]);
      lengths.push(docLength(weights));
      for (const [t, w] of weights) {
        let p = postings.get(t);
        if (!p) postings.set(t, (p = [[], []]));
        p[0].push(id);
        p[1].push(w);
      }
      for (const [t, forms] of s) countForms(formCounts, t, forms);
    }
  }
  const surfaces = commonestForms(formCounts);
  const typed = new Map<string, Postings>([...postings].map(([t, [ids, tf]]) => [t, { ids: Uint32Array.from(ids), tf: Uint32Array.from(tf) }]));
  let vocab: string[] | undefined;
  const total = lengths.reduce((s, n) => s + n, 0);
  const index: SearchIndex = {
    size: docs.length,
    avgLength: docs.length ? total / docs.length : 1,
    length: (id) => lengths[id]!,
    postings: (t) => typed.get(t),
    df: (t) => typed.get(t)?.ids.length ?? 0,
    vocabulary: () => (vocab ??= [...typed.keys()].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))),
    forms: (t) => (typed.has(t) ? (surfaces.get(t) ?? t).split(" ") : []),
    doc: (id) => docs[id]!,
    acts: acts.map((a) => ({ slug: a.summary.slug, short: a.summary.short, title: a.summary.title, ...(a.summary.curation === "automatic" ? { automatic: true } : {}) })),
    units: (slug) => units.get(slug),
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
  /** A window of text around the matches, from the text in force when it matches. */
  snippet: string;
  /** `[start, end)` offsets of the matched words in {@link snippet}. */
  marks: [number, number][];
  /** True when the words occur only in an earlier (or later) version, not the current one. */
  historic: boolean;
  score: number;
}

export interface SearchJump {
  act: string;
  slug: string;
  label: string;
  heading?: string;
  /** False when the exact provision is not in the act and the jump goes to the closest one above it. */
  exact: boolean;
}

export interface SearchResult {
  query: string;
  /** The query as searched, when it was read differently (transliterated from Latin letters). */
  understood?: string;
  /** Set when the query reads as a citation of a covered act. */
  jump?: SearchJump;
  hits: SearchHit[];
  total: number;
  /** True when no provision has every word and the hits are the closest matches. */
  partial?: boolean;
  /** A spelling that would find more, when a word matched only with typos or not at all. */
  suggestion?: string;
}

export interface SearchOptions {
  /** Complete the last word as a prefix (typing in the search box). */
  prefix?: boolean;
  /** Only provisions of this act. */
  within?: string;
}

/** How a query word matched the index: each term it reached and the weight given to it. */
interface Group {
  word: string;
  terms: [string, number][];
  /** None of its terms is the word itself (stemmed): matched by prefix, transliteration or typo. */
  inexact: boolean;
  typo?: string;
}

const PREFIX_TERMS = 12;
const FUZZY_TERMS = 4;

/** The vocabulary range of terms starting with `p` (binary search). */
function prefixRange(vocab: readonly string[], p: string): [number, number] {
  let lo = 0;
  let hi = vocab.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (vocab[mid]! < p) lo = mid + 1;
    else hi = mid;
  }
  let end = lo;
  while (end < vocab.length && vocab[end]!.startsWith(p)) end++;
  return [lo, end];
}

/** Buckets of the vocabulary by first letter and by second letter, for the typo scan. */
const buckets = new WeakMap<readonly string[], Map<string, number[]>>();
function bucketsOf(vocab: readonly string[]): Map<string, number[]> {
  let b = buckets.get(vocab);
  if (!b) {
    b = new Map();
    for (let i = 0; i < vocab.length; i++) {
      const t = vocab[i]!;
      if (t.length < 3 || /\d/.test(t)) continue;
      for (const k of [`1${t[0]}`, `2${t[1]}`]) {
        let l = b.get(k);
        if (!l) b.set(k, (l = []));
        l.push(i);
      }
    }
    buckets.set(vocab, b);
  }
  return b;
}

/** Terms within the typo budget of `s`, nearest and commonest first. */
function fuzzyTerms(index: SearchIndex, s: string, cheap: boolean): [string, number][] {
  const budget = cheap ? Math.max(1, typoBudget(s.length)) : typoBudget(s.length);
  if (!budget || /\d/.test(s)) return [];
  const vocab = index.vocabulary();
  const b = bucketsOf(vocab);
  const seen = new Set<number>();
  const found: [string, number, number][] = [];
  for (const k of [`1${s[0]}`, `2${s[1]}`]) {
    for (const i of b.get(k) ?? []) {
      if (seen.has(i)) continue;
      seen.add(i);
      const t = vocab[i]!;
      if (Math.abs(t.length - s.length) > budget) continue;
      const d = editDistance(s, t, budget, cheap);
      if (d <= budget) found.push([t, d, index.df(t)]);
    }
  }
  found.sort((x, y) => x[1] - y[1] || y[2] - x[2]);
  return found.slice(0, FUZZY_TERMS).map(([t, d]) => [t, d === 0 ? 0.9 : d === 1 ? 0.6 : 0.4]);
}

/** What a typed word reaches: itself, its transliteration, its completions, its near spellings. */
function groupOf(index: SearchIndex, word: string, complete: boolean): Group {
  const out = new Map<string, number>();
  const put = (t: string, w: number) => out.set(t, Math.max(out.get(t) ?? 0, w));
  const latin = /[a-z]/.test(word) && !/[а-я]/.test(word);
  const variants: [string, boolean][] = [[word, false]];
  if (latin) variants.push([toCyrillic(word), true]);
  let exact = false;
  for (const [v] of variants) {
    const s = stem(v);
    if (index.df(s)) {
      put(s, 1);
      exact = true;
    }
  }
  const vocab = index.vocabulary();
  for (const [v] of variants) {
    if (!(complete || !exact) || v.length < 3) continue;
    const s = stem(v);
    // Completions: terms that start with what was typed or with its stem („постановлени“ →
    // „постановлени(е)“, „договорит“ → „договор“).
    const more = new Map<string, number>();
    for (const p of new Set([v, s])) {
      if (p.length < 3) continue;
      const [lo, hi] = prefixRange(vocab, p);
      for (let i = lo; i < hi && i < lo + 2000; i++) more.set(vocab[i]!, index.df(vocab[i]!));
    }
    for (const [t] of [...more].sort((x, y) => y[1] - x[1]).slice(0, PREFIX_TERMS)) put(t, t === s ? 1 : 0.8);
  }
  let typo: string | undefined;
  if (!out.size) {
    for (const [v, cheap] of variants) for (const [t, w] of fuzzyTerms(index, stem(v), cheap)) put(t, w);
    const best = [...out].sort((x, y) => y[1] - x[1] || index.df(y[0]) - index.df(x[0]))[0];
    if (best) {
      // The written form nearest to what was typed: „постановлние“ → „постановление“, not „постановления“.
      const forms = index.forms(best[0]);
      typo = forms.sort((x, y) => editDistance(word, x, 9) - editDistance(word, y, 9))[0] ?? best[0];
    }
  }
  return { word, terms: [...out], inexact: !exact, ...(typo ? { typo } : {}) };
}

const BM25_K1 = 1.2;
const BM25_B = 0.75;

/** BM25 contribution of each document of a group (its best term), weighted by how the term matched. */
function groupScores(index: SearchIndex, g: Group): Map<number, number> {
  const n = index.size;
  const avg = index.avgLength || 1;
  const out = new Map<number, number>();
  for (const [t, w] of g.terms) {
    const p = index.postings(t);
    if (!p) continue;
    const df = p.ids.length;
    const idf = Math.log(1 + (n - df + 0.5) / (df + 0.5));
    for (let i = 0; i < p.ids.length; i++) {
      const id = p.ids[i]!;
      const tf = p.tf[i]!;
      const s = (w * idf * tf * (BM25_K1 + 1)) / (tf + BM25_K1 * (1 - BM25_B + (BM25_B * index.length(id)) / avg));
      if (s > (out.get(id) ?? 0)) out.set(id, s);
    }
  }
  return out;
}

/** The citation jump for a query, if it reads as one: the provision, or the closest one above it. */
export function citationJump(index: SearchIndex, query: string): SearchJump | undefined {
  const cited = parseLooseCitation(query, index.acts);
  if (!cited) return undefined;
  const { act, path } = cited;
  const units = index.units(act.slug);
  if (!units) return { act: act.slug, slug: pathSlug(path), label: pathLabel(path, act.short), exact: false };
  const find = (p: Seg[]) => units.list.find(([slug]) => slug === pathSlug(p));
  let hit = find(path);
  // „§ 5 ЗППЦК“ without its zone: the § 5 the act has, if it has only one.
  if (!hit && path.some((s) => s.t === "sec" && !s.zone)) {
    const want = pathSlug(path);
    const zoned = units.list.filter(([slug]) => slug.replace(/^[a-z]+\//, "") === want);
    if (zoned.length === 1) hit = zoned[0];
  }
  let exact = !!hit;
  let p = path;
  while (!hit && p.length > 1) {
    p = p.slice(0, -1);
    hit = find(p);
    exact = false;
  }
  if (!hit) return { act: act.slug, slug: pathSlug(path), label: pathLabel(path, act.short), exact: false };
  const [slug, label, heading] = hit;
  return { act: act.slug, slug, label: `${label} от ${act.short}`, ...(heading ? { heading } : {}), exact };
}

/** Matched words of `text`: offsets of every word whose stem is one of `want`. */
function marksIn(text: string, want: Set<string>): [number, number][] {
  const out: [number, number][] = [];
  for (const m of text.matchAll(WORD)) {
    const w = fold(m[0]);
    if (want.has(stem(w))) out.push([m.index!, m.index! + m[0].length]);
  }
  return out;
}

/** A window of `text` with the most matched words in it, and their offsets inside the window. */
export function snippetOf(text: string, want: Set<string>, width = 240): { snippet: string; marks: [number, number][] } {
  const all = marksIn(text, want);
  if (!all.length) {
    const s = text.slice(0, width);
    return { snippet: s + (text.length > width ? "…" : ""), marks: [] };
  }
  let best = 0;
  let bestCount = 0;
  for (let i = 0, j = 0; i < all.length; i++) {
    while (j < all.length && all[j]![1] - all[i]![0] <= width - 80) j++;
    if (j - i > bestCount) {
      bestCount = j - i;
      best = i;
    }
  }
  let start = Math.max(0, all[best]![0] - 70);
  if (start > 0) {
    const sp = text.lastIndexOf(" ", start);
    if (sp >= 0 && all[best]![0] - sp < 100) start = sp + 1;
  }
  let end = Math.min(text.length, start + width);
  if (end < text.length) {
    const sp = text.lastIndexOf(" ", end);
    if (sp > all[best]![1]) end = sp;
  }
  const lead = start > 0 ? "…" : "";
  const marks = all.filter(([a, b]) => a >= start && b <= end).map(([a, b]) => [a - start + lead.length, b - start + lead.length] as [number, number]);
  return { snippet: `${lead}${text.slice(start, end)}${end < text.length ? "…" : ""}`, marks };
}

/** Whether the stems of `words` occur next to each other, in order, in `text`. */
function adjacent(text: string, stems: string[]): boolean {
  if (stems.length < 2) return false;
  const seq = terms(text);
  outer: for (let i = 0; i + stems.length <= seq.length; i++) {
    for (let k = 0; k < stems.length; k++) if (seq[i + k] !== stems[k]) continue outer;
    return true;
  }
  return false;
}

const RERANK = 60;

interface Ranked {
  q: string;
  understood?: string;
  jump?: SearchJump;
  /** Document ids and scores, best first. */
  list: [number, number][];
  partial?: boolean;
  suggestion?: string;
  want: Set<string>;
  /** Per group, the terms it reached: a hit is current when its current text has every group. */
  groups: Set<string>[];
  /** Re-ranked hits of the top of the list, by document id. */
  head: Map<number, { text: string; historic: boolean }>;
}

const results = new WeakMap<SearchIndex, Lru<string, Ranked>>();

/** Drop the ranked lists kept for an index (benchmarks measure the uncached path). */
export function forgetResults(index: SearchIndex): void {
  results.delete(index);
}

function rank(index: SearchIndex, q: string, opts: SearchOptions): Ranked {
  const key = `${opts.prefix ? 1 : 0}\u0000${opts.within ?? ""}\u0000${q}`;
  let cache = results.get(index);
  if (!cache) results.set(index, (cache = new Lru<string, Ranked>(256)));
  const hit = cache.get(key);
  if (hit) return hit;

  const out: Ranked = { q, list: [], want: new Set(), groups: [], head: new Map() };
  const jump = opts.within ? undefined : citationJump(index, q);
  if (jump) {
    out.jump = jump;
    // A citation is answered by the jump; its numbers would only match noise in the text.
    cache.set(key, out);
    return out;
  }
  const words = queryWords(q);
  if (!words.length) return out;
  if (hasLatin(q)) {
    const cyr = toCyrillic(fold(q));
    if (cyr !== fold(q)) out.understood = cyr;
  }
  const complete = !!opts.prefix && !/\s$/.test(q);
  const groups = words.map((w, i) => groupOf(index, w, complete && i === words.length - 1));
  const live = groups.filter((g) => g.terms.length);
  out.groups = groups.map((g) => new Set(g.terms.map(([t]) => t)));
  for (const g of groups) for (const [t] of g.terms) out.want.add(t);
  if (groups.some((g) => g.typo)) {
    let sug = fold(q).replace(/\s+/g, " ").trim();
    for (const g of groups) {
      if (!g.typo) continue;
      const esc = g.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      sug = sug.replace(new RegExp(`(^|[^\\p{L}\\d])${esc}(?=$|[^\\p{L}\\d])`, "u"), `$1${g.typo}`);
    }
    out.suggestion = toCyrillic(sug);
  }

  const scored = live.map((g) => groupScores(index, g)).sort((a, b) => a.size - b.size);
  let list: [number, number][] = [];
  if (live.length === groups.length && scored.length) {
    // Every word must match.
    for (const [id, s0] of scored[0]!) {
      let s = s0;
      let ok = true;
      for (let k = 1; k < scored.length; k++) {
        const v = scored[k]!.get(id);
        if (v === undefined) {
          ok = false;
          break;
        }
        s += v;
      }
      if (ok) list.push([id, s]);
    }
  }
  if (!list.length && groups.length > 1 && scored.length) {
    // Nothing has every word: rank by how many words match, then by score.
    out.partial = true;
    const acc = new Map<number, [number, number]>();
    for (const m of scored) for (const [id, s] of m) {
      const a = acc.get(id) ?? [0, 0];
      acc.set(id, [a[0] + 1, a[1] + s]);
    }
    const need = Math.min(scored.length, Math.max(1, Math.ceil(groups.length / 2)));
    list = [...acc].filter(([, [n]]) => n >= need).map(([id, [n, s]]) => [id, n * 1000 + s]);
  }
  if (opts.within) {
    const u = index.units(opts.within);
    const [lo, hi] = u ? [u.first, u.first + u.list.length] : [0, 0];
    list = list.filter(([id]) => id >= lo && id < hi);
  }
  list.sort((a, b) => b[1] - a[1] || a[0] - b[0]);

  // Re-rank the top on the text: in force today, the words side by side.
  const stems = words.map(stem);
  const head = list.slice(0, RERANK).map(([id, s]) => {
    const d = index.doc(id);
    const cur = d.current ? new Set(terms(`${d.current} ${d.heading ?? ""}`)) : undefined;
    const has = (text: Set<string>) => out.groups.every((g) => !g.size || [...g].some((t) => text.has(t)));
    const inCurrent = !!cur && (out.partial ? out.groups.some((g) => [...g].some((t) => cur.has(t))) : has(cur));
    const text = inCurrent ? d.current! : (d.texts.find((x) => [...out.want].some((t) => new Set(terms(x)).has(t))) ?? d.current ?? d.texts[0] ?? "");
    out.head.set(id, { text, historic: !inCurrent });
    let f = inCurrent ? 1 : 0.7;
    if (adjacent(`${d.heading ?? ""} ${text}`, stems)) f *= 1.5;
    return [id, s * f] as [number, number];
  });
  head.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  out.list = [...head, ...list.slice(RERANK)];
  cache.set(key, out);
  return out;
}

/** Search; every query word must match (AND), ranked by BM25 and re-ranked on the text. */
export function search(index: SearchIndex, query: string, limit = 20, offset = 0, opts: SearchOptions = {}): SearchResult {
  const q = query.trim().slice(0, 200);
  const out: SearchResult = { query: q, hits: [], total: 0 };
  if (!q) return out;
  const r = rank(index, opts.prefix ? query.slice(0, 200).replace(/^\s+/, "") : q, opts);
  if (r.jump) out.jump = r.jump;
  if (r.understood) out.understood = r.understood;
  if (r.partial) out.partial = true;
  if (r.suggestion) out.suggestion = r.suggestion;
  out.total = r.list.length;
  for (const [id, score] of r.list.slice(offset, offset + limit)) {
    const d = index.doc(id);
    let h = r.head.get(id);
    if (!h) {
      const cur = d.current ? new Set(terms(`${d.current} ${d.heading ?? ""}`)) : undefined;
      const inCurrent = !!cur && r.groups.some((g) => [...g].some((t) => cur.has(t)));
      h = { text: inCurrent ? d.current! : (d.texts.find((x) => [...r.want].some((t) => new Set(terms(x)).has(t))) ?? d.current ?? ""), historic: !inCurrent };
    }
    const { snippet, marks } = snippetOf(h.text, r.want);
    out.hits.push({ act: d.act, short: d.short, slug: d.slug, label: d.label, ...(d.heading ? { heading: d.heading } : {}), snippet, marks, historic: h.historic, score: Math.round(score * 100) / 100 });
  }
  return out;
}

