<!--
SPDX-FileCopyrightText: 2026 Alethia Labs
SPDX-License-Identifier: CC0-1.0
-->

# Rendering at full-corpus scale (#46)

## What is prerendered

`next build` prerenders only what grows with the number of **acts**:

| Route | Prerendered | Otherwise |
|---|---|---|
| Shell pages (home, lists, about, API docs, feeds, sitemap) | all | – |
| Act front page, change list, Markdown twin, JSON download | every act | – |
| Finding page, Open Graph and Twitter images, Markdown twin | the first `PRERENDER_FINDINGS` (150): proven, then probable, then signal, newest break first | rendered on first request, then cached |
| Unit (provision) pages and their Markdown twins | none | first request |
| Text of an act on a day, ДВ issue diffs, two-date diffs | none | first request (two-date diff: per request, not indexed) |

The rules live in `apps/web/lib/render-budget.ts`. `tests/render-budget.test.ts` fails
when the current corpus, or a projected corpus of 400 laws with 10 000 findings, would
prerender more than `ROUTE_BUDGET` (5 000) routes.

## Measured

`pnpm build` on an Apple M-series laptop (9 workers), 11 December 2026, 7 acts, 22
findings:

| | |
|---|---|
| Prerendered routes | 184 |
| Static generation | 8.0 s |
| Whole build (compile + generate) | 16 s wall |
| `.next` size | 359 MB |

## Budget

| | Today | 400 laws (projected) |
|---|---|---|
| Prerendered routes | 184 | ≈ 4 040 (2 800 act routes + 1 200 finding routes + shell) |
| Static generation | 8 s | ≈ 3 min at today's rate per route |
| Build budget | | **≤ 10 min** on the deploy runner |

The projection is linear in routes. Every act route reads its act from the export once
per worker (the data module caches it), so a larger act makes its own routes slower but
does not slow the others. Without the cap, 10 000 findings would add 80 000 routes:
about 60 minutes at today's rate, past any deploy limit. That is why findings past the
first 150 render on demand.

## When it no longer fits

1. Lower `PRERENDER_FINDINGS`: finding routes are the only part that is not tied to acts.
2. Stop prerendering the Markdown twins of acts (`app/md`): agents ask for few of them.
3. Prerender act front pages only for acts with findings; the rest render on first request.

## Memory: the data layer (#137)

`apps/web/lib/data.ts` does not keep the corpus in memory. One pass over the acts (one act
parsed at a time) writes a cache directory keyed by a fingerprint of the export
(`MURTVI_CACHE_DIR`, default `<tmp>/koigonapisa-cache`; the processes of one build or one
container share it, waiting on a lock while the first one builds it):

| File | In memory | Read by |
|---|---|---|
| `catalog.json` | always: per act summary, ДВ timeline, findings, deliberate references, the references findings name, the days its versions start; span and status of every unit a finding cites | feeds, digest, committees, coverage, sitemap, llms.txt, scrubber stops, citation checks across acts |
| `skeleton/<act>.json` | 16 acts at most | sitemap, links to cited units |
| `search/` (postings, documents, offsets) | the term dictionary and offsets only | /tarsene, /api/v1/search, MCP search |

A full act is parsed when a page or a check needs it and kept in an LRU cache of
`MURTVI_ACT_CACHE_MB` (default 64) of act JSON. The search index is built by the site, not
the export, so the export needs no new file and the index always matches the site's stemmer.
Where `data/export` comes from (`make fetch-export`, an image) does not matter.

Measured by `.github/workflows/web-memory.yml` (`apps/web/bench/memory.ts`; every act loaded
once, ten searches, ten citation checks), 15 December 2026, GitHub Actions runner:

| | acts | peak RSS | heap kept after GC |
|---|---|---|---|
| every act kept (before) | 34 | 746 MB | 370 MB |
| bounded store | 34 | 436 MB with a 256 MB V8 heap limit | 87 MB |
| every act kept (before), the export seven times | 238 | 3 733 MB | 2 403 MB |
| bounded store, the export seven times | 238 | 471 MB with a 256 MB V8 heap limit (673 MB while building the cache) | 164 MB |

Without a heap limit V8 collects lazily and RSS reaches about 1 GB at 238 acts. In
production, set `--max-old-space-size` to hold it near the figures above. Building the cache
takes about 9 s at 34 acts and 50 s at 238 acts, once per export and machine.
