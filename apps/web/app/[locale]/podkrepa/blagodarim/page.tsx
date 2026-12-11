// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.support" });
  return { title: t("doneTitle"), robots: { index: false } };
}

export default async function Thanks({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.support");
  return (
    <Container className="py-20">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("doneTitle")}</h1>
      <p className="mt-3 max-w-2xl text-[17px] text-text-secondary">{t("doneText")}</p>
      <p className="mt-8 flex gap-6 text-[14px]">
        <Link href="/aktove" className="mc-link">{t("doneActs")}</Link>
        <Link href="/vklyuchete-se" className="mc-link">{t("doneJoin")}</Link>
      </p>
    </Container>
  );
}
