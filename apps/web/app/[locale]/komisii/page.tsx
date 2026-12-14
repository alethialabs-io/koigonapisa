// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { COMMITTEES } from "@/lib/committees";
import { committeeLists, committeeMarkdown } from "@/lib/committee-list";
import { getActs, getIndex } from "@/lib/data";
import { formatDate, formatDv, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "committees" });
  return { title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/komisii") } };
}

/** „По комисии“ (#70): a cleanup list for each committee of the National Assembly. */
export default async function CommitteesPage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("committees");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const { asOf } = getIndex();
  const lists = committeeLists(getActs());
  return (
    <Container className="py-14">
      <p className="vx-eyebrow">{t("eyebrow")}</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <p className="mt-2 max-w-2xl text-[13px] text-text-tertiary">
        {t("basis", { assembly: COMMITTEES.assembly, date: formatDate(asOf, lang) })}
      </p>
      <nav aria-label={t("jump")} className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-[13.5px]">
        {lists.map((l) => (
          <a key={l.id} href={`#k-${l.id}`} className="mc-link">
            {l.name} <span className="font-mono text-[12px] tabular text-text-tertiary">({l.total})</span>
          </a>
        ))}
      </nav>
      {lists.map((l) => (
        <section key={l.id} id={`k-${l.id}`} aria-labelledby={`k-${l.id}-h`} className="mt-12 max-w-4xl scroll-mt-20">
          <h2 id={`k-${l.id}-h`} className="text-[22px] tracking-tight">{l.name}</h2>
          <p className="mt-1 text-[13px] text-text-secondary">
            {t("summary", { breaks: l.total, acts: l.acts.length })} ·{" "}
            <a href={l.url} className="mc-link" rel="noopener">parliament.bg</a>
          </p>
          <div className="mt-3 flex flex-wrap gap-3">
            <CopyButton text={committeeMarkdown(l, lang, asOf, (k) => tk(k))} label={t("copy")} done={t("copied")} failed={t("copyFailed")} />
            <a href={`/api/v1/digest?committee=${l.id}&lang=${lang}`} className="vx-clamp inline-flex h-9 items-center border border-input px-3.5 text-[13px] font-medium hover:bg-surface-muted">
              {t("digest")}
            </a>
          </div>
          {l.acts.map((a) => (
            <div key={a.slug} className="mt-6">
              <h3 className="flex flex-wrap items-baseline gap-x-3 text-[15px] font-medium">
                <Link href={`/akt/${a.slug}`} className="hover:underline">{a.short}</Link>
                <span className="text-[13px] font-normal text-text-secondary">{a.title}</span>
              </h3>
              {a.breaks.length ? (
                <ol className="mt-2 divide-y divide-border border-y border-border">
                  {a.breaks.map((f) => (
                    <li key={f.id} className="flex flex-wrap items-baseline gap-x-4 gap-y-1 py-2.5">
                      <Link href={`/nahodka/${f.id}`} className="min-w-0 flex-1 text-[14px] hover:underline">
                        {f.src.label} → {f.tgt.label}
                      </Link>
                      <span className="text-[12.5px] text-text-secondary">{tk(f.kind)}</span>
                      <TierMark tier={f.tier} label={tt(f.tier)} />
                      {f.brokenSince ? (
                        <span className="font-mono text-[11.5px] tabular text-text-tertiary">
                          {formatDate(f.brokenSince.date, lang)}
                          {f.brokenSince.cause?.dv ? ` · ${formatDv(f.brokenSince.cause.dv, lang)}` : ""}
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="mt-1 text-[13px] text-text-tertiary">{t("none")}</p>
              )}
              {a.signals ? <p className="mt-1.5 text-[12.5px] text-text-tertiary">{t("signals", { count: a.signals })}</p> : null}
            </div>
          ))}
        </section>
      ))}
      <p className="mt-12 max-w-2xl text-[12.5px] text-text-tertiary">{t("footer")}</p>
    </Container>
  );
}
