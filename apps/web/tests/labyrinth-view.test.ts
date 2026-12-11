// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getGraph } from "@/lib/data";
import { egoGraph, neighbourhood, searchNodes } from "@/lib/labyrinth-view";
import { yearTicks } from "@/lib/year-ticks";
import { layout } from "@/lib/labyrinth-layout";

const g = getGraph();

describe("labyrinth view", () => {
  it("the default view is small and keeps every finding edge", () => {
    const v = neighbourhood(g);
    expect(v.nodes.length).toBeLessThan(600);
    const withFinding = g.edges.filter((e) => e.finding).length;
    expect(v.edges.filter((e) => e.finding).length).toBe(withFinding);
    const ids = new Set(v.nodes.map((n) => n.id));
    for (const e of v.edges) expect(ids.has(e.source) && ids.has(e.target)).toBe(true);
  });

  it("the page payload stays far under the full graph", () => {
    const size = (x: unknown) => JSON.stringify(x).length;
    expect(size(neighbourhood(g))).toBeLessThan(size(g) / 10);
  });

  it("focus is capped by depth and size", () => {
    const start = g.edges.find((e) => e.finding)!.source;
    const v = egoGraph(g, start, () => true, 3, 50);
    expect(v.nodes.length).toBeLessThanOrEqual(50);
    expect(v.nodes.some((n) => n.id === start)).toBe(true);
  });

  it("search needs two letters and caps the list", () => {
    expect(searchNodes(g, "ч")).toEqual([]);
    expect(searchNodes(g, "ГПК").length).toBeLessThanOrEqual(30);
    expect(searchNodes(g, "чл. 78а от ГПК")[0]?.label).toContain("78а");
  });
});

describe("scrubber year labels", () => {
  it("never crowd and always show the latest year", () => {
    const days = ["1998-01-01", "1999-01-01", "2000-01-01", "2001-01-01", ...Array.from({ length: 96 }, (_, k) => `${2002 + Math.floor(k / 4)}-0${(k % 4) + 1}-01`)];
    const ticks = yearTicks(days);
    for (let k = 1; k < ticks.length; k++) expect((ticks[k]!.i - ticks[k - 1]!.i) / (days.length - 1)).toBeGreaterThanOrEqual(0.05);
    expect(ticks.at(-1)!.y).toBe(days.at(-1)!.slice(0, 4));
  });
});

describe("server layout of the overview", () => {
  it("gives every node a finite, deterministic position", () => {
    const g = {
      nodes: ["a", "b", "c"].map((id) => ({ id, act: "x", label: id, inDegree: 1 })),
      edges: [
        { source: "a", target: "b" },
        { source: "b", target: "c" },
      ],
    } as unknown as Parameters<typeof layout>[0];
    const p = layout(g);
    expect(Object.keys(p).sort()).toEqual(["a", "b", "c"]);
    for (const [x, y] of Object.values(p)) expect(Number.isFinite(x) && Number.isFinite(y)).toBe(true);
    expect(layout(g)).toEqual(p);
  });
});
