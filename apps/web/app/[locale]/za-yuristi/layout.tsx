// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { NextIntlClientProvider } from "next-intl";
import { getMessages, setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";

/**
 * The lawyers' pages add their own namespace for the client forms (verify-form, token-button),
 * so the root layout does not ship it to every page.
 */
export default async function LawyersLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const all = await getMessages();
  return (
    <NextIntlClientProvider locale={locale} messages={{ lawyers: all.lawyers }}>
      {children}
    </NextIntlClientProvider>
  );
}
