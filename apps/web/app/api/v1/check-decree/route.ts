// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs, getIndex, getTimelines } from "@/lib/data";
import { todayInSofia } from "@/lib/legal/check";
import { checkDecree, MAX_DECREE_CHARS } from "@/lib/legal/decree";

export const dynamic = "force-dynamic";

const NO_STORE = { "Cache-Control": "no-store" };

/**
 * POST /api/v1/check-decree {"text": "…", "date"?: "YYYY-MM-DD"} — „Провери наказателно
 * постановление“. Every provision the text cites, checked on the violation date. A decree holds
 * personal data: it travels in the body, never in a URL, and is neither logged nor stored.
 */
export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Expected a JSON body {\"text\": \"…\"}." }, { status: 400, headers: NO_STORE });
  }
  const { text, date } = (body ?? {}) as { text?: unknown; date?: unknown };
  if (typeof text !== "string" || (date !== undefined && date !== null && typeof date !== "string")) {
    return Response.json({ error: "`text` must be a string; `date`, when given, YYYY-MM-DD." }, { status: 400, headers: NO_STORE });
  }
  if (text.length > MAX_DECREE_CHARS * 2) {
    return Response.json({ error: `Text too long (at most ${MAX_DECREE_CHARS} characters are read).` }, { status: 413, headers: NO_STORE });
  }
  const index = getIndex();
  const result = checkDecree({ index, acts: getActs(), timelines: getTimelines }, text, date ?? undefined, todayInSofia());
  return Response.json(
    { demo: index.demo, ...(index.demo ? { notice: "DEMO DATA: every act in this dataset is fictional." } : {}), result },
    { headers: NO_STORE },
  );
}
