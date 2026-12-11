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
