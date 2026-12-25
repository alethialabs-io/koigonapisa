// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The sitemap, split: a sitemap holds at most 50 000 URLs, and every provision of every act has
 * a page (about 290 000 at 340 acts). /sitemap.xml is the index; /sitemap/<n>.xml are the parts.
 */

import { getActsLight, getAllFindings, getSkeleton } from "./data";
import { supportEnabled } from "./support";

/** URLs per part: under the protocol's 50 000, and a part stays a few MB. */
export const SITEMAP_PART = 40_000;

const STATIC = ["/", "/aktove", "/metodologia", "/danni", "/pokritie", "/popravki", "/komisii", "/proveri", "/proveri/np", "/za-proekta", "/pregled", "/za-yuristi", "/vklyuchete-se"];

/**
 * Every page path, in a stable order: the static pages, then act by act, then the findings. Each
 * path once: one ДВ issue can carry several amendments of the same act (several timeline events),
 * but it has one /izmenenia/<year>-<number> page.
 */
export function sitemapPaths(): string[] {
  return dedupe([
    ...STATIC,
    ...(supportEnabled() ? ["/podkrepa"] : []),
    ...getActsLight().flatMap((a) => [
      `/akt/${a.summary.slug}`,
      `/akt/${a.summary.slug}/tekst`,
      `/akt/${a.summary.slug}/izmenenia`,
      ...a.timeline.filter((e) => e.dv.number).map((e) => `/akt/${a.summary.slug}/izmenenia/${e.dv.year}-${e.dv.number}`),
      ...(getSkeleton(a.summary.slug)?.units ?? []).map((u) => `/akt/${a.summary.slug}/${u.slug}`),
    ]),
    ...getAllFindings().map((f) => `/nahodka/${f.id}`),
  ]);
}

/** The paths in their first order, each once. */
export function dedupe(paths: string[]): string[] {
  return [...new Set(paths)];
}

export function sitemapParts(total: number): number {
  return Math.max(1, Math.ceil(total / SITEMAP_PART));
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export function sitemapIndexXml(site: string, parts: number, lastModified: string): string {
  const items = Array.from({ length: parts }, (_, i) => `<sitemap><loc>${esc(`${site}/sitemap/${i}.xml`)}</loc><lastmod>${lastModified}</lastmod></sitemap>`);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${items.join("\n")}\n</sitemapindex>\n`;
}

export function sitemapPartXml(site: string, paths: string[], part: number, lastModified: string): string | undefined {
  if (!Number.isInteger(part) || part < 0 || part >= sitemapParts(paths.length)) return undefined;
  const items = paths
    .slice(part * SITEMAP_PART, (part + 1) * SITEMAP_PART)
    .map((p) => `<url><loc>${esc(`${site}${p === "/" ? "" : p}`)}</loc><lastmod>${lastModified}</lastmod></url>`);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${items.join("\n")}\n</urlset>\n`;
}

export const XML = { "Content-Type": "application/xml; charset=utf-8" };
