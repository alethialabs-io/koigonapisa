// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { prerenderedFindings } from "@/lib/render-budget";
import { getAllFindings } from "@/lib/data";
import { findingCard } from "@/lib/og-card";

export const alt = "koigonapisa.bg · проблем";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export function generateStaticParams() {
  return prerenderedFindings(getAllFindings()).map((f) => ({ id: f.id }));
}

/** The finding's Legal Bug Card (see lib/og-card.tsx). */
export default async function Image({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return findingCard(id);
}
