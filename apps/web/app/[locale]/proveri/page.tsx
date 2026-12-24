// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CheckBox } from "@/components/check-box";
import { CheckTabs } from "@/components/check-tabs";
import { ScopedMessages } from "@/components/scoped-messages";
import { Container } from "@/components/marks";
import { getDataset, getIndex } from "@/lib/data";
import { checkCitation, todayInSofia } from "@/lib/legal/check";
import type { Lang } from "@/lib/trust";
import { checkExample } from "@/lib/view";
import { pageMeta } from "@/lib/meta";

type Params = Promise<{ locale: string }>;
type Search = Promise<{ q?: string | string[]; den?: string | string[] }>;

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";

export async function generateMetadata({ params, searchParams }: { params: Params; searchParams: Search }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "check" });
  // The tool is a page to find; an answer to one query is not.
  const answer = Boolean(one((await searchParams).q));
  return { ...pageMeta({ title: t("title"), description: t("lede"), path: "/proveri" }), ...(answer ? { robots: { index: false } } : {}) };
}

/** The no-JavaScript answer page for the homepage form; with JS the same box answers inline. */
export default async function CheckPage({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const sp = await searchParams;
  const q = one(sp.q).slice(0, 300);
  const den = one(sp.den);
  const t = await getTranslations("check");
  const index = getIndex();
  const result = checkCitation(getDataset(), q, den, todayInSofia());
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 id="check-h" className="sr-only">{t("pageTitle")}</h1>
      <CheckTabs current="/proveri" />
      <div className="mt-4 max-w-3xl">
        <ScopedMessages namespaces={["check"]}>
          <CheckBox lang={lang} demo={index.demo} initialQuery={q} initialDate={den} initialResult={result} headingId="check-h" example={checkExample()} />
        </ScopedMessages>
      </div>
      <p className="mt-10 max-w-3xl t-meta text-text-tertiary">{t("lede")}</p>
    </Container>
  );
}
