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
      title: "Мъртви членове API",
      version: "1.0.0",
      summary: "Cross-references in Bulgarian legislation, checked with Lean 4 proofs.",
      description:
        (demo ? "DEMO DEPLOYMENT: every act is fictional. " : "") +
        "Read-only static JSON. Every finding carries a tier (proven, probable, signal). Lean proves that, given the recorded facts, the rule returns the verdict; it does not prove that the facts were read correctly. Quote the tier and this boundary with any finding. An MCP server is available at /mcp.",
      license: { name: "CC0-1.0 (data)", identifier: "CC0-1.0" },
      contact: { name: "Alethia Labs", url: "https://alethialabs.io" },
    },
    servers: [{ url: siteUrl }],
    paths: {
      "/api/v1/index.json": { get: { operationId: "getIndex", summary: "Act index and totals", responses: { "200": json(schema("Index"), "Index") } } },
      "/api/v1/acts/{slug}.json": {
        get: {
          operationId: "getAct",
          summary: "Full act: units with versions, references, findings, ДВ timeline",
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
      "/api/v1/graph.json": { get: { operationId: "getGraph", summary: "Citation graph", responses: { "200": json(schema("Graph"), "Graph") } } },
      "/api/v1/schema.json": { get: { operationId: "getSchema", summary: "JSON Schema 2020-12 of the export contract", responses: { "200": { description: "JSON Schema" } } } },
    },
  };
}
