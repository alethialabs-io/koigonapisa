// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs, getIndex, getTimelines, knownFrom } from "@/lib/data";
import { todayInSofia } from "@/lib/legal/check";
import { checkDecree, checkReading, MAX_DECREE_CHARS, parseReading } from "@/lib/legal/decree";
import { LIMITS, limited } from "@/lib/rate-limit";

export const dynamic = "force-dynamic";

const NO_STORE = { "Cache-Control": "no-store" };

/**
 * POST /api/v1/check-decree {"text": "…", "date"?: "YYYY-MM-DD"} — „Провери наказателно
 * постановление“. Every provision the text cites, checked on the violation date. A decree holds
 * personal data: it travels in the body, never in a URL, and is neither logged nor stored. The
 * site's form sends only what the browser extracted (`reading`): the text stays on the device.
 */
export const POST = limited(LIMITS.checkDecree, async (req: Request) => {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Expected a JSON body {\"text\": \"…\"}." }, { status: 400, headers: NO_STORE });
  }
  const { text, reading, date } = (body ?? {}) as { text?: unknown; reading?: unknown; date?: unknown };
  if (date !== undefined && date !== null && typeof date !== "string") {
    return Response.json({ error: "`date`, when given, must be YYYY-MM-DD." }, { status: 400, headers: NO_STORE });
  }
  const index = getIndex();
  const ds = { index, acts: getActs(), timelines: getTimelines, knownFrom };
  let result;
  if (reading !== undefined) {
    // The site's own form: the browser read the decree; only citations and dates arrive.
    const r = parseReading(reading);
    if (typeof r === "string") return Response.json({ error: r }, { status: 400, headers: NO_STORE });
    result = checkReading(ds, r, date ?? undefined, todayInSofia());
  } else {
    if (typeof text !== "string") {
      return Response.json({ error: "Send `text` (the decree) or `reading` (from readDecree)." }, { status: 400, headers: NO_STORE });
    }
    if (text.length > MAX_DECREE_CHARS * 2) {
      return Response.json({ error: `Text too long (at most ${MAX_DECREE_CHARS} characters are read).` }, { status: 413, headers: NO_STORE });
    }
    result = checkDecree(ds, text, date ?? undefined, todayInSofia());
  }
  return Response.json(
    { demo: index.demo, ...(index.demo ? { notice: "DEMO DATA: every act in this dataset is fictional." } : {}), result },
    { headers: NO_STORE },
  );
});
