// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

/** A redirect as next.config's `redirects()` takes it; `permanent: true` answers 308. */
export interface SlugRedirect {
  source: string;
  destination: string;
  permanent: true;
}

/**
 * The redirects of acts renamed since they were published: the export index's `formerSlugs`
 * (old slug → slug now, from the registry's former titles, data/bulk/census-facts.yaml).
 * `/akt/<old>`, every page under it and its markdown twin go to the same place under the new
 * slug, so a shared link to `/akt/ztr/chl-19/al-6` keeps working after ЗТР became ЗТРРЮЛНЦ.
 */
export function formerSlugRedirects(formerSlugs: Record<string, string> | undefined): SlugRedirect[] {
  const out: SlugRedirect[] = [];
  for (const [old, now] of Object.entries(formerSlugs ?? {}).sort(([a], [b]) => a.localeCompare(b))) {
    if (!/^[a-z0-9]+$/.test(old) || !/^[a-z0-9]+$/.test(now) || old === now) continue;
    out.push(
      { source: `/akt/${old}`, destination: `/akt/${now}`, permanent: true },
      { source: `/akt/${old}.md`, destination: `/akt/${now}.md`, permanent: true },
      { source: `/akt/${old}/:path*`, destination: `/akt/${now}/:path*`, permanent: true },
    );
  }
  return out;
}

/** `formerSlugs` of the export's index.json in `dir` (none when there is no export). */
export function readFormerSlugs(dir: string): Record<string, string> | undefined {
  const file = path.join(dir, "index.json");
  if (!existsSync(file)) return undefined;
  const index = JSON.parse(readFileSync(file, "utf8")) as { formerSlugs?: Record<string, string> };
  return index.formerSlugs;
}
