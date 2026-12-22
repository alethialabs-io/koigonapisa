// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ActFindings, ActTree, TimelineStrip } from "@/components/act-client";
import { DayLink, DayScope } from "@/components/day";
import { DayPicker } from "@/components/day-picker";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, actHeadline } from "@/lib/buckets";
import { actSlugs, getAct, getConsolidation, getIndex } from "@/lib/data";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { effectiveDays, slimAct } from "@/lib/slim";
import { actTitle, relatedActs, scrubberLabels, stopsForActs, targetsFor } from "@/lib/view";
import { withSocial } from "@/lib/meta";

export function generateStaticParams() {
  return actSlugs().map((slug) => ({ slug }));
}

export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const lang = locale as Lang;
  const t = await getTranslations({ locale, namespace: "act" });
  const tkind = await getTranslations({ locale, namespace: "actKind" });
  const s = act.summary;
  // The meta line under the title: kind, status, promulgation, last amendment.
  const description = [
    tkind(s.kind),
    s.status === "repealed" ? t("repealed") : s.status === "pending" ? t("pendingAct") : t("inForce"),
    s.promulgated ? `${t("promulgated").toLowerCase()} ${formatDv(s.promulgated, lang)}` : null,
    `${t("lastAmended").toLowerCase()} ${formatDv(s.lastAmended, lang)}`,
  ]
    .filter(Boolean)
    .join(" · ");
  return withSocial({
    title: `${actTitle(act, lang)} (${act.summary.short})`,
    description,
    alternates: {
      canonical: localePath(lang, `/akt/${slug}`),
      types: { "text/markdown": localePath(lang, `/akt/${slug}.md`), "application/json": `/api/v1/acts/${slug}.json` },
    },
  });
}

export default async function ActPage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const slim = slimAct(act);
  const lang = locale as Lang;
  const t = await getTranslations("act");
  const tt = await getTranslations("tier");
  const tkind = await getTranslations("actKind");
  const ts = await getTranslations("scrubber");
  const tr = await getTranslations("review");
  const tread = await getTranslations("reader");
  const index = getIndex();
  const s = act.summary;
  const h = s.health;
  const k = s.kernel;
  const targets = targetsFor(act.findings);
  const head = actHeadline(s);
  const deliberate = act.deliberate ?? [];
  const tk = await getTranslations("kind");
  const stops = stopsForActs(relatedActs(act));
  const statusLabel = s.status === "repealed" ? t("repealed") : s.status === "pending" ? t("pendingAct") : t("inForce");

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Legislation",
    name: s.title,
    alternateName: [s.short, s.titleEn].filter(Boolean),
    legislationIdentifier: s.short,
    legislationType: tkind(s.kind),
    legislationJurisdiction: { "@type": "AdministrativeArea", name: "BG" },
    legislationDate: s.promulgated?.date,
    dateModified: s.lastAmended.date,
    legislationLegalForce: s.status === "repealed" ? "https://schema.org/NotInForce" : "https://schema.org/InForce",
    legislationChanges: act.timeline.slice(1).map((e) => ({
      "@type": "Legislation",
      name: `${formatDv(e.dv, "bg")}: ${e.change}`,
      legislationDate: e.dv.date,
    })),
    inLanguage: "bg",
    url: `${SITE_URL}${localePath(lang, `/akt/${slug}`)}`,
    isAccessibleForFree: true,
    ...(index.demo ? { description: "DEMO: fictional act. Not Bulgarian law." } : {}),
  };

  return (
    <DayScope asOf={index.asOf}>
      <JsonLd data={jsonLd} />
      <Container className="py-12">
        <nav aria-label={t("breadcrumb")} className="text-[13px] text-text-secondary">
          <Link href="/aktove" className="mc-link">{t("allActs")}</Link> / {s.short}
        </nav>
        <h1 className="mt-3 max-w-4xl text-[length:var(--text-display-sm)] leading-tight">{actTitle(act, lang)}</h1>
        {lang === "en" ? <p className="mt-1 text-text-secondary">{s.title}</p> : null}
        <p className="mt-3 max-w-4xl text-[14px] text-text-secondary">
          {[
            tkind(s.kind),
            statusLabel,
            s.promulgated ? `${t("promulgated").toLowerCase()} ${formatDv(s.promulgated, lang)}` : null,
            `${t("lastAmended").toLowerCase()} ${formatDv(s.lastAmended, lang)}`,
            s.consolidation === "partial" ? t("partialText") : null,
            s.curation === "automatic" ? t("automatic") : null,
            s.coverage?.aiSteps ? t("aiSteps", { count: s.coverage.aiSteps }) : null,
            s.partial ? t("partialLabel") : null,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
        <p className="mt-5 flex flex-wrap gap-x-5 gap-y-1 text-[14px]">
          <DayLink href={`/akt/${slug}/tekst`} className="mc-link font-medium">{tread("read")}</DayLink>
          <Link href={`/akt/${slug}/izmenenia`} className="mc-link">{tread("changes")}</Link>
        </p>
        <DayPicker stops={stops} lang={lang} />
        {s.partial ? (
          <p role="note" className="mt-5 max-w-3xl border-l-2 border-border-strong pl-3 text-[13px] text-text-secondary">
            {t("partialAct")}
          </p>
        ) : null}
        {getConsolidation(slug)?.annexes === "not-modelled" ? (
          <p role="note" className="mt-5 max-w-3xl border-l-2 border-border-strong pl-3 text-[13px] text-text-secondary">
            {t("annexesNotModelled")}
          </p>
        ) : null}

        <section aria-labelledby="health-h" className="mt-10 border-y border-border py-5">
          <h2 id="health-h" className="sr-only">{t("numbers")}</h2>
          <dl className="flex flex-wrap items-baseline gap-x-10 gap-y-3">
            {(index.totals.proven ? (["proven", "probable", "signal"] as const) : (["probable", "signal"] as const)).map((tier) => (
              <div key={tier}>
                <dt><TierMark tier={tier} label={tt(tier)} /></dt>
                <dd className="mt-1 font-mono text-[28px] font-medium leading-none tabular">
                  {tier === "signal" ? head.signals : h.findings[tier]}
                </dd>
              </div>
            ))}
            <div>
              <dt className="vx-eyebrow">{t("referencesLabel")}</dt>
              <dd className="mt-1 font-mono text-[28px] font-medium leading-none tabular">{h.references}</dd>
            </div>
          </dl>
          {k ? (
            <details className="mt-4 text-[13px] text-text-secondary" data-kernel-checked={k.checked}>
              <summary className="cursor-pointer">{t("kernelSummary")}</summary>
              <div className="mt-2 max-w-3xl space-y-1">
                <p>{t("kernel", { checked: k.checked, date: formatDate(k.asOf, lang), ok: k.ok, defect: k.defect, inactive: k.inactive })}</p>
                {k.outOfScope ? <p>{t("kernelScope", { count: k.outOfScope })}</p> : null}
                {k.unchecked ? <p>{t("kernelUnchecked", { count: k.unchecked })}</p> : null}
                {h.findings.signal ? <p>{t("signalRanges", { count: head.signals, members: h.findings.signal })}</p> : null}
                {h.labyrinth ? (
                  <p>{t("labyrinth", { median: h.labyrinth.median ?? 0, p90: h.labyrinth.p90 ?? 0, max: h.labyrinth.maxDepth ?? 0 })}</p>
                ) : null}
              </div>
            </details>
          ) : null}
        </section>

        <div className="mt-10 max-w-4xl">
          <ActFindings act={slim} targets={targets} lang={lang} />
        </div>

        <section aria-labelledby="structure-h" className="mt-14 max-w-4xl">
          <h2 id="structure-h" className="text-xl tracking-tight">{t("structure")}</h2>
          <div className="mt-3">
            <ActTree act={slim} targets={targets} />
          </div>
        </section>

        {deliberate.length ? (
          <section id="deliberate" aria-labelledby="deliberate-h" className="mt-14 max-w-4xl scroll-mt-20">
            <h2 id="deliberate-h" className="text-xl tracking-tight">{t("deliberate")}</h2>
            <p className="mt-2 text-[13px] text-text-secondary">{t("deliberateLede")}</p>
            <ol className="mt-4 divide-y divide-border border-y border-border">
              {deliberate.map((d) => {
                const verdict = act.references.find((r) => r.id === d.reference)?.kernel?.verdict;
                return (
                  <li key={d.reference} className="py-3 text-[13.5px]" data-rule={d.rule}>
                    <p>
                      <DayLink href={`/akt/${d.src.act}/${d.src.slug}`} className="mc-link">{d.src.label}</DayLink>
                      <span className="text-text-tertiary"> → </span>
                      {d.tgt.label}
                      <span className="ml-2 text-text-tertiary">„{d.quote}“</span>
                    </p>
                    <p className="mt-1 text-[12.5px] text-text-secondary">
                      {tk(d.kind)} · {DELIBERATE_RULE[d.rule][lang]}
                      {verdict ? <span className="ml-2 font-mono text-[11px] text-text-tertiary">{t("verdict")}: {verdict}</span> : null}
                    </p>
                    <p className="mt-1 text-[12.5px] text-text-secondary">{d.reason[lang]}</p>
                  </li>
                );
              })}
            </ol>
          </section>
        ) : null}

        <div className="mt-16">
          <TimelineStrip act={slim} effective={effectiveDays(act)} lang={lang} />
        </div>
        <p className="mt-10 flex flex-wrap gap-4 text-[13px] text-text-secondary">
          <a className="mc-link" href={`/api/v1/acts/${slug}.json`}>{t("json")}</a>
          <a className="mc-link" href={localePath(lang, `/akt/${slug}.md`)}>Markdown</a>
          <Link className="mc-link" href={`/pregled?target=${slug}`}>{tr("action")}</Link>
        </p>
      </Container>
      <Scrubber stops={stops} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
