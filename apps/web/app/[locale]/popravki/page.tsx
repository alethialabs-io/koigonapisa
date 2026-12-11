// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { commitUrl, CORRECTIONS, testUrl } from "@/lib/corrections";
import { getIndex } from "@/lib/data";
import { formatDate, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "corrections" });
  return { title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/popravki") } };
}

/** „Поправки“: every confirmed reading error, how it was fixed, and the test that keeps it fixed. */
export default async function CorrectionsPage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("corrections");
  const acts = new Map(getIndex().acts.map((a) => [a.slug, a.short]));
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <p className="mt-2 max-w-2xl text-[13px] text-text-tertiary">{t("report")}</p>
      <ol className="mt-10 max-w-4xl divide-y divide-border border-y border-border">
        {CORRECTIONS.map((c) => (
          <li key={c.id} id={c.id} className="py-5">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 font-mono text-[11.5px] tabular text-text-tertiary">
              <span className="font-medium text-text-primary">{c.id}</span>
              <span>{formatDate(c.date, lang)}</span>
              <span className="uppercase tracking-[0.08em]">{t(`area.${c.area}`)}</span>
              {c.act && acts.has(c.act) ? (
                <Link href={`/akt/${c.act}`} className="mc-link">{acts.get(c.act)}</Link>
              ) : null}
            </div>
            <p className="mt-2 text-[14px] leading-relaxed" lang="bg">{c.wrong}</p>
            <p className="mt-2 text-[12.5px] text-text-secondary">
              {t("fixed")}{" "}
              {c.fix.split(/,\s*/).map((sha, i) => (
                <span key={sha}>
                  {i > 0 ? ", " : ""}
                  <a href={commitUrl(sha)} className="mc-link font-mono" rel="noopener">{sha}</a>
                </span>
              ))}
              {" · "}
              {t("test")} <a href={testUrl(c.test)} className="mc-link font-mono text-[12px]" rel="noopener">{c.test}</a>
            </p>
          </li>
        ))}
      </ol>
    </Container>
  );
}
