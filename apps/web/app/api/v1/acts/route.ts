// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { linkHeader, listActs, rawOf } from "@/lib/api-lists";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/** GET /api/v1/acts?problemi=veroyatno&komisia=3816&tip=kodeks&ot=2000&do=2010 — /aktove's filters, as JSON. */
export const GET = limited(LIMITS.list, async (req: Request) => {
  const url = new URL(req.url);
  const body = listActs(rawOf(url.searchParams));
  const link = linkHeader(url, body.total, body.limit, body.offset);
  return Response.json(body, { headers: { "Cache-Control": "public, max-age=300, s-maxage=3600", ...(link ? { Link: link } : {}) } });
});
