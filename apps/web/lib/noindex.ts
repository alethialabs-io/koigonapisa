// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * A server that must never be indexed: staging (docs/runbook-staging.md) runs the production image
 * with SITE_NOINDEX=1. Read at request time (proxy.ts), so one image serves both: every page then
 * carries `X-Robots-Tag: noindex, nofollow` and /robots.txt disallows everything.
 */
export function noindex(env: Record<string, string | undefined> = process.env): boolean {
  return env.SITE_NOINDEX === "1";
}

export const X_ROBOTS_NOINDEX = "noindex, nofollow";

export const ROBOTS_DISALLOW_ALL = "User-agent: *\nDisallow: /\n";
