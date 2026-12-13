// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { createMcpHandler } from "mcp-handler";
import { LIMITS, limited } from "@/lib/rate-limit";
import { z } from "zod";
import { getActs, getIndex, getTimelines, knownFrom } from "@/lib/data";
import { todayInSofia } from "@/lib/legal/check";
import {
  toolGetAct,
  toolGetFinding,
  toolGetProvision,
  toolListFindings,
  toolResolveCitation,
  toolCheckDecree,
  toolValidateCitations,
  toolSearch,
  type Dataset,
} from "@/lib/mcp-tools";

/** Read-only MCP server over Streamable HTTP at /mcp. No auth: the data is CC0. */
export const dynamic = "force-dynamic";

const dataset = (): Dataset => ({ index: getIndex(), acts: getActs() });
const result = (value: object) => ({
  content: [{ type: "text" as const, text: JSON.stringify(value, null, 2) }],
  structuredContent: value as Record<string, unknown>,
});
const readOnly = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const date = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional().describe("Day to evaluate on, YYYY-MM-DD. Defaults to the dataset's as-of date.");

const handler = createMcpHandler(
  (server) => {
    server.registerTool(
      "search",
      {
        title: "Search acts, provisions and findings",
        description: "Full-text search over act titles and acronyms, provision text and findings. Findings come with tier and trust boundary.",
        inputSchema: z.object({ query: z.string().min(1).max(200), limit: z.number().int().min(1).max(50).optional() }),
        annotations: readOnly,
      },
      async ({ query, limit }) => result(toolSearch(dataset(), query, limit)),
    );
    server.registerTool(
      "get_act",
      {
        title: "Get an act",
        description: "An act's summary, health, ДВ amendment timeline, provisions with status on the date, and findings active on the date.",
        inputSchema: z.object({ slug: z.string().min(1).max(80).describe("Act slug, e.g. 'zpp'"), date }),
        annotations: readOnly,
      },
      async ({ slug, date: d }) => result(toolGetAct(dataset(), slug, d)),
    );
    server.registerTool(
      "get_provision",
      {
        title: "Get a provision on a date",
        description: "The version of a provision in force on the date (point-in-time), its references and the findings that apply.",
        inputSchema: z.object({
          act: z.string().min(1).max(80).describe("Act slug or acronym, e.g. 'zpp' or 'ЗПП'"),
          path: z.string().min(1).max(120).describe("Slug like 'chl-5/al-1' or citation like 'чл. 5, ал. 1'"),
          date,
        }),
        annotations: readOnly,
      },
      async ({ act, path, date: d }) => result(toolGetProvision(dataset(), act, path, d)),
    );
    server.registerTool(
      "resolve_citation",
      {
        title: "Resolve a Bulgarian citation",
        description: "Parse a citation such as 'чл. 45, ал. 2 от ЗПП' and say where it leads on the date: a provision in force, a repealed or voided one, or nothing.",
        inputSchema: z.object({ text: z.string().min(1).max(300), date }),
        annotations: readOnly,
      },
      async ({ text, date: d }) => result(toolResolveCitation(dataset(), text, d)),
    );
    server.registerTool(
      "check_decree",
      {
        title: "Check a penalty decree",
        description:
          "Find every provision a Bulgarian penalty decree (наказателно постановление) or similar text cites, and check each on the violation date: in force, repealed, declared unconstitutional, not yet in force, or never existed. The violation date is read from the text unless given. Acts outside the corpus come back as 'uncovered', never as in order. Each verdict names its Lean theorem when one exists. Information, not legal advice.",
        inputSchema: z.object({
          text: z.string().min(1).max(20000),
          date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional().describe("Violation date, YYYY-MM-DD. Default: read from the text, else today."),
        }),
        annotations: readOnly,
      },
      async ({ text, date: d }) => result(toolCheckDecree({ ...dataset(), timelines: getTimelines, knownFrom }, text, d, todayInSofia())),
    );
    server.registerTool(
      "validate_citations",
      {
        title: "Validate citations in a text",
        description:
          "Check every Bulgarian legal citation in a text (for example your own draft answer) on one day: flags 'invented' (no version of the act ever had it), 'repealed', 'act-repealed', 'ks-voided' (declared unconstitutional), 'pending' (not yet in force), 'absent'; 'uncovered' means the act is outside the corpus and nothing is claimed. Run it before quoting Bulgarian law. Checks existence and force only, not content.",
        inputSchema: z.object({ text: z.string().min(1).max(20000), date }),
        annotations: readOnly,
      },
      async ({ text, date: d }) => result(toolValidateCitations({ ...dataset(), timelines: getTimelines, knownFrom }, text, d)),
    );
    server.registerTool(
      "list_findings",
      {
        title: "List findings",
        description: "Findings filtered by act, tier, kind and the date on which they apply. Each carries its tier and the trust-boundary sentence.",
        inputSchema: z.object({
          act: z.string().max(80).optional(),
          tier: z.enum(["proven", "probable", "signal"]).optional(),
          kind: z.string().max(40).optional(),
          date,
          limit: z.number().int().min(1).max(200).optional(),
        }),
        annotations: readOnly,
      },
      async (filters) => result(toolListFindings(dataset(), filters)),
    );
    server.registerTool(
      "get_finding",
      {
        title: "Get a finding",
        description: "One finding with its Lean proof, source anchors, tier and trust boundary.",
        inputSchema: z.object({ id: z.string().min(1).max(200) }),
        annotations: readOnly,
      },
      async ({ id }) => result(toolGetFinding(dataset(), id)),
    );
  },
  {
    serverInfo: { name: "koigonapisa", version: "0.1.0" },
    instructions:
      "koigonapisa.bg: checks cross-references in Bulgarian legislation. When you quote a finding, always state its tier (Proven / Probable / Signal) and its trust boundary: Lean proves the rule given the facts, not that the facts were read correctly. If a result says demo: true, the acts are fictional.",
  },
);

const limitedHandler = limited(LIMITS.mcp, handler);

export { limitedHandler as GET, limitedHandler as POST, limitedHandler as DELETE };
