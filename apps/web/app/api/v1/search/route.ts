// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs, getIndex } from "@/lib/data";
import { search, searchIndex } from "@/lib/search";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/** GET /api/v1/search?q=…&limit=20&offset=0 — full-text search over every version of every provision. */
export const GET = limited(LIMITS.search, async (req: Request) => {
  const url = new URL(req.url);
  const q = (url.searchParams.get("q") ?? "").slice(0, 200);
  const limit = Math.min(100, Math.max(1, Number(url.searchParams.get("limit")) || 20));
  const offset = Math.max(0, Number(url.searchParams.get("offset")) || 0);
  const index = getIndex();
  const result = search(searchIndex(getActs(), index.asOf), q, limit, offset);
  return Response.json({ demo: index.demo, asOf: index.asOf, ...result }, { headers: { "Cache-Control": "public, max-age=300" } });
});
