// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { homeCardContent, siteCard } from "@/lib/og-card";

export const alt = "koigonapisa.bg · Къде води законът?";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** The home page's share card: how many dead references, in how many acts. */
export default async function Image({ params }: { params: Promise<{ locale: string }> }) {
  const lang = (await params).locale === "en" ? "en" : "bg";
  return siteCard(homeCardContent(lang), lang);
}
