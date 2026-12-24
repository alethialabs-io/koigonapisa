// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { XML, sitemapIndexXml, sitemapParts, sitemapPaths } from "@/lib/sitemap";

export const dynamic = "force-static";

/** The sitemap index: the parts under /sitemap/<n>.xml (lib/sitemap.ts). */
export function GET() {
  return new Response(sitemapIndexXml(SITE_URL, sitemapParts(sitemapPaths().length), getIndex().generatedAt), { headers: XML });
}
