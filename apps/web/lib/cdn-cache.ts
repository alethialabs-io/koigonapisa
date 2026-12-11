// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Pages rendered per request whose output changes only with a deploy: unit pages
 * (`/akt/{slug}/{unit…}`, `/en/…`) and Markdown twins (`….md`). The CDN caches them for a day;
 * a deploy purges the CDN anyway. Act-level subpages (tekst, izmenenia) are excluded.
 */
const UNIT = /^(\/en)?\/akt\/[^/]+\/(?!tekst(\/|$)|izmenenia(\/|$))[^/]+/;

export const CDN_CACHE = "public, s-maxage=86400, stale-while-revalidate=604800";

export function cdnCacheable(pathname: string): boolean {
  return UNIT.test(pathname) || pathname.endsWith(".md");
}
