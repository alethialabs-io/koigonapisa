// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs, getIndex, getTimelines, knownFrom } from "@/lib/data";
import { checkCitation, todayInSofia } from "@/lib/legal/check";
import { checkTrustBoundary } from "@/lib/trust";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

const MAX_INPUT = 300;

/**
 * GET /api/v1/check?q=чл. 45, ал. 2 от ЗЗД&date=2024-01-01 — the „Провери препратка“ answer.
 * `date` defaults to today in Sofia. A verdict carries its tier and the trust boundary.
 */
export const GET = limited(LIMITS.check, async (req: Request) => {
  const url = new URL(req.url);
  const q = (url.searchParams.get("q") ?? "").slice(0, MAX_INPUT);
  const date = url.searchParams.get("date") ?? url.searchParams.get("den") ?? undefined;
  const index = getIndex();
  const result = checkCitation({ index, acts: getActs(), timelines: getTimelines, knownFrom }, q, date, todayInSofia());
  const trustBoundary =
    result.type === "verdict"
      ? Object.fromEntries((["bg", "en"] as const).map((l) => {
          const tb = checkTrustBoundary(result, l);
          return [l, `${tb.proves} ${tb.doesNotProve}`];
        }))
      : undefined;
  return Response.json(
    { demo: index.demo, ...(index.demo ? { notice: "DEMO DATA: every act in this dataset is fictional." } : {}), result, ...(trustBoundary ? { trustBoundary } : {}) },
    { headers: { "Cache-Control": "public, max-age=60" } },
  );
});
