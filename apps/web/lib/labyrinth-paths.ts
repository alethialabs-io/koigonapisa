// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Къде води законът?“: the paths of /labirint, as pure functions (tests/labyrinth-paths.test.ts).
 *
 * The reader picks a starting provision; the page shows where its references lead, one step at a
 * time, left to right. A provision's references include those of the provisions inside it (a
 * reference to чл. 84а leads on through every алинея of чл. 84а). Everything is taken on one day:
 * a reference not in force that day is not drawn, and a reference with a finding is dead (or to
 * be checked) only while the finding holds that day ({@link findingActiveAt}).
 *
 * The corpus graph (27k provisions) never goes to the browser whole: the page fetches one act's
 * {@link Slice} at a time, as the path reaches it.
 */

import type { Finding, Graph, Interval, Tier, Unit } from "@murtvi/schema";
import { findingActiveAt, inSpan, type RefState } from "./legal/timeline";

// ---------------------------------------------------------------------------------------------
// Data
// ---------------------------------------------------------------------------------------------

/** One reference: source and target provision ids (`act/slug`), finding id, days in force. */
export interface SliceEdge {
  s: string;
  t: string;
  f?: string;
  live?: Interval;
}

/** The references that start or end in one act, and the labels of every provision they touch. */
export interface Slice {
  act: string;
  labels: Record<string, string>;
  edges: SliceEdge[];
}

/** What the day logic needs of a finding, shipped with the page (a few hundred of them). */
export interface FindingLite {
  id: string;
  act: string;
  kind: Finding["kind"];
  tier: Tier;
  /** The day the reference broke, when known. */
  since?: string;
  /** Citing and cited provision, `act/slug` (the key of {@link DayContext.targets}). */
  src: string;
  tgt: string;
  srcLabel: string;
  tgtLabel: string;
  /** Days the citing text is in force (the reference's `live`). */
  live?: Interval;
}

export const actOf = (id: string) => id.split("/")[0]!;

/** Slice of the corpus graph for `act`. Computed at build time, served as /api/labyrinth/{act}. */
export function sliceFor(g: Graph, act: string): Slice {
  const edges: SliceEdge[] = [];
  const touched = new Set<string>();
  for (const e of g.edges) {
    if (actOf(e.source) !== act && actOf(e.target) !== act) continue;
    edges.push({ s: e.source, t: e.target, ...(e.finding ? { f: e.finding } : {}), ...(e.live ? { live: e.live } : {}) });
    touched.add(e.source).add(e.target);
  }
  const labels: Record<string, string> = {};
  for (const n of g.nodes) if (touched.has(n.id) || n.act === act) labels[n.id] = n.label;
  return { act, labels, edges };
}

export function findingLite(f: Finding, live?: Interval): FindingLite {
  // `act/slug`, as lib/view.ts targetsFor keys the targets (a whole-act citation has slug "").
  const id = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;
  return {
    id: f.id,
    act: f.act,
    kind: f.kind,
    tier: f.tier,
    ...(f.brokenSince ? { since: f.brokenSince.date } : {}),
    src: id(f.src),
    tgt: id(f.tgt),
    srcLabel: f.src.label,
    tgtLabel: f.tgt.label,
    ...(live ? { live } : {}),
  };
}

/** The slices loaded so far, merged and indexed. Immutable: {@link withSlice} returns a new one. */
export interface PathIndex {
  acts: ReadonlySet<string>;
  labels: ReadonlyMap<string, string>;
  /** Edges by the act of their source and of their target (an edge sits under both). */
  bySourceAct: ReadonlyMap<string, SliceEdge[]>;
  byTargetAct: ReadonlyMap<string, SliceEdge[]>;
}

export const emptyIndex = (): PathIndex => ({ acts: new Set(), labels: new Map(), bySourceAct: new Map(), byTargetAct: new Map() });

export function withSlice(ix: PathIndex, slice: Slice): PathIndex {
  if (ix.acts.has(slice.act)) return ix;
  const labels = new Map(ix.labels);
  for (const [k, v] of Object.entries(slice.labels)) labels.set(k, v);
  const bySourceAct = new Map(ix.bySourceAct);
  const byTargetAct = new Map(ix.byTargetAct);
  // An edge between two loaded acts arrives twice; keep it once.
  const seen = new Set<string>();
  for (const list of ix.bySourceAct.values()) for (const e of list) seen.add(`${e.s}\u0000${e.t}\u0000${e.f ?? ""}`);
  for (const e of slice.edges) {
    const k = `${e.s}\u0000${e.t}\u0000${e.f ?? ""}`;
    if (seen.has(k)) continue;
    seen.add(k);
    const sa = actOf(e.s);
    const ta = actOf(e.t);
    bySourceAct.set(sa, [...(bySourceAct.get(sa) ?? []), e]);
    byTargetAct.set(ta, [...(byTargetAct.get(ta) ?? []), e]);
  }
  return { acts: new Set([...ix.acts, slice.act]), labels, bySourceAct, byTargetAct };
}

// ---------------------------------------------------------------------------------------------
// One step
// ---------------------------------------------------------------------------------------------

export interface DayContext {
  day: string;
  findings: ReadonlyMap<string, FindingLite>;
  /** Span and status of the units findings cite, keyed `act/slug` (lib/view.ts targetsFor). */
  targets: Record<string, Pick<Unit, "versions">>;
}

/** The state of a reference on the day, or null when it is not in force that day. */
export function edgeState(e: SliceEdge, ctx: DayContext): { state: RefState; finding?: FindingLite } | null {
  if (e.live && !inSpan(e.live, ctx.day)) return null;
  const f = e.f ? ctx.findings.get(e.f) : undefined;
  if (!f) return { state: "ok" };
  const active = findingActiveAt({ kind: f.kind, brokenSince: f.since ? { date: f.since } : undefined }, e.live ? { live: e.live } : undefined, ctx.targets[f.tgt], ctx.day);
  if (!active) return { state: "ok" };
  return { state: f.tier === "signal" ? "signal" : "defect", finding: f };
}

/** A reference as the path shows it: `from` leads to `to`. */
export interface Step {
  from: string;
  to: string;
  state: RefState;
  /** The finding behind a dead or to-check step. */
  finding?: string;
  tier?: Tier;
  /** The provision inside `from` (outgoing) or `to` (incoming) that holds the reference itself. */
  via?: string;
  /** A citer of the root, shown with „Кой препраща тук?“. */
  back?: true;
}

const RANK: Record<RefState, number> = { defect: 0, signal: 1, ok: 2 };

/** `id` itself or a provision inside it (`zdsl/chl-84a` holds `zdsl/chl-84a/al-4`). */
export const within = (id: string, node: string) => id === node || id.startsWith(`${node}/`);

/** Natural order of provision ids: чл. 2 before чл. 10, чл. 84 before чл. 84а. */
export const byId = (a: string, b: string) => a.localeCompare(b, "bg", { numeric: true });

/**
 * The references out of `node` (dir "out": where it leads) or into it (dir "in": what cites it)
 * on the day, one step per neighbour, the worst state first. A self-reference inside `node`
 * (ал. 4 citing ал. 1 of the same член, when `node` is the член) is no step.
 */
export function stepsOf(ix: PathIndex, node: string, dir: "out" | "in", ctx: DayContext): Step[] {
  const list = (dir === "out" ? ix.bySourceAct : ix.byTargetAct).get(actOf(node)) ?? [];
  const best = new Map<string, Step>();
  for (const e of list) {
    const near = dir === "out" ? e.s : e.t;
    const far = dir === "out" ? e.t : e.s;
    if (!within(near, node) || within(far, node)) continue;
    const st = edgeState(e, ctx);
    if (!st) continue;
    const step: Step = {
      from: dir === "out" ? node : far,
      to: dir === "out" ? far : node,
      state: st.state,
      ...(st.finding ? { finding: st.finding.id, tier: st.finding.tier } : {}),
      ...(near !== node ? { via: near } : {}),
    };
    const prev = best.get(far);
    if (!prev || RANK[step.state] < RANK[prev.state]) best.set(far, step);
  }
  return [...best.values()].sort((a, b) => RANK[a.state] - RANK[b.state] || byId(dir === "out" ? a.to : a.from, dir === "out" ? b.to : b.from));
}

// ---------------------------------------------------------------------------------------------
// The path view
// ---------------------------------------------------------------------------------------------

export interface Exploration {
  root: string;
  /** Provisions whose references are shown (the root always is). */
  open: readonly string[];
  /** Provisions whose references are shown in full, past the cap. */
  all: readonly string[];
  /** Show what cites the root. */
  back: boolean;
}

export interface PathNode {
  id: string;
  label: string;
  /** Steps from the root: 0 for the root, 1 for what it cites, -1 for what cites it. */
  depth: number;
  open: boolean;
  /** References onward on the day; undefined while the node's act is not loaded. */
  onward?: number;
  /** Steps out of an open node not drawn because of the cap. */
  hidden: number;
  /** Reached only through dead (or to-check) references: the path ends here. */
  end?: "defect" | "signal";
}

export interface PathView {
  nodes: PathNode[];
  steps: Step[];
}

export const STEP_CAP = 12;

/**
 * The nodes and steps to draw: from the root, the references of every open node reachable from
 * it, breadth first (a node keeps the depth it was first reached at), capped at `cap` steps per
 * node unless the node is in `all`. With `back`, the root's citers sit one step to its left.
 */
export function explore(ix: PathIndex, x: Exploration, ctx: DayContext, cap = STEP_CAP): PathView {
  const open = new Set([x.root, ...x.open]);
  const all = new Set(x.all);
  const depth = new Map<string, number>([[x.root, 0]]);
  const hidden = new Map<string, number>();
  const steps: Step[] = [];
  const queue = [x.root];
  while (queue.length) {
    const cur = queue.shift()!;
    if (!open.has(cur)) continue;
    const out = stepsOf(ix, cur, "out", ctx);
    const shown = all.has(cur) ? out : out.slice(0, cap);
    hidden.set(cur, out.length - shown.length);
    for (const s of shown) {
      steps.push(s);
      if (!depth.has(s.to)) {
        depth.set(s.to, depth.get(cur)! + 1);
        queue.push(s.to);
      }
    }
  }
  if (x.back) {
    const into = stepsOf(ix, x.root, "in", ctx);
    const shown = all.has(`<${x.root}`) ? into : into.slice(0, cap);
    for (const s of shown) {
      steps.push({ ...s, back: true });
      if (!depth.has(s.from)) depth.set(s.from, -1);
    }
  }
  const nodes: PathNode[] = [...depth].map(([id, d]) => {
    const into = steps.filter((s) => !s.back && s.to === id && depth.get(s.from)! < d);
    const end = d > 0 && into.length > 0 && into.every((s) => s.state !== "ok") ? (into.some((s) => s.state === "defect") ? "defect" : "signal") : undefined;
    return {
      id,
      label: ix.labels.get(id) ?? id,
      depth: d,
      open: open.has(id) && d >= 0,
      onward: ix.acts.has(actOf(id)) ? stepsOf(ix, id, "out", ctx).length : undefined,
      hidden: (open.has(id) && d >= 0 ? hidden.get(id) : undefined) ?? 0,
      ...(end ? { end } : {}),
    };
  });
  return { nodes, steps };
}

/** Steps hidden from the root's citers by the cap (the key `<root` in {@link Exploration.all}). */
export function hiddenCiters(ix: PathIndex, x: Exploration, ctx: DayContext, cap = STEP_CAP): number {
  if (!x.back || x.all.includes(`<${x.root}`)) return 0;
  return Math.max(0, stepsOf(ix, x.root, "in", ctx).length - cap);
}

/** Open or close `id`; closing also forgets the "show all" choice for it. */
export function toggle(x: Exploration, id: string): Exploration {
  if (id === x.root) return x;
  return x.open.includes(id) ? { ...x, open: x.open.filter((o) => o !== id), all: x.all.filter((a) => a !== id) } : { ...x, open: [...x.open, id] };
}

/** The path view as a tree for the list: each step under its parent, a node's children once. */
export interface TreeItem {
  step: Step;
  node: PathNode;
  children: TreeItem[];
  /** The node is already in the tree higher up or earlier; its children are shown there. */
  repeat: boolean;
}

export function asTree(view: PathView, root: string): { out: TreeItem[]; into: TreeItem[] } {
  const nodes = new Map(view.nodes.map((n) => [n.id, n]));
  const placed = new Set([root]);
  const build = (id: string): TreeItem[] => {
    const items: TreeItem[] = [];
    for (const s of view.steps) {
      if (s.back || s.from !== id || s.to === root) continue;
      const first = !placed.has(s.to);
      placed.add(s.to);
      items.push({ step: s, node: nodes.get(s.to)!, children: [], repeat: !first });
      if (first) items.at(-1)!.children = build(s.to);
    }
    return items;
  };
  const out = build(root);
  const into = view.steps.filter((s) => s.back).map((s) => ({ step: s, node: nodes.get(s.from)!, children: [], repeat: false }));
  return { out, into };
}

// ---------------------------------------------------------------------------------------------
// Starting points
// ---------------------------------------------------------------------------------------------

/** Findings that hold on the day, with their state. */
export function activeFindings(findings: Iterable<FindingLite>, ctx: Pick<DayContext, "day" | "targets">): FindingLite[] {
  const out: FindingLite[] = [];
  for (const f of findings) {
    const ref = f.live ? { live: f.live } : undefined;
    if (findingActiveAt({ kind: f.kind, brokenSince: f.since ? { date: f.since } : undefined }, ref, ctx.targets[f.tgt], ctx.day)) out.push(f);
  }
  return out;
}

export interface ActEntry {
  act: string;
  dead: number;
  check: number;
}

/** Acts by dead references on the day, most first; acts with none are left out. */
export function actsByDead(active: FindingLite[]): ActEntry[] {
  const by = new Map<string, ActEntry>();
  for (const f of active) {
    const e = by.get(f.act) ?? { act: f.act, dead: 0, check: 0 };
    if (f.tier === "signal") e.check++;
    else e.dead++;
    by.set(f.act, e);
  }
  return [...by.values()].sort((a, b) => b.dead - a.dead || b.check - a.check || a.act.localeCompare(b.act));
}

/** What `from` names: a provision, an act, a finding (which starts at its citing provision), or nothing. */
export type Start = { type: "node"; id: string; finding?: string } | { type: "act"; act: string } | { type: "none" };

export function parseFrom(from: string | null | undefined, acts: ReadonlySet<string>, findings: ReadonlyMap<string, FindingLite>): Start {
  const v = (from ?? "").trim().replace(/^\/+|\/+$/g, "");
  if (!v) return { type: "none" };
  const f = findings.get(v);
  if (f) return { type: "node", id: f.src, finding: f.id };
  if (acts.has(v)) return { type: "act", act: v };
  if (v.includes("/") && acts.has(actOf(v))) return { type: "node", id: v };
  return { type: "none" };
}

// ---------------------------------------------------------------------------------------------
// Labels and search
// ---------------------------------------------------------------------------------------------

/**
 * „чл. 84а, ал. 4 от ЗДСл“ → head „чл. 84а, ал. 4“, act „ЗДСл“ (for two-line node labels);
 * „§ 2, ал. 1 от ПЗР на ЗСВ“ → head „§ 2, ал. 1 от ПЗР“, act „ЗСВ“.
 */
export function splitLabel(label: string): { head: string; act: string } {
  const i = label.lastIndexOf(" от ");
  if (i <= 0) return { head: label, act: "" };
  const rest = label.slice(i + 4);
  const j = rest.lastIndexOf(" на ");
  if (j > 0) return { head: `${label.slice(0, i)} от ${rest.slice(0, j)}`, act: rest.slice(j + 4) };
  return { head: label.slice(0, i), act: rest };
}

/** Comparison form of a citation: case, spaces, punctuation and the word „от“ do not count. */
export function citationKey(s: string): string {
  return s
    .toLocaleLowerCase("bg")
    .replace(/(^|\s)(от|на)(?=\s)/gu, " ")
    .replace(/[\s.,;:„“"]+/gu, "");
}

/**
 * Provisions in the loaded slices whose label matches `q` („чл. 84а, ал. 4 ЗДСл“ and
 * „чл. 84а, ал. 4 от ЗДСл“ alike): exact first, then by prefix, shortest first, at most `limit`.
 */
export function searchProvisions(ix: Pick<PathIndex, "labels">, q: string, act: string | undefined, limit = 8): { id: string; label: string }[] {
  const needle = citationKey(q);
  if (needle.length < 2) return [];
  const hits: { id: string; label: string; key: string }[] = [];
  for (const [id, label] of ix.labels) {
    if (act && actOf(id) !== act) continue;
    const key = citationKey(label);
    if (key.startsWith(needle) || key.includes(needle)) hits.push({ id, label, key });
  }
  const score = (h: { key: string }) => (h.key === needle ? 0 : h.key.startsWith(needle) ? 1 : 2);
  return hits
    .sort((a, b) => score(a) - score(b) || a.key.length - b.key.length || byId(a.id, b.id))
    .slice(0, limit)
    .map(({ id, label }) => ({ id, label }));
}
