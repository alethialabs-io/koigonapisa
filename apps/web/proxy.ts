// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import createMiddleware from "next-intl/middleware";
import { NextResponse, type NextRequest } from "next/server";
import { actDayRedirect, actDayRewrite } from "./lib/act-day";
import { BROWSER_CACHE, CDN_CACHE, cdnCacheable } from "./lib/cdn-cache";
import { isLocaleImage } from "./lib/locale-image";
import { englishRedirect } from "./lib/single-locale";
import { removedPageRedirect } from "./lib/redirects";
import { markdownRewrite } from "./lib/md-route";
import { noindex, ROBOTS_DISALLOW_ALL, X_ROBOTS_NOINDEX } from "./lib/noindex";
import { routing } from "./i18n/routing";

const intl = createMiddleware(routing);

/**
 * 1. Markdown twins: `/akt/zpp.md`, `/en/nahodka/{id}.md` … are rewritten to the `/md/{locale}/…`
 *    route handler (a `.md` suffix would otherwise be swallowed by the `[slug]` page segment).
 * 2. An act on a chosen day (`/akt/{slug}?den=…`) is rewritten to its day route (lib/act-day.ts),
 *    so Next caches each day's page.
 * 3. Everything else that is a page goes through next-intl (bg unprefixed, en under /en).
 */
export default function proxy(request: NextRequest) {
  // Staging (SITE_NOINDEX=1, lib/noindex.ts): disallow every crawler and mark every page noindex.
  const hidden = noindex();
  if (hidden && request.nextUrl.pathname === "/robots.txt") {
    return new NextResponse(ROBOTS_DISALLOW_ALL, { headers: { "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": X_ROBOTS_NOINDEX } });
  }
  const res = route(request);
  if (hidden) res.headers.set("X-Robots-Tag", X_ROBOTS_NOINDEX);
  // 4. Pages that only change with a deploy may be kept by a CDN and revalidated by the browser.
  if (res.status === 200 && cdnCacheable(request.nextUrl.pathname)) {
    res.headers.set("CDN-Cache-Control", CDN_CACHE);
    res.headers.set("Cache-Control", BROWSER_CACHE);
  }
  return res;
}

function route(request: NextRequest): NextResponse {
  const bg = englishRedirect(request.nextUrl.pathname);
  if (bg !== null) {
    const url = request.nextUrl.clone();
    url.pathname = bg;
    return NextResponse.redirect(url, 308);
  }
  const moved = removedPageRedirect(request.nextUrl.pathname, request.nextUrl.searchParams);
  if (moved !== null) return NextResponse.redirect(new URL(moved, request.nextUrl), 308);
  const internal = actDayRedirect(request.nextUrl.pathname);
  if (internal !== null) return NextResponse.redirect(new URL(internal, request.nextUrl), 308);
  const dayRoute = actDayRewrite(request.nextUrl.pathname, request.nextUrl.searchParams);
  if (dayRoute) {
    const url = request.nextUrl.clone();
    url.pathname = `/${routing.defaultLocale}${dayRoute}`;
    url.searchParams.delete("den");
    url.searchParams.delete("day");
    return NextResponse.rewrite(url);
  }
  const target = markdownRewrite(request.nextUrl.pathname);
  if (target) {
    const url = request.nextUrl.clone();
    url.pathname = target;
    return NextResponse.rewrite(url);
  }
  if (isPassThrough(request.nextUrl.pathname)) return NextResponse.next();
  // Next emits og:image/twitter:image URLs with the internal locale segment (`/bg/nahodka/…/
  // opengraph-image`); serve them as they are instead of redirecting crawlers to the unprefixed path.
  if (isLocaleImage(request.nextUrl.pathname)) return NextResponse.next();
  return intl(request);
}

/** Non-page paths that reach the proxy: internal handlers, metadata files, any file with an extension. */
function isPassThrough(pathname: string): boolean {
  if (/^\/(md|llms)(\/|\.|-|$)/.test(pathname)) return true;
  return /\.[a-z0-9]+$/i.test(pathname.split("/").pop() ?? "");
}

export const config = {
  // Everything but API/MCP handlers and Next internals; the function sorts out the rest.
  matcher: ["/((?!api|mcp|_next).*)"],
};
