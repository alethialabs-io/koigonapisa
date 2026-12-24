// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { isIsoDate } from "@/lib/legal/timeline";
import { ActPage, actMetadata } from "../../act-page";

/**
 * The act on another day. Its public URL is `/akt/{slug}?den={day}`: proxy.ts rewrites that here,
 * so each day is a path Next caches like any other page (docs/RENDERING.md „The page cache“), and
 * redirects this path, when asked for directly, back to it.
 */
export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string; day: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  return actMetadata(locale, slug);
}

export default async function ActDayPage({ params }: { params: Params }) {
  const { locale, slug, day } = await params;
  if (!isIsoDate(day)) notFound();
  return <ActPage locale={locale} slug={slug} day={day} />;
}
