// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getIndex, getSearchIndex } from "@/lib/data";
import { matchesName } from "@/lib/list-query";
import { localePath } from "@/lib/format";
import { search } from "@/lib/search";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;
type Search = Promise<{ q?: string | string[]; str?: string | string[] }>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
const PAGE = 20;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "search" });
  return { ...pageMeta({ title: t("title"), description: t("lede"), path: "/tarsene" }), robots: { index: false } };
}

/** Full-text search: a plain GET form, server-rendered; a citation jumps to the provision. */
export default async function SearchPage({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const sp = await searchParams;
  const q = one(sp.q).slice(0, 200);
  const page = Math.max(1, Number(one(sp.str)) || 1);
  const t = await getTranslations("search");
  const r = q ? search(getSearchIndex(), q, PAGE, (page - 1) * PAGE) : undefined;
  const pages = r ? Math.ceil(r.total / PAGE) : 0;
  const acts = q && page === 1 ? getIndex().acts.filter((a) => matchesName(a, q)).sort((x, y) => Number(x.curation === "automatic") - Number(y.curation === "automatic") || x.short.length - y.short.length).slice(0, 6) : [];
  const pageHref = (n: number) => `/tarsene?${new URLSearchParams({ q, ...(n > 1 ? { str: String(n) } : {}) })}`;
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 id="search-h" className="t-title">{q ? t("titleFor", { q }) : t("title")}</h1>
      <form action={localePath(lang, "/tarsene")} method="get" role="search" aria-labelledby="search-h" className="mt-3 flex max-w-3xl gap-2">
        <label className="flex-1">
          <span className="sr-only">{t("title")}</span>
          <input name="q" type="search" defaultValue={q} placeholder={t("placeholder")} autoComplete="off" maxLength={200} className="ui-input ui-input--lg w-full" />
        </label>
        <button type="submit" className="ui-btn ui-btn--primary ui-btn--lg">{t("submit")}</button>
      </form>
      <p className="mt-2 max-w-3xl t-meta text-text-tertiary">{t("lede")}</p>
      {acts.length ? (
        <section aria-labelledby="acts-h" className="mt-6 max-w-4xl">
          <h2 id="acts-h" className="t-meta text-text-secondary">{t("acts")}</h2>
          <ul className="mt-1 flex flex-wrap gap-1.5">
            {acts.map((a) => (
              <li key={a.slug}>
                <Link href={`/akt/${a.slug}`} className="ui-btn max-w-[22rem] font-normal" title={a.title}>
                  <span className="font-medium">{a.short}</span>
                  <span className="truncate text-text-secondary">{a.title}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {r ? (
        <div className="mt-6 max-w-4xl">
          {r.jump ? (
            <p className="mb-4 rounded-lg border border-border bg-surface p-3 t-body">
              {t("jump")} <Link href={`/akt/${r.jump.act}/${r.jump.slug}`} className="mc-link font-medium">{r.jump.label}</Link>
              {" · "}
              <Link href={`/proveri?${new URLSearchParams({ q })}`} className="mc-link">{t("check")}</Link>
            </p>
          ) : null}
          <p className="font-mono text-[12px] tabular text-text-tertiary">{t("total", { count: r.total })}</p>
          {r.partial ? <p className="mt-1 text-[13px] text-text-secondary">{t("partial")}</p> : null}
          <ol className="mt-2 divide-y divide-border-faint border-y border-border">
            {r.hits.map((h) => (
              <li key={`${h.act}/${h.slug}`} className="py-3">
                <div className="flex flex-wrap items-baseline gap-x-3">
                  <Link href={`/akt/${h.act}/${h.slug}`} className="font-medium hover:underline">{`${h.short}, ${h.label}`}</Link>
                  {h.heading ? <span className="t-label text-text-secondary">{h.heading}</span> : null}
                  {h.historic ? <span className="ui-badge">{t("historic")}</span> : null}
                </div>
                <p className="mt-1 t-label text-text-secondary">{h.snippet}</p>
              </li>
            ))}
          </ol>
          {pages > 1 ? (
            <nav aria-label={t("pages")} className="mt-3 flex items-center justify-end gap-1 t-label">
              {page > 1 ? <Link href={pageHref(page - 1)} rel="prev" className="ui-btn ui-btn--ghost">{t("prev")}</Link> : null}
              <span className="px-2 font-mono text-[12px] tabular text-text-secondary">{t("page", { page, pages })}</span>
              {page < pages ? <Link href={pageHref(page + 1)} rel="next" className="ui-btn ui-btn--ghost">{t("next")}</Link> : null}
            </nav>
          ) : null}
        </div>
      ) : null}
    </Container>
  );
}
