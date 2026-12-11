// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { DayScope } from "@/components/day";
import { Labyrinth } from "@/components/labyrinth";
import { Container } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { getAllFindings, getGraph, getIndex } from "@/lib/data";
import { layout } from "@/lib/labyrinth-layout";
import { neighbourhood } from "@/lib/labyrinth-view";
import type { Lang } from "@/lib/trust";
import { allStops, scrubberLabels, targetsFor } from "@/lib/view";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "graph" });
  return { title: t("title"), description: t("lede") };
}

export default async function LabyrinthPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("graph");
  const ts = await getTranslations("scrubber");
  // Only the findings' neighbourhood goes into the page; the full graph is fetched on focus.
  const graph = neighbourhood(getGraph());
  const positions = layout(graph);
  const findings = getAllFindings().map(({ id, kind, tier, brokenSince, tgt }) => ({ id, kind, tier, brokenSince, tgt }));
  const acts = getIndex().acts.map((a) => a.slug);
  return (
    <DayScope asOf={getIndex().asOf}>
      <Container className="py-12">
        <p className="vx-eyebrow">{t("eyebrow")}</p>
        <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
        <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
        <div className="mt-10">
          <Labyrinth graph={graph} positions={positions} findings={findings} targets={targetsFor(findings)} acts={acts} lang={locale as Lang} />
        </div>
      </Container>
      <Scrubber stops={allStops()} lang={locale as Lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
