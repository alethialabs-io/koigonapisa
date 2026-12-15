// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Read-only access to the static export (`data/export/`, schema in packages/schema). Resolved
 * from the repository root, overridable with MURTVI_DATA_DIR; falls back to the synthetic demo
 * set in `data/demo/export/` when no real export exists. Every file is parsed with the zod
 * mirror of the JSON Schema, so a contract break fails the build instead of rendering garbage.
 */

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import type { ConsolidationFile } from "./coverage";
import { indexTimeline, type KernelIndex, type KernelTimelineFile } from "./legal/kernel-timeline";
import {
  Act as ActSchema,
  Graph as GraphSchema,
  Index as IndexSchema,
  type Act,
  type Finding,
  type Graph,
  type Index,
  type Reference,
  type Unit,
} from "@murtvi/schema";

/** Walk up from `start` to the directory holding pnpm-workspace.yaml (the repo root). */
export function findRepoRoot(start = process.cwd()): string {
  let dir = path.resolve(/* turbopackIgnore: true */ start);
  for (;;) {
    if (existsSync(path.join(/* turbopackIgnore: true */ dir, "pnpm-workspace.yaml"))) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) return path.resolve(/* turbopackIgnore: true */ start, "../..");
    dir = parent;
  }
}

/** The directory holding index.json, acts/ and graph.json. */
export function resolveDataDir(env: NodeJS.ProcessEnv = process.env, root = findRepoRoot()): string {
  if (env.MURTVI_DATA_DIR) return path.resolve(/* turbopackIgnore: true */ root, env.MURTVI_DATA_DIR);
  const real = path.join(/* turbopackIgnore: true */ root, "data", "export");
  if (existsSync(path.join(real, "index.json"))) return real;
  return path.join(/* turbopackIgnore: true */ root, "data", "demo", "export");
}

interface Store {
  dir: string;
  index: Index;
  acts: Map<string, Act>;
  graph: Graph;
  findings: Map<string, Finding>;
}

let store: Store | undefined;

function readJson(file: string): unknown {
  return JSON.parse(readFileSync(file, "utf8"));
}

function load(): Store {
  if (store) return store;
  const dir = resolveDataDir();
  const index = IndexSchema.parse(readJson(path.join(dir, "index.json")));
  const acts = new Map<string, Act>();
  const findings = new Map<string, Finding>();
  for (const summary of index.acts) {
    const file = path.join(dir, "acts", `${summary.slug}.json`);
    if (!existsSync(file)) continue;
    const act = ActSchema.parse(readJson(file));
    acts.set(summary.slug, act);
    for (const f of act.findings) findings.set(f.id, f);
  }
  const graphFile = path.join(dir, "graph.json");
  const graph = existsSync(graphFile) ? GraphSchema.parse(readJson(graphFile)) : { nodes: [], edges: [] };
  store = { dir, index, acts, graph, findings };
  return store;
}

const timelines = new Map<string, KernelIndex | undefined>();

/** Kernel-checked unit timelines of one act (`timelines/<act>.json`), loaded on first use. */
export function getTimelines(act: string): KernelIndex | undefined {
  if (!timelines.has(act)) {
    const file = path.join(load().dir, "timelines", `${act}.json`);
    timelines.set(act, existsSync(file) ? indexTimeline(readJson(file) as KernelTimelineFile) : undefined);
  }
  return timelines.get(act);
}

/** How an act was rebuilt (`consolidation/<act>.json`): base or seed, completeness, steps. */
export function getConsolidation(act: string): ConsolidationFile | undefined {
  const file = path.join(load().dir, "consolidation", `${act}.json`);
  return existsSync(file) ? (readJson(file) as ConsolidationFile) : undefined;
}

/**
 * The first day a seeded act is known (#110): its seed's entry into force, or for an act whose
 * earliest text is not available (#138) its first amendment we hold; undefined for acts rebuilt
 * from ДВ.
 */
export function knownFrom(act: string): string | undefined {
  const c = getConsolidation(act);
  return c?.seed || c?.unknownBase ? c.baseInForce : undefined;
}

export function getIndex(): Index {
  return load().index;
}

export function getAct(slug: string): Act | undefined {
  return load().acts.get(slug);
}

export function getActs(): Act[] {
  return [...load().acts.values()];
}

export function getGraph(): Graph {
  return load().graph;
}

export function getFinding(id: string): Finding | undefined {
  return load().findings.get(id);
}

export function getAllFindings(): Finding[] {
  return [...load().findings.values()];
}

export function getUnit(act: string, slug: string): Unit | undefined {
  return getAct(act)?.units.find((u) => u.slug === slug);
}

export function getReference(act: string, id: string): Reference | undefined {
  return getAct(act)?.references.find((r) => r.id === id);
}

/** Resolve a reference id across all acts (findings name references by id). */
export function findReference(id: string): Reference | undefined {
  for (const act of load().acts.values()) {
    const r = act.references.find((x) => x.id === id);
    if (r) return r;
  }
  return undefined;
}

/** Child units of `slug` (by `parent`), in document order. */
export function childUnits(act: Act, slug: string): Unit[] {
  return act.units.filter((u) => u.parent === slug);
}

/** Findings that involve a unit as source or target (including its descendants). */
export function findingsForUnit(act: string, slug: string): Finding[] {
  const hit = (r: { act: string; slug: string }) => r.act === act && (r.slug === slug || r.slug.startsWith(`${slug}/`));
  return getAllFindings().filter((f) => hit(f.src) || hit(f.tgt));
}

/** Findings sorted newest break first — "latest breaks". */
export function latestBreaks(limit = 5): Finding[] {
  return getAllFindings()
    .filter((f) => f.brokenSince)
    .sort((a, b) => (a.brokenSince!.date < b.brokenSince!.date ? 1 : -1))
    .slice(0, limit);
}

export function actShort(slug: string): string {
  return getAct(slug)?.summary.short ?? slug.toUpperCase();
}

/** Whether the act exists in the dataset (UnitRefs may name amending acts we do not publish). */
export function hasAct(slug: string): boolean {
  return load().acts.has(slug);
}
