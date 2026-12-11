// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import Graph from "graphology";
import forceAtlas2 from "graphology-layout-forceatlas2";
import type { Graph as GraphData } from "@murtvi/schema";

import { FA2_ITERATIONS, seedPosition, type Positions } from "./labyrinth-seed";

export type { Positions };

/**
 * ForceAtlas2 positions for a view. The /labirint overview is laid out once on the server, so
 * the browser only draws it (the layout was ~2 s of main-thread work on a phone).
 */
export function layout(g: GraphData): Positions {
  const graph = new Graph({ type: "directed", multi: true });
  const acts = [...new Set(g.nodes.map((n) => n.act))];
  g.nodes.forEach((n, i) => {
    const [x, y] = seedPosition(g.nodes, i, acts);
    graph.addNode(n.id, { x, y, size: 3 + Math.sqrt(n.inDegree ?? 0) * 1.5 });
  });
  for (const e of g.edges) if (graph.hasNode(e.source) && graph.hasNode(e.target)) graph.addDirectedEdge(e.source, e.target);
  forceAtlas2.assign(graph, {
    iterations: FA2_ITERATIONS,
    settings: { ...forceAtlas2.inferSettings(graph), gravity: 1.5, slowDown: 4, barnesHutOptimize: graph.order > 300 },
  });
  const out: Positions = {};
  graph.forEachNode((id, a) => {
    out[id] = [Math.round((a.x as number) * 1000) / 1000, Math.round((a.y as number) * 1000) / 1000];
  });
  return out;
}
