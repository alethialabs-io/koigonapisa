// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { ElkNode } from "elkjs/lib/elk-api";
import type { PathView } from "./labyrinth-paths";

export const NODE_W = 196;
export const NODE_H = 56;

export type Positions = Record<string, { x: number; y: number }>;

/**
 * The ELK input for a path view: layered, left to right, one column per step from the root.
 * Columns are fixed by partition (the root's citers, then the root, then each step), so a
 * reference back into the path never pulls a node out of its column.
 */
export function elkGraph(view: PathView): ElkNode {
  const min = Math.min(0, ...view.nodes.map((n) => n.depth));
  return {
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "RIGHT",
      "elk.partitioning.activate": "true",
      "elk.layered.spacing.nodeNodeBetweenLayers": "140",
      "elk.spacing.nodeNode": "14",
      "elk.layered.nodePlacement.strategy": "BRANDES_KOEPF",
      "elk.layered.nodePlacement.bk.fixedAlignment": "BALANCED",
      "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
      "elk.layered.crossingMinimization.forceNodeModelOrder": "false",
    },
    children: view.nodes.map((n) => ({
      id: n.id,
      width: NODE_W,
      height: NODE_H,
      layoutOptions: { "elk.partitioning.partition": String(n.depth - min) },
    })),
    edges: view.steps.map((s, i) => ({ id: `e${i}`, sources: [s.from], targets: [s.to] })),
  };
}

/** Node positions from ELK (elk.bundled runs in the browser and in vitest alike). */
export async function layout(view: PathView): Promise<Positions> {
  const { default: ELK } = await import("elkjs/lib/elk.bundled.js");
  const out = await new ELK().layout(elkGraph(view));
  const pos: Positions = {};
  for (const c of out.children ?? []) pos[c.id] = { x: c.x ?? 0, y: c.y ?? 0 };
  return pos;
}
