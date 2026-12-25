// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { actSlugs } from "@/lib/data";
import { actCardContent, siteCard } from "@/lib/og-card";

export const alt = "koigonapisa.bg · акт";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export function generateStaticParams() {
  return actSlugs().map((slug) => ({ slug }));
}

/** An act's share card: its name, dead references, references checked, health. */
export default async function Image({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params;
  const lang = locale === "en" ? "en" : "bg";
  const c = actCardContent(slug, lang);
  if (!c) return new Response("Not found", { status: 404 });
  return siteCard(c, lang);
}
