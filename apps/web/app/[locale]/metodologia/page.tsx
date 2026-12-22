// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { REPO_URL } from "@/lib/format";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getIndex } from "@/lib/data";
import { TIER_DEFINITION, trustBoundary, type Lang } from "@/lib/trust";
import { pageMeta } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.method" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/metodologia" });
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
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title">{t("title")}</h1>
      <div className="mt-4 grid gap-10 lg:grid-cols-[11rem_minmax(0,1fr)]">
      <nav aria-label={t("toc")} className="hidden lg:block">
        <ul className="sticky top-16 space-y-1 t-label">
          {(["s1", "s2", "s3", "s4", "s6", "s8", "s9", "deliberate", "more"] as const).map((id) => (
            <li key={id}>
              <a href={`#${id}`} className="block rounded-[2px] px-2 py-1 text-text-secondary hover:bg-surface-muted hover:text-text-primary">{t(id === "deliberate" ? "s7" : id)}</a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0">
      <div className="vx-prose max-w-3xl">
        <h2 id="s1" className="scroll-mt-20">{t("s1")}</h2>
        <p>{t("p1")}</p>
        <h2 id="s2" className="scroll-mt-20">{t("s2")}</h2>
        <p>{t("p2")}</p>
        <h2 id="s3" className="scroll-mt-20">{t("s3")}</h2>
      </div>
      <ul className="mt-4 grid max-w-4xl gap-4 md:grid-cols-3">
        {(["proven", "probable", "signal"] as const).map((tier) => (
          <li key={tier} className="rounded-lg border border-border bg-surface p-4">
            <TierMark tier={tier} label={tt(tier)} />
            <p className="mt-3 text-[14px] text-text-secondary">{TIER_DEFINITION[tier][lang]}</p>
          </li>
        ))}
      </ul>
      <p className="mt-4 max-w-3xl text-[14.5px] text-text-secondary">{t("automatic")}</p>
      <div className="vx-prose mt-10 max-w-3xl">
        <h2 id="s4" className="scroll-mt-20">{t("s4")}</h2>
        <p>{t("p4")}</p>
      </div>
      <blockquote className="mt-4 max-w-3xl rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-5 text-[14.5px]">
        <p>{tb.proves}</p>
        <p className="mt-1">{tb.doesNotProve}</p>
      </blockquote>
      <div className="vx-prose mt-10 max-w-3xl">
        <h2 id="s6" className="scroll-mt-20">{t("s6")}</h2>
        <p>{t("p6")}</p>
        <h2 id="s8" className="scroll-mt-20">{t("s8")}</h2>
        <p>{t("p8")}</p>
        <h2 id="s9" className="scroll-mt-20">{t("s9")}</h2>
        <p>{t("p9")}</p>
        <h2 id="deliberate" className="scroll-mt-20">{t("s7")}</h2>
        <p>
          {t("p7")}{" "}
          <Link href="/pokritie?izgled=umishleni">{t("deliberateLink")}</Link>
          {deliberate !== undefined ? ` (${deliberate}).` : "."}
        </p>
        <h2 id="more" className="scroll-mt-20">{t("more")}</h2>
        <ul>
          <li><Link href="/pokritie">{t("moreSources")}</Link></li>
          <li><Link href="/popravki">{t("moreCorrections")}</Link></li>
          <li><a href={`${REPO_URL}/blob/main/docs/METHODOLOGY.md`}>{t("moreFull")}</a></li>
        </ul>
      </div>
      </div>
      </div>
    </Container>
  );
}
