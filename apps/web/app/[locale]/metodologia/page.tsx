// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { REPO_URL } from "@/lib/format";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getIndex } from "@/lib/data";
import { TIER_DEFINITION, trustBoundary, type Lang } from "@/lib/trust";
import { withSocial } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.method" });
  return withSocial({ title: t("title"), description: t("lede") }, "/metodologia");
}

export default async function Methodology({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("pages.method");
  const tt = await getTranslations("tier");
  const tb = trustBoundary("repealed", "proven", lang);
  const deliberate = getIndex().totals.deliberate;
  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-[17px] text-text-secondary">{t("lede")}</p>
      <div className="vx-prose mt-12 max-w-3xl">
        <h2>{t("s1")}</h2>
        <p>{t("p1")}</p>
        <h2>{t("s2")}</h2>
        <p>{t("p2")}</p>
        <h2>{t("s3")}</h2>
      </div>
      <ul className="mt-4 grid max-w-4xl gap-4 md:grid-cols-3">
        {(["proven", "probable", "signal"] as const).map((tier) => (
          <li key={tier} className="mc-panel p-5">
            <TierMark tier={tier} label={tt(tier)} />
            <p className="mt-3 text-[14px] text-text-secondary">{TIER_DEFINITION[tier][lang]}</p>
          </li>
        ))}
      </ul>
      <p className="mt-4 max-w-3xl text-[14.5px] text-text-secondary">{t("automatic")}</p>
      <div className="vx-prose mt-12 max-w-3xl">
        <h2>{t("s4")}</h2>
        <p>{t("p4")}</p>
      </div>
      <blockquote className="mt-4 max-w-3xl rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-5 text-[14.5px]">
        <p>{tb.proves}</p>
        <p className="mt-1">{tb.doesNotProve}</p>
      </blockquote>
      <div className="vx-prose mt-12 max-w-3xl">
        <h2>{t("s6")}</h2>
        <p>{t("p6")}</p>
        <h2>{t("s8")}</h2>
        <p>{t("p8")}</p>
        <h2>{t("s9")}</h2>
        <p>{t("p9")}</p>
        <h2 id="deliberate">{t("s7")}</h2>
        <p>
          {t("p7")}{" "}
          <Link href="/pokritie?izgled=umishleni">{t("deliberateLink")}</Link>
          {deliberate !== undefined ? ` (${deliberate}).` : "."}
        </p>
        <h2>{t("more")}</h2>
        <ul>
          <li><Link href="/pokritie">{t("moreSources")}</Link></li>
          <li><Link href="/popravki">{t("moreCorrections")}</Link></li>
          <li><a href={`${REPO_URL}/blob/main/docs/METHODOLOGY.md`}>{t("moreFull")}</a></li>
        </ul>
      </div>
    </Container>
  );
}
