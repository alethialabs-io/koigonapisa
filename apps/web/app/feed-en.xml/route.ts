// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getActs, getIndex } from "@/lib/data";
import { atomFeed, digestEntries } from "@/lib/digest";

export const dynamic = "force-static";

/** Atom feed: ДВ issues that changed an act and references that broke, newest first. */
export function GET() {
  return new Response(atomFeed(digestEntries(getActs(), "en"), "en", getIndex().generatedAt), {
    headers: { "Content-Type": "application/atom+xml; charset=utf-8" },
  });
}
