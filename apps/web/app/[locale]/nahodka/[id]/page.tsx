// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { DayLink, DayScope } from "@/components/day";
import { FindingDayNote } from "@/components/finding-day";
import { FindingOpinionsSection } from "@/components/finding-opinions";
import { FindingPanel } from "@/components/inspector";
import { FindingLawyers } from "@/components/lawyer/finding-lawyers";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { timingText } from "@/lib/buckets";
import { prerenderedFindings } from "@/lib/render-budget";
import { findReference, getAct, getAllFindings, getFinding, getIndex } from "@/lib/data";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import { findingMarkdown, findingUrl } from "@/lib/markdown";
import { opinionsFor } from "@/lib/opinions";
import { plainFinding } from "@/lib/plain";
import { TIER_LABEL, kernelVerdictWord, type Lang } from "@/lib/trust";
import { relatedActs, scrubberLabels, stopsForActs, targetHrefs, targetsFor } from "@/lib/view";

export function generateStaticParams() {
  return prerenderedFindings(getAllFindings()).map((f) => ({ id: f.id }));
}

// Findings past the prerender budget render on first request (lib/render-budget.ts).
export const dynamicParams = true;

export async function generateMetadata({ params }: { params: Promise<{ locale: string; id: string }> }): Promise<Metadata> {
  const { locale, id } = await params;
  const f = getFinding(id);
  if (!f) return {};
  const lang = locale as Lang;
  const plain = plainFinding(f, lang);
  const title = `${f.src.label} → ${f.tgt.label}`;
  const description = `${getIndex().demo ? (lang === "bg" ? "ДЕМО (измислени данни). " : "DEMO (fictional data). ") : ""}${plain.what} ${plain.why}`;
  return {
    title,
    description,
    openGraph: { title: plain.what, description: plain.why, type: "article", url: localePath(lang, `/nahodka/${id}`) },
    twitter: { card: "summary_large_image", title: plain.what, description: plain.why },
    alternates: {
      canonical: localePath(lang, `/nahodka/${id}`),
      types: { "text/markdown": localePath(lang, `/nahodka/${id}.md`), "application/json": `/api/v1/findings/${id}.json` },
    },
  };
}

export default async function FindingPage({ params }: { params: Promise<{ locale: string; id: string }> }) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const f = getFinding(id);
  if (!f) notFound();
  const lang = locale as Lang;
  const index = getIndex();
  const t = await getTranslations("finding");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const ts = await getTranslations("scrubber");
  const tr = await getTranslations("review");
  const ref = findReference(f.reference);
  const act = getAct(f.act)!;
  const tKey = `${f.tgt.act}/${f.tgt.slug}`;
  const target = targetsFor([f])[tKey];
  const hrefs = targetHrefs([f, { tgt: f.src }]);
  const md = findingMarkdown(f, lang, { demo: index.demo });
  const plain = plainFinding(f, lang);
  const opinions = opinionsFor(f.id);
  const reviewHref = `/pregled?target=${encodeURIComponent(f.id)}`;
  const citation =
    lang === "bg"
      ? `„${f.src.label} → ${f.tgt.label}“, ${TIER_LABEL[f.tier].bg}, koigonapisa.bg, ${f.asOf}, ${findingUrl(lang, f.id)}`
      : `"${f.src.label} → ${f.tgt.label}", ${TIER_LABEL[f.tier].en}, koigonapisa.bg, ${f.asOf}, ${findingUrl(lang, f.id)}`;
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Claim",
    name: `${f.src.label} → ${f.tgt.label}`,
    text: f.explanation[lang],
    datePublished: f.asOf,
    url: `${SITE_URL}${localePath(lang, `/nahodka/${f.id}`)}`,
    about: { "@type": "Legislation", name: act.summary.title, legislationIdentifier: act.summary.short },
    ...(index.demo ? { disambiguatingDescription: "DEMO: fictional finding. Not Bulgarian law." } : {}),
  };

  return (
    <DayScope asOf={index.asOf}>
      <JsonLd data={jsonLd} />
      <Container className="py-12">
        <nav aria-label={t("breadcrumb")} className="text-[13px] text-text-secondary">
          <Link href={`/akt/${act.summary.slug}`} className="mc-link">{act.summary.short}</Link> / {t("eyebrow")}
        </nav>
        <h1 className="mt-3 max-w-4xl text-[26px] leading-[1.18] tracking-tight md:text-[34px]">{plain.what}</h1>
        <p className="mt-4 max-w-3xl text-[17px] text-text-secondary">{plain.why}</p>
        <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
          <TierMark tier={f.tier} label={tt(f.tier)} />
          <span className="text-[14px] text-text-secondary">{tk(f.kind)}</span>
          {f.review?.verdict === "holds" ? <span className="text-[14px] text-text-secondary">{tt("aiChecked")}</span> : null}
          {f.brokenSince ? (
            <span className="text-[14px]">
              {f.brokenSince.cause?.dv ? t("blame", { dv: formatDv(f.brokenSince.cause.dv, lang) }) : `${t("brokenSince")} ${formatDate(f.brokenSince.date, lang)}`}
              {f.brokenSince.cause?.by ? <span className="text-text-secondary">, {f.brokenSince.cause.by.label}</span> : null}
              {f.brokenSince.cause?.dv ? (
                <span className="ml-2 font-mono text-[12px] text-text-tertiary">{t("blameDate", { date: formatDate(f.brokenSince.date, lang) })}</span>
              ) : null}
            </span>
          ) : null}
        </div>
        <div className="mt-4">
          <FindingDayNote finding={f} reference={ref} target={target} lang={lang} />
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <Link href={reviewHref} className="vx-clamp inline-flex h-10 items-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90">
            {tr("action")}
          </Link>
          <CopyButton text={citation} label={t("copyCitation")} done={t("copied")} failed={t("copyFailed")} />
        </div>
        <div className="mt-3">
          <FindingLawyers f={f} />
        </div>

        <h2 className="mt-12 text-xl tracking-tight">{t("details")}</h2>
        <p className="mt-2 font-mono text-[13px] text-text-secondary">
          {f.src.label} <span className="text-text-tertiary">→</span> {f.tgt.label}
        </p>

        <div className="mt-6 grid gap-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <dl className="space-y-4 text-[14px]">
            <div>
              <dt className="vx-eyebrow">{t("from")}</dt>
              <dd className="mt-1">
                {hrefs[`${f.src.act}/${f.src.slug}`] ? (
                  <DayLink className="mc-link" href={hrefs[`${f.src.act}/${f.src.slug}`]!}>{f.src.label}</DayLink>
                ) : (
                  f.src.label
                )}
                <span className="ml-2 text-text-tertiary">{ref ? `„${ref.quote}“` : ""}</span>
              </dd>
            </div>
            <div>
              <dt className="vx-eyebrow">{t("to")}</dt>
              <dd className="mt-1">
                {hrefs[tKey] ? <DayLink className="mc-link" href={hrefs[tKey]!}>{f.tgt.label}</DayLink> : f.tgt.label}
              </dd>
            </div>
            <div>
              <dt className="vx-eyebrow">{t("asOf")}</dt>
              <dd className="mt-1 font-mono tabular">{formatDate(f.asOf, lang)}</dd>
            </div>
            {f.timing ? (
              <div>
                <dt className="vx-eyebrow">{t("timing")}</dt>
                <dd className="mt-1 text-[13.5px]" data-timing={f.timing.case}>{timingText(f, lang)}</dd>
              </div>
            ) : null}
            {f.basis || f.lexifinaKind ? (
              <div>
                <dt className="vx-eyebrow">{t("basis")}</dt>
                <dd className="mt-1 text-[13px] text-text-secondary">
                  {f.basis ? t(`basisValue.${f.basis}`) : null}
                  {f.lexifinaKind ? (
                    <span className="ml-2 font-mono text-[11.5px] text-text-tertiary">
                      {f.basis ?? "—"} · <code>{f.lexifinaKind}</code>
                    </span>
                  ) : null}
                </dd>
              </div>
            ) : null}
            {ref?.kernel?.theorem ? (
              <div>
                <dt className="vx-eyebrow">{t("verdictList")}</dt>
                <dd className="mt-1 text-[13px] text-text-secondary">
                  {kernelVerdictWord(ref.kernel.verdict ?? "", lang)}{" "}
                  <code className="font-mono text-[11.5px]">
                    {ref.kernel.theorem} [{ref.kernel.index}]
                  </code>
                </dd>
              </div>
            ) : null}
            <div>
              <dt className="vx-eyebrow">{t("citation")}</dt>
              <dd className="mt-1 text-[13px] text-text-secondary">{citation}</dd>
            </div>
            <div>
              <DayLink className="mc-link text-[13px]" href={`/akt/${f.src.act}/${f.src.slug}`}>{t("openInspector")}</DayLink>
            </div>
          </dl>
          <FindingPanel f={f} lang={lang} />
        </div>

        <p className="mt-10 flex flex-wrap items-center gap-4 text-[13px] text-text-secondary">
          <span className="font-mono text-[12px] text-text-tertiary">{f.id}</span>
          <CopyButton text={md} label={t("copyAi")} done={t("copied")} failed={t("copyFailed")} />
          <a className="mc-link" href={`/api/v1/findings/${f.id}.json`}>{t("json")}</a>
          <a className="mc-link" href={localePath(lang, `/nahodka/${f.id}.md`)}>{t("markdown")}</a>
          <a className="mc-link" href={localePath(lang, `/nahodka/${f.id}/opengraph-image`)} download={`murtvi-${f.id}.png`}>{t("downloadCard")}</a>
        </p>

        <FindingOpinionsSection
          data={opinions}
          reviewHref={reviewHref}
          Link={Link}
          labels={{
            title: tr("opinions.title"),
            counts: tr("opinions.counts", opinions.counts),
            none: tr("opinions.none"),
            give: tr("opinions.give"),
            note: tr("opinions.note"),
            method: tr("opinions.method"),
            conflict: tr("opinions.conflict"),
            issue: (number) => tr("opinions.issue", { number }),
            verdict: (v) => tr(v),
            role: (r) => tr(`roles.${r}` as "roles.other"),
          }}
        />
      </Container>
      <Scrubber stops={stopsForActs(relatedActs(act))} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
