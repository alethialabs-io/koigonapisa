// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { DayScope } from "@/components/day";
import { DayPicker } from "@/components/day-picker";
import { Inspector } from "@/components/inspector";
import { Container, JsonLd } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { Link } from "@/i18n/navigation";
import { getAct, getIndex } from "@/lib/data";
import { readerHrefOf } from "@/lib/reader-html";
import { SITE_URL, localePath } from "@/lib/format";
import { versionAt } from "@/lib/legal/timeline";
import { slugAlias } from "@/lib/slug-alias";
import type { Lang } from "@/lib/trust";
import { actTitle, findingsUnder, refsUnder, relatedActs, scrubberLabels, stopsForActs, targetHrefs, targetsFor, unitsUnder } from "@/lib/view";
import { withSocial } from "@/lib/meta";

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
  return withSocial({
    title: `${unit.label} ${lang === "bg" ? "от" : "of"} ${act.summary.short}`,
    description: versionAt(unit, getIndex().asOf)?.text?.slice(0, 180),
    alternates: {
      canonical: localePath(lang, `/akt/${slug}/${unitSlug}`),
      types: { "text/markdown": localePath(lang, `/akt/${slug}/${unitSlug}.md`) },
    },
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
  const t = await getTranslations("inspector");
  const ts = await getTranslations("scrubber");
  const tr = await getTranslations("review");
  const tread = await getTranslations("reader");
  const references = refsUnder(act, units);
  const findings = findingsUnder(act, units);
  const cited = [...references, ...findings];
  const current = versionAt(unit, index.asOf);
  const parent = unit.parent ? act.units.find((u) => u.slug === unit.parent) : undefined;
  const stops = stopsForActs(relatedActs(act));

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Legislation",
    name: `${unit.label} ${act.summary.short}`,
    legislationIdentifier: `${act.summary.short} ${unit.label}`,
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
      <Container className="py-12">
        <nav aria-label="breadcrumb" className="text-[13px] text-text-secondary">
          <Link href={`/akt/${slug}`} className="mc-link">
            {act.summary.short}
          </Link>
          {parent ? (
            <>
              {" / "}
              <Link href={`/akt/${slug}/${parent.slug}`} className="mc-link">
                {parent.label}
              </Link>
            </>
          ) : null}
          {" / "}
          <span aria-current="page">{unit.label}</span>
        </nav>
        <h1 className="mt-3 text-[length:var(--text-display-sm)] leading-tight">
          {unit.label} {lang === "bg" ? "от" : "of"} {act.summary.short}
          {unit.heading ? <span className="text-text-tertiary"> · {unit.heading}</span> : null}
        </h1>
        <p className="mt-1 text-text-secondary">{actTitle(act, lang)}</p>
        <p className="mt-4 flex flex-wrap gap-4 text-[13px] text-text-secondary">
          <Link className="mc-link" href={readerHrefOf(act, index.asOf, unit.slug)}>{tread("inText")}</Link>
          <a className="mc-link" href={localePath(lang, `/akt/${slug}/${unitSlug}.md`)}>Markdown</a>
          <Link className="mc-link" href={`/pregled?target=${encodeURIComponent(`${slug}/${unitSlug}`)}`}>{tr("action")}</Link>
        </p>
        <DayPicker stops={stops} lang={lang} />
        <div className="mt-10">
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
      </Container>
      <Scrubber stops={stops} lang={lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
