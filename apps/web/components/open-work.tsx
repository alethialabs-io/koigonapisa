// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { loadContribute, type WorkItem, type WorkKind } from "@/lib/contribute";
import { SITE_URL } from "@/lib/format";
import { REPO } from "@/lib/join";
import { CopyButton } from "./copy-button";

const KINDS: WorkKind[] = ["act", "review", "pipeline", "first"];

/**
 * The open work from GitHub and who did what (was /prinos, then /vklyuchete-se; on /za-proekta#zadachi
 * since 26.12, docs/DESIGN.md „Pages“). The page that renders it revalidates hourly.
 */
export async function OpenWork() {
  const t = await getTranslations("pages.contribute");
  const data = await loadContribute(REPO.replace("https://github.com/", ""));
  const free = data.items.filter((i) => i.status.kind === "free").length;

  const status = (i: WorkItem) =>
    i.status.kind === "free" ? (
      <span className="ui-badge">{t("free")}</span>
    ) : i.status.kind === "claimed" ? (
      <span className="t-label text-text-secondary">{t("claimedBy", { who: i.status.by })}</span>
    ) : (
      <a href={i.status.url} className="mc-link t-label" rel="noopener">{t("inReview", { pr: i.status.pr })}</a>
    );

  return (
    <>
      {!data.ok ? (
        <p className="mt-10 max-w-2xl rounded-[var(--radius-md)] border border-border p-5 text-[14px] text-text-secondary">
          {t("unavailable")} <a href={`${REPO}/issues`} className="mc-link" rel="noopener">{t("onGithub")}</a>
        </p>
      ) : (
        <>
          <p className="mt-2 font-mono text-[12px] text-text-tertiary">{t("summary", { total: data.items.length, free })}</p>
          {KINDS.map((k) => {
            const rows = data.items.filter((i) => i.kind === k);
            if (rows.length === 0) return null;
            return (
              <section key={k} className="mt-8 max-w-5xl" aria-labelledby={`k-${k}`}>
                <h3 id={`k-${k}`} className="t-heading">{t(`kind_${k}`)}</h3>
                <p className="mt-1 t-label text-text-secondary">{t(`kind_${k}Text`)}</p>
                <div className="mt-4 overflow-x-auto">
                  <table className="ui-table min-w-[720px]">
                    <thead>
                      <tr>
                        <th scope="col" className="w-16">#</th>
                        <th scope="col" className="">{t("colWork")}</th>
                        <th scope="col" className="w-40">{t("colStatus")}</th>
                        <th scope="col" className="w-32 whitespace-nowrap">{t("colAgent")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((i) => (
                        <tr key={i.number} className="align-top">
                          <td className="font-mono text-[12.5px] tabular text-text-tertiary">{i.number}</td>
                          <td>
                            <a href={i.url} className="hover:underline" rel="noopener">{i.title}</a>
                          </td>
                          <td>{status(i)}</td>
                          <td className="whitespace-nowrap !py-1.5">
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

          <section className="mt-10 max-w-5xl" aria-labelledby="people-h">
            <h3 id="people-h" className="t-heading">{t("people")}</h3>
            <p className="mt-1 t-label text-text-secondary">{t("peopleText")}</p>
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

          <section className="mt-10 max-w-5xl" aria-labelledby="lawyers-h">
            <h3 id="lawyers-h" className="t-heading">{t("lawyers")}</h3>
            <p className="mt-1 t-label text-text-secondary">{t("lawyersText")}</p>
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
    </>
  );
}
