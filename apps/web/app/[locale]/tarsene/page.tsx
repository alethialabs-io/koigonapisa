// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { redirect } from "next/navigation";
import { Container, TierMark } from "@/components/marks";
import { Marked } from "@/components/search/search-options";
import { Link } from "@/i18n/navigation";
import { searchEverything } from "@/lib/data";
import { localePath } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;
type Search = Promise<{ q?: string | string[]; page?: string | string[]; str?: string | string[] }>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
const PAGE = 20;
const EXAMPLES = ["189з здвп", "§ 5 ПЗР ЗППЦК", "кодекса на труда", "срок за обжалване", "zakon za dvizhenieto"];

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "search" });
  return { ...pageMeta({ title: t("title"), description: t("lede"), path: "/tarsene" }), robots: { index: false } };
}

/**
 * The results page of the site's search engine (lib/search-engine.ts, docs/SEARCH.md): a plain GET
 * form, server-rendered, the state in the URL (`?q=&page=`; `str` is still read). A query that is
 * an exact citation goes straight to the provision.
 */
export default async function SearchPage({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const sp = await searchParams;
  const q = one(sp.q).slice(0, 200).trim();
  const page = Math.max(1, Math.floor(Number(one(sp.page) || one(sp.str))) || 1);
  const t = await getTranslations("search");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const r = q ? searchEverything(q, { limit: PAGE, offset: (page - 1) * PAGE }) : undefined;
  if (r?.jump?.exact && page === 1) redirect(localePath(lang, `/akt/${r.jump.act}/${r.jump.slug}`));
  const pages = r ? Math.ceil(r.total / PAGE) : 0;
  const href = (query: string, n = 1) => `/tarsene?${new URLSearchParams({ q: query, ...(n > 1 ? { page: String(n) } : {}) })}`;
  const nothing = r && !r.total && !r.acts.length && !r.jump && !r.findings.length;
  const from = (page - 1) * PAGE + 1;
  const to = r ? Math.min(r.total, page * PAGE) : 0;

  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 id="search-h" className="t-title">{q ? t("titleFor", { q }) : t("title")}</h1>
      <form action={localePath(lang, "/tarsene")} method="get" role="search" aria-labelledby="search-h" className="mt-3 flex max-w-3xl gap-2">
        <label className="flex-1">
          <span className="sr-only">{t("title")}</span>
          <input name="q" type="search" defaultValue={q} placeholder={t("placeholder")} autoComplete="off" maxLength={200} className="ui-input ui-input--lg w-full [&::-webkit-search-cancel-button]:appearance-none" />
        </label>
        <button type="submit" className="ui-btn ui-btn--primary ui-btn--lg">{t("submit")}</button>
      </form>
      {!q ? <p className="mt-2 max-w-3xl t-meta text-text-tertiary">{t("lede")}</p> : null}

      {r ? (
        <div className="mt-4 max-w-4xl">
          {r.understood || r.within ? (
            <p className="t-label text-text-secondary">
              {r.understood ? t("understood", { q: r.understood }) : null}
              {r.understood && r.within ? " " : null}
              {r.within ? (
                <>
                  {t("within", { short: r.within.short })}{" "}
                  <Link href={href(q.split(/\s+/).filter((w) => w.toLocaleLowerCase("bg") !== r.within!.short.toLocaleLowerCase("bg")).join(" "))} className="mc-link">
                    {t("everywhere")}
                  </Link>
                </>
              ) : null}
            </p>
          ) : null}

          {nothing ? (
            <div className="mt-4 rounded-lg border border-border bg-surface p-4">
              <p className="t-body">{t("none", { q })}</p>
              {r.suggestion ? (
                <p className="mt-2 t-body">
                  <Link href={href(r.suggestion)} className="mc-link font-medium">{t("didYouMean", { q: r.suggestion })}</Link>
                </p>
              ) : null}
              <p className="mt-3 flex flex-wrap items-center gap-1.5 t-label text-text-secondary">
                {t("try")}
                {EXAMPLES.map((e) => (
                  <Link key={e} href={href(e)} className="ui-btn font-normal">{e}</Link>
                ))}
              </p>
            </div>
          ) : null}

          {r.jump || r.provisions.length ? (
            <section aria-labelledby="prov-h" className="mt-6">
              <h2 id="prov-h" className="t-meta text-text-secondary">{t("provisions")}</h2>
              <ul className="mt-1 divide-y divide-border-faint border-y border-border">
                {(r.provisions.length ? r.provisions : [{ act: r.jump!.act, slug: r.jump!.slug, label: r.jump!.label, short: "", heading: r.jump!.heading, text: undefined }]).map((p, i) => (
                  <li key={`${p.act}/${p.slug}`} className="py-2.5">
                    <Link href={`/akt/${p.act}/${p.slug}`} className="font-medium hover:underline">{i === 0 && r.jump ? r.jump.label : `${p.short}, ${p.label}`}</Link>
                    {p.heading ? <span className="ml-3 t-label text-text-secondary">{p.heading}</span> : null}
                    {p.text ? <p className="mt-1 t-label text-text-secondary">{p.text}</p> : null}
                  </li>
                ))}
              </ul>
              <p className="mt-2 t-meta">
                <Link href={`/proveri?${new URLSearchParams({ q })}`} className="mc-link">{t("checkDate")}</Link>
              </p>
            </section>
          ) : null}

          {r.acts.length ? (
            <section aria-labelledby="acts-h" className="mt-6">
              <h2 id="acts-h" className="t-meta text-text-secondary">{t("acts")}</h2>
              <ul className="mt-1 flex flex-wrap gap-1.5">
                {r.acts.map((a) => (
                  <li key={a.slug}>
                    <Link href={`/akt/${a.slug}`} className="ui-btn max-w-[24rem] font-normal" title={a.title}>
                      <span className="font-medium">{a.short}</span>
                      <span className="truncate text-text-secondary">{a.title}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {r.findings.length ? (
            <section aria-labelledby="find-h" className="mt-6">
              <h2 id="find-h" className="t-meta text-text-secondary">{t("findings")}</h2>
              <ul className="mt-1 divide-y divide-border-faint border-y border-border">
                {r.findings.map((f) => (
                  <li key={f.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5">
                    <Link href={`/nahodka/${f.id}`} className="t-body hover:underline">{f.label}</Link>
                    <TierMark tier={f.tier} label={tt(f.tier)} />
                    <span className="t-meta text-text-secondary">{tk(f.kind)}</span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {r.total ? (
            <section aria-labelledby="hits-h" className="mt-6">
              <div className="flex items-baseline justify-between gap-4">
                <h2 id="hits-h" className="t-meta text-text-secondary">{t("texts")}</h2>
                <p className="font-mono text-[12px] tabular text-text-tertiary" aria-live="polite">{t("total", { count: r.total })}</p>
              </div>
              {r.partial ? <p className="mt-1 text-[13px] text-text-secondary">{t("partial")}</p> : null}
              {r.suggestion && page === 1 ? (
                <p className="mt-1 text-[13px]">
                  <Link href={href(r.suggestion)} className="mc-link">{t("didYouMean", { q: r.suggestion })}</Link>
                </p>
              ) : null}
              <ol className="mt-1 divide-y divide-border-faint border-y border-border">
                {r.hits.map((h) => (
                  <li key={`${h.act}/${h.slug}`} className="py-3">
                    <div className="flex flex-wrap items-baseline gap-x-3">
                      <Link href={`/akt/${h.act}/${h.slug}`} className="font-medium hover:underline">{`${h.short}, ${h.label}`}</Link>
                      {h.heading ? <span className="t-label text-text-secondary">{h.heading}</span> : null}
                      {h.historic ? <span className="ui-badge">{t("historic")}</span> : null}
                    </div>
                    <p className="mt-1 t-label text-text-secondary">
                      <Marked text={h.snippet} marks={h.marks} />
                    </p>
                  </li>
                ))}
              </ol>
              {pages > 1 ? (
                <nav aria-label={t("pages")} className="mt-3 flex flex-wrap items-center justify-between gap-2 t-label">
                  <span className="font-mono text-[12px] tabular text-text-tertiary">{t("range", { from, to, total: r.total })}</span>
                  <span className="flex items-center gap-1">
                    {page > 1 ? <Link href={href(q, page - 1)} rel="prev" className="ui-btn ui-btn--ghost">{t("prev")}</Link> : null}
                    <span className="px-2 font-mono text-[12px] tabular text-text-secondary">{t("page", { page, pages })}</span>
                    {page < pages ? <Link href={href(q, page + 1)} rel="next" className="ui-btn ui-btn--ghost">{t("next")}</Link> : null}
                  </span>
                </nav>
              ) : null}
            </section>
          ) : null}
        </div>
      ) : null}
    </Container>
  );
}
