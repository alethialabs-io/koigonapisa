// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CheckBox } from "@/components/check-box";
import { Link } from "@/i18n/navigation";
import { Container } from "@/components/marks";
import { getActs, getIndex, getTimelines, knownFrom } from "@/lib/data";
import { localePath } from "@/lib/format";
import { checkCitation, todayInSofia } from "@/lib/legal/check";
import type { Lang } from "@/lib/trust";
import { checkExample } from "@/lib/view";

type Params = Promise<{ locale: string }>;
type Search = Promise<{ q?: string | string[]; den?: string | string[] }>;

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "check" });
  return { title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/proveri") }, robots: { index: false } };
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
  const td = await getTranslations("decree");
  const index = getIndex();
  const result = checkCitation({ index, acts: getActs(), timelines: getTimelines, knownFrom }, q, den, todayInSofia());
  return (
    <Container className="py-14">
      <h1 id="check-h" className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <div className="mt-8 max-w-3xl">
        <CheckBox lang={lang} demo={index.demo} initialQuery={q} initialDate={den} initialResult={result} headingId="check-h" example={checkExample()} />
        <p className="mt-6 text-[14px]">
          <Link href="/proveri/np" className="mc-link font-medium">{td("cta")}</Link>
        </p>
      </div>
    </Container>
  );
}
