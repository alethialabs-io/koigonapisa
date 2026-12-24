// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { WordDiff } from "@/components/word-diff";
import { Link } from "@/i18n/navigation";
import { getAct } from "@/lib/data";
import { formatDate, formatDv, localePath } from "@/lib/format";
import { dvIssueUrl } from "@/lib/legal/check";
import { changesInIssue, parseIssueKey } from "@/lib/legal/changes";
import type { Lang } from "@/lib/trust";

export function generateStaticParams() {
  return [];
}

export const dynamicParams = true;

type Params = Promise<{ locale: string; slug: string; issue: string }>;

function load(slug: string, issue: string) {
  const act = getAct(slug);
  const key = parseIssueKey(issue);
  if (!act || !key) return null;
  const changes = changesInIssue(act, key);
  return changes ? { act, changes } : null;
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug, issue } = await params;
  const hit = load(slug, issue);
  if (!hit) return {};
  const lang = locale as Lang;
  const t = await getTranslations({ locale, namespace: "changes" });
  return {
    title: t("issueTitle", { dv: formatDv(hit.changes.dv, lang), act: hit.act.summary.short }),
    alternates: { canonical: localePath(lang, `/akt/${slug}/izmenenia/${issue}`) },
  };
}

/** What one ДВ issue changed in one act: provision by provision, word by word, with the source. */
export default async function IssueChanges({ params }: { params: Params }) {
  const { locale, slug, issue } = await params;
  setRequestLocale(locale);
  const hit = load(slug, issue);
  if (!hit) notFound();
  const { act, changes } = hit;
  const lang = locale as Lang;
  const t = await getTranslations("changes");
  const url = dvIssueUrl(changes.dv);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <nav aria-label={t("eyebrow")} className="t-label text-text-secondary">
        <Link href={`/akt/${slug}`} className="hover:text-text-primary">{act.summary.short}</Link> <span aria-hidden="true">/</span>{" "}
        <Link href={`/akt/${slug}/izmenenia`} className="hover:text-text-primary">{t("eyebrow")}</Link>
      </nav>
      <h1 className="mt-1 t-title">{t("issueTitle", { dv: formatDv(changes.dv, lang), act: act.summary.short })}</h1>
      {changes.change ? <p className="mt-1 max-w-3xl t-label text-text-secondary">{changes.change}</p> : null}
      <p className="mt-2 text-[13px] text-text-secondary">
        {formatDate(changes.dv.date, lang)} ·{" "}
        {url ? <a href={url} className="mc-link" rel="noopener nofollow">{t("source")}</a> : t("source")} · {t("count", { count: changes.changes.length })}
      </p>
      <p className="mt-4 max-w-3xl text-[12.5px] text-text-tertiary">{t("legend")}</p>
      <ol className="mt-8 max-w-4xl divide-y divide-border border-y border-border">
        {changes.changes.map((c) => (
          <li key={c.unit.slug} className="py-5">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <Link href={`/akt/${slug}/${c.unit.slug}?den=${c.from}`} className="mc-link font-medium">{c.unit.label}</Link>
              <span className="t-meta text-text-tertiary">{t(`kind.${c.kind}`)}</span>
              <span className="font-mono text-[11.5px] tabular text-text-tertiary">{t("from", { date: formatDate(c.from, lang) })}</span>
            </div>
            {c.by ? <p className="mt-1 text-[12.5px] text-text-secondary">{c.by}</p> : null}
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
