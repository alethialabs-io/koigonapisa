// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations, setRequestLocale } from "next-intl/server";
import { CheckBox } from "@/components/check-box";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { actHeadline, indexHeadline } from "@/lib/buckets";
import { brokenAge } from "@/lib/broken-age";
import { automaticActs, curatedFindings, getIndex, latestBreaks } from "@/lib/data";
import { formatDate, formatDv } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { checkExample } from "@/lib/view";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("home");
  const tc = await getTranslations("check");
  const td = await getTranslations("decree");
  const ta = await getTranslations("acts");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const index = getIndex();
  const auto = automaticActs();
  const top = index.acts
    .filter((a) => !auto.has(a.slug))
    .sort((a, b) => b.health.findings.probable - a.health.findings.probable || actHeadline(b).signals - actHeadline(a).signals)
    .slice(0, 5);
  const breaks = latestBreaks(5);
  const head = indexHeadline(index);
  const age = brokenAge(curatedFindings(), index.asOf);
  const numLocale = lang === "en" ? "en" : "bg";

  return (
    <>
      <section className="relative overflow-hidden border-b border-border">
        <div className="ah-grid-bg" aria-hidden="true" />
        <Container className="relative py-20 md:py-28">
          <h1 className="max-w-4xl text-[length:var(--text-display-md)] leading-[1.05] md:text-[length:var(--text-display-lg)]">
            <span className="tabular">{t("figure", { count: head.defects })}</span>{" "}
            <span className="text-text-tertiary">{t("figureActs", { count: index.totals.acts })}</span>
          </h1>
          <p className="mt-6 max-w-2xl text-[17px] text-text-secondary">{t("lede")}</p>
          {age ? (
            <dl className="mt-10 grid max-w-4xl grid-cols-2 gap-x-8 gap-y-6 border-y border-border py-6 md:grid-cols-4">
              {[
                [index.totals.references.toLocaleString(numLocale), t("facts.references")],
                [t("facts.yearsValue", { years: age.median.toLocaleString(numLocale, { maximumFractionDigits: 1 }) }), t("facts.median")],
                [String(age.overTen), t("facts.overTen")],
                [t("facts.yearsValue", { years: age.max.toLocaleString(numLocale, { maximumFractionDigits: 1 }) }), t("facts.oldest")],
              ].map(([v, l]) => (
                <div key={l} className="flex flex-col-reverse">
                  <dt className="mt-2 text-[13px] text-text-secondary">{l}</dt>
                  <dd className="font-mono text-[28px] font-medium leading-none tabular">{v}</dd>
                </div>
              ))}
            </dl>
          ) : null}
          <p className="mt-3 text-[12.5px] text-text-tertiary">{t("asOf", { date: formatDate(index.asOf, lang) })}</p>
          <section aria-labelledby="check-h" className="mc-panel mt-10 max-w-3xl bg-background p-5 md:p-6">
            <h2 id="check-h" className="text-xl tracking-tight">{tc("title")}</h2>
            <p className="mt-1 text-[14px] text-text-secondary">{tc("lede")}</p>
            <div className="mt-5">
              <CheckBox lang={lang} demo={index.demo} headingId="check-h" example={checkExample()} />
            </div>
            <p className="mt-4 text-[13.5px]">
              <Link href="/proveri/np" className="mc-link font-medium">{td("cta")}</Link>
            </p>
          </section>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/aktove" className="vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
              {t("ctaActs")}
            </Link>
            <Link href="/metodologia" className="vx-clamp inline-flex h-10 items-center border border-input px-5 text-[14px] font-medium hover:bg-surface-muted">
              {t("ctaMethod")}
            </Link>
          </div>
        </Container>
      </section>

      {/* The film (apps/film, rendered by .github/workflows/render-film.yml). Not autoplay. */}
      <section className="border-b border-border">
        <Container className="py-12 md:py-16">
          <div className="relative aspect-video overflow-hidden border border-border bg-[#050505]">
            <video
              src="/film/film.mp4"
              poster="/film/film-poster.jpg"
              width={1920}
              height={1080}
              controls
              playsInline
              preload="metadata"
              aria-label={t("film.label")}
              className="block h-full w-full"
            >
              <track kind="captions" src="/film/film.bg.vtt" srcLang="bg" label={t("film.captions")} />
            </video>
          </div>
        </Container>
      </section>

      <section aria-labelledby="np-h" className="border-b border-border">
        <Container className="grid gap-6 py-12 md:grid-cols-[3fr_2fr] md:items-center">
          <div>
            <h2 id="np-h" className="text-2xl tracking-tight">{td("homeTitle")}</h2>
            <p className="mt-3 max-w-2xl text-[15px] text-text-secondary">{td("homeText")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-4 md:justify-end">
            <Link href="/proveri/np" className="vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
              {td("homeCta")}
            </Link>
            <Link href="/pokritie" className="mc-link text-[13px]">{td("coverageLink")}</Link>
          </div>
        </Container>
      </section>

      <Container className="grid gap-14 py-16 lg:grid-cols-[3fr_2fr]">
        <section aria-labelledby="lb-h">
          <div className="flex items-baseline justify-between">
            <h2 id="lb-h" className="text-xl tracking-tight">{t("leaderboard")}</h2>
            <Link href="/aktove" className="mc-link text-[13px] text-text-secondary">{t("leaderboardAll")}</Link>
          </div>
          <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[420px] text-[14px]">
            <thead>
              <tr className="border-b border-border text-left">
                <th scope="col" className="vx-eyebrow py-2 font-medium">{ta("act")}</th>
                <th scope="col" className="vx-eyebrow py-2 pl-4 text-right font-medium">{ta("references")}</th>
                {index.totals.proven ? <th scope="col" className="vx-eyebrow py-2 pl-4 text-right font-medium">{tt("proven")}</th> : null}
                <th scope="col" className="vx-eyebrow py-2 pl-4 text-right font-medium">{tt("probable")}</th>
                <th scope="col" className="vx-eyebrow py-2 pl-4 text-right font-medium">{tt("signal")}</th>
              </tr>
            </thead>
            <tbody>
              {top.map((a) => (
                <tr key={a.slug} className="border-b border-border-faint">
                  <td className="py-2.5">
                    <Link href={`/akt/${a.slug}`} className="hover:underline">
                      <span className="font-medium">{a.short}</span>{" "}
                      <span className="hidden text-text-secondary sm:inline">{lang === "en" ? (a.titleEn ?? a.title) : a.title}</span>
                    </Link>
                  </td>
                  <td className="py-2.5 pl-4 text-right font-mono tabular">{a.health.references.toLocaleString(lang === "en" ? "en" : "bg")}</td>
                  {index.totals.proven ? (
                  <td className="py-2.5 pl-4 text-right font-mono tabular">
                    {a.health.findings.proven > 0 ? <Link href={`/akt/${a.slug}#findings`} className="hover:underline">{a.health.findings.proven}</Link> : <span className="text-text-tertiary">0</span>}
                  </td>
                  ) : null}
                  <td className="py-2.5 pl-4 text-right font-mono tabular">
                    {a.health.findings.probable > 0 ? <Link href={`/akt/${a.slug}#findings`} className="hover:underline">{a.health.findings.probable}</Link> : <span className="text-text-tertiary">0</span>}
                  </td>
                  <td className="py-2.5 pl-4 text-right font-mono tabular">
                    {actHeadline(a).signals > 0 ? <Link href={`/akt/${a.slug}#findings`} className="hover:underline">{actHeadline(a).signals}</Link> : <span className="text-text-tertiary">0</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </section>

        <section aria-labelledby="lt-h">
          <h2 id="lt-h" className="text-xl tracking-tight">{t("latest")}</h2>
          <ol className="mt-4 space-y-4">
            {breaks.map((f) => (
              <li key={f.id} className="border-l border-border pl-4">
                <p className="font-mono text-[11.5px] tabular text-text-tertiary">
                  {f.brokenSince?.cause?.dv ? formatDv(f.brokenSince.cause.dv, lang) : ""} · {formatDate(f.brokenSince!.date, lang)}
                </p>
                <Link href={`/nahodka/${f.id}`} className="mt-1 block text-[14px] hover:underline">
                  {f.src.label} → {f.tgt.label}
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-3">
                  <TierMark tier={f.tier} label={tt(f.tier)} />
                  <span className="text-[12.5px] text-text-secondary">{tk(f.kind)}</span>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </Container>
    </>
  );
}
