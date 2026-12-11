// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs } from "@/lib/data";
import { digestEntries, digestMarkdown } from "@/lib/digest";
import { isIsoDate } from "@/lib/legal/timeline";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/**
 * GET /api/v1/digest?since=YYYY-MM-DD&lang=bg|en&format=md|json — what changed since a day:
 * the newsletter body and one-line social posts (Markdown), or the entries as JSON.
 */
export const GET = limited(LIMITS.search, async (req: Request) => {
  const url = new URL(req.url);
  const since = url.searchParams.get("since");
  const lang = url.searchParams.get("lang") === "en" ? "en" : "bg";
  const entries = digestEntries(getActs(), lang, { ...(isIsoDate(since) ? { since } : {}), limit: 500 });
  if (url.searchParams.get("format") === "json") {
    return Response.json({ since: isIsoDate(since) ? since : null, entries }, { headers: { "Cache-Control": "public, max-age=300" } });
  }
  return new Response(digestMarkdown(entries, lang, isIsoDate(since) ? since : undefined), {
    headers: { "Content-Type": "text/markdown; charset=utf-8", "Cache-Control": "public, max-age=300" },
  });
});
