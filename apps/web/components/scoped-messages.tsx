// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { NextIntlClientProvider } from "next-intl";
import { getMessages } from "next-intl/server";
import type { ReactNode } from "react";
import { CLIENT_NAMESPACES } from "@/lib/client-messages";

/**
 * Messages for the client parts of one page only (the checkers' long copy), so every other page
 * does not ship them (the blocking-time budget, docs/DESIGN.md „Performance budget“).
 */
export async function ScopedMessages({ namespaces, children }: { namespaces: string[]; children: ReactNode }) {
  const all = await getMessages();
  const messages = Object.fromEntries([...CLIENT_NAMESPACES, ...namespaces].map((k) => [k, all[k]]));
  return <NextIntlClientProvider messages={messages}>{children}</NextIntlClientProvider>;
}
