// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Graph } from "@murtvi/schema";

/**
 * What the labyrinth draws. The whole corpus graph (7k+ units) is too much to lay out and read
 * in a browser, so the page shows:
 *  - by default, the neighbourhood of every finding: the units on both ends of each defective
 *    reference and up to `perNode` of their neighbours;
 *  - on focus, the units a provision leads to (and is led to from), up to `maxDepth` hops and
 *    `maxNodes` units, taken from the full graph, which the client fetches only then.
 */
export function neighbourhood(g: Graph, perNode = 6): Graph {
  const core = new Set<string>();
  for (const e of g.edges) if (e.finding) core.add(e.source).add(e.target);
  const adj = new Map<string, string[]>();
  for (const e of g.edges) {
    adj.set(e.source, [...(adj.get(e.source) ?? []), e.target]);
    adj.set(e.target, [...(adj.get(e.target) ?? []), e.source]);
  }
  const keep = new Set(core);
  for (const c of core) for (const n of (adj.get(c) ?? []).slice(0, perNode)) keep.add(n);
  return restrict(g, keep);
}

/** Breadth-first both ways from `start` over the edges live on `day`, capped. */
export function egoGraph(g: Graph, start: string, live: (e: Graph["edges"][number]) => boolean, maxDepth = 3, maxNodes = 200): Graph {
  const out = new Map<string, string[]>();
  const inc = new Map<string, string[]>();
  for (const e of g.edges) {
    if (!live(e)) continue;
    out.set(e.source, [...(out.get(e.source) ?? []), e.target]);
    inc.set(e.target, [...(inc.get(e.target) ?? []), e.source]);
  }
  const depth = new Map([[start, 0]]);
  const queue = [start];
  while (queue.length && depth.size < maxNodes) {
    const cur = queue.shift()!;
    const d = depth.get(cur)!;
    if (d >= maxDepth) continue;
    for (const nx of [...(out.get(cur) ?? []), ...(inc.get(cur) ?? [])]) {
      if (depth.has(nx)) continue;
      depth.set(nx, d + 1);
      queue.push(nx);
      if (depth.size >= maxNodes) break;
    }
  }
  return restrict(g, new Set(depth.keys()));
}

function restrict(g: Graph, keep: Set<string>): Graph {
  return {
    ...g,
    nodes: g.nodes.filter((n) => keep.has(n.id)),
    edges: g.edges.filter((e) => keep.has(e.source) && keep.has(e.target)),
  };
}

/** Labels matching `q` (case-insensitive), at most `limit`, shortest first. */
export function searchNodes(g: Pick<Graph, "nodes">, q: string, limit = 30): { id: string; label: string }[] {
  const needle = q.trim().toLocaleLowerCase("bg");
  if (needle.length < 2) return [];
  return g.nodes
    .filter((n) => n.label.toLocaleLowerCase("bg").includes(needle))
    .sort((a, b) => a.label.length - b.label.length)
    .slice(0, limit)
    .map((n) => ({ id: n.id, label: n.label }));
}
