// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { MetadataRoute } from "next";
import { getActsLight, getAllFindings, getIndex, getSkeleton } from "@/lib/data";
import { SITE_URL } from "@/lib/format";

const STATIC = ["/", "/aktove", "/metodologia", "/danni", "/pokritie", "/popravki", "/komisii", "/proveri/np", "/za-proekta", "/pregled", "/za-yuristi", "/za-ai", "/vklyuchete-se", "/prinos", "/podkrepa"];

export default function sitemap(): MetadataRoute.Sitemap {
  const lastModified = getIndex().generatedAt;
  const paths = [
    ...STATIC,
    ...getActsLight().flatMap((a) => [
      `/akt/${a.summary.slug}`,
      `/akt/${a.summary.slug}/tekst`,
      `/akt/${a.summary.slug}/izmenenia`,
      ...a.timeline.filter((e) => e.dv.number).map((e) => `/akt/${a.summary.slug}/izmenenia/${e.dv.year}-${e.dv.number}`),
      ...getSkeleton(a.summary.slug)!.units.map((u) => `/akt/${a.summary.slug}/${u.slug}`),
    ]),
    ...getAllFindings().map((f) => `/nahodka/${f.id}`),
  ];
  return paths.map((p) => ({
    url: `${SITE_URL}${p === "/" ? "" : p}`,
    lastModified,
  }));
}
