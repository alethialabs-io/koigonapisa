// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CiteBox } from "@/components/cite-box";
import { CopyButton } from "@/components/copy-button";
import { DayLink, DayScope } from "@/components/day";
import { FindingDayNote } from "@/components/finding-day";
import { FindingOpinionsSection } from "@/components/finding-opinions";
import { FindingPanel } from "@/components/inspector";
import { FindingLawyers } from "@/components/lawyer/finding-lawyers";
import { forumOn } from "@/lib/forum";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { timingText } from "@/lib/buckets";
import { prerenderedFindings } from "@/lib/render-budget";
import { findReference, getAct, getAllFindings, getFinding, getIndex } from "@/lib/data";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import { findingMarkdown, findingUrl } from "@/lib/markdown";
import { SITE_NAME } from "@/lib/meta";
import { opinionsFor } from "@/lib/opinions";
import { plainFinding } from "@/lib/plain";
import { TIER_LABEL, kernelVerdictWord, type Lang } from "@/lib/trust";
import { scrubberLabels, stopsForAct, targetHrefs, targetsFor } from "@/lib/view";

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
  const title = `${f.src.label} → ${f.tgt.label} – ${TIER_LABEL[f.tier].bg}`;
  const description = `${getIndex().demo ? (lang === "bg" ? "ДЕМО (измислени данни). " : "DEMO (fictional data). ") : ""}${plain.what} ${plain.why}`;
  return {
    title,
    description,
    openGraph: { title: `${plain.what} · ${SITE_NAME}`, description: plain.why, type: "article", url: localePath(lang, `/nahodka/${id}`), siteName: SITE_NAME, locale: "bg_BG" },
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
  const tforum = await getTranslations("forum");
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
  const dvAnchor = f.anchors.find((a) => a.source === "dv");
  const rawTheorem = f.proof?.theorem ?? ref?.kernel?.theorem;
  // The theorem's name, qualified once by its module.
  const theorem = rawTheorem && f.proof?.module && !rawTheorem.startsWith(`${f.proof.module}.`) ? `${f.proof.module}.${rawTheorem}` : rawTheorem;
  const citeLines = [
    { label: t("citeReference"), value: `${f.src.label} → ${f.tgt.label}` },
    { label: t("citeTier"), value: `${TIER_LABEL[f.tier].bg} · ${tk(f.kind)}` },
    ...(f.brokenSince
      ? [{ label: t("citeBroken"), value: `${formatDate(f.brokenSince.date, lang)}${f.brokenSince.cause?.dv ? `, ${formatDv(f.brokenSince.cause.dv, lang)}` : ""}` }]
      : []),
    ...(dvAnchor ? [{ label: t("citeDv"), value: dvAnchor.url, href: dvAnchor.url }] : []),
    ...(theorem ? [{ label: t("citeLean"), value: theorem }] : []),
    { label: t("citeAsOf"), value: formatDate(f.asOf, lang) },
    { label: t("citeUrl"), value: findingUrl(lang, f.id) },
  ];
  const citation = [
    `„${f.src.label} → ${f.tgt.label}“ – ${TIER_LABEL[f.tier].bg}: ${tk(f.kind).toLowerCase()}.`,
    f.brokenSince ? `${t("citeBroken")}: ${formatDate(f.brokenSince.date, lang)}${f.brokenSince.cause?.dv ? `, ${formatDv(f.brokenSince.cause.dv, lang)}` : ""}.` : null,
    dvAnchor ? `${t("citeDv")}: ${dvAnchor.url}` : null,
    theorem ? `${t("citeLean")}: ${theorem}` : null,
    `${SITE_NAME}, ${t("citeAsOf").toLowerCase()} ${formatDate(f.asOf, lang)}: ${findingUrl(lang, f.id)}`,
  ]
    .filter(Boolean)
    .join("\n");
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Claim",
    name: `${f.src.label} → ${f.tgt.label}`,
    text: f.explanation[lang],
    datePublished: f.asOf,
    url: `${SITE_URL}${localePath(lang, `/nahodka/${f.id}`)}`,
    about: {
      "@type": "LegislationObject",
      name: f.src.label,
      url: `${SITE_URL}${localePath(lang, `/akt/${f.src.act}/${f.src.slug}`)}`,
      isPartOf: { "@type": "Legislation", name: act.summary.title, legislationIdentifier: act.summary.short, url: `${SITE_URL}${localePath(lang, `/akt/${act.summary.slug}`)}` },
    },
    ...(f.anchors.find((a) => a.source === "dv") ? { isBasedOn: f.anchors.find((a) => a.source === "dv")!.url } : {}),
    author: { "@type": "Organization", name: "Alethia Labs", url: "https://alethialabs.io" },
    ...(index.demo ? { disambiguatingDescription: "DEMO: fictional finding. Not Bulgarian law." } : {}),
  };

  return (
    <DayScope asOf={index.asOf}>
      <JsonLd data={jsonLd} />
      <Container className="pt-4 pb-16 md:pt-6">
        <nav aria-label={t("breadcrumb")} className="t-label text-text-secondary">
          <Link href={`/akt/${act.summary.slug}`} className="hover:text-text-primary">{act.summary.short}</Link> <span aria-hidden="true">/</span> {t("eyebrow")}
        </nav>
        <h1 className="mt-1 max-w-4xl t-title text-balance">{plain.what}</h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5">
          <TierMark tier={f.tier} label={tt(f.tier)} />
          <span className="t-label text-text-secondary">{tk(f.kind)}</span>
          {f.review?.verdict === "holds" ? <span className="ui-badge">{tt("aiChecked")}</span> : null}
          {f.brokenSince ? (
            <span className="t-label">
              {f.brokenSince.cause?.dv ? t("blame", { dv: formatDv(f.brokenSince.cause.dv, lang) }) : `${t("brokenSince")} ${formatDate(f.brokenSince.date, lang)}`}
              {f.brokenSince.cause?.by ? <span className="text-text-secondary">, {f.brokenSince.cause.by.label}</span> : null}
              {f.brokenSince.cause?.dv ? (
                <span className="ml-2 font-mono text-[12px] text-text-tertiary">{t("blameDate", { date: formatDate(f.brokenSince.date, lang) })}</span>
              ) : null}
            </span>
          ) : null}
        </div>
        <p className="mt-4 max-w-3xl t-copy text-text-secondary">{plain.why}</p>
        <div className="mt-3">
          <FindingDayNote finding={f} reference={ref} target={target} lang={lang} />
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Link href={reviewHref} className="ui-btn ui-btn--primary">{tr("action")}</Link>
          <a href="#cite" className="ui-btn">{t("citeTitle")}</a>
          <FindingLawyers f={f} />
          {forumOn() ? <Link href={`/forum/problem/${f.id}`} className="ui-btn ui-btn--ghost">{tforum("problemLink")}</Link> : null}
          <DayLink className="ui-btn ui-btn--ghost" href={`/akt/${f.src.act}/${f.src.slug}`}>{t("openInspector")}</DayLink>
        </div>

        <h2 className="mt-10 t-heading">{t("details")}</h2>
        <p className="mt-1 font-mono text-[13px] text-text-secondary">
          {f.src.label} <span className="text-text-tertiary">→</span> {f.tgt.label}
        </p>

        <div className="mt-4 grid gap-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <dl className="space-y-4 text-[14px]">
            <div>
              <dt className="t-meta text-text-tertiary">{t("from")}</dt>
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
              <dt className="t-meta text-text-tertiary">{t("to")}</dt>
              <dd className="mt-1">
                {hrefs[tKey] ? <DayLink className="mc-link" href={hrefs[tKey]!}>{f.tgt.label}</DayLink> : f.tgt.label}
              </dd>
            </div>
            <div>
              <dt className="t-meta text-text-tertiary">{t("asOf")}</dt>
              <dd className="mt-1 font-mono tabular">{formatDate(f.asOf, lang)}</dd>
            </div>
            {f.timing ? (
              <div>
                <dt className="t-meta text-text-tertiary">{t("timing")}</dt>
                <dd className="mt-1 text-[13.5px]" data-timing={f.timing.case}>{timingText(f, lang)}</dd>
              </div>
            ) : null}
            {f.basis || f.lexifinaKind ? (
              <div>
                <dt className="t-meta text-text-tertiary">{t("basis")}</dt>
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
                <dt className="t-meta text-text-tertiary">{t("verdictList")}</dt>
                <dd className="mt-1 text-[13px] text-text-secondary">
                  {kernelVerdictWord(ref.kernel.verdict ?? "", lang)}{" "}
                  <code className="font-mono text-[11.5px]">
                    {ref.kernel.theorem} [{ref.kernel.index}]
                  </code>
                </dd>
              </div>
            ) : null}
          </dl>
          <FindingPanel f={f} lang={lang} />
        </div>

        <div className="mt-10 max-w-3xl">
          <CiteBox lines={citeLines} text={citation} />
        </div>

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
        <p className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border pt-3 t-meta text-text-secondary">
          <CopyButton text={md} label={t("copyAi")} done={t("copied")} failed={t("copyFailed")} />
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/api/v1/findings/${f.id}.json`}>JSON</a>
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={localePath(lang, `/nahodka/${f.id}.md`)}>Markdown</a>
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/nahodka/${f.id}/opengraph-image`} download={`koigonapisa-${f.id}.png`}>{t("downloadCard")}</a>
          <span className="ml-auto font-mono text-text-tertiary">{f.id}</span>
        </p>
      </Container>
      <Scrubber stops={stopsForAct(act)} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
