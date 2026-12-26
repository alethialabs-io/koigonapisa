// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CiteBox } from "@/components/cite-box";
import { CopyButton } from "@/components/copy-button";
import { DayScope } from "@/components/day";
import { FindingDayNote } from "@/components/finding-day";
import { FindingOpinionsSection } from "@/components/finding-opinions";
import { ProblemCompare } from "@/components/problem-compare";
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
import { buildDossier } from "@/lib/lawyer-dossier";
import { opinionsFor } from "@/lib/opinions";
import { problemView, shortLabel } from "@/lib/problem";
import { plainFinding } from "@/lib/plain";
import { TIER_LABEL, kernelVerdictWord, trustBoundary, type Lang } from "@/lib/trust";
import { scrubberLabels, stopsForAct, targetsFor } from "@/lib/view";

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
  const md = findingMarkdown(f, lang, { demo: index.demo });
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
    author: { "@type": "Person", name: "Borislav Borisov" },
    ...(index.demo ? { disambiguatingDescription: "DEMO: fictional finding. Not Bulgarian law." } : {}),
  };

  const dossier = buildDossier(f);
  const view = problemView(f, ref, act, f.tgt.act === f.act ? act : getAct(f.tgt.act));
  const short = (label: string) => shortLabel(label, act.summary.short);
  const what = plainFinding({ ...f, src: { ...f.src, label: short(f.src.label) }, tgt: { ...f.tgt, label: short(f.tgt.label) } }, lang).what;
  const tl = await getTranslations("lawyers");
  const timing = timingText(f, lang);
  const tb = trustBoundary(f.kind, f.tier, lang, Boolean(f.proof));
  // one primary action: a lawyer's check while the problem waits for one; else the open review
  const primary =
    f.tier !== "proven"
      ? { href: `/za-yuristi/proverka/${f.id}`, label: tl("action") }
      : { href: reviewHref, label: tr("action") };

  return (
    <DayScope asOf={index.asOf}>
      <JsonLd data={jsonLd} />
      <Container className="pt-4 pb-16 md:pt-6">
        <nav aria-label={t("breadcrumb")} className="t-label text-text-secondary">
          <Link href={`/akt/${act.summary.slug}`} className="hover:text-text-primary">{act.summary.short}</Link> <span aria-hidden="true">/</span> {short(f.src.label)}
        </nav>
        <h1 className="mt-1 max-w-4xl t-title text-balance">{what}</h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 t-label text-text-secondary">
          <TierMark tier={f.tier} label={<span className="font-medium text-text-primary">{tt(f.tier)}</span>} />
          {f.review?.verdict === "holds" ? <span className="ui-badge">{tt("aiChecked")}</span> : null}
          <span>{tk(f.kind)}</span>
          {f.brokenSince ? (
            <span>
              · {f.brokenSince.cause?.dv ? t("blame", { dv: formatDv(f.brokenSince.cause.dv, lang) }) : `${t("brokenSince")} ${formatDate(f.brokenSince.date, lang)}`}
            </span>
          ) : null}
        </div>

        <ProblemCompare view={view} lang={lang} actShort={short} />
        <FindingDayNote finding={f} reference={ref} target={target} lang={lang} />

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Link href={primary.href} className="ui-btn ui-btn--primary ui-btn--lg">{primary.label}</Link>
          <CopyButton text={citation} label={t("copyCitation")} done={t("copied")} failed={t("copyFailed")} />
          {forumOn() ? <Link href={`/forum/problem/${f.id}`} className="ui-btn ui-btn--ghost">{tforum("problemLink")}</Link> : null}
          <FindingLawyers f={f} line />
        </div>

        <details id="evidence" className="group mt-8 max-w-4xl border-t border-border pt-3">
          <summary className="flex min-h-8 cursor-pointer items-center gap-2 t-heading">
            <span aria-hidden="true" className="text-text-tertiary transition-transform group-open:rotate-90">›</span>
            {t("howWeKnow")}
          </summary>
          <div className="mt-3 space-y-6">
            <p className="max-w-3xl t-copy text-text-secondary">{f.explanation[lang]}</p>
            {timing ? <p className="max-w-3xl t-label text-text-secondary" data-timing={f.timing?.case}>{timing}</p> : null}

            {dossier.target.rows.length ? (
              <section aria-labelledby="ev-history">
                <h3 id="ev-history" className="t-label font-medium">{tl("historyTitle", { label: short(f.tgt.label) })}</h3>
                {!dossier.target.exact ? <p className="mt-1 t-meta text-text-secondary">{tl("historyAncestor", { label: dossier.target.label })}</p> : null}
                <div className="mt-2 overflow-x-auto">
                  <table className="w-full min-w-[520px] t-body">
                    <thead>
                      <tr className="border-b border-border text-left t-meta text-text-tertiary">
                        <th className="px-3 py-2 font-normal">{tl("historyFrom")}</th>
                        <th className="px-3 py-2 font-normal">{tl("historyTo")}</th>
                        <th className="px-3 py-2 font-normal">{tl("historyState")}</th>
                        <th className="px-3 py-2 font-normal">{tl("historyCause")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dossier.target.rows.map((r, i) => (
                        <tr key={i} className="border-b border-border-faint align-top">
                          <td className="px-3 py-2 font-mono tabular text-[13px]">{r.from}</td>
                          <td className="px-3 py-2 font-mono tabular text-[13px]">{r.to ?? "–"}</td>
                          <td className="px-3 py-2">{tl(`versionStatus.${r.status}`)}</td>
                          <td className="px-3 py-2">
                            {r.cause}
                            {r.dv ? (
                              <>
                                {" · "}
                                <a href={r.dv.url} className="mc-link" rel="noopener">{r.dv.label}</a>
                              </>
                            ) : null}
                            {r.by ? <span className="text-text-secondary"> · {r.by}</span> : null}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ) : null}

            {f.anchors.length ? (
              <section aria-labelledby="ev-sources">
                <h3 id="ev-sources" className="t-label font-medium">{tl("sourcesTitle")}</h3>
                <ul className="mt-2 space-y-2 t-body">
                  {f.anchors.map((a, i) => (
                    <li key={i}>
                      <a href={a.url} className="mc-link" rel="noopener nofollow">{a.fact ?? a.url}</a>
                      {a.quote ? <blockquote className="mt-1 border-l border-border pl-3 text-text-secondary">„{a.quote}“</blockquote> : null}
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}

            <section aria-labelledby="ev-kernel">
              <h3 id="ev-kernel" className="t-label font-medium">{tl("kernelTitle")}</h3>
              <p className="mt-1 max-w-3xl t-label text-text-secondary">
                {tb.proves} {tb.doesNotProve}
              </p>
              {f.proof || ref?.kernel?.theorem ? (
                <details className="mt-2">
                  <summary className="cursor-pointer t-label text-text-secondary hover:text-text-primary">{t("showTheorem")}</summary>
                  {f.proof ? (
                    <>
                      <pre className="mc-code mt-2"><code>{f.proof.statement}</code></pre>
                      <p className="mt-1 font-mono text-[11px] text-text-tertiary">
                        {theorem}
                        {f.proof.leanVersion ? ` · Lean ${f.proof.leanVersion}` : ""}
                        {f.proof.checked ? ` · ${f.proof.checked}` : ""}
                      </p>
                      {f.proof.source ? <pre className="mc-code mt-2"><code>{f.proof.source}</code></pre> : null}
                      <pre className="mc-code mt-2">
                        <code>
                          {f.proof.axioms?.length
                            ? `'${f.proof.theorem}' depends on axioms: [${f.proof.axioms.join(", ")}]`
                            : `'${f.proof.theorem}' does not depend on any axioms`}
                        </code>
                      </pre>
                    </>
                  ) : ref?.kernel?.theorem ? (
                    <p className="mt-2 t-label text-text-secondary">
                      {kernelVerdictWord(ref.kernel.verdict ?? "", lang)}{" "}
                      <code className="font-mono text-[11.5px]">{ref.kernel.theorem} [{ref.kernel.index}]</code>
                    </p>
                  ) : null}
                </details>
              ) : null}
            </section>

            <CiteBox lines={citeLines} text={citation} copy={false} />
          </div>
        </details>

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
