// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Rendering budget (#46). What `next build` prerenders, and what it leaves to the first
 * request (rendered once, then cached like a static page: `dynamicParams = true`).
 *
 * Prerendered: the shell pages, every act's front page and change list, and the findings
 * people are most likely to open first (proven before probable before signal, newest
 * break first), up to PRERENDER_FINDINGS. Everything else (unit pages, the text of an
 * act on a day, ДВ issue diffs, older findings) renders on first request. The build then
 * grows with the number of acts, not with the number of units or findings: see
 * docs/RENDERING.md for the numbers.
 */

import type { Finding } from "@murtvi/schema";

/** Findings prerendered at build time (each is 4 routes per language: page, two images, Markdown). */
export const PRERENDER_FINDINGS = 150;

/** Routes a build may prerender at most; the test fails above it. */
export const ROUTE_BUDGET = 5000;

const TIER_RANK = { proven: 0, probable: 1, signal: 2 } as const;

/** The findings worth prerendering, most important first. */
export function prerenderedFindings(all: Finding[], cap = PRERENDER_FINDINGS): Finding[] {
  return [...all]
    .sort(
      (a, b) =>
        TIER_RANK[a.tier] - TIER_RANK[b.tier] ||
        (b.brokenSince?.date ?? "").localeCompare(a.brokenSince?.date ?? "") ||
        a.id.localeCompare(b.id),
    )
    .slice(0, cap);
}

/** The prerendered route count for a corpus of `acts` acts and `findings` findings. */
export function prerenderedRoutes(acts: number, findings: number, cap = PRERENDER_FINDINGS): number {
  const locales = 2;
  const shell = 40; // home, lists, about pages, API docs, feeds, sitemap … (both languages)
  const perAct = locales * 3 + 1; // front page, change list, Markdown; JSON download
  const perFinding = locales * 4; // page, Open Graph image, Twitter image, Markdown
  return shell + acts * perAct + Math.min(findings, cap) * perFinding;
}
