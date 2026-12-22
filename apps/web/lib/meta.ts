// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";

/**
 * A page's metadata with its own share card text. Next merges `openGraph` and `twitter` whole, not
 * key by key, so a page that sets only a title and description would share the site's title and
 * description (the layout's). This copies the page's title, description and canonical URL into
 * both; the image stays the file-based one of the nearest segment.
 */
export function withSocial(m: Metadata, canonical?: string): Metadata {
  const title = typeof m.title === "string" ? m.title : undefined;
  const description = m.description ?? undefined;
  const url = (typeof m.alternates?.canonical === "string" ? m.alternates.canonical : undefined) ?? canonical;
  return {
    ...m,
    ...(url && !m.alternates?.canonical ? { alternates: { ...m.alternates, canonical: url } } : {}),
    openGraph: {
      siteName: "koigonapisa.bg",
      locale: "bg_BG",
      type: "website",
      ...(title ? { title } : {}),
      ...(description ? { description } : {}),
      ...(url ? { url } : {}),
      ...m.openGraph,
    },
    twitter: {
      card: "summary_large_image",
      ...(title ? { title } : {}),
      ...(description ? { description } : {}),
      ...m.twitter,
    },
  };
}
