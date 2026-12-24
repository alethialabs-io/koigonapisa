// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { WordDiff } from "@/components/word-diff";
import { Link } from "@/i18n/navigation";
import { getAct, getIndex } from "@/lib/data";
import { formatDate, formatDv, localePath } from "@/lib/format";
import { changesBetween, issueKey, rangeOf } from "@/lib/legal/changes";
import type { Lang } from "@/lib/trust";
import { RangeForm } from "../range-form";

/** Rendered per request: the two days come from `?ot=` and `?do=`. */
export const dynamic = "force-dynamic";

type Params = Promise<{ locale: string; slug: string }>;
type Search = Promise<{ ot?: string | string[]; do?: string | string[] }>;

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const t = await getTranslations({ locale, namespace: "changes" });
  return {
    title: t("betweenMetaTitle", { act: act.summary.short }),
    alternates: { canonical: localePath(locale as Lang, `/akt/${slug}/izmenenia/mezhdu`) },
    robots: { index: false },
  };
}

/** What changed in an act between any two days: provision by provision, word by word. */
export default async function ChangesBetween({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const lang = locale as Lang;
  const t = await getTranslations("changes");
  const q = await searchParams;
  const [from, to] = rangeOf(one(q.ot), one(q.do), getIndex().asOf);
  const changes = changesBetween(act, from, to);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <nav aria-label={t("eyebrow")} className="t-label text-text-secondary">
        <Link href={`/akt/${slug}`} className="hover:text-text-primary">{act.summary.short}</Link> <span aria-hidden="true">/</span>{" "}
        <Link href={`/akt/${slug}/izmenenia`} className="hover:text-text-primary">{t("eyebrow")}</Link>
      </nav>
      <h1 className="mt-1 t-title">
        {t("betweenTitle", { act: act.summary.short, from: formatDate(from, lang), to: formatDate(to, lang) })}
      </h1>
      <RangeForm lang={lang} slug={slug} from={from} to={to} />
      <p className="mt-4 text-[13px] text-text-secondary">{t("count", { count: changes.length })}</p>
      <p className="mt-2 max-w-3xl text-[12.5px] text-text-tertiary">{t("legend")}</p>
      <ol className="mt-8 max-w-4xl divide-y divide-border border-y border-border">
        {changes.map((c) => (
          <li key={c.unit.slug} className="py-5">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <Link href={`/akt/${slug}/${c.unit.slug}?den=${to}`} className="mc-link font-medium">{c.unit.label}</Link>
              <span className="t-meta text-text-tertiary">{t(`kind.${c.kind}`)}</span>
            </div>
            {c.by.length > 0 ? (
              <p className="mt-1 text-[12.5px] text-text-secondary">
                {c.by.map((dv, i) => (
                  <span key={issueKey(dv)}>
                    {i > 0 ? ", " : ""}
                    <Link href={`/akt/${slug}/izmenenia/${issueKey(dv)}`} className="mc-link">{formatDv(dv, lang)}</Link>
                  </span>
                ))}
              </p>
            ) : null}
            {c.kind === "repealed" || c.kind === "voided" ? (
              c.before ? <p className="mc-text mt-2 text-[14px] text-text-tertiary line-through">{c.before}</p> : null
            ) : (
              <WordDiff diff={c.diff} />
            )}
          </li>
        ))}
      </ol>
    </Container>
  );
}
