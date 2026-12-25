// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import type { Dossier } from "@/lib/lawyer-dossier";

/**
 * What a lawyer judges, on one page (docs/REVIEW-LAWYERS.md §1): the claim and the question,
 * the citing text on the day, the cited provision's history with its ДВ issues, the machine
 * check and the sources. Self-contained: takes a prepared `Dossier`, renders sections with
 * hairline rules and no page chrome, so any page layout can hold it.
 */
export async function LawyerDossier({ d }: { d: Dossier }) {
  const t = await getTranslations("lawyers");
  const quote = d.citing.quote;
  const text = d.citing.text;
  // the quoted words, set off in the citing text when they are in it
  const at = quote && text ? text.indexOf(quote) : -1;
  return (
    <div className="space-y-10 text-[15px]">
      <section aria-labelledby="ld-q">
        <h2 id="ld-q" className="text-[22px] font-medium tracking-tight">{t("questionTitle")}</h2>
        <p className="mt-3 max-w-3xl text-[17px]">{d.claim}</p>
        <p className="mt-2 text-text-secondary">{t("question", { date: d.date })}</p>
      </section>

      <section aria-labelledby="ld-citing">
        <h3 id="ld-citing" className="text-[13px] font-medium text-text-secondary">
          {t("citingTitle", { date: d.date })} · {d.citing.label}
        </h3>
        {text ? (
          <blockquote className="mt-3 max-w-3xl whitespace-pre-line border-l border-border pl-4 leading-relaxed">
            {at >= 0 ? (
              <>
                {text.slice(0, at)}
                <mark className="bg-surface-muted px-0.5 font-medium text-text-primary underline decoration-dashed underline-offset-4">
                  {quote}
                </mark>
                {text.slice(at + quote!.length)}
              </>
            ) : (
              text
            )}
          </blockquote>
        ) : (
          <p className="mt-3 text-text-secondary">{t("citingNone")}</p>
        )}
        {quote && at < 0 ? <p className="mt-2 text-[13px] text-text-secondary">„{quote}“</p> : null}
      </section>

      <section aria-labelledby="ld-history">
        <h3 id="ld-history" className="text-[13px] font-medium text-text-secondary">
          {t("historyTitle", { label: d.finding.tgt.label })}
        </h3>
        {!d.target.exact && d.target.rows.length ? (
          <p className="mt-2 text-[13px] text-text-secondary">{t("historyAncestor", { label: d.target.label })}</p>
        ) : null}
        {d.target.rows.length ? (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[560px] text-[14px]">
              <thead>
                <tr className="border-b border-border text-left text-[12.5px] text-text-tertiary">
                  <th className="px-3 py-2 font-normal">{t("historyFrom")}</th>
                  <th className="px-3 py-2 font-normal">{t("historyTo")}</th>
                  <th className="px-3 py-2 font-normal">{t("historyState")}</th>
                  <th className="px-3 py-2 font-normal">{t("historyCause")}</th>
                </tr>
              </thead>
              <tbody>
                {d.target.rows.map((r, i) => (
                  <tr key={i} className="border-b border-border-faint align-top">
                    <td className="px-3 py-2.5 font-mono tabular text-[13px]">{r.from}</td>
                    <td className="px-3 py-2.5 font-mono tabular text-[13px]">{r.to ?? "—"}</td>
                    <td className="px-3 py-2.5">{t(`versionStatus.${r.status}`)}</td>
                    <td className="px-3 py-2.5">
                      {r.cause}
                      {r.dv ? (
                        <>
                          {" · "}
                          <a href={r.dv.url} className="mc-link" rel="noopener">
                            {r.dv.label}
                          </a>
                        </>
                      ) : null}
                      {r.by ? <span className="text-text-secondary"> · {r.by}</span> : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-3 text-text-secondary">{t("historyNone")}</p>
        )}
      </section>

      <section aria-labelledby="ld-kernel">
        <h3 id="ld-kernel" className="text-[13px] font-medium text-text-secondary">{t("kernelTitle")}</h3>
        {d.kernel ? (
          <>
            <pre className="mc-code mt-3">
              <code>{d.kernel.statement}</code>
            </pre>
            <p className="mt-1 font-mono text-[11.5px] text-text-tertiary">{d.kernel.theorem}</p>
            <p className="mt-2 max-w-3xl text-[13.5px] text-text-secondary">{t("kernelNote")}</p>
          </>
        ) : (
          <p className="mt-3 text-text-secondary">{t("kernelNone")}</p>
        )}
      </section>

      {d.anchors.length ? (
        <section aria-labelledby="ld-sources">
          <h3 id="ld-sources" className="text-[13px] font-medium text-text-secondary">{t("sourcesTitle")}</h3>
          <ul className="mt-3 space-y-2 text-[14px]">
            {d.anchors.map((a, i) => (
              <li key={i}>
                <a href={a.url} className="mc-link" rel="noopener nofollow">
                  {a.fact ?? a.url}
                </a>
                {a.quote ? <blockquote className="mt-1 border-l border-border pl-3 text-[13.5px] text-text-secondary">„{a.quote}“</blockquote> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
