// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/** OpenAPI 3.1 description of the static JSON API. Schemas are $refs into the export contract. */
export function openApi(siteUrl: string, demo: boolean) {
  const schema = (def: string) => ({ $ref: `${siteUrl}/api/v1/schema.json#/$defs/${def}` });
  const json = (s: object, description: string) => ({ description, content: { "application/json": { schema: s } } });
  return {
    openapi: "3.1.0",
    jsonSchemaDialect: "https://json-schema.org/draft/2020-12/schema",
    info: {
      title: "koigonapisa.bg API",
      version: "1.0.0",
      summary: "Cross-references in Bulgarian legislation, checked with Lean 4 proofs.",
      description:
        (demo ? "DEMO DEPLOYMENT: every act is fictional. " : "") +
        "Read-only static JSON. Every finding carries a tier (proven, probable, signal). Lean proves that, given the recorded facts, the rule returns the verdict; it does not prove that the facts were read correctly. Quote the tier and this boundary with any finding. An MCP server is available at /mcp. Rate limits per client and minute: check 60, check-decree 20, search 120, /mcp 60; responses carry RateLimit-* headers and a refusal is 429 with Retry-After. The static JSON files and the dataset releases are not limited: use them for bulk access.",
      license: { name: "CC0-1.0 (data)", identifier: "CC0-1.0" },
      contact: { name: "Alethia Labs", url: "https://alethialabs.io" },
    },
    servers: [{ url: siteUrl }],
    paths: {
      "/api/v1/index.json": { get: { operationId: "getIndex", summary: "Act index and totals", responses: { "200": json(schema("Index"), "Index") } } },
      "/api/v1/acts/{slug}.json": {
        get: {
          operationId: "getAct",
          summary: "Full act: units with versions, references (each with its kernel-checked verdict on asOf, or why it has none), findings, ДВ timeline",
          parameters: [{ name: "slug", in: "path", required: true, schema: schema("ActSlug") }],
          responses: { "200": json(schema("Act"), "Act"), "404": { description: "Unknown act" } },
        },
      },
      "/api/v1/findings/{id}.json": {
        get: {
          operationId: "getFinding",
          summary: "One finding with its trust boundary and permalink",
          parameters: [{ name: "id", in: "path", required: true, schema: { type: "string" } }],
          responses: {
            "200": json(
              {
                type: "object",
                required: ["finding", "trustBoundary", "permalink", "demo"],
                properties: {
                  finding: schema("Finding"),
                  demo: { type: "boolean" },
                  permalink: { type: "string", format: "uri" },
                  trustBoundary: { type: "object", properties: { bg: { type: "string" }, en: { type: "string" } } },
                },
              },
              "Finding",
            ),
            "404": { description: "Unknown finding" },
          },
        },
      },
      "/api/v1/check": {
        get: {
          operationId: "checkCitation",
          summary: "Check one citation on one day („Провери препратка“)",
          description:
            "Parses a Bulgarian citation and applies the certified checker's rule on the given day. An act outside the corpus returns type 'uncovered', never a verdict. A verdict carries its tier (the backing finding's, else 'signal') and the trust boundary. When the cited unit has a certified timeline, `kernel` names the Lean theorem that fixes the unit's verdict on every day (via Murtvi.timeline_at) and whether it agrees with this answer.",
          parameters: [
            { name: "q", in: "query", required: true, schema: { type: "string", maxLength: 300 }, example: "чл. 45, ал. 2 от ЗЗД" },
            { name: "date", in: "query", required: false, schema: { type: "string", format: "date" }, description: "Default: today in Sofia" },
          ],
          responses: {
            "200": json(
              {
                type: "object",
                required: ["demo", "result"],
                properties: {
                  demo: { type: "boolean" },
                  result: {
                    type: "object",
                    required: ["type"],
                    properties: {
                      type: { enum: ["empty", "unparsed", "bad-date", "no-act", "uncovered", "ambiguous", "before-seed", "verdict"] },
                      verdict: { enum: ["ok", "act-repealed", "dangling", "repealed", "ks-voided", "pending", "absent", "ambiguous"] },
                      tier: schema("Tier"),
                    },
                  },
                  trustBoundary: { type: "object", properties: { bg: { type: "string" }, en: { type: "string" } } },
                },
              },
              "Check result",
            ),
          },
        },
      },
      "/api/v1/check-decree": {
        post: {
          operationId: "checkDecree",
          summary: "Check every citation in a penalty decree („Провери наказателно постановление“)",
          description:
            "Reads a pasted наказателно постановление (or any text), finds every provision it cites (chains such as „чл. 6, ал. 1 и ал. 2 вр. чл. 183 от …“, „от същия закон“), finds the violation and decree dates, and checks each provision on the violation date with the rule of /api/v1/check. `later` lists a different verdict on the decree date or today. Acts outside the corpus are 'uncovered'. The text is neither logged nor stored; send it in the body, never in a URL.",
          requestBody: {
            required: true,
            content: {
              "application/json": {
                schema: {
                  type: "object",
                  required: ["text"],
                  properties: { text: { type: "string", maxLength: 20000 }, date: { type: "string", format: "date", description: "Violation date; default: read from the text" } },
                },
              },
            },
          },
          responses: {
            "200": json(
              {
                type: "object",
                required: ["demo", "result"],
                properties: {
                  demo: { type: "boolean" },
                  result: {
                    type: "object",
                    required: ["type"],
                    properties: {
                      type: { enum: ["empty", "bad-date", "no-citations", "decree"] },
                      date: { type: "string", format: "date" },
                      dateSource: { enum: ["given", "found", "guessed", "today"] },
                      links: { type: "array", items: { type: "object", properties: { citation: { type: "object" }, count: { type: "integer" }, result: { type: "object" }, later: { type: "array" } } } },
                    },
                  },
                },
              },
              "Decree check",
            ),
            "400": { description: "Malformed body" },
            "413": { description: "Text too long" },
          },
        },
      },
      "/api/v1/search": {
        get: {
          operationId: "search",
          summary: "Full-text search over every version of every provision",
          description: "Bulgarian light stemming (articles, plurals, final vowels); every term must match. A query that reads as a citation of a covered act also returns `jump`. `historic` marks hits whose words occur only in a version not in force on the dataset date.",
          parameters: [
            { name: "q", in: "query", required: true, schema: { type: "string", maxLength: 200 }, example: "срок за обжалване" },
            { name: "limit", in: "query", required: false, schema: { type: "integer", minimum: 1, maximum: 100 } },
            { name: "offset", in: "query", required: false, schema: { type: "integer", minimum: 0 } },
          ],
          responses: { "200": json({ type: "object", required: ["query", "hits", "total"], properties: { query: { type: "string" }, total: { type: "integer" }, jump: { type: "object" }, hits: { type: "array", items: { type: "object" } } } }, "Search result") },
        },
      },
      "/api/v1/graph.json": { get: { operationId: "getGraph", summary: "Citation graph", responses: { "200": json(schema("Graph"), "Graph") } } },
      "/api/v1/schema.json": { get: { operationId: "getSchema", summary: "JSON Schema 2020-12 of the export contract", responses: { "200": { description: "JSON Schema" } } } },
    },
  };
}
