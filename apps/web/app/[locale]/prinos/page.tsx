// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { loadContribute, type WorkItem, type WorkKind } from "@/lib/contribute";
import { SITE_URL } from "@/lib/format";
import { REPO } from "@/lib/join";
import { withSocial } from "@/lib/meta";

/** GitHub is read at most once an hour. */
export const revalidate = 3600;

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "pages.contribute" });
  return withSocial({ title: t("title"), description: t("lede") }, "/prinos");
}

const KINDS: WorkKind[] = ["act", "review", "pipeline", "first"];

export default async function Contribute({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("pages.contribute");
  const data = await loadContribute(REPO.replace("https://github.com/", ""));
  const free = data.items.filter((i) => i.status.kind === "free").length;

  const status = (i: WorkItem) =>
    i.status.kind === "free" ? (
      <span className="font-mono text-[12px] uppercase tracking-wide text-text-primary">{t("free")}</span>
    ) : i.status.kind === "claimed" ? (
      <span className="text-[13px] text-text-secondary">{t("claimedBy", { who: i.status.by })}</span>
    ) : (
      <a href={i.status.url} className="mc-link text-[13px]" rel="noopener">{t("inReview", { pr: i.status.pr })}</a>
    );

  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-[17px] text-text-secondary">{t("lede")}</p>
      <p className="mt-4 text-[14px]">
        <Link href="/vklyuchete-se" className="mc-link">{t("howTo")}</Link>
      </p>

      {!data.ok ? (
        <p className="mt-10 max-w-2xl rounded-[var(--radius-md)] border border-border p-5 text-[14px] text-text-secondary">
          {t("unavailable")} <a href={`${REPO}/issues`} className="mc-link" rel="noopener">{t("onGithub")}</a>
        </p>
      ) : (
        <>
          <p className="mt-10 font-mono text-[13px] text-text-secondary">{t("summary", { total: data.items.length, free })}</p>
          {KINDS.map((k) => {
            const rows = data.items.filter((i) => i.kind === k);
            if (rows.length === 0) return null;
            return (
              <section key={k} className="mt-10 max-w-5xl" aria-labelledby={`k-${k}`}>
                <h2 id={`k-${k}`} className="text-xl tracking-tight">{t(`kind_${k}`)}</h2>
                <p className="mt-1 text-[13px] text-text-secondary">{t(`kind_${k}Text`)}</p>
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full min-w-[720px] text-[14px]">
                    <thead>
                      <tr className="border-b border-border text-left">
                        <th scope="col" className="vx-eyebrow w-16 py-2 pr-3 font-normal">#</th>
                        <th scope="col" className="vx-eyebrow py-2 pr-3 font-normal">{t("colWork")}</th>
                        <th scope="col" className="vx-eyebrow w-40 py-2 pr-3 font-normal">{t("colStatus")}</th>
                        <th scope="col" className="vx-eyebrow w-32 whitespace-nowrap py-2 font-normal">{t("colAgent")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((i) => (
                        <tr key={i.number} className="border-b border-border-faint align-top">
                          <td className="py-2.5 pr-3 font-mono text-[12.5px] tabular text-text-tertiary">{i.number}</td>
                          <td className="py-2.5 pr-3">
                            <a href={i.url} className="hover:underline" rel="noopener">{i.title}</a>
                          </td>
                          <td className="py-2.5 pr-3">{status(i)}</td>
                          <td className="whitespace-nowrap py-1.5">
                            {i.status.kind === "free" ? (
                              <CopyButton
                                text={`Прочети ${SITE_URL}/join.txt и вземи issue #${i.number} в ${REPO}.`}
                                label={t("copyAgent")}
                                done={t("copied")}
                                failed={t("copyFailed")}
                              />
                            ) : null}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            );
          })}

          <section className="mt-16 max-w-5xl" aria-labelledby="people-h">
            <h2 id="people-h" className="text-xl tracking-tight">{t("people")}</h2>
            <p className="mt-1 text-[13px] text-text-secondary">{t("peopleText")}</p>
            <ul className="mt-4 grid gap-x-6 gap-y-2 sm:grid-cols-2 md:grid-cols-3">
              {data.people.map((p) => (
                <li key={p.login} className="flex items-baseline justify-between gap-3 border-b border-border-faint py-1.5 text-[14px]">
                  <a href={p.url} className="hover:underline" rel="noopener">
                    {p.login}
                    {p.bot ? <span className="ml-1.5 font-mono text-[11px] text-text-tertiary">{t("bot")}</span> : null}
                  </a>
                  <span className="font-mono text-[12px] tabular text-text-tertiary">{t("commits", { n: p.commits })}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="mt-12 max-w-5xl" aria-labelledby="lawyers-h">
            <h2 id="lawyers-h" className="text-xl tracking-tight">{t("lawyers")}</h2>
            <p className="mt-1 text-[13px] text-text-secondary">{t("lawyersText")}</p>
            {data.reviewers.named.length === 0 && data.reviewers.anonymous === 0 ? (
              <p className="mt-4 text-[14px]">
                {t("noReviews")} <Link href="/pregled" className="mc-link">{t("firstReview")}</Link>
              </p>
            ) : (
              <ul className="mt-4 space-y-1.5 text-[14px]">
                {data.reviewers.named.map((r) => (
                  <li key={r.name}>
                    {r.name} <span className="font-mono text-[12px] text-text-tertiary">· {t("reviews", { n: r.reviews })}</span>
                  </li>
                ))}
                {data.reviewers.anonymous > 0 ? <li className="text-text-secondary">{t("anonymous", { n: data.reviewers.anonymous })}</li> : null}
              </ul>
            )}
          </section>
        </>
      )}
    </Container>
  );
}
