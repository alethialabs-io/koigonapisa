// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The full-text index on disk, so search costs no memory per act (docs/SEARCH.md). Built in one
 * pass over the acts (one act in memory at a time) by {@link SearchIndexWriter}; read by
 * {@link openSearchIndex}, which keeps the term dictionary, the sorted vocabulary and the
 * document lengths in memory and reads a term's postings, a hit's text and an act's unit list
 * from disk when a query needs them.
 *
 * Files, in one directory:
 * - `terms.json`: `{ size, avgLength, acts: { [act]: first doc }, terms: [[term, first, count, forms?], …] }`,
 *   sorted by term, positions in postings.bin; `forms`: its commonest written forms, space-separated, when not just the term;
 * - `postings.bin`: little-endian uint32 pairs (doc id, weight), each term's run by doc id;
 * - `lengths.bin`: uint32 per document, its length in terms (BM25);
 * - `docs.bin`: the documents ({@link SearchDoc}) as UTF-8 JSON, back to back;
 * - `offsets.bin`: float64 byte offsets into docs.bin, one per document plus the end;
 * - `units/<act>.json`: the act's searchable units in document order, `[slug, label, heading?]`.
 *
 * Same documents, ids, weights and ranking as the in-memory {@link searchIndex}.
 */

import { closeSync, mkdirSync, openSync, readFileSync, readSync, writeFileSync, writeSync } from "node:fs";
import path from "node:path";
import type { Act } from "@murtvi/schema";
import type { ActEntry } from "./search-acts";
import { Lru } from "./lru";
import { commonestForms, countForms, docLength, searchable, searchDoc, type ActUnits, type Postings, type SearchDoc, type SearchIndex } from "./search";

/** Growable typed array of uint32. */
class U32 {
  data = new Uint32Array(1 << 16);
  length = 0;
  push(x: number) {
    if (this.length === this.data.length) {
      const next = new Uint32Array(this.data.length * 2);
      next.set(this.data);
      this.data = next;
    }
    this.data[this.length++] = x;
  }
}

/** A row of terms.json: the term, its first posting, its document count, its written form. */
type TermRow = [string, number, number] | [string, number, number, string];

const file = (dir: string, name: string) => path.join(/* turbopackIgnore: true */ dir, name);

export class SearchIndexWriter {
  private readonly termIds = new Map<string, number>();
  private readonly forms = new Map<string, Map<string, number>>();
  private readonly tTerm = new U32();
  private readonly tDoc = new U32();
  private readonly tWeight = new U32();
  private readonly lengths = new U32();
  private readonly offsets: number[] = [0];
  private readonly firsts: Record<string, number> = {};
  private readonly docs: number;
  private bytes = 0;
  private size = 0;
  private total = 0;

  constructor(
    private readonly dir: string,
    private readonly asOf: string,
  ) {
    mkdirSync(file(dir, "units"), { recursive: true });
    this.docs = openSync(file(dir, "docs.bin"), "w");
  }

  /** Add every searchable unit of an act, in document order. */
  add(act: Pick<Act, "summary" | "units">): void {
    this.firsts[act.summary.slug] = this.size;
    const units: [string, string, string?][] = [];
    for (const u of act.units) {
      if (!searchable(u)) continue;
      const id = this.size++;
      const { doc, weights, surfaces } = searchDoc(act, u, this.asOf);
      units.push(u.heading ? [u.slug, u.label, u.heading] : [u.slug, u.label]);
      const buf = Buffer.from(JSON.stringify(doc), "utf8");
      writeSync(this.docs, buf);
      this.bytes += buf.length;
      this.offsets.push(this.bytes);
      const len = docLength(weights);
      this.lengths.push(len);
      this.total += len;
      for (const [t, w] of weights) {
        let tid = this.termIds.get(t);
        if (tid === undefined) this.termIds.set(t, (tid = this.termIds.size));
        const f = surfaces.get(t);
        if (f) countForms(this.forms, t, f);
        this.tTerm.push(tid);
        this.tDoc.push(id);
        this.tWeight.push(w);
      }
    }
    writeFileSync(file(this.dir, `units/${act.summary.slug}.json`), JSON.stringify(units));
  }

  /** Write the postings, term dictionary, lengths and offsets; the writer is done after this. */
  finish(): void {
    closeSync(this.docs);
    const n = this.termIds.size;
    const count = new Uint32Array(n);
    for (let i = 0; i < this.tTerm.length; i++) count[this.tTerm.data[i]!]!++;
    const start = new Float64Array(n);
    for (let t = 1; t < n; t++) start[t] = start[t - 1]! + count[t - 1]!;
    const fill = Float64Array.from(start);
    const postings = new Uint32Array(this.tTerm.length * 2);
    // Pairs were added doc by doc, so each term's run comes out by ascending doc id.
    for (let i = 0; i < this.tTerm.length; i++) {
      const at = fill[this.tTerm.data[i]!]!++;
      postings[2 * at] = this.tDoc.data[i]!;
      postings[2 * at + 1] = this.tWeight.data[i]!;
    }
    writeFileSync(file(this.dir, "postings.bin"), Buffer.from(postings.buffer, postings.byteOffset, postings.byteLength));
    // Sorted, so opening the index needs no sort for the prefix lookups.
    const surfaces = commonestForms(this.forms);
    this.forms.clear();
    const terms = [...this.termIds]
      .sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))
      .map(([t, id]): TermRow => {
        const s = surfaces.get(t) ?? t;
        return s === t ? [t, start[id]!, count[id]!] : [t, start[id]!, count[id]!, s];
      });
    const avgLength = this.size ? this.total / this.size : 1;
    writeFileSync(file(this.dir, "terms.json"), JSON.stringify({ size: this.size, avgLength, acts: this.firsts, terms }));
    const lengths = this.lengths.data.subarray(0, this.lengths.length);
    writeFileSync(file(this.dir, "lengths.bin"), Buffer.from(lengths.buffer, lengths.byteOffset, lengths.byteLength));
    const off = Float64Array.from(this.offsets);
    writeFileSync(file(this.dir, "offsets.bin"), Buffer.from(off.buffer, off.byteOffset, off.byteLength));
  }
}

function readAt(fd: number, position: number, length: number): Buffer {
  const buf = Buffer.alloc(length);
  let done = 0;
  while (done < length) {
    const n = readSync(fd, buf, done, length - done, position + done);
    if (n === 0) break;
    done += n;
  }
  return buf;
}

/** Budget of postings kept between queries (the common terms of a typed query), in bytes. */
const POSTINGS_CACHE = 24 * 2 ** 20;

/**
 * Open an index written by {@link SearchIndexWriter}. `acts` names the covered acts (citation
 * parsing and the act group).
 */
export function openSearchIndex(dir: string, acts: ActEntry[]): SearchIndex {
  const meta = JSON.parse(readFileSync(file(dir, "terms.json"), "utf8")) as { size: number; avgLength: number; acts: Record<string, number>; terms: TermRow[] };
  const vocab = meta.terms.map((r) => r[0]);
  const dict = new Map<string, [number, number, string?]>(meta.terms.map((r) => [r[0], r.length === 4 ? [r[1], r[2], r[3]] : [r[1], r[2]]]));
  const raw = readFileSync(file(dir, "offsets.bin"));
  const offsets = new Float64Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
  const rawLen = readFileSync(file(dir, "lengths.bin"));
  const lengths = new Uint32Array(rawLen.buffer.slice(rawLen.byteOffset, rawLen.byteOffset + rawLen.byteLength));
  const postingsFd = openSync(file(dir, "postings.bin"), "r");
  const docsFd = openSync(file(dir, "docs.bin"), "r");
  const cache = new Lru<string, Postings>(POSTINGS_CACHE, (p) => p.ids.byteLength * 2);
  const unitCache = new Lru<string, ActUnits | undefined>(16);
  return {
    size: meta.size,
    avgLength: meta.avgLength,
    acts,
    length: (id) => lengths[id]!,
    df: (t) => dict.get(t)?.[1] ?? 0,
    vocabulary: () => vocab,
    forms: (t) => {
      const e = dict.get(t);
      return e ? (e[2] ?? t).split(" ") : [];
    },
    postings(term) {
      const hit = cache.get(term);
      if (hit) return hit;
      const at = dict.get(term);
      if (!at) return undefined;
      const [first, count] = at;
      const buf = readAt(postingsFd, first * 8, count * 8);
      const pairs = new Uint32Array(buf.buffer, buf.byteOffset, count * 2);
      const ids = new Uint32Array(count);
      const tf = new Uint32Array(count);
      for (let i = 0; i < count; i++) {
        ids[i] = pairs[2 * i]!;
        tf[i] = pairs[2 * i + 1]!;
      }
      const p = { ids, tf };
      cache.set(term, p);
      return p;
    },
    doc(id) {
      const from = offsets[id]!;
      return JSON.parse(readAt(docsFd, from, offsets[id + 1]! - from).toString("utf8")) as SearchDoc;
    },
    units(act) {
      if (unitCache.has(act)) return unitCache.get(act);
      const first = meta.acts[act];
      let u: ActUnits | undefined;
      if (first !== undefined) {
        try {
          u = { first, list: JSON.parse(readFileSync(file(dir, `units/${act}.json`), "utf8")) as ActUnits["list"] };
        } catch {
          u = undefined;
        }
      }
      unitCache.set(act, u);
      return u;
    },
  };
}
