// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { parsePathSlug, pathSlug } from "./legal/path";

/**
 * The current slug of a unit asked for by an older one, or undefined (#108).
 *
 * Two kinds of old URL are still out there:
 * - the web's former slug forms (`par-1-dr`, `chl-143ya-4`), which parse to the same path;
 * - slugs from before #94, when a superscript straight on the number was flattened into it:
 *   ЗДвП чл. 166¹ was `chl-1661`, now `chl-166_1`. Matched only when exactly one unit fits.
 */
export function slugAlias(slugs: ReadonlySet<string>, requested: string): string | undefined {
  if (slugs.has(requested)) return undefined;
  const parsed = parsePathSlug(requested);
  if (parsed) {
    const canonical = pathSlug(parsed);
    if (canonical !== requested && slugs.has(canonical)) return canonical;
  }
  const flattened = [...slugs].filter((s) => s.includes("_") && s.replaceAll("_", "") === requested);
  return flattened.length === 1 ? flattened[0] : undefined;
}
