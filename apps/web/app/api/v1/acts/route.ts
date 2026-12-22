// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { listActs, rawOf } from "@/lib/api-lists";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/** GET /api/v1/acts?problemi=veroyatno&komisia=3816&tip=kodeks&ot=2000&do=2010 — /aktove's filters, as JSON. */
export const GET = limited(LIMITS.list, async (req: Request) => {
  return Response.json(listActs(rawOf(new URL(req.url).searchParams)), { headers: { "Cache-Control": "public, max-age=300, s-maxage=3600" } });
});
