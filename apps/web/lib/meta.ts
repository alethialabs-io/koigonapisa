// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";

export const SITE_NAME = "koigonapisa.bg";

/**
 * A page's own title, description and URL for search engines and share cards (docs/DESIGN.md
 * „Shareability“): og: and twitter: carry the page's, never the site's, with og:locale bg_BG. The
 * card image comes from the route's opengraph-image file when it has one, else the site's.
 */
export function pageMeta({
  title,
  description,
  path,
  type = "website",
  alternates,
}: {
  title: string;
  description: string;
  path: string;
  type?: "website" | "article";
  alternates?: NonNullable<Metadata["alternates"]>["types"];
}): Metadata {
  const full = `${title} · ${SITE_NAME}`;
  return {
    title,
    description,
    alternates: { canonical: path, ...(alternates ? { types: alternates } : {}) },
    openGraph: { title: full, description, url: path, type, siteName: SITE_NAME, locale: "bg_BG" },
    twitter: { card: "summary_large_image", title: full, description },
  };
}
