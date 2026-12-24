// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getActsLight } from "@/lib/data";
import { actsOfCommittee, COMMITTEES } from "@/lib/committees";
import { digestEntries, digestMarkdown } from "@/lib/digest";
import { isIsoDate } from "@/lib/legal/timeline";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

/**
 * GET /api/v1/digest?since=YYYY-MM-DD&lang=bg|en&format=md|json&committee=<id> — what changed since a
 * day: the newsletter body and one-line social posts (Markdown), or the entries as JSON. With
 * `committee` (a parliament.bg committee id, see /api/v1/digest?committees), only the acts it leads.
 */
export const GET = limited(LIMITS.search, async (req: Request) => {
  const url = new URL(req.url);
  const since = url.searchParams.get("since");
  const lang = url.searchParams.get("lang") === "en" ? "en" : "bg";
  if (url.searchParams.has("committees")) return Response.json(COMMITTEES, { headers: { "Cache-Control": "public, max-age=3600" } });
  const committeeId = url.searchParams.get("committee");
  const committee = committeeId ? COMMITTEES.committees[committeeId] : undefined;
  if (committeeId && !committee) return Response.json({ error: "Unknown committee; see /api/v1/digest?committees" }, { status: 404 });
  const entries = digestEntries(getActsLight(), lang, { ...(isIsoDate(since) ? { since } : {}), ...(committee ? { only: actsOfCommittee(committeeId!) } : {}), limit: 500 });
  if (url.searchParams.get("format") === "json") {
    return Response.json({ since: isIsoDate(since) ? since : null, entries }, { headers: { "Cache-Control": "public, max-age=300" } });
  }
  return new Response(digestMarkdown(entries, lang, isIsoDate(since) ? since : undefined, committee), {
    headers: { "Content-Type": "text/markdown; charset=utf-8", "Cache-Control": "public, max-age=300" },
  });
});
