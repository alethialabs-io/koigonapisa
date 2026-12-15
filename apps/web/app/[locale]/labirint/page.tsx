// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { DayScope } from "@/components/day";
import { Labyrinth } from "@/components/labyrinth";
import { Container } from "@/components/marks";
import { Scrubber } from "@/components/scrubber";
import { getAllFindings, getGraph, getIndex } from "@/lib/data";
import { findingLite } from "@/lib/labyrinth-paths";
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
  const index = getIndex();
  // The page carries only the findings; each act's references are fetched as the path reaches it.
  const live = new Map(getGraph().edges.filter((e) => e.finding).map((e) => [e.finding!, e.live]));
  const all = getAllFindings();
  const findings = all.map((f) => findingLite(f, live.get(f.id)));
  const acts = index.acts.map(({ slug, short, title }) => ({ slug, short, title }));
  return (
    <DayScope asOf={index.asOf}>
      <Container className="py-12">
        <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
        <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
        <div className="mt-8">
          <Labyrinth acts={acts} findings={findings} targets={targetsFor(all)} />
        </div>
      </Container>
      <Scrubber stops={allStops()} lang={locale as Lang} labels={scrubberLabels(ts)} />
    </DayScope>
  );
}
