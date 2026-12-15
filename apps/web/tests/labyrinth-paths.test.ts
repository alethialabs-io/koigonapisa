// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getAllFindings, getGraph, getIndex } from "@/lib/data";
import { elkGraph, layout } from "@/lib/labyrinth-layout";
import {
  actOf,
  activeFindings,
  actsByDead,
  asTree,
  citationKey,
  edgeState,
  emptyIndex,
  explore,
  findingLite,
  hiddenCiters,
  parseFrom,
  searchProvisions,
  sliceFor,
  splitLabel,
  stepsOf,
  toggle,
  withSlice,
  type DayContext,
  type Exploration,
  type PathIndex,
} from "@/lib/labyrinth-paths";
import { targetsFor } from "@/lib/view";

const g = getGraph();
const asOf = getIndex().asOf;
const findingEdge = new Map(g.edges.filter((e) => e.finding).map((e) => [e.finding!, e]));
const all = getAllFindings();
const findings = new Map(all.map((f) => [f.id, findingLite(f, findingEdge.get(f.id)?.live)]));
const targets = targetsFor(all);
const ctx = (day = asOf): DayContext => ({ day, findings, targets });
const indexOf = (...acts: string[]): PathIndex => acts.reduce((ix, a) => withSlice(ix, sliceFor(g, a)), emptyIndex());
const probable = all.find((f) => f.tier === "probable" && f.brokenSince)!;
const signal = all.find((f) => f.tier === "signal")!;

describe("act slices", () => {
  it("hold every reference that starts or ends in the act, with a label for each end", () => {
    const s = sliceFor(g, "zdsl");
    expect(s.edges.length).toBe(g.edges.filter((e) => actOf(e.source) === "zdsl" || actOf(e.target) === "zdsl").length);
    for (const e of s.edges) expect(s.labels[e.s] && s.labels[e.t]).toBeTruthy();
  });

  it("are a small part of the graph, so the page never loads it whole", () => {
    const size = (x: unknown) => JSON.stringify(x).length;
    const largest = Math.max(...getIndex().acts.map((a) => size(sliceFor(g, a.slug))));
    expect(largest).toBeLessThan(size(g) / 8);
  });

  it("merge without counting a reference between two loaded acts twice", () => {
    const cross = g.edges.find((e) => actOf(e.source) !== actOf(e.target))!;
    const ix = indexOf(actOf(cross.source), actOf(cross.target));
    const n = (m: ReadonlyMap<string, { s: string; t: string }[]>) => [...m.values()].flat().filter((e) => e.s === cross.source && e.t === cross.target).length;
    expect(n(ix.bySourceAct)).toBe(g.edges.filter((e) => e.source === cross.source && e.target === cross.target).length);
    expect(withSlice(ix, sliceFor(g, actOf(cross.source)))).toBe(ix);
  });

  it("a finding's citing provision is the source of its edge in the graph", () => {
    for (const f of findings.values()) expect(findingEdge.get(f.id)?.source).toBe(f.src);
  });
});

describe("one step", () => {
  it("a reference with a finding is dead on the day it holds, and fine before it broke", () => {
    const e = findingEdge.get(probable.id)!;
    const edge = { s: e.source, t: e.target, f: e.finding, live: e.live };
    expect(edgeState(edge, ctx())?.state).toBe("defect");
    const before = probable.brokenSince!.date;
    const dayBefore = new Date(Date.parse(`${before}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10);
    if (!e.live || e.live.from <= dayBefore) expect(edgeState(edge, ctx(dayBefore))?.state).toBe("ok");
    const se = findingEdge.get(signal.id)!;
    const holds = activeFindings([findings.get(signal.id)!], ctx()).length === 1;
    expect(edgeState({ s: se.source, t: se.target, f: se.finding, live: se.live }, ctx())?.state).toBe(holds ? "signal" : "ok");
  });

  it("a reference not yet in force is not a step", () => {
    const e = g.edges.find((x) => x.live && x.live.from > "1990-01-01")!;
    expect(edgeState({ s: e.source, t: e.target, live: e.live }, ctx("1990-01-01"))).toBeNull();
  });

  it("leads from a provision to what it cites, dead references first", () => {
    const e = findingEdge.get(probable.id)!;
    const ix = indexOf(actOf(e.source));
    const steps = stepsOf(ix, e.source, "out", ctx());
    expect(steps[0]!.state).toBe("defect");
    expect(steps.some((s) => s.to === e.target && s.finding === probable.id && s.tier === "probable")).toBe(true);
    for (const s of steps) expect(s.from).toBe(e.source);
    expect(new Set(steps.map((s) => s.to)).size).toBe(steps.length);
  });

  it("a provision's steps include those of the provisions inside it", () => {
    const ix = indexOf("zdsl");
    const inner = stepsOf(ix, "zdsl/chl-84a/al-4/t-1", "out", ctx());
    const outer = stepsOf(ix, "zdsl/chl-84a", "out", ctx());
    for (const s of inner) if (!s.to.startsWith("zdsl/chl-84a/")) expect(outer.some((o) => o.to === s.to)).toBe(true);
    for (const s of outer) expect(s.to.startsWith("zdsl/chl-84a/")).toBe(false);
    expect(outer.some((s) => s.via)).toBe(true);
  });

  it("back: what cites a provision", () => {
    const e = findingEdge.get(probable.id)!;
    const ix = indexOf(actOf(e.source), actOf(e.target));
    const into = stepsOf(ix, e.target, "in", ctx());
    expect(into.some((s) => s.from === e.source && s.to === e.target)).toBe(true);
  });
});

describe("the path view", () => {
  const e = findingEdge.get(probable.id)!;
  const ix = indexOf(actOf(e.source), actOf(e.target));
  const x: Exploration = { root: e.source, open: [], all: [], back: false };

  it("starts with the root and the provisions it cites, one step right", () => {
    const v = explore(ix, x, ctx());
    const root = v.nodes.find((n) => n.id === e.source)!;
    expect(root.depth).toBe(0);
    expect(root.open).toBe(true);
    for (const n of v.nodes) if (n.id !== e.source) expect(n.depth).toBe(1);
    expect(v.steps.length).toBe(Math.min(stepsOf(ix, e.source, "out", ctx()).length, 12));
  });

  it("marks the target of a dead reference as the end of the path", () => {
    const v = explore(ix, x, ctx());
    const dead = v.nodes.find((n) => n.id === e.target)!;
    expect(dead.end).toBe("defect");
    for (const n of v.nodes) if (n.end) expect(v.steps.some((s) => s.to === n.id && s.state !== "ok")).toBe(true);
  });

  it("opening a node adds its references one column further; closing removes them", () => {
    const v0 = explore(ix, x, ctx());
    const next = v0.nodes.find((n) => n.depth === 1 && (n.onward ?? 0) > 0 && v0.steps.filter((s) => s.from === n.id).length === 0);
    expect(next).toBeDefined();
    if (!next) return;
    const opened = toggle(x, next.id);
    const v1 = explore(ix, opened, ctx());
    const fresh = v1.nodes.filter((n) => !v0.nodes.some((o) => o.id === n.id));
    for (const n of fresh) expect(n.depth).toBe(2);
    expect(v1.steps.some((s) => s.from === next.id)).toBe(true);
    expect(explore(ix, toggle(opened, next.id), ctx())).toEqual(v0);
    expect(toggle(x, x.root)).toBe(x);
  });

  it("caps the steps per node and shows them all on request", () => {
    const busy = "kso/chl-351/al-1/t-2"; // 242 references in the export
    const kix = indexOf("kso");
    const k: Exploration = { root: busy, open: [], all: [], back: false };
    const capped = explore(kix, k, ctx());
    const root = capped.nodes.find((n) => n.id === busy)!;
    expect(capped.steps.length).toBe(12);
    expect(root.hidden).toBe(stepsOf(kix, busy, "out", ctx()).length - 12);
    expect(explore(kix, { ...k, all: [busy] }, ctx()).steps.length).toBe(12 + root.hidden);
  });

  it("back puts the root's citers one step left", () => {
    const v = explore(ix, { ...x, root: e.target, back: true }, ctx());
    const citer = v.nodes.find((n) => n.id === e.source)!;
    expect(citer.depth).toBe(-1);
    expect(v.steps.find((s) => s.from === e.source && s.to === e.target)?.back).toBe(true);
    expect(hiddenCiters(ix, { ...x, root: e.target, back: true }, ctx())).toBeGreaterThanOrEqual(0);
  });

  it("the list view holds the same steps as the diagram", () => {
    const v = explore(ix, { ...x, back: true }, ctx());
    const { out, into } = asTree(v, x.root);
    const count = (items: typeof out): number => items.reduce((n, i) => n + 1 + count(i.children), 0);
    expect(count(out) + into.length).toBe(v.steps.length);
  });
});

describe("starting points", () => {
  const acts = new Set(getIndex().acts.map((a) => a.slug));

  it("the default lists acts by dead references on the day", () => {
    const active = activeFindings(findings.values(), ctx());
    const rows = actsByDead(active);
    expect(rows.length).toBeGreaterThan(0);
    for (let i = 1; i < rows.length; i++) expect(rows[i - 1]!.dead >= rows[i]!.dead).toBe(true);
    expect(rows.reduce((n, r) => n + r.dead + r.check, 0)).toBe(active.length);
    expect(activeFindings(findings.values(), ctx("1990-01-01")).length).toBeLessThan(active.length);
  });

  it("from= takes a provision, an act or a finding", () => {
    expect(parseFrom("zdsl/chl-84a/al-4", acts, findings)).toEqual({ type: "node", id: "zdsl/chl-84a/al-4" });
    expect(parseFrom("zdsl", acts, findings)).toEqual({ type: "act", act: "zdsl" });
    expect(parseFrom(probable.id, acts, findings)).toEqual({ type: "node", id: findings.get(probable.id)!.src, finding: probable.id });
    expect(parseFrom("nope/chl-1", acts, findings)).toEqual({ type: "none" });
    expect(parseFrom(null, acts, findings)).toEqual({ type: "none" });
  });
});

describe("labels and search", () => {
  it("splits a label into the provision and the act", () => {
    expect(splitLabel("чл. 84а, ал. 4 от ЗДСл")).toEqual({ head: "чл. 84а, ал. 4", act: "ЗДСл" });
    expect(splitLabel("чл. 1")).toEqual({ head: "чл. 1", act: "" });
    expect(splitLabel("§ 2, ал. 1 от ПЗР на ЗСВ")).toEqual({ head: "§ 2, ал. 1 от ПЗР", act: "ЗСВ" });
  });

  it("finds „чл. 84а, ал. 4 ЗДСл“ with or without „от“", () => {
    expect(citationKey("чл. 84а, ал. 4 ЗДСл")).toBe(citationKey("чл. 84а, ал. 4 от ЗДСл"));
    const ix = indexOf("zdsl");
    expect(searchProvisions(ix, "чл. 84а, ал. 4 ЗДСл", "zdsl")[0]?.id).toBe("zdsl/chl-84a/al-4");
    expect(searchProvisions(ix, "чл. 84а, ал. 4 от ЗДСл", undefined)[0]?.id).toBe("zdsl/chl-84a/al-4");
    expect(searchProvisions(ix, "ч", undefined)).toEqual([]);
    expect(searchProvisions(ix, "чл. 1", "zdsl").length).toBeLessThanOrEqual(8);
  });
});

describe("layout", () => {
  it("puts each step one column right of the last, citers left of the root", async () => {
    const e = findingEdge.get(probable.id)!;
    const ix = indexOf(actOf(e.source), actOf(e.target));
    const v = explore(ix, { root: e.target, open: [], all: [], back: true }, ctx());
    expect(elkGraph(v).children).toHaveLength(v.nodes.length);
    const pos = await layout(v);
    const col = (d: number) => v.nodes.filter((n) => n.depth === d).map((n) => pos[n.id]!.x);
    for (const x of col(-1)) expect(x).toBeLessThan(pos[e.target]!.x);
    for (const x of col(1)) expect(x).toBeGreaterThan(pos[e.target]!.x);
  });
});
