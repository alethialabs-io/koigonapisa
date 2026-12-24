// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { ActPage, actMetadata } from "./act-page";

/**
 * The act on the export's day. Rendered on its first request and then served from Next's page
 * cache until the next deploy (docs/RENDERING.md „The page cache“); another day (`?den=`) is
 * `den/[day]`.
 */
export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  return actMetadata(locale, slug);
}

export default async function ActTodayPage({ params }: { params: Params }) {
  const { locale, slug } = await params;
  return <ActPage locale={locale} slug={slug} />;
}
