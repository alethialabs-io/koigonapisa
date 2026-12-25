// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex, searchEverything } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

const int = (v: string | null, fallback: number) => (v !== null && /^\d+$/.test(v) ? Number(v) : fallback);

/**
 * GET /api/v1/search?q=…&limit=20&offset=0&mode=instant — the site's one search engine
 * (docs/SEARCH.md): a citation jump, acts, problems and full-text hits over every version of every
 * provision. `mode=instant` completes the last word (as a search box does while typing) and keeps
 * the groups short. `page` (from 1) may stand for `offset`.
 */
export const GET = limited(LIMITS.search, async (req: Request) => {
  const t0 = performance.now();
  const url = new URL(req.url);
  const q = (url.searchParams.get("q") ?? "").slice(0, 200);
  const instant = url.searchParams.get("mode") === "instant";
  const limit = Math.min(100, Math.max(1, int(url.searchParams.get("limit"), instant ? 5 : 20)));
  const page = int(url.searchParams.get("page"), 0);
  const offset = page > 0 ? (page - 1) * limit : Math.max(0, int(url.searchParams.get("offset"), 0));
  const index = getIndex();
  const r = searchEverything(q, { limit, offset, prefix: instant });
  const at = (p: string) => `${SITE_URL}${p}`;
  const body = {
    demo: index.demo,
    asOf: index.asOf,
    query: r.query,
    ...(r.understood ? { understood: r.understood } : {}),
    ...(r.top ? { top: r.top } : {}),
    ...(r.jump ? { jump: { ...r.jump, url: at(`/akt/${r.jump.act}/${r.jump.slug}`) } } : {}),
    ...(r.within ? { within: r.within } : {}),
    acts: r.acts.map((a) => ({ ...a, url: at(`/akt/${a.slug}`) })),
    provisions: r.provisions.map((p) => ({ ...p, url: at(`/akt/${p.act}/${p.slug}`) })),
    findings: r.findings.map((f) => ({ ...f, url: at(`/nahodka/${f.id}`) })),
    total: r.total,
    limit,
    offset,
    ...(r.partial ? { partial: true } : {}),
    ...(r.suggestion ? { suggestion: r.suggestion } : {}),
    hits: r.hits.map((h) => ({ ...h, url: at(`/akt/${h.act}/${h.slug}`) })),
  };
  const ms = performance.now() - t0;
  return Response.json(body, { headers: { "Cache-Control": "public, max-age=300", "Server-Timing": `search;dur=${ms.toFixed(1)}` } });
});
