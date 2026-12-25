// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The benchmark's "tool" condition as a local MCP server over stdio: one tool,
 * check_citation, answering exactly as the site's checker (and /mcp) does.
 *   npx jiti bench/mcp-stdio.ts
 */

import { McpServer } from "@modelcontextprotocol/server";
import { StdioServerTransport } from "@modelcontextprotocol/server/stdio";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { z } from "zod";
import type { Act, Index } from "@murtvi/schema";
import { checkCitation } from "../lib/legal/check";

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = process.env.MURTVI_BENCH_DATA ?? path.resolve(here, "../../../data/export");
const index = JSON.parse(readFileSync(path.join(dir, "index.json"), "utf8")) as Index;
const acts = index.acts.map((a) => JSON.parse(readFileSync(path.join(dir, "acts", `${a.slug}.json`), "utf8")) as Act);
const ds = { index, acts };

const server = new McpServer({ name: "murtvi-bench", version: "1.0.0" });
server.registerTool(
  "check_citation",
  {
    title: "Check a citation",
    description:
      "Checks a citation of a Bulgarian legal provision on a date against the official ДВ texts, with the certified semantics of murtvichlenove.bg. Input: the citation as written („чл. 78а, ал. 1 от ГПК“) and a date YYYY-MM-DD.",
    inputSchema: z.object({ citation: z.string(), date: z.string() }),
  },
  async ({ citation, date }) => ({ content: [{ type: "text" as const, text: JSON.stringify(checkCitation(ds, citation, date, index.asOf)) }] }),
);
await server.connect(new StdioServerTransport());
