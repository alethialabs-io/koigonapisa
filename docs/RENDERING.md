<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Rendering at full-corpus scale (#46)

## What is prerendered

`next build` prerenders only what grows with the number of **acts**:

| Route | Prerendered | Otherwise |
|---|---|---|
| Shell pages (home, lists, about, API docs, feeds, sitemap) | all | – |
| Change list, Markdown twin, JSON download | every act | – |
| Act front page, per day (`?den=`) | none | first request, then [the page cache](#the-page-cache) |
| Finding page, Open Graph and Twitter images, Markdown twin | the first `PRERENDER_FINDINGS` (150): proven, then probable, then signal, newest break first | rendered on first request, then cached |
| Unit (provision) pages, per day (`?den=`) | none | first request, then [the page cache](#the-page-cache) |
| Markdown twins of units | none | first request |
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

## The page cache

The act page and the provision pages are drawn on the server for their day (docs/DESIGN.md
„Performance budget“). Drawing ЗСВ's page takes about 70 ms on a 4-core runner and up to 2 s on
the site's one vCPU, so they are not drawn per request: each is rendered on its first request and
then served from Next's page cache (ISR with `dynamicParams`, no revalidation: the export changes
only with a deploy, which starts a new container).

- **A day is a path.** Next caches pages by path, not query, so `proxy.ts` rewrites
  `/akt/{slug}[/{unit…}]?den={day}` to the route `/akt/{slug}/den/{day}[/{unit…}]`
  (`lib/act-day.ts`); the address bar keeps `?den=`, and the route asked for directly redirects
  to it. Without `?den=` the page is the export's day. Each exact day is its own entry: the page
  shows the day chosen, so days are not merged into the version that applies.
- **Memory only, bounded.** `cacheMaxMemorySize` is `MURTVI_PAGE_CACHE_MB` (default 160 MB,
  counted as HTML characters plus RSC bytes, so up to about twice that in RSS) and
  `experimental.isrFlushToDisk` is off: nothing is written to the container's disk, where
  every day of every act and unit would pile up. The least recently used page goes first. With
  the act LRU (`MURTVI_ACT_CACHE_MB`, 128 MB of JSON) this stays well inside the 1 GiB heap.
  ЗСВ's page is about 2.5 MB in the cache, a provision page 0.2–0.5 MB.
- **Per replica.** Each container has its own cache, so the first request for a page on a
  replica renders it (as before); every later one is a cache hit.
- **Headers.** Act and provision pages carry `Cache-Control: public, max-age=0, s-maxage=86400`
  (browsers keep them and revalidate with the ETag; a CDN may keep them a day) and
  `CDN-Cache-Control` as before (`lib/cdn-cache.ts`).

## Memory: the data layer (#137)

`apps/web/lib/data.ts` does not keep the corpus in memory. One pass over the acts (one act
parsed at a time) writes a cache directory keyed by a fingerprint of the export
(`MURTVI_CACHE_DIR`, default `<tmp>/koigonapisa-cache`; the processes of one build or one
container share it, waiting on a lock while the first one builds it):

| File | In memory | Read by |
|---|---|---|
| `catalog.json` | always: per act summary, ДВ timeline, findings, deliberate references, the references findings name, the days its versions start; span and status of every unit a finding cites | feeds, digest, committees, coverage, sitemap, llms.txt, scrubber stops, citation checks across acts |
| `skeleton/<act>.json` | 16 acts at most | sitemap, links to cited units |
| `search/` (postings, documents, offsets, lengths, unit lists: docs/SEARCH.md) | the term dictionary, vocabulary, lengths and offsets | /tarsene, the home search, the palette, /api/v1/search, MCP search |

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
