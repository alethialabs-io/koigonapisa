// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { LawyerQueueList } from "@/components/lawyer/queue";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getAllFindings } from "@/lib/data";
import { acknowledged, queue } from "@/lib/lawyer-data";
import { hrefWith, pageParam, paginate, type RawQuery } from "@/lib/list-query";
import { pageMeta } from "@/lib/meta";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "lawyers" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/za-yuristi" });
}

const BUTTON =
  "ui-btn ui-btn--primary ui-btn--lg";

export default async function ForLawyersPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<RawQuery> }) {
  const { locale } = await params;
  const page = pageParam(await searchParams);
  setRequestLocale(locale);
  const t = await getTranslations("lawyers");
  const q = queue();
  const thanks = acknowledged();
  const confirmed = getAllFindings().filter((f) => f.tier === "proven").length;
  const list = (key: "how" | "privacy" | "sign") => (t.raw(key) as string[]).map((s, i) => <li key={i}>{s}</li>);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("title")}</h1>
      <p className="mt-1 max-w-3xl t-label text-text-secondary">{t("lede")}</p>

      <dl className="mt-8 flex flex-wrap gap-x-12 gap-y-4">
        {[
          ["lawyers", thanks.count],
          ["confirmed", confirmed],
          ["waiting", q.length],
        ].map(([k, n]) => (
          <div key={k as string}>
            <dd className="font-mono text-[28px] tabular leading-none">{(n as number).toLocaleString("bg-BG")}</dd>
            <dt className="mt-1 text-[13px] text-text-secondary">{t(`figures.${k}`)}</dt>
          </div>
        ))}
      </dl>

      {q[0] ? (
        <Link href={`/za-yuristi/proverka/${q[0].finding.id}`} className={`${BUTTON} mt-8`}>
          {t("start")}
        </Link>
      ) : null}

      <div className="mt-14 grid gap-12 lg:grid-cols-2">
        <section aria-labelledby="why">
          <h2 id="why" className="t-heading">{t("whyTitle")}</h2>
          <p className="mt-3 text-text-secondary">{t("why")}</p>
        </section>
        <section aria-labelledby="how">
          <h2 id="how" className="t-heading">{t("howTitle")}</h2>
          <ol className="mt-3 list-decimal space-y-2 pl-5 text-text-secondary">{list("how")}</ol>
        </section>
        <section aria-labelledby="podpis-h" id="podpis" className="scroll-mt-20">
          <h2 id="podpis-h" className="t-heading">{t("signTitle")}</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5 text-text-secondary">{list("sign")}</ul>
        </section>
        <section aria-labelledby="credit">
          <h2 id="credit" className="t-heading">{t("creditTitle")}</h2>
          <p className="mt-3 text-text-secondary">{t("credit")}</p>
          <h3 className="mt-6 text-[13px] font-medium text-text-secondary">{t("thanksTitle")}</h3>
          <p className="mt-2">
            {thanks.names.length ? thanks.names.join(", ") : t("thanksNone")}
            {thanks.names.length && thanks.count > thanks.names.length ? (
              <span className="text-text-secondary"> {t("thanksAnonymous", { count: thanks.count - thanks.names.length })}</span>
            ) : null}
          </p>
        </section>
        <section aria-labelledby="danni-h" id="danni" className="scroll-mt-20">
          <h2 id="danni-h" className="t-heading">{t("privacyTitle")}</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5 text-[14px] text-text-secondary">{list("privacy")}</ul>
        </section>
      </div>

      <section aria-labelledby="queue-h" id="queue" className="mt-14 scroll-mt-20">
        <h2 id="queue-h" className="t-heading">
          {t("queueTitle")} <span className="ml-2 font-mono text-[14px] tabular text-text-tertiary">{q.length}</span>
        </h2>
        <p className="mt-2 text-[13px] text-text-secondary">{t("queueOrder")}</p>
        <LawyerQueueList paged={paginate(q, page)} href={(p) => `${hrefWith("/za-yuristi", {}, { str: p })}#queue`} />
      </section>
    </Container>
  );
}
