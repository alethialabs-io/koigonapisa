// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getAct } from "@/lib/data";
import { formatDate, formatDv } from "@/lib/format";
import { issueCounts, issueKey } from "@/lib/legal/changes";
import type { Lang } from "@/lib/trust";
import { RangeForm } from "./range-form";
import { pageMeta } from "@/lib/meta";

export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const t = await getTranslations({ locale, namespace: "changes" });
  return pageMeta({ title: t("listTitle", { act: act.summary.short }), description: `${act.summary.title}: всяко изменение в Държавен вестник.`, path: `/akt/${slug}/izmenenia` });
}

/** Every ДВ issue that changed the act, newest first, each linking to its word-level diff. */
export default async function ChangesList({ params }: { params: Params }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const lang = locale as Lang;
  const t = await getTranslations("changes");
  const rows = issueCounts(act);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <nav aria-label={t("eyebrow")} className="t-label text-text-secondary">
        <Link href={`/akt/${slug}`} className="hover:text-text-primary">{act.summary.short}</Link> <span aria-hidden="true">/</span> {t("eyebrow")}
      </nav>
      <h1 className="mt-1 t-title">{t("listTitle", { act: act.summary.short })}</h1>
      <h2 className="mt-6 t-heading">{t("betweenHeading")}</h2>
      <RangeForm lang={lang} slug={slug} />
      <ol className="mt-8 max-w-4xl divide-y divide-border-faint border-y border-border">
        {rows.map((r) => (
          <li key={issueKey(r.dv)} className="grid gap-1 py-3 sm:grid-cols-[11rem_1fr_auto] sm:items-baseline sm:gap-4">
            <span>
              <Link href={`/akt/${slug}/izmenenia/${issueKey(r.dv)}`} className="mc-link font-mono text-[13px] tabular font-medium">{formatDv(r.dv, lang)}</Link>
              <span className="block font-mono text-[11px] text-text-tertiary">{formatDate(r.dv.date, lang)}</span>
            </span>
            <span className="text-[13.5px] text-text-secondary">{r.change}</span>
            <span className="font-mono text-[12px] tabular text-text-tertiary">{t("count", { count: r.count })}</span>
          </li>
        ))}
      </ol>
    </Container>
  );
}
