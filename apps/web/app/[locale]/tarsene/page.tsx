// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getSearchIndex } from "@/lib/data";
import { localePath } from "@/lib/format";
import { search } from "@/lib/search";
import type { Lang } from "@/lib/trust";
import { withSocial } from "@/lib/meta";

type Params = Promise<{ locale: string }>;
type Search = Promise<{ q?: string | string[]; str?: string | string[] }>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
const PAGE = 20;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "search" });
  return withSocial({ title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/tarsene") }, robots: { index: false } });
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
  const pageHref = (n: number) => `/tarsene?${new URLSearchParams({ q, ...(n > 1 ? { str: String(n) } : {}) })}`;
  return (
    <Container className="py-8">
      <h1 id="search-h" className="text-[22px] font-medium tracking-[-0.01em]">{t("title")}</h1>
      <p className="mt-1 max-w-2xl text-[13.5px] text-text-secondary">{t("lede")}</p>
      <form action={localePath(lang, "/tarsene")} method="get" role="search" aria-labelledby="search-h" className="mt-5 flex max-w-3xl gap-3">
        <input
          name="q"
          type="search"
          defaultValue={q}
          placeholder={t("placeholder")}
          autoComplete="off"
          maxLength={200}
          className="vx-clamp block h-11 flex-1 border border-input bg-background px-3 text-[15px] outline-none focus-visible:border-text-primary"
        />
        <button type="submit" className="vx-clamp inline-flex h-11 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
          {t("submit")}
        </button>
      </form>
      <p className="mt-3 text-[13px] text-text-secondary">
        {t("byName")}{" "}
        <Link href={q ? `/aktove?${new URLSearchParams({ q })}` : "/aktove"} className="mc-link">{t("byNameLink")}</Link>
      </p>
      {r ? (
        <div className="mt-6 max-w-4xl">
          {r.jump ? (
            <p className="mc-panel mb-6 p-4 text-[14px]">
              {t("jump")} <Link href={`/akt/${r.jump.act}/${r.jump.slug}`} className="mc-link font-medium">{r.jump.label}</Link>
              {" · "}
              <Link href={`/proveri?${new URLSearchParams({ q })}`} className="mc-link">{t("check")}</Link>
            </p>
          ) : null}
          <p className="font-mono text-[12px] tabular text-text-tertiary">{t("total", { count: r.total })}</p>
          {r.partial ? <p className="mt-1 text-[13px] text-text-secondary">{t("partial")}</p> : null}
          <ol className="mt-3 divide-y divide-border border-y border-border">
            {r.hits.map((h) => (
              <li key={`${h.act}/${h.slug}`} className="py-4">
                <div className="flex flex-wrap items-baseline gap-x-3">
                  <Link href={`/akt/${h.act}/${h.slug}`} className="mc-link font-medium">{`${h.label} ${lang === "bg" ? "от" : "of"} ${h.short}`}</Link>
                  {h.heading ? <span className="text-[13px] text-text-secondary">{h.heading}</span> : null}
                  {h.historic ? <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-text-tertiary">{t("historic")}</span> : null}
                </div>
                <p className="mc-text mt-1.5 text-[13.5px] text-text-secondary">{h.snippet}</p>
              </li>
            ))}
          </ol>
          {pages > 1 ? (
            <nav aria-label={t("pages")} className="mt-6 flex items-center gap-4 text-[13px]">
              {page > 1 ? <Link href={pageHref(page - 1)} className="mc-link">{t("prev")}</Link> : null}
              <span className="font-mono tabular text-text-tertiary">{t("page", { page, pages })}</span>
              {page < pages ? <Link href={pageHref(page + 1)} className="mc-link">{t("next")}</Link> : null}
            </nav>
          ) : null}
        </div>
      ) : null}
    </Container>
  );
}
