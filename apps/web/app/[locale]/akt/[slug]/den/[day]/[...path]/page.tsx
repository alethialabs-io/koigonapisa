// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { isIsoDate } from "@/lib/legal/timeline";
import { ProvisionPage, provisionMetadata } from "../../../[...path]/provision-page";

/**
 * A provision on another day. Its public URL is `/akt/{slug}/{unit…}?den={day}`: proxy.ts
 * rewrites that here, so each day is a path Next caches (docs/RENDERING.md „The page cache“).
 */
export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string; day: string; path: string[] }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug, path } = await params;
  return provisionMetadata(locale, slug, path);
}

export default async function ProvisionDayPage({ params }: { params: Params }) {
  const { locale, slug, day, path } = await params;
  if (!isIsoDate(day)) notFound();
  return <ProvisionPage locale={locale} slug={slug} path={path} day={day} />;
}
