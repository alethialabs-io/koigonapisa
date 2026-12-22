// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { Search } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { actHeadline, indexHeadline } from "@/lib/buckets";
import { brokenAge } from "@/lib/broken-age";
import { automaticActs, curatedFindings, getIndex, latestBreaks } from "@/lib/data";
import { SITE_URL, formatDate, formatDv } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "home" });
  const m = await getTranslations({ locale, namespace: "meta" });
  const index = getIndex();
  const head = indexHeadline(index);
  return {
    ...pageMeta({ title: m("tagline"), description: t("description", { defects: head.defects, acts: index.totals.acts }), path: "/" }),
    title: { absolute: `${m("title")} · ${m("tagline")}` },
  };
}

/**
 * The home page (docs/DESIGN.md „Pages“): the headline figure as the one line, the search, the real
 * figures (curated acts only), then the most affected acts and the latest problems. No hero.
 */
export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("home");
  const ta = await getTranslations("acts");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const ts = await getTranslations("search");
  const index = getIndex();
  const auto = automaticActs();
  const top = index.acts
    .filter((a) => !auto.has(a.slug))
    .sort((a, b) => b.health.findings.probable - a.health.findings.probable || actHeadline(b).signals - actHeadline(a).signals)
    .slice(0, 8);
  const breaks = latestBreaks(6);
  const head = indexHeadline(index);
  const age = brokenAge(curatedFindings(), index.asOf);
  const num = (n: number) => n.toLocaleString("bg-BG");
  const years = (n: number) => t("facts.yearsValue", { years: n.toLocaleString("bg-BG", { maximumFractionDigits: 1 }) });

  // Every figure here is over the curated acts only (index.totals): the corpus headline.
  const figures: [string, string, string?][] = [
    [num(head.defects), t("facts.defects"), "/aktove?problemi=yurist,veroyatno&vid=kurirani"],
    [num(index.totals.acts), t("facts.acts"), "/aktove?vid=kurirani"],
    [num(index.totals.references), t("facts.references")],
    ...(age
      ? ([
          [years(age.median), t("facts.median")],
          [num(age.overTen), t("facts.overTen")],
        ] as [string, string][])
      : []),
  ];

  const site = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "koigonapisa.bg",
    url: SITE_URL,
    inLanguage: "bg",
    potentialAction: { "@type": "SearchAction", target: `${SITE_URL}/tarsene?q={q}`, "query-input": "required name=q" },
  };

  return (
    <Container className="pt-6 pb-16 md:pt-10">
      <JsonLd data={site} />
      <h1 className="t-title max-w-3xl text-balance md:text-[24px] md:leading-[32px]">
        {t("figure", { count: head.defects })} <span className="text-text-tertiary">{t("figureActs", { count: index.totals.acts })}</span>
      </h1>

      <form action="/tarsene" method="get" role="search" className="mt-4 flex max-w-3xl gap-2">
        <label className="relative flex-1">
          <span className="sr-only">{ts("title")}</span>
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-tertiary" aria-hidden="true" />
          <input type="search" name="q" maxLength={200} placeholder={t("searchPlaceholder")} className="ui-input ui-input--lg w-full pl-10" />
        </label>
        <button type="submit" className="ui-btn ui-btn--primary ui-btn--lg">{ts("submit")}</button>
      </form>
      <p className="mt-2 hidden t-meta text-text-tertiary sm:block">
        {t("searchHint")} <kbd>⌘K</kbd>
      </p>

      <dl className="mt-8 grid max-w-5xl grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border lg:grid-cols-5">
        {figures.map(([v, l, href], i) => (
          <div key={l} className={`flex flex-col-reverse justify-end bg-surface p-4 ${i === 0 && figures.length % 2 ? "col-span-2 lg:col-span-1" : ""}`}>
            <dt className="mt-1.5 t-label text-text-secondary">{l}</dt>
            <dd className="t-figure-lg">
              {href ? <Link href={href} className="hover:underline decoration-1 underline-offset-4">{v}</Link> : v}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 t-meta text-text-tertiary">
        {t("asOf", { date: formatDate(index.asOf, lang) })} · <Link href="/metodologia" className="mc-link">{t("ctaMethod")}</Link>
      </p>

      <div className="mt-12 grid gap-12 lg:grid-cols-[3fr_2fr]">
        <section aria-labelledby="lb-h" className="min-w-0">
          <div className="flex items-baseline justify-between gap-4">
            <h2 id="lb-h" className="t-heading">{t("leaderboard")}</h2>
            <Link href="/aktove" className="t-label text-text-secondary hover:text-text-primary">{t("leaderboardAll")} →</Link>
          </div>
          <div className="mt-2 overflow-x-auto">
            <table className="ui-table min-w-[420px]">
              <thead>
                <tr>
                  <th scope="col">{ta("act")}</th>
                  <th scope="col" className="!text-right">{ta("references")}</th>
                  {index.totals.proven ? <th scope="col" className="!text-right">{tt("proven")}</th> : null}
                  <th scope="col" className="!text-right">{tt("probable")}</th>
                  <th scope="col" className="!text-right">{tt("signal")}</th>
                </tr>
              </thead>
              <tbody>
                {top.map((a) => (
                  <tr key={a.slug}>
                    <td>
                      <Link href={`/akt/${a.slug}`} className="hover:underline">
                        <span className="font-medium">{a.short}</span> <span className="hidden text-text-secondary sm:inline">{a.title}</span>
                      </Link>
                    </td>
                    <td className="num">{num(a.health.references)}</td>
                    {index.totals.proven ? <td className={`num ${a.health.findings.proven ? "" : "zero"}`}>{a.health.findings.proven}</td> : null}
                    <td className={`num ${a.health.findings.probable ? "" : "zero"}`}>{a.health.findings.probable}</td>
                    <td className={`num ${actHeadline(a).signals ? "" : "zero"}`}>{actHeadline(a).signals}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="lt-h" className="min-w-0">
          <h2 id="lt-h" className="t-heading">{t("latest")}</h2>
          <ol className="mt-2 divide-y divide-border-faint border-t border-border">
            {breaks.map((f) => (
              <li key={f.id} className="py-2.5">
                <Link href={`/nahodka/${f.id}`} className="t-body hover:underline">
                  {f.src.label} → {f.tgt.label}
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
                  <TierMark tier={f.tier} label={tt(f.tier)} />
                  <span className="t-meta text-text-secondary">{tk(f.kind)}</span>
                  <span className="ml-auto font-mono text-[11.5px] tabular text-text-tertiary">
                    {f.brokenSince?.cause?.dv ? formatDv(f.brokenSince.cause.dv, lang) : formatDate(f.brokenSince!.date, lang)}
                  </span>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </div>

      <section aria-labelledby="tools-h" className="mt-12">
        <h2 id="tools-h" className="sr-only">{t("tools")}</h2>
        <div className="grid gap-px overflow-hidden rounded-lg border border-border bg-border md:grid-cols-3">
          {(
            [
              ["/proveri", t("tool.check"), t("tool.checkText")],
              ["/proveri/np", t("tool.decree"), t("tool.decreeText")],
              ["/danni", t("tool.data"), t("tool.dataText")],
            ] as const
          ).map(([href, title, text]) => (
            <Link key={href} href={href} className="group block bg-surface p-4 hover:bg-surface-muted">
              <p className="t-body font-medium">{title} <span className="text-text-tertiary transition-transform group-hover:translate-x-0.5">→</span></p>
              <p className="mt-1 t-label text-text-secondary">{text}</p>
            </Link>
          ))}
        </div>
      </section>

      {/* The film (apps/film, rendered by .github/workflows/render-film.yml). Not autoplay. */}
      <section aria-labelledby="film-h" className="mt-12 max-w-4xl">
        <h2 id="film-h" className="t-heading">{t("film.title")}</h2>
        <div className="relative mt-3 aspect-video overflow-hidden rounded-lg border border-border bg-[#050505]">
          <video
            src="/film/film.mp4"
            poster="/film/film-poster.jpg"
            width={1920}
            height={1080}
            controls
            playsInline
            preload="none"
            aria-label={t("film.label")}
            className="block h-full w-full"
          >
            <track kind="captions" src="/film/film.bg.vtt" srcLang="bg" label={t("film.captions")} />
          </video>
        </div>
      </section>
    </Container>
  );
}
