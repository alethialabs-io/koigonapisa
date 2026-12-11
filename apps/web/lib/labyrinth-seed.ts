// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Graph as GraphData } from "@murtvi/schema";

export type Positions = Record<string, [number, number]>;

/** The seed placement: acts in sectors of a circle, so related provisions start together. */
export function seedPosition(nodes: GraphData["nodes"], i: number, actList: string[]): [number, number] {
  const n = nodes[i]!;
  const sector = (actList.indexOf(n.act) / Math.max(actList.length, 1)) * Math.PI * 2;
  const angle = sector + (i % 7) * 0.25;
  const r = 1 + (i % 3) * 0.4;
  return [Math.cos(angle) * r, Math.sin(angle) * r];
}

export const FA2_ITERATIONS = 80;
