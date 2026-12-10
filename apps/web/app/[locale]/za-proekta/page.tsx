// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { AlethiaLockup } from "@alethialabs/brand/lockup";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { REPO_URL } from "@/lib/format";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.about" });
  return { title: t("eyebrow"), description: t("p1") };
}

export default async function About({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.about");
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <div className="vx-prose mt-8 max-w-3xl">
        <p>{t("p1")}</p>
        <p>{t("p2")}</p>
        <p>{t("p3")}</p>
      </div>
      <section className="mc-panel mt-12 max-w-3xl p-8" aria-labelledby="alethia-h">
        <h2 id="alethia-h" className="vx-eyebrow">{t("builtBy")}</h2>
        <a href="https://alethialabs.io" className="mt-5 inline-block text-text-primary hover:opacity-80" aria-label="Alethia Labs">
          <AlethiaLockup tag="labs" size={40} />
        </a>
        <p className="mt-5 text-text-secondary">{t("builtByText")}</p>
        <p className="mt-3 text-[13px] text-text-tertiary">{t("license")}</p>
        <p className="mt-5">
          <a href={REPO_URL} className="mc-link text-[14px]">
            {t("source")}
          </a>
        </p>
      </section>
    </Container>
  );
}
