// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { isIsoDate } from "./legal/timeline";

/**
 * An act's or a provision's page on a chosen day (`/akt/{slug}[/{unit…}]?den={day}`, or `?day=`)
 * is served by the route `/akt/{slug}/den/{day}[/{unit…}]`: a path, so Next keeps each day's page
 * in its page cache like any other page (docs/RENDERING.md „The page cache“) instead of drawing it
 * on every request. proxy.ts rewrites the public URL to it; a day that is not a calendar date
 * keeps the export's day, as resolveDay does. The act's other pages (tekst, izmenenia, the share
 * images, Markdown twins) read the day themselves.
 */
const PAGE = /^\/akt\/([^/.]+)((?:\/[^/.]+)*)$/;
const OWN = /^\/(tekst|izmenenia|den|opengraph-image|twitter-image)(\/|$)/;
const DAY_ROUTE = /^\/akt\/([^/.]+)\/den\/([^/]+)((?:\/[^/]+)*)$/;

/** The internal path for an act or provision page asked for on a day, or null. */
export function actDayRewrite(pathname: string, params: URLSearchParams): string | null {
  const m = PAGE.exec(pathname);
  if (!m || OWN.test(m[2]!)) return null;
  const day = params.get("den") || params.get("day");
  return isIsoDate(day) ? `/akt/${m[1]}/den/${day}${m[2]}` : null;
}

/** The public URL for the internal day route asked for directly, or null. */
export function actDayRedirect(pathname: string): string | null {
  const m = DAY_ROUTE.exec(pathname);
  return m ? `/akt/${m[1]}${m[3]}?den=${m[2]}` : null;
}
