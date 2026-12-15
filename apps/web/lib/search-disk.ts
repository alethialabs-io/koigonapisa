// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The full-text index on disk, so search costs no memory per act. Built in one pass over the
 * acts (one act in memory at a time) by {@link SearchIndexWriter}; read by
 * {@link openSearchIndex}, which keeps only the term dictionary and the document offsets in
 * memory and reads a term's postings and a hit's text from disk when a query needs them.
 *
 * Files, in one directory:
 * - `terms.json`: `{ size, terms: { [term]: [first, count] } }`, positions in postings.bin;
 * - `postings.bin`: little-endian uint32 pairs (doc id, weight), each term's run by doc id;
 * - `docs.bin`: the documents ({@link SearchDoc}) as UTF-8 JSON, back to back;
 * - `offsets.bin`: float64 byte offsets into docs.bin, one per document plus the end.
 *
 * Same documents, ids, weights and ranking as the in-memory {@link searchIndex}.
 */

import { closeSync, openSync, readFileSync, readSync, writeFileSync, writeSync } from "node:fs";
import path from "node:path";
import type { Act, Unit } from "@murtvi/schema";
import type { ActName } from "./legal/citation";
import { searchable, searchDoc, type SearchDoc, type SearchIndex } from "./search";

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

export class SearchIndexWriter {
  private readonly termIds = new Map<string, number>();
  private readonly tTerm = new U32();
  private readonly tDoc = new U32();
  private readonly tWeight = new U32();
  private readonly offsets: number[] = [0];
  private readonly docs: number;
  private bytes = 0;
  private size = 0;

  constructor(
    private readonly dir: string,
    private readonly asOf: string,
  ) {
    this.docs = openSync(path.join(/* turbopackIgnore: true */ dir, "docs.bin"), "w");
  }

  /** Add every searchable unit of an act, in document order. */
  add(act: Pick<Act, "summary" | "units">): void {
    for (const u of act.units) {
      if (!searchable(u)) continue;
      const id = this.size++;
      const { doc, weights } = searchDoc(act, u, this.asOf);
      const buf = Buffer.from(JSON.stringify(doc), "utf8");
      writeSync(this.docs, buf);
      this.bytes += buf.length;
      this.offsets.push(this.bytes);
      for (const [t, w] of weights) {
        let tid = this.termIds.get(t);
        if (tid === undefined) this.termIds.set(t, (tid = this.termIds.size));
        this.tTerm.push(tid);
        this.tDoc.push(id);
        this.tWeight.push(w);
      }
    }
  }

  /** Write the postings, term dictionary and offsets; the writer is done after this. */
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
    writeFileSync(path.join(/* turbopackIgnore: true */ this.dir, "postings.bin"), Buffer.from(postings.buffer, postings.byteOffset, postings.byteLength));
    const terms: Record<string, [number, number]> = {};
    for (const [t, id] of this.termIds) terms[t] = [start[id]!, count[id]!];
    writeFileSync(path.join(/* turbopackIgnore: true */ this.dir, "terms.json"), JSON.stringify({ size: this.size, terms }));
    const off = Float64Array.from(this.offsets);
    writeFileSync(path.join(/* turbopackIgnore: true */ this.dir, "offsets.bin"), Buffer.from(off.buffer, off.byteOffset, off.byteLength));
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

/**
 * Open an index written by {@link SearchIndexWriter}. `acts` names the covered acts (citation
 * parsing); `units` gives an act's units for a citation jump (one act, loaded on demand).
 */
export function openSearchIndex(dir: string, acts: ActName[], units: (act: string) => Pick<Unit, "slug" | "label" | "path">[] | undefined): SearchIndex {
  const { size, terms } = JSON.parse(readFileSync(path.join(/* turbopackIgnore: true */ dir, "terms.json"), "utf8")) as { size: number; terms: Record<string, [number, number]> };
  const dict = new Map(Object.entries(terms));
  const raw = readFileSync(path.join(/* turbopackIgnore: true */ dir, "offsets.bin"));
  const offsets = new Float64Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
  const postingsFd = openSync(path.join(/* turbopackIgnore: true */ dir, "postings.bin"), "r");
  const docsFd = openSync(path.join(/* turbopackIgnore: true */ dir, "docs.bin"), "r");
  return {
    size,
    acts,
    units,
    postings(term) {
      const at = dict.get(term);
      if (!at) return undefined;
      const [first, count] = at;
      const buf = readAt(postingsFd, first * 8, count * 8);
      const pairs = new Uint32Array(buf.buffer, buf.byteOffset, count * 2);
      const out = new Map<number, number>();
      for (let i = 0; i < count; i++) out.set(pairs[2 * i]!, pairs[2 * i + 1]!);
      return out;
    },
    doc(id) {
      const from = offsets[id]!;
      return JSON.parse(readAt(docsFd, from, offsets[id + 1]! - from).toString("utf8")) as SearchDoc;
    },
  };
}
