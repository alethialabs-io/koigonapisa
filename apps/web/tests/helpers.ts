// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { Act, Index } from "@murtvi/schema";

const here = path.dirname(fileURLToPath(import.meta.url));
export const REPO = path.resolve(here, "../../..");
export const DEMO = path.join(REPO, "data/demo/export");

export const readJson = (p: string): unknown => JSON.parse(readFileSync(p, "utf8"));

export function demoFiles(): { file: string; def: "Index" | "Act" | "Graph" }[] {
  return [
    { file: path.join(DEMO, "index.json"), def: "Index" },
    { file: path.join(DEMO, "graph.json"), def: "Graph" },
    ...readdirSync(path.join(DEMO, "acts")).map((f) => ({ file: path.join(DEMO, "acts", f), def: "Act" as const })),
  ];
}

export function demoDataset(): { index: Index; acts: Act[] } {
  const index = readJson(path.join(DEMO, "index.json")) as Index;
  const acts = index.acts.map((a) => readJson(path.join(DEMO, "acts", `${a.slug}.json`)) as Act);
  return { index, acts };
}
