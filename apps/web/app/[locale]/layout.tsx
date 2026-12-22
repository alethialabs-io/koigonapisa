// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { NextIntlClientProvider, hasLocale } from "next-intl";
import { getMessages, getTranslations, setRequestLocale } from "next-intl/server";
import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";
import { DemoBanner } from "@/components/demo-banner";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { routing } from "@/i18n/routing";
import { getIndex } from "@/lib/data";
import { fontVariables } from "@/lib/fonts";
import { SITE_URL } from "@/lib/format";

const CLIENT_NAMESPACES = ["nav", "status", "tier", "kind", "act", "acts", "inspector", "finding", "review", "scrubber", "check", "decree", "changes"] as const;

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "meta" });
  return {
    metadataBase: new URL(SITE_URL),
    title: { default: `${t("title")} · ${t("tagline")}`, template: `%s · ${t("title")}` },
    description: t("description"),
    applicationName: t("title"),
    openGraph: { title: t("title"), description: t("description"), siteName: t("title"), type: "website", locale: "bg_BG" },
    twitter: { card: "summary_large_image", title: t("title"), description: t("description") },
    alternates: { types: { "text/plain": "/llms.txt", "application/atom+xml": "/feed.xml" } },
  };
}

export default async function LocaleLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const index = getIndex();
  // Client components only need these namespaces; the long-form page copy stays on the server.
  const all = await getMessages();
  const messages = Object.fromEntries(CLIENT_NAMESPACES.map((k) => [k, all[k]]));
  return (
    <html lang={locale} suppressHydrationWarning className={fontVariables}>
      <body className="min-h-full antialiased">
        <ThemeProvider attribute="class" forcedTheme="light" enableSystem={false} disableTransitionOnChange>
          <NextIntlClientProvider messages={messages}>
            {index.demo ? <DemoBanner /> : null}
            <SiteHeader />
            <main id="main">{children}</main>
            <SiteFooter />
          </NextIntlClientProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
