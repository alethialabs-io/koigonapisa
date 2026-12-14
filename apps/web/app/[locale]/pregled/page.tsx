// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { ReviewForm } from "@/components/review-form";
import { Link } from "@/i18n/navigation";
import { findReference, getFinding } from "@/lib/data";
import { formatDate } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { submitReview } from "./actions";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "review" });
  return { title: t("title"), description: t("lede") };
}

/** What the reviewer is judging, so they need not leave the page: citing text, target, kind, day. */
async function FindingSummary({ id, lang }: { id: string; lang: Lang }) {
  const f = getFinding(id);
  if (!f) return null;
  const t = await getTranslations("review");
  const tk = await getTranslations("kind");
  const quote = findReference(f.reference)?.quote;
  return (
    <section aria-labelledby="summary" className="mc-panel mt-10 max-w-2xl p-5 text-[14px]">
      <h2 id="summary" className="vx-eyebrow">{t("summary")}</h2>
      <dl className="mt-3 space-y-3">
        <div>
          <dt className="text-text-tertiary">{t("summaryCiting")}</dt>
          <dd className="mt-0.5">
            {f.src.label}
            {quote ? <span className="ml-2 text-text-secondary">„{quote}“</span> : null}
          </dd>
        </div>
        <div>
          <dt className="text-text-tertiary">{t("summaryTarget")}</dt>
          <dd className="mt-0.5">{f.tgt.label}</dd>
        </div>
        <div className="flex flex-wrap gap-x-8 gap-y-3">
          <div>
            <dt className="text-text-tertiary">{t("summaryKind")}</dt>
            <dd className="mt-0.5">{tk(f.kind)}</dd>
          </div>
          <div>
            <dt className="text-text-tertiary">{t("summaryDate")}</dt>
            <dd className="mt-0.5 font-mono tabular">{formatDate(f.asOf, lang)}</dd>
          </div>
        </div>
      </dl>
      <p className="mt-3 text-[13px] text-text-secondary">{f.explanation[lang]}</p>
      <Link href={`/nahodka/${f.id}`} className="mc-link mt-3 inline-block text-[13px]">{t("summaryOpen")}</Link>
    </section>
  );
}

export default async function ReviewPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("review");
  const raw = (await searchParams).target;
  const target = typeof raw === "string" ? raw.slice(0, 200) : "";
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      {target ? <FindingSummary id={target} lang={locale as Lang} /> : null}
      <div className="mt-10 max-w-2xl">
        <ReviewForm action={submitReview} target={target} />
      </div>
    </Container>
  );
}
