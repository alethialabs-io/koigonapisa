// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getIndex } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { XML, sitemapPartXml, sitemapParts, sitemapPaths } from "@/lib/sitemap";

export const dynamicParams = false;

export function generateStaticParams() {
  return Array.from({ length: sitemapParts(sitemapPaths().length) }, (_, i) => ({ file: `${i}.xml` }));
}

/** One part of the sitemap: /sitemap/<n>.xml. */
export async function GET(_: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const m = /^(\d+)\.xml$/.exec(file);
  const xml = m ? sitemapPartXml(SITE_URL, sitemapPaths(), Number(m[1]), getIndex().generatedAt) : undefined;
  return xml ? new Response(xml, { headers: XML }) : new Response("Not found", { status: 404 });
}
