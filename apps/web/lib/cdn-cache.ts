// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Pages whose output changes only with a deploy: unit pages (`/akt/{slug}/{unit…}`, `/en/…`),
 * act pages and Markdown twins (`….md`). The server keeps act and unit pages in Next's page cache
 * (docs/RENDERING.md „The page cache“); a CDN, when there is one, caches them for a day;
 * a deploy purges the CDN anyway. Act-level subpages (tekst, izmenenia) are excluded. The list
 * pages (/aktove, /komisii, /pokritie) are cached per query string too.
 */
const UNIT = /^(\/en)?\/akt\/[^/]+\/(?!tekst(\/|$)|izmenenia(\/|$))[^/]+/;

export const CDN_CACHE = "public, s-maxage=86400, stale-while-revalidate=604800";

/**
 * `Cache-Control` for the same pages: a shared cache keeps them a day; a browser stores them but
 * asks again each time (the ETag makes that a 304), so a deploy's new script chunks are never
 * paired with a page it kept. Set in proxy.ts; Next keeps a `Cache-Control` already set.
 */
export const BROWSER_CACHE = "public, max-age=0, s-maxage=86400";

/** The list pages: rendered per query, but every query's answer changes only with a deploy. */
const LISTS = new Set(["/aktove", "/komisii", "/pokritie"]);

/** An act's page, drawn per day (`?den=`, the day route of lib/act-day.ts). */
const ACT = /^(\/en)?\/akt\/[^/.]+$/;

export function cdnCacheable(pathname: string): boolean {
  return UNIT.test(pathname) || ACT.test(pathname) || pathname.endsWith(".md") || LISTS.has(pathname);
}
