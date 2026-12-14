// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ActFindings, ActTree, TimelineStrip } from "@/components/act-client";
import { DayLink, DayScope } from "@/components/day";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, actHeadline } from "@/lib/buckets";
import { getAct, getActs, getConsolidation, getIndex } from "@/lib/data";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";
import { effectiveDays, slimAct } from "@/lib/slim";
import { actTitle, relatedActs, scrubberLabels, stopsForActs, targetsFor } from "@/lib/view";

export function generateStaticParams() {
  return getActs().map((a) => ({ slug: a.summary.slug }));
}

export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const lang = locale as Lang;
  return {
    title: `${actTitle(act, lang)} (${act.summary.short})`,
    alternates: {
      canonical: localePath(lang, `/akt/${slug}`),
      types: { "text/markdown": localePath(lang, `/akt/${slug}.md`), "application/json": `/api/v1/acts/${slug}.json` },
    },
  };
}

export default async function ActPage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const slim = slimAct(act);
  const lang = locale as Lang;
  const t = await getTranslations("act");
  const tacts = await getTranslations("acts");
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
        <p className="vx-eyebrow">
          {tkind(s.kind)} · {s.short}
        </p>
        <h1 className="mt-2 max-w-4xl text-[length:var(--text-display-sm)] leading-tight">{actTitle(act, lang)}</h1>
        {lang === "en" ? <p className="mt-1 text-text-secondary">{s.title}</p> : null}
        <p className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-[13.5px]">
          <DayLink href={`/akt/${slug}/tekst`} className="mc-link font-medium">{tread("read")}</DayLink>
          <Link href={`/akt/${slug}/izmenenia`} className="mc-link">{tread("changes")}</Link>
        </p>
        <dl className="mt-6 grid max-w-3xl grid-cols-2 gap-x-8 gap-y-3 text-[13px] sm:grid-cols-4">
          <div>
            <dt className="vx-eyebrow">{t("status")}</dt>
            <dd className="mt-1">{statusLabel}</dd>
          </div>
          {s.promulgated ? (
            <div>
              <dt className="vx-eyebrow">{t("promulgated")}</dt>
              <dd className="mt-1 font-mono tabular">{formatDv(s.promulgated, lang)}</dd>
            </div>
          ) : null}
          <div>
            <dt className="vx-eyebrow">{t("lastAmended")}</dt>
            <dd className="mt-1 font-mono tabular">{formatDv(s.lastAmended, lang)}</dd>
          </div>
          <div>
            <dt className="vx-eyebrow">{t("consolidation")}</dt>
            <dd className="mt-1">{tacts(s.consolidation)}</dd>
          </div>
        </dl>
        {getConsolidation(slug)?.annexes === "not-modelled" ? (
          <p role="note" className="mt-5 max-w-3xl border-l-2 border-border-strong pl-3 text-[13px] text-text-secondary">
            {t("annexesNotModelled")}
          </p>
        ) : null}
        <p className="mt-5 flex flex-wrap gap-4 text-[13px] text-text-secondary">
          <a className="mc-link" href={`/api/v1/acts/${slug}.json`}>{t("json")}</a>
          <a className="mc-link" href={localePath(lang, `/akt/${slug}.md`)}>Markdown</a>
          <Link className="mc-link" href={`/pregled?target=${slug}`}>{tr("action")}</Link>
        </p>

        <div className="mt-12 grid gap-12 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <section aria-labelledby="structure-h">
            <h2 id="structure-h" className="text-xl tracking-tight">{t("structure")}</h2>
            <div className="mt-3">
              <ActTree act={slim} targets={targets} />
            </div>
          </section>
          <div className="space-y-12">
            <section aria-labelledby="health-h" className="mc-panel p-6">
              <h2 id="health-h" className="vx-eyebrow">{t("health")}</h2>
              <p className="mt-3 flex items-baseline gap-2">
                <span className="font-mono text-[44px] font-medium leading-none tabular">{h.score}</span>
                <span className="text-text-tertiary">{t("score")}</span>
              </p>
              <p className="mt-2 text-[13px] text-text-secondary">{t("references", { count: h.references })}</p>
              {k ? (
                <div className="mt-2 space-y-1 text-[12.5px] text-text-secondary" data-kernel-checked={k.checked}>
                  <p>{t("kernel", { checked: k.checked, date: formatDate(k.asOf, lang), ok: k.ok, defect: k.defect, inactive: k.inactive })}</p>
                  {k.outOfScope ? <p>{t("kernelScope", { count: k.outOfScope })}</p> : null}
                  {k.unchecked ? <p>{t("kernelUnchecked", { count: k.unchecked })}</p> : null}
                </div>
              ) : null}
              <ul className="mt-4 space-y-2">
                {(["proven", "probable", "signal"] as const).map((tier) => (
                  <li key={tier} className="flex items-center justify-between">
                    <TierMark tier={tier} label={tt(tier)} />
                    <span className="font-mono tabular">{tier === "signal" ? head.signals : h.findings[tier]}</span>
                  </li>
                ))}
              </ul>
              {h.findings.signal ? (
                <p className="mt-2 text-[12px] text-text-tertiary">{t("signalRanges", { count: head.signals, members: h.findings.signal })}</p>
              ) : null}
              {deliberate.length ? (
                <p className="mt-2 text-[12px] text-text-tertiary">
                  <a href="#deliberate" className="mc-link">{t("deliberateCount", { count: deliberate.length })}</a>
                </p>
              ) : null}
              {h.labyrinth ? (
                <p className="mt-4 font-mono text-[11.5px] text-text-tertiary">
                  {t("labyrinth", { median: h.labyrinth.median ?? 0, p90: h.labyrinth.p90 ?? 0, max: h.labyrinth.maxDepth ?? 0 })}
                </p>
              ) : null}
            </section>
            <ActFindings act={slim} targets={targets} lang={lang} />
            {deliberate.length ? (
              <section id="deliberate" aria-labelledby="deliberate-h" className="scroll-mt-20">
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
          </div>
        </div>

        <div className="mt-16">
          <TimelineStrip act={slim} effective={effectiveDays(act)} lang={lang} />
        </div>
      </Container>
      <Scrubber stops={stops} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
