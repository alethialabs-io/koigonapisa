// SPDX-FileCopyrightText: 2026 Borislav Borisov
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
        "Read-only static JSON. Every finding carries a tier (proven, probable, signal). Lean proves that, given the recorded facts, the rule returns the verdict; it does not prove that the facts were read correctly. Quote the tier and this boundary with any finding. An MCP server is available at /mcp. Rate limits per client and minute: check 60, check-decree 20, search 120, acts and findings lists 120, /mcp 60; responses carry RateLimit-* headers and a refusal is 429 with Retry-After. The static JSON files and the dataset releases are not limited: use them for bulk access. The acts and findings lists page with limit and offset and carry an RFC 8288 Link header (first, prev, next, last).",
      license: { name: "CC0-1.0 (data)", identifier: "CC0-1.0" },
      contact: { name: "Borislav Borisov", url: "https://github.com/alethialabs-io/koigonapisa", email: "inquiry@koigonapisa.bg" },
    },
    servers: [{ url: siteUrl }],
    paths: {
      "/api/v1/index.json": { get: { operationId: "getIndex", summary: "Act index and totals", responses: { "200": json(schema("Index"), "Index") } } },
      "/api/v1/acts": {
        get: {
          operationId: "listActs",
          summary: "Acts, filtered and sorted as on /aktove",
          description: "The site's act filters. Each filter takes several values, comma-separated or repeated; values of one filter are ORed, filters are ANDed. Figures that stand for the corpus are over curated acts only (`vid=kurirani`).",
          parameters: [
            { name: "q", in: "query", schema: { type: "string", maxLength: 200 }, description: "Abbreviation or title" },
            { name: "vid", in: "query", schema: { type: "string" }, description: "Curation: kurirani, avtomatichni" },
            { name: "problemi", in: "query", schema: { type: "string" }, description: "da (any), yurist, veroyatno, za-proverka, ne" },
            { name: "defekt", in: "query", schema: { type: "string" }, description: "Kind of problem: dangling, absent, repealed, act-repealed, pending, ks-voided, ks-partial, misdirected, ambiguous, orphan-delegation, expired-deadline, cycle" },
            { name: "komisia", in: "query", schema: { type: "string" }, description: "Committee id of the National Assembly (parliament.bg)" },
            { name: "tip", in: "query", schema: { type: "string" }, description: "Kind of act: konstitutsiya, kodeks, zakon, zid, pravilnik, naredba, postanovlenie, reshenie-ks, other" },
            { name: "izvor", in: "query", schema: { type: "string" }, description: "Base text: dv, seed, unknown" },
            { name: "ot", in: "query", schema: { type: "integer" }, description: "Promulgated in or after this year" },
            { name: "do", in: "query", schema: { type: "integer" }, description: "Promulgated in or before this year" },
            { name: "podredba", in: "query", schema: { enum: ["act", "references", "proven", "probable", "signal", "lastDv", "consolidation"] } },
            { name: "red", in: "query", schema: { enum: ["asc", "desc"] } },
            { name: "limit", in: "query", schema: { type: "integer", minimum: 1, maximum: 500, default: 100 } },
            { name: "offset", in: "query", schema: { type: "integer", minimum: 0 } },
          ],
          responses: { "200": json({ type: "object", required: ["total", "acts"], properties: { asOf: { type: "string" }, total: { type: "integer" }, limit: { type: "integer" }, offset: { type: "integer" }, filter: { type: "object" }, acts: { type: "array", items: schema("ActSummary") } } }, "Acts") },
        },
      },
      "/api/v1/findings": {
        get: {
          operationId: "listFindings",
          summary: "Findings, filtered, oldest break first",
          description: "Every finding with its tier, kind, the day it broke, the ДВ issue and the Lean theorem it rests on. Quote the tier with any finding: „probable“ is not confirmed by a lawyer.",
          parameters: [
            { name: "akt", in: "query", schema: { type: "string" }, description: "Act slugs, e.g. zzd,gpk" },
            { name: "komisia", in: "query", schema: { type: "string" }, description: "Committee ids" },
            { name: "vid", in: "query", schema: { type: "string" }, description: "kurirani, avtomatichni" },
            { name: "problemi", in: "query", schema: { type: "string" }, description: "Tier: yurist, veroyatno, za-proverka" },
            { name: "defekt", in: "query", schema: { type: "string" }, description: "Kind of problem" },
            { name: "ot", in: "query", schema: { type: "integer" }, description: "Broke in or after this year" },
            { name: "do", in: "query", schema: { type: "integer" }, description: "Broke in or before this year" },
            { name: "limit", in: "query", schema: { type: "integer", minimum: 1, maximum: 500, default: 100 } },
            { name: "offset", in: "query", schema: { type: "integer", minimum: 0 } },
          ],
          responses: { "200": json({ type: "object", required: ["total", "findings"], properties: { asOf: { type: "string" }, total: { type: "integer" }, findings: { type: "array", items: { type: "object", properties: { id: { type: "string" }, act: { type: "string" }, src: { type: "string" }, tgt: { type: "string" }, kind: { type: "string" }, tier: { enum: ["proven", "probable", "signal"] }, brokenSince: { type: ["object", "null"] }, theorem: { type: ["string", "null"] }, dv: { type: ["string", "null"] }, url: { type: "string" }, json: { type: "string" } } } } } }, "Findings") },
        },
      },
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
          summary: "The site's search engine: citation jump, acts, problems and full text",
          description:
            "One query, four groups (docs/SEARCH.md). `jump`: the provision a citation names, typed in any order or spelling („чл. 189з ЗДвП“, „189з здвп“, „ЗДвП 189з ал. 2“, „§ 5 ПЗР ЗППЦК“, „chl 45 zzd“); `exact` is false when the act lacks that provision and the jump goes to the closest one above it. `acts`: by abbreviation, title or nickname, with typos and in Latin letters. `findings`: the problems of the cited provision or act, or whose explanation has the words. `hits`: BM25 over the stemmed text of every version of every provision; `marks` are [start, end) offsets of the matched words in `snippet`; `historic` marks hits whose words occur only in a version not in force on the dataset date. `understood` is the query transliterated from Latin letters, `suggestion` a spelling that finds more, `within` the act a query was limited to when it starts or ends with its abbreviation. Groups other than `hits` come with the first page only.",
          parameters: [
            { name: "q", in: "query", required: true, schema: { type: "string", maxLength: 200 }, example: "189з здвп" },
            { name: "limit", in: "query", required: false, schema: { type: "integer", minimum: 1, maximum: 100, default: 20 } },
            { name: "offset", in: "query", required: false, schema: { type: "integer", minimum: 0 } },
            { name: "page", in: "query", required: false, schema: { type: "integer", minimum: 1 }, description: "Instead of offset: (page − 1) × limit." },
            { name: "mode", in: "query", required: false, schema: { type: "string", enum: ["instant"] }, description: "Search as you type: complete the last word, five hits by default." },
          ],
          responses: {
            "200": json(
              {
                type: "object",
                required: ["query", "acts", "provisions", "findings", "hits", "total"],
                properties: {
                  query: { type: "string" },
                  understood: { type: "string" },
                  top: { type: "string", enum: ["jump", "act"] },
                  jump: { type: "object", properties: { act: { type: "string" }, slug: { type: "string" }, label: { type: "string" }, exact: { type: "boolean" }, url: { type: "string" } } },
                  within: { type: "object" },
                  acts: { type: "array", items: { type: "object" } },
                  provisions: { type: "array", items: { type: "object" } },
                  findings: { type: "array", items: { type: "object" } },
                  total: { type: "integer" },
                  partial: { type: "boolean" },
                  suggestion: { type: "string" },
                  hits: { type: "array", items: { type: "object", properties: { act: { type: "string" }, slug: { type: "string" }, label: { type: "string" }, snippet: { type: "string" }, marks: { type: "array", items: { type: "array", items: { type: "integer" } } }, historic: { type: "boolean" }, url: { type: "string" } } } },
                },
              },
              "Search result",
            ),
          },
        },
      },
      "/api/v1/graph.json": { get: { operationId: "getGraph", summary: "Citation graph", responses: { "200": json(schema("Graph"), "Graph") } } },
      "/api/v1/schema.json": { get: { operationId: "getSchema", summary: "JSON Schema 2020-12 of the export contract", responses: { "200": { description: "JSON Schema" } } } },
    },
  };
}
