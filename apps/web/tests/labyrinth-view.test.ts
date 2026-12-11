// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getGraph } from "@/lib/data";
import { egoGraph, neighbourhood, searchNodes } from "@/lib/labyrinth-view";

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
