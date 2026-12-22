// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ActFindings, ActTree, TimelineStrip } from "@/components/act-server";
import { DayLink, DayScope } from "@/components/day";
import { DayPicker } from "@/components/day-picker";
import { Container, JsonLd, TierMark } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, actHeadline } from "@/lib/buckets";
import { getAct, getConsolidation, getIndex } from "@/lib/data";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import { resolveDay } from "@/lib/legal/timeline";
import { one } from "@/lib/list-query";
import type { Lang } from "@/lib/trust";
import { effectiveDays, slimAct } from "@/lib/slim";
import { actTitle, scrubberLabels, stopsForAct, targetsFor } from "@/lib/view";

/**
 * Drawn per request for the chosen day (`?den=`), so the problems, the tree and the timeline arrive
 * as HTML and the browser gets no copy of the act (docs/DESIGN.md „Performance budget“). The CDN
 * caches every day's page (lib/cdn-cache.ts): it changes only with a deploy.
 */
export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const lang = locale as Lang;
  const t = await getTranslations({ locale, namespace: "act" });
  const s = act.summary;
  const head = actHeadline(s);
  return pageMeta({
    title: `${s.short} – ${actTitle(act, lang)}`,
    description: t("description", { short: s.short, defects: s.health.findings.proven + s.health.findings.probable, signals: head.signals, references: s.health.references, date: formatDate(getIndex().asOf, lang) }),
    path: `/akt/${slug}`,
    type: "article",
    alternates: { "text/markdown": localePath(lang, `/akt/${slug}.md`), "application/json": `/api/v1/acts/${slug}.json` },
  });
}

export default async function ActPage({ params, searchParams }: { params: Promise<{ locale: string; slug: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { locale, slug } = await params;
  const sp = await searchParams;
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
  const day = resolveDay(one(sp.den) || one(sp.day), index.asOf);
  const s = act.summary;
  const h = s.health;
  const k = s.kernel;
  const targets = targetsFor(act.findings);
  const head = actHeadline(s);
  const deliberate = act.deliberate ?? [];
  const tk = await getTranslations("kind");
  const stops = stopsForAct(act);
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
    <DayScope asOf={index.asOf} day={day}>
      <JsonLd data={jsonLd} />
      <Container className="pt-4 pb-16 md:pt-6">
        <nav aria-label={t("breadcrumb")} className="t-label text-text-secondary">
          <Link href="/aktove" className="hover:text-text-primary">{t("allActs")}</Link> <span aria-hidden="true">/</span> {s.short}
        </nav>
        <h1 className="mt-1 max-w-4xl t-title text-balance">{actTitle(act, lang)}</h1>
        <p className="mt-1 max-w-4xl t-label text-text-secondary">
          {[
            tkind(s.kind),
            statusLabel,
            s.promulgated ? `${t("promulgated").toLowerCase()} ${formatDv(s.promulgated, lang)}` : null,
            `${t("lastAmended").toLowerCase()} ${formatDv(s.lastAmended, lang)}`,
            s.consolidation === "partial" ? t("partialText") : null,
            s.coverage?.aiSteps ? t("aiSteps", { count: s.coverage.aiSteps }) : null,
          ]
            .filter(Boolean)
            .join(" · ")}
          {s.curation === "automatic" ? <span className="ui-badge ml-2">{t("automatic")}</span> : null}
          {s.partial ? <span className="ui-badge ml-2">{t("partialLabel")}</span> : null}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <DayLink href={`/akt/${slug}/tekst`} className="ui-btn ui-btn--primary">{tread("read")}</DayLink>
          <Link href={`/akt/${slug}/izmenenia`} className="ui-btn">{tread("changes")}</Link>
          <DayPicker stops={stops} lang={lang} />
        </div>
        {s.partial ? (
          <p role="note" className="mt-4 max-w-3xl border-l-2 border-border-strong pl-3 t-label text-text-secondary">
            {t("partialAct")}
          </p>
        ) : null}
        {getConsolidation(slug)?.annexes === "not-modelled" ? (
          <p role="note" className="mt-4 max-w-3xl border-l-2 border-border-strong pl-3 t-label text-text-secondary">
            {t("annexesNotModelled")}
          </p>
        ) : null}

        <section aria-labelledby="health-h" className="mt-6">
          <h2 id="health-h" className="sr-only">{t("numbers")}</h2>
          <dl className={`grid max-w-4xl gap-px overflow-hidden rounded-lg border border-border bg-border ${index.totals.proven ? "grid-cols-2 sm:grid-cols-4" : "grid-cols-3"}`}>
            {(index.totals.proven ? (["proven", "probable", "signal"] as const) : (["probable", "signal"] as const)).map((tier) => (
              <div key={tier} className="flex flex-col-reverse justify-end bg-surface p-3.5">
                <dt className="mt-1"><TierMark tier={tier} label={tt(tier)} /></dt>
                <dd className="t-figure">{tier === "signal" ? head.signals : h.findings[tier]}</dd>
              </div>
            ))}
            <div className="flex flex-col-reverse justify-end bg-surface p-3.5">
              <dt className="mt-1 t-label text-text-secondary">{t("referencesLabel")}</dt>
              <dd className="t-figure">{h.references.toLocaleString("bg-BG")}</dd>
            </div>
          </dl>
          {k ? (
            <details className="mt-2 t-label text-text-secondary" data-kernel-checked={k.checked}>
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

        <div className="mt-8 max-w-4xl">
          <ActFindings act={slim} targets={targets} lang={lang} day={day} asOf={index.asOf} />
        </div>

        <section aria-labelledby="structure-h" className="mt-12 max-w-4xl">
          <h2 id="structure-h" className="t-heading">{t("structure")}</h2>
          <div className="mt-3">
            <ActTree act={slim} targets={targets} day={day} asOf={index.asOf} />
          </div>
        </section>

        {deliberate.length ? (
          <section id="deliberate" aria-labelledby="deliberate-h" className="mt-12 max-w-4xl scroll-mt-20">
            <h2 id="deliberate-h" className="t-heading">{t("deliberate")}</h2>
            <p className="mt-1 t-label text-text-secondary">{t("deliberateLede")}</p>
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

        <div className="mt-12">
          <TimelineStrip act={slim} effective={effectiveDays(act)} lang={lang} day={day} asOf={index.asOf} />
        </div>
        <p className="mt-10 flex flex-wrap gap-x-4 gap-y-1 border-t border-border pt-3 t-meta text-text-secondary">
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/api/v1/acts/${slug}.json`}>JSON</a>
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={localePath(lang, `/akt/${slug}.md`)}>Markdown</a>
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/akt/${slug}/opengraph-image`}>{t("card")}</a>
          <Link className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/pregled?target=${slug}`}>{tr("action")}</Link>
          <span className="ml-auto font-mono text-text-tertiary">{SITE_URL.replace(/^https?:\/\//, "")}/akt/{slug}</span>
        </p>
      </Container>
      <Scrubber stops={stops} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
