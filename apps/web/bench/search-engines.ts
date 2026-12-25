// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The search engines we weighed (docs/SEARCH.md „Engine choice“), on the same documents: every
 * searchable unit of the certified export, its every version's text, the same stemmer. Runs on CI
 * (.github/workflows/search-bench.yml), never on a laptop:
 *   npx jiti bench/search-engines.ts ours|fts5|minisearch|orama|flexsearch
 * MURTVI_DATA_DIR picks the export; ENGINES_DIR holds the npm packages of the JavaScript engines
 * (installed by the workflow, not dependencies of the site). Prints one JSON line: build seconds,
 * index bytes on disk (or serialized), heap kept after GC, peak RSS, query p50/p95 in ms over the
 * golden set's queries (uncached), and how many of them return anything.
 */

import { mkdtempSync, readFileSync, readdirSync, rmSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import type { Act, Index } from "@murtvi/schema";
import { resolveDataDir } from "../lib/data";
import { forgetResults, search, searchable, searchDoc, stem, terms } from "../lib/search";
import { openSearchIndex, SearchIndexWriter } from "../lib/search-disk";
import { fold } from "../lib/search-text";

const engine = process.argv[2] ?? "ours";
const dir = resolveDataDir();
const index = JSON.parse(readFileSync(path.join(dir, "index.json"), "utf8")) as Index;
const golden = (JSON.parse(readFileSync(path.join(import.meta.dirname, "../tests/fixtures/search-golden.json"), "utf8")) as { cases: { q: string; kind: string }[] }).cases;
// Engines without a citation parser or act matcher are timed on the text queries only.
const QUERIES = golden.map((c) => c.q);
const mb = (b: number) => Math.round(b / 2 ** 20);
const gc = () => (globalThis as { gc?: () => void }).gc?.();

function* acts(): Generator<Act> {
  for (const s of index.acts) {
    const file = path.join(dir, "acts", `${s.slug}.json`);
    try {
      yield JSON.parse(readFileSync(file, "utf8")) as Act;
    } catch {
      // not in this export
    }
  }
}

/** Every document as one string of stemmed terms, the way each engine is fed. */
function* docs(): Generator<{ id: number; text: string }> {
  let id = 0;
  for (const a of acts())
    for (const u of a.units) {
      if (!searchable(u)) continue;
      const { doc } = searchDoc(a, u, index.asOf);
      yield { id: id++, text: terms(`${doc.heading ?? ""} ${doc.texts.join(" ")}`).join(" ") };
    }
}

const dirSize = (d: string): number => readdirSync(d, { withFileTypes: true }).reduce((s, e) => s + (e.isDirectory() ? dirSize(path.join(d, e.name)) : statSync(path.join(d, e.name)).size), 0);
const qStems = (q: string) => (fold(q).match(/[\p{L}\d]+/gu) ?? []).filter((w) => w.length > 1).map(stem);

function time(run: (q: string) => number): { p50: number; p95: number; answered: number } {
  for (const q of QUERIES) run(q);
  const t: number[] = [];
  let answered = 0;
  for (const q of QUERIES) {
    const t0 = performance.now();
    if (run(q) > 0) answered++;
    t.push(performance.now() - t0);
  }
  t.sort((a, b) => a - b);
  return { p50: +t[Math.floor(t.length / 2)]!.toFixed(2), p95: +t[Math.floor(t.length * 0.95)]!.toFixed(2), answered };
}

const t0 = performance.now();
let bytes = 0;
let n = 0;
let run: (q: string) => number;
const req = createRequire(path.join(process.env.ENGINES_DIR ?? tmpdir(), "node_modules", "x.js"));

if (engine === "ours") {
  const out = mkdtempSync(path.join(tmpdir(), "kgn-search-"));
  const w = new SearchIndexWriter(out, index.asOf);
  for (const a of acts()) w.add(a);
  w.finish();
  bytes = dirSize(out);
  const idx = openSearchIndex(out, index.acts.map((a) => ({ slug: a.slug, short: a.short, title: a.title })));
  idx.vocabulary();
  n = idx.size;
  run = (q) => {
    forgetResults(idx);
    const r = search(idx, q, 20, 0, { prefix: true });
    return r.total + (r.jump ? 1 : 0);
  };
  process.on("exit", () => rmSync(out, { recursive: true, force: true }));
} else if (engine === "fts5") {
  const { DatabaseSync } = req("node:sqlite") as {
    DatabaseSync: new (file: string) => { exec(sql: string): void; prepare(sql: string): { run(...a: unknown[]): void; all(...a: unknown[]): unknown[] } };
  };
  const out = mkdtempSync(path.join(tmpdir(), "kgn-fts5-"));
  const db = new DatabaseSync(path.join(out, "search.db"));
  db.exec("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; CREATE VIRTUAL TABLE d USING fts5(body, tokenize='unicode61 remove_diacritics 2', prefix='2 3');");
  const ins = db.prepare("INSERT INTO d(rowid, body) VALUES (?, ?)");
  db.exec("BEGIN");
  for (const d of docs()) {
    ins.run(d.id, d.text);
    n++;
  }
  db.exec("COMMIT; INSERT INTO d(d) VALUES('optimize');");
  bytes = dirSize(out);
  const sel = db.prepare("SELECT rowid FROM d WHERE d MATCH ? ORDER BY rank LIMIT 20");
  run = (q) => {
    const s = qStems(q).map((t) => `"${t.replace(/"/g, "")}"`);
    if (!s.length) return 0;
    s[s.length - 1] += "*";
    return sel.all(s.join(" AND ")).length;
  };
  process.on("exit", () => rmSync(out, { recursive: true, force: true }));
} else if (engine === "minisearch") {
  const MiniSearch = req("minisearch") as new (o: object) => { add(d: object): void; search(q: string, o: object): unknown[] };
  const ms = new MiniSearch({ fields: ["text"], idField: "id", tokenize: (s: string) => s.split(" "), processTerm: (t: string) => t });
  for (const d of docs()) {
    ms.add(d);
    n++;
  }
  bytes = Buffer.byteLength(JSON.stringify(ms));
  run = (q) => ms.search(qStems(q).join(" "), { prefix: true, fuzzy: 0.2, combineWith: "AND" }).length;
} else if (engine === "orama") {
  const { create, insertMultiple, search: oSearch, save } = req("@orama/orama") as {
    create(o: object): unknown;
    insertMultiple(db: unknown, docs: object[]): Promise<unknown>;
    search(db: unknown, o: object): { count: number };
    save(db: unknown): unknown;
  };
  const db = create({ schema: { text: "string" }, components: { tokenizer: { tokenize: (s: string) => s.split(" "), language: "english", normalizationCache: new Map() } } });
  let batch: { text: string }[] = [];
  for (const d of docs()) {
    batch.push({ text: d.text });
    n++;
    if (batch.length === 5000) {
      await insertMultiple(db, batch);
      batch = [];
    }
  }
  if (batch.length) await insertMultiple(db, batch);
  bytes = Buffer.byteLength(JSON.stringify(save(db)));
  run = (q) => {
    return oSearch(db, { term: qStems(q).join(" "), tolerance: 1, limit: 20 }).count;
  };
} else if (engine === "flexsearch") {
  const FlexSearch = req("flexsearch") as { Index: new (o: object) => { add(id: number, s: string): void; search(q: string, o: object): number[]; export(cb: (k: string, v: string) => void): void } };
  const fx = new FlexSearch.Index({ tokenize: "forward", encode: (s: string) => s.split(" "), resolution: 9 });
  for (const d of docs()) {
    fx.add(d.id, d.text);
    n++;
  }
  // FlexSearch 0.7 exports asynchronously, key by key: wait for the callbacks to settle.
  fx.export((_k, v) => (bytes += v ? Buffer.byteLength(v) : 0));
  await new Promise((r) => setTimeout(r, 2000));
  run = (q) => fx.search(qStems(q).join(" "), { limit: 20, suggest: true }).length;
} else throw new Error(`unknown engine ${engine}`);

const buildSeconds = +((performance.now() - t0) / 1000).toFixed(1);
gc();
const heapAfterGcMB = mb(process.memoryUsage().heapUsed);
const latency = time(run!);
console.log(JSON.stringify({ engine, docs: n, buildSeconds, indexMB: mb(bytes), heapAfterGcMB, maxRssMB: Math.round(process.resourceUsage().maxRSS / 1024), queries: QUERIES.length, ...latency }));
