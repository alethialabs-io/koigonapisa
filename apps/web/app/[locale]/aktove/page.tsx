// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { Link } from "@/i18n/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Leaderboard } from "@/components/leaderboard";
import { Container } from "@/components/marks";
import { getIndex } from "@/lib/data";
import type { Lang } from "@/lib/trust";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "acts" });
  return { title: t("title"), description: t("lede") };
}

export default async function ActsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("acts");
  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <p className="mt-4 flex gap-5 text-[13.5px]">
        <Link href="/komisii" className="mc-link">{t("byCommittee")}</Link>
        <Link href="/pokritie" className="mc-link">{t("sources")}</Link>
      </p>
      <div className="mt-10">
        <Leaderboard rows={getIndex().acts} lang={locale as Lang} />
      </div>
    </Container>
  );
}
