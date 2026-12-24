// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { linkHeader, listFindings, rawOf } from "@/lib/api-lists";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/** GET /api/v1/findings?akt=zzd,gpk&problemi=veroyatno&defekt=repealed&ot=2015 — every finding, filtered, oldest break first. */
export const GET = limited(LIMITS.list, async (req: Request) => {
  const url = new URL(req.url);
  const body = listFindings(rawOf(url.searchParams));
  const link = linkHeader(url, body.total, body.limit, body.offset);
  return Response.json(body, { headers: { "Cache-Control": "public, max-age=300, s-maxage=3600", ...(link ? { Link: link } : {}) } });
});
