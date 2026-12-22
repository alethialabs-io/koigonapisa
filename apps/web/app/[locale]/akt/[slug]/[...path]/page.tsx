// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CiteBox } from "@/components/cite-box";
import { DayScope } from "@/components/day";
import { DayPicker } from "@/components/day-picker";
import { Inspector } from "@/components/inspector";
import { Container, JsonLd } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { getAct, getIndex } from "@/lib/data";
import { readerHrefOf } from "@/lib/reader-html";
import { SITE_URL, formatDate, formatDv, localePath } from "@/lib/format";
import { pageMeta } from "@/lib/meta";
import { versionAt } from "@/lib/legal/timeline";
import { slugAlias } from "@/lib/slug-alias";
import type { Lang } from "@/lib/trust";
import { actTitle, findingsUnder, refsUnder, scrubberLabels, stopsForAct, targetHrefs, targetsFor, unitsUnder } from "@/lib/view";

/**
 * Unit pages render per request and are cached by the CDN (proxy.ts sets CDN-Cache-Control),
 * not prerendered and not ISR: a corpus of 20+ codes has tens of thousands of units, and every
 * deploy would otherwise rewrite them all into the ISR cache as crawlers walk the site (that
 * spent the hosting plan's 200,000 ISR writes on launch day). Unknown paths still 404.
 */
export const dynamic = "force-dynamic";

type Params = Promise<{ locale: string; slug: string; path: string[] }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug, path } = await params;
  const act = getAct(slug);
  const unitSlug = path.join("/");
  const unit = act?.units.find((u) => u.slug === unitSlug);
  if (!act || !unit) return {};
  const lang = locale as Lang;
  const text = versionAt(unit, getIndex().asOf)?.text;
  return pageMeta({
    title: `${act.summary.short}, ${unit.label}${unit.heading ? ` – ${unit.heading}` : ""}`,
    description: text ? (text.length > 180 ? `${text.slice(0, 177).trimEnd()}…` : text) : `${unit.label} ${lang === "bg" ? "от" : "of"} ${actTitle(act, lang)}`,
    path: `/akt/${slug}/${unitSlug}`,
    type: "article",
    alternates: { "text/markdown": localePath(lang, `/akt/${slug}/${unitSlug}.md`) },
  });
}

export default async function ProvisionPage({ params }: { params: Params }) {
  const { locale, slug, path } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  const unitSlug = path.join("/");
  const units = act ? unitsUnder(act, unitSlug) : [];
  const unit = units[0];
  if (act && !unit) {
    const alias = slugAlias(new Set(act.units.map((u) => u.slug)), unitSlug);
    if (alias) permanentRedirect(localePath(locale as Lang, `/akt/${slug}/${alias}`));
  }
  if (!act || !unit) notFound();
  const lang = locale as Lang;
  const index = getIndex();
  const tf = await getTranslations("finding");
  const ts = await getTranslations("scrubber");
  const tr = await getTranslations("review");
  const tread = await getTranslations("reader");
  const references = refsUnder(act, units);
  const findings = findingsUnder(act, units);
  const cited = [...references, ...findings];
  const current = versionAt(unit, index.asOf);
  const parent = unit.parent ? act.units.find((u) => u.slug === unit.parent) : undefined;
  const stops = stopsForAct(act);

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "LegislationObject",
    name: `${act.summary.short}, ${unit.label}`,
    legislationIdentifier: `${act.summary.short}, ${unit.label}`,
    legislationLegalValue: "https://schema.org/UnofficialLegalValue",
    encodingFormat: "text/html",
    legislationJurisdiction: { "@type": "AdministrativeArea", name: "BG" },
    legislationDate: unit.versions[0]?.span.from,
    legislationLegalForce: current?.status === "live" ? "https://schema.org/InForce" : current?.status === "pending" ? "https://schema.org/PartiallyInForce" : "https://schema.org/NotInForce",
    legislationChanges: unit.versions.slice(1).map((v) => ({ "@type": "Legislation", legislationDate: v.span.from, name: v.cause.type })),
    isPartOf: { "@type": "Legislation", name: act.summary.title, legislationIdentifier: act.summary.short, url: `${SITE_URL}${localePath(lang, `/akt/${slug}`)}` },
    text: current?.text,
    inLanguage: "bg",
    url: `${SITE_URL}${localePath(lang, `/akt/${slug}/${unitSlug}`)}`,
    ...(index.demo ? { description: "DEMO: fictional provision. Not Bulgarian law." } : {}),
  };

  return (
    <DayScope asOf={index.asOf}>
      <JsonLd data={jsonLd} />
      <Container className="pt-4 pb-16 md:pt-6">
        <nav aria-label={tf("breadcrumb")} className="t-label text-text-secondary">
          <Link href={`/akt/${slug}`} className="hover:text-text-primary">{act.summary.short}</Link>
          {parent ? (
            <>
              {" / "}
              <Link href={`/akt/${slug}/${parent.slug}`} className="hover:text-text-primary">{parent.label}</Link>
            </>
          ) : null}
          {" / "}
          <span aria-current="page">{unit.label}</span>
        </nav>
        <h1 className="mt-1 t-title text-balance">
          {act.summary.short}, {unit.label}
          {unit.heading ? <span className="text-text-tertiary"> – {unit.heading}</span> : null}
        </h1>
        <p className="mt-1 t-label text-text-secondary">
          {actTitle(act, lang)}
          {current?.cause.dv ? ` · ${tread("versionFrom", { issue: formatDv(current.cause.dv, lang), date: formatDate(current.span.from, lang) })}` : ""}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Link className="ui-btn" href={readerHrefOf(act, index.asOf, unit.slug)}>{tread("inText")}</Link>
          <DayPicker stops={stops} lang={lang} />
        </div>
        <div className="mt-6">
          <Inspector
            lang={lang}
            actSlug={slug}
            units={units}
            references={references}
            findings={findings}
            targets={targetsFor(findings)}
            targetHref={targetHrefs(cited)}
          />
        </div>
        <div className="mt-10 max-w-3xl">
          <CiteBox
            id="cite"
            lines={[
              { label: tf("citeProvision"), value: `${act.summary.short}, ${unit.label}` },
              { label: tf("citeAct"), value: act.summary.title },
              ...(current?.cause.dv ? [{ label: tf("citeVersion"), value: `${formatDv(current.cause.dv, lang)}, ${tf("citeInForce", { date: formatDate(current.span.from, lang) })}` }] : []),
              { label: tf("citeUrl"), value: `${SITE_URL}${localePath(lang, `/akt/${slug}/${unitSlug}`)}` },
            ]}
            text={[
              `${act.summary.short}, ${unit.label}${unit.heading ? ` (${unit.heading})` : ""}`,
              current?.cause.dv ? `${tf("citeVersion")}: ${formatDv(current.cause.dv, lang)}, ${tf("citeInForce", { date: formatDate(current.span.from, lang) })}` : null,
              `${SITE_URL}${localePath(lang, `/akt/${slug}/${unitSlug}`)}`,
            ]
              .filter(Boolean)
              .join("\n")}
          />
        </div>
        <p className="mt-6 flex flex-wrap gap-x-4 gap-y-1 border-t border-border pt-3 t-meta text-text-secondary">
          <a className="inline-flex min-h-6 items-center hover:text-text-primary" href={localePath(lang, `/akt/${slug}/${unitSlug}.md`)}>Markdown</a>
          <Link className="inline-flex min-h-6 items-center hover:text-text-primary" href={`/pregled?target=${encodeURIComponent(`${slug}/${unitSlug}`)}`}>{tr("action")}</Link>
        </p>
      </Container>
      <Scrubber stops={stops} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
