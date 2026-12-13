// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getAct, getIndex } from "@/lib/data";
import { PrintButton } from "@/components/print-button";
import { formatDate, formatDv, localePath, SITE_URL } from "@/lib/format";
import { dvIssueUrl } from "@/lib/legal/check";
import { resolveDay } from "@/lib/legal/timeline";
import { readerHtml } from "@/lib/reader-html";
import type { Lang } from "@/lib/trust";
import { actTitle } from "@/lib/view";

/** Rendered per request: the day comes from `?den=`. */
export const dynamic = "force-dynamic";

type Params = Promise<{ locale: string; slug: string }>;
type Search = Promise<{ den?: string | string[] }>;


export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const t = await getTranslations({ locale, namespace: "reader" });
  return { title: t("title", { act: act.summary.short }), alternates: { canonical: localePath(locale as Lang, `/akt/${slug}/tekst`) } };
}

/**
 * The act as a readable text on one day (#42): every provision in force, in document order,
 * every reference a link coloured by its verdict on that day. Server-rendered, no client code,
 * so it prints and works without JavaScript.
 */
export default async function Reader({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const lang = locale as Lang;
  const t = await getTranslations("reader");
  const ts = await getTranslations("status");
  const index = getIndex();
  const den = (await searchParams).den;
  const day = resolveDay(Array.isArray(den) ? den[0] : den, index.asOf);
  const last = [...act.timeline].reverse().find((e) => e.dv.date <= day);
  const prefix = localePath(lang, "").replace(/\/$/, "");
  const base = `${prefix}/akt/${slug}`;

  return (
    <Container className="py-14 print:py-0">
      <p className="vx-eyebrow print:hidden">
        <Link href={`/akt/${slug}`} className="mc-link">{act.summary.short}</Link> · {t("eyebrow")}
      </p>
      <h1 className="mt-2 max-w-4xl text-[length:var(--text-display-sm)]">{actTitle(act, lang)}</h1>
      <p className="mt-3 text-[14px] text-text-secondary">
        {t("onDay", { date: formatDate(day, lang) })}
        {last ? (
          <>
            {" · "}
            {t("lastChange")}{" "}
            {dvIssueUrl(last.dv) ? <a href={dvIssueUrl(last.dv)} className="mc-link" rel="noopener nofollow">{formatDv(last.dv, lang)}</a> : formatDv(last.dv, lang)}
          </>
        ) : null}
      </p>
      <form method="get" action={localePath(lang, `/akt/${slug}/tekst`)} className="mt-4 flex items-end gap-3 print:hidden">
        <label>
          <span className="vx-eyebrow">{t("dateLabel")}</span>
          <input
            type="date"
            name="den"
            defaultValue={day}
            className="vx-clamp mt-1 block h-10 border border-input bg-background px-3 font-mono text-[13px] tabular outline-none focus-visible:border-text-primary"
          />
        </label>
        <button type="submit" className="vx-clamp inline-flex h-10 items-center border border-input px-4 text-[13px] font-medium hover:bg-surface-muted">
          {t("show")}
        </button>
        <PrintButton label={t("print")} />
        <Link href={`/akt/${slug}/izmenenia`} className="mc-link ml-auto text-[13px]">{t("changes")}</Link>
      </form>
      <p className="mt-4 max-w-3xl text-[12.5px] text-text-tertiary">{t("note", { asOf: formatDate(index.asOf, lang) })}</p>

      {/* One HTML string, not ~3,000 React elements: serialized once, hydrated as one node (#42). */}
      <article
        className="mt-10 max-w-3xl"
        lang="bg"
        dangerouslySetInnerHTML={{
          __html: readerHtml(act, { day, prefix, slug, labels: { repealed: t("repealed"), voided: t("voided"), state: (s) => ts(s as Parameters<typeof ts>[0]) } }, index.asOf),
        }}
      />

      {/* Printed only: where the text comes from, so a printout can be checked against the ДВ. */}
      <section className="mt-10 hidden border-t border-border pt-4 text-[11px] leading-snug print:block" lang="bg">
        <p>
          {t("permalink")}: {SITE_URL}
          {base}/tekst?den={day}
        </p>
        <p>
          {t("printedData", { asOf: formatDate(index.asOf, lang) })}
        </p>
        <p className="mt-2 font-medium">{t("sources")}</p>
        <ol className="mt-1 columns-2 gap-6">
          {act.timeline
            .filter((e) => e.dv.date <= day)
            .map((e) => (
              <li key={`${e.dv.year}-${e.dv.number}`}>
                {formatDv(e.dv, lang)}
                {dvIssueUrl(e.dv) ? ` — ${dvIssueUrl(e.dv)}` : ""}
              </li>
            ))}
        </ol>
      </section>
    </Container>
  );
}
