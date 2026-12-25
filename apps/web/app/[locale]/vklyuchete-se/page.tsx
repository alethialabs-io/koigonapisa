// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { Container } from "@/components/marks";
import { OpenWork } from "@/components/open-work";
import { Link } from "@/i18n/navigation";
import { SITE_URL } from "@/lib/format";
import { REPO, WORK, workUrl } from "@/lib/join";
import { pageMeta } from "@/lib/meta";

/** The open work is read from GitHub at most once an hour. */
export const revalidate = 3600;

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.join" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/vklyuchete-se" });
}

export default async function Join({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.join");
  const tc = await getTranslations("pages.contribute");
  const line = `Прочети ${SITE_URL}/join.txt и го следвай.`;
  const steps = ["step1", "step2", "step3", "step4", "step5"] as const;
  const after = ["after1", "after2", "after3", "after4"] as const;
  const addresses: [string, string][] = [
    [`${SITE_URL}/join.txt`, t("addrJoin")],
    [`${SITE_URL}/llms.txt`, t("addrLlms")],
    [`${SITE_URL}/mcp`, t("addrMcp")],
    [`${SITE_URL}/api/v1/index.json`, t("addrApi")],
    [`${REPO}/blob/main/docs/METHODOLOGY.md`, t("addrMethod")],
    [`${REPO}/blob/main/CONTRIBUTING.md`, t("addrContrib")],
  ];
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title">{t("title")}</h1>

      <section className="mt-4 max-w-3xl rounded-lg border border-border bg-surface-sunken p-4">
        <p className="text-[14px] text-text-secondary">{t("pasteIntro")}</p>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <code className="font-mono text-[14px]">{line}</code>
          <CopyButton text={line} label={t("copy")} done={t("copied")} failed={t("copyFailed")} />
        </div>
      </section>

      <section className="mt-14 max-w-3xl" aria-labelledby="work-h">
        <h2 id="work-h" className="t-heading">{t("workTitle")}</h2>
        <ul className="mt-5 grid gap-4 sm:grid-cols-2">
          {WORK.map((w) => (
            <li key={w.key} className="rounded-lg border border-border bg-surface p-4">
              <a href={workUrl(w.query)} className="text-[15px] font-medium hover:underline" rel="noopener">
                {t(`work_${w.key}`)} →
              </a>
              <p className="mt-1.5 text-[13px] text-text-secondary">{t(`work_${w.key}Text`)}</p>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[13px] text-text-secondary">
          {t("lawyers")} <Link href="/pregled" className="mc-link">{t("lawyersLink")}</Link>
        </p>
      </section>

      <section id="zadachi" className="mt-12 scroll-mt-20" aria-labelledby="open-h">
        <h2 id="open-h" className="t-heading">{tc("title")}</h2>
        <OpenWork />
      </section>

      <section className="mt-14 max-w-3xl" aria-labelledby="steps-h">
        <h2 id="steps-h" className="t-heading">{t("stepsTitle")}</h2>
        <ol className="mt-5 space-y-4">
          {steps.map((s, i) => (
            <li key={s} className="grid grid-cols-[2rem_1fr] gap-3">
              <span className="font-mono text-[13px] tabular text-text-tertiary">{String(i + 1).padStart(2, "0")}</span>
              <div>
                <p className="font-medium">{t(`${s}Title`)}</p>
                <p className="mt-1 text-[14px] text-text-secondary">{t(`${s}Text`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="mt-14 max-w-3xl" aria-labelledby="after-h">
        <h2 id="after-h" className="t-heading">{t("afterTitle")}</h2>
        <ul className="mt-5 space-y-2 text-[14px] text-text-secondary">
          {after.map((a) => (
            <li key={a} className="flex gap-3">
              <span aria-hidden="true" className="text-text-tertiary">—</span>
              <span>{t(a)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-14 max-w-4xl" aria-labelledby="addr-h">
        <h2 id="addr-h" className="t-heading">{t("addrEyebrow")}</h2>
        <p className="mt-2 max-w-3xl text-[14px] text-text-secondary">{t("addrIntro")}</p>
        <div className="mt-4 overflow-x-auto">
          <table className="ui-table min-w-[640px]">
            <thead>
              <tr>
                <th scope="col">{t("addrName")}</th>
                <th scope="col">{t("addrWhat")}</th>
              </tr>
            </thead>
            <tbody>
              {addresses.map(([url, what]) => (
                <tr key={url} className="align-top">
                  <td className="font-mono text-[12.5px]">
                    <a href={url} className="hover:underline" rel="noopener">{url.replace(/^https?:\/\//, "")}</a>
                  </td>
                  <td className="text-text-secondary">{what}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </Container>
  );
}
