// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex } from "@/lib/data";

export const dynamic = "force-static";

/**
 * The command palette's act list (components/command-palette.tsx): `[slug, abbreviation, title,
 * automatic]` per act, curated first, about 60 KB before compression. Static: it changes only with
 * a deploy.
 */
export function GET() {
  const acts = [...getIndex().acts]
    .sort((a, b) => Number(a.curation === "automatic") - Number(b.curation === "automatic") || b.health.findings.probable - a.health.findings.probable)
    .map((a) => [a.slug, a.short, a.title, a.curation === "automatic" ? 1 : 0]);
  return Response.json(acts, { headers: { "Cache-Control": "public, max-age=3600, s-maxage=86400" } });
}
