// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { ProvisionPage, provisionMetadata } from "./provision-page";

/**
 * A provision on the export's day; another day (`?den=`) is `../den/[day]/[...path]`. Rendered on
 * its first request and then served from Next's page cache until the next deploy (docs/RENDERING.md
 * „The page cache“). None is prerendered: a corpus of 20+ codes has tens of thousands of units. The
 * cache is in memory and bounded, so crawlers walking every unit cost memory up to its bound, not
 * disk. Unknown paths still 404.
 */
export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string; path: string[] }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug, path } = await params;
  return provisionMetadata(locale, slug, path);
}

export default async function ProvisionTodayPage({ params }: { params: Params }) {
  const { locale, slug, path } = await params;
  return <ProvisionPage locale={locale} slug={slug} path={path} />;
}
