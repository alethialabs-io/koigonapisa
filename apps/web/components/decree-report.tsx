// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Download, Printer } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link } from "@/i18n/navigation";
import { formatDate, formatDv } from "@/lib/format";
import type { ActName } from "@/lib/legal/citation";
import { strippedReading, type DecreeCheck, type DecreeResult } from "@/lib/legal/decree";
import { readDecreeFragment } from "@/lib/legal/permalink";
import { coverageLine, decreeReport, laterLine, outcomeLine, reportText, versionLine, type DecreeReport, type ReportRow } from "@/lib/legal/report";
import type { Lang } from "@/lib/trust";
import { StateMark } from "./marks";

/** A URL without its scheme, for print: the reader types it, the PDF keeps the link. */
const bare = (url: string) => url.replace(/^https?:\/\//, "");

/**
 * The court-ready report (#50): the check behind a `#np=…` link, laid out as an A4 document.
 * „Запазете като PDF“ is the browser's print-to-PDF; nothing is rendered on the server. The
 * decree number is typed here and stays in this component (#50 W12).
 */
export function DecreeReportView({ lang, acts, seeds = {} }: { lang: Lang; acts: ActName[]; seeds?: Record<string, string> }) {
  const t = useTranslations("decree");
  const tc = useTranslations("check");
  const [state, setState] = useState<"loading" | "missing" | "failed" | DecreeCheck>("loading");
  const [decreeNo, setDecreeNo] = useState("");

  useEffect(() => {
    const ctrl = new AbortController();
    const link = readDecreeFragment(window.location.hash);
    // no link: nothing to fetch, but still answer off the effect's own turn
    if (!link) {
      void Promise.resolve().then(() => setState("missing"));
      return;
    }
    fetch("/api/v1/check-decree", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reading: strippedReading(link.reading), ...(link.date ? { date: link.date } : {}) }),
      signal: ctrl.signal,
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(String(res.status));
        const r = ((await res.json()) as { result: DecreeResult }).result;
        setState(r.type === "decree" ? { ...r, dates: link.reading.dates } : "missing");
      })
      .catch((e: Error) => {
        if (e.name !== "AbortError") setState("failed");
      });
    return () => ctrl.abort();
  }, []);

  if (state === "loading") return <p className="text-[13px] text-text-secondary" aria-live="polite">{t("reportLoading")}</p>;
  if (state === "missing" || state === "failed") {
    return (
      <div className="text-[13px] text-text-secondary" role="status">
        <p>{state === "missing" ? t("reportMissing") : t("error")}</p>
        <Link href="/proveri/np" className="mc-link mt-2 inline-block">{t("title")}</Link>
      </div>
    );
  }

  const rep = decreeReport(state, { lang, acts, seeds });
  const no = decreeNo.trim();

  function download() {
    const blob = new Blob([`﻿${reportText(rep, t, tc, lang, no)}\n`], { type: "text/plain;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `spravka-np-${rep.date}.txt`;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  return (
    <div>
      <div className="mb-6 flex flex-col gap-4 print:hidden">
        <Link href={`/proveri/np#${rep.fragment}`} className="mc-link text-[13px]">← {t("backToCheck")}</Link>
        <label className="block max-w-sm text-[13px]">
          <span className="text-text-secondary">{t("decreeNoLabel")}</span>
          <input
            type="text"
            value={decreeNo}
            onChange={(e) => setDecreeNo(e.target.value.slice(0, 80))}
            autoComplete="off"
            spellCheck={false}
            className="ui-input mt-1 block w-full font-mono text-[13px]"
          />
          <span className="mt-1 block text-[12px] text-text-tertiary">{t("decreeNoHint")}</span>
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => window.print()} className="ui-btn ui-btn--primary">
            <Printer className="size-4" aria-hidden="true" />
            {t("savePdf")}
          </button>
          <button type="button" onClick={download} className="ui-btn">
            <Download className="size-4" aria-hidden="true" />
            {t("downloadText")}
          </button>
          <span className="text-[12px] text-text-tertiary">{t("savePdfHint")}</span>
        </div>
      </div>
      <ReportSheet rep={rep} lang={lang} decreeNo={no} />
    </div>
  );
}

function ReportSheet({ rep, lang, decreeNo }: { rep: DecreeReport; lang: Lang; decreeNo: string }) {
  const t = useTranslations("decree");
  const tc = useTranslations("check");
  const source = rep.dateSource === "given" ? t("dateGiven") : rep.dateSource === "found" ? t("dateFound") : rep.dateSource === "guessed" ? t("dateGuessed") : t("dateToday");
  const anyLater = rep.rows.some((r) => r.later.length > 0);
  const anyQualifier = rep.rows.some((r) => r.qualifiers.length > 0);
  return (
    <article className="np-report mx-auto max-w-[210mm] border border-border bg-background p-5 sm:p-10 print:max-w-none print:border-0 print:p-0" aria-labelledby="np-report-h">
      <header className="border-b border-border-strong pb-3">
        <h1 id="np-report-h" className="text-[19px] font-medium tracking-tight">{t("reportTitle")}</h1>
        {decreeNo ? <p className="mt-1 text-[15px]">{t("decreeNo", { no: decreeNo })}</p> : null}
        <p className="np-muted mt-1.5 font-mono text-[11px] text-text-secondary">
          {t("printedFrom", { date: formatDate(new Date().toISOString().slice(0, 10), lang) })} · {t("dataAsOf", { date: formatDate(rep.asOf, lang) })}
          {rep.lean ? ` · Lean ${rep.lean}` : ""}
        </p>
      </header>

      <section className="mt-4">
        <p className="text-[16px] font-medium">{t("checkedOn", { date: formatDate(rep.date, lang) })}</p>
        <p className="np-muted mt-0.5 text-[13px] text-text-secondary">
          {source}
          {rep.decreeDate ? ` · ${t("decreeDate", { date: formatDate(rep.decreeDate, lang) })}` : ""}
        </p>
        <p className="np-muted mt-2 font-mono text-[12px] tabular text-text-secondary">{t("summary", rep.counts)}</p>
      </section>

      <div className="mt-4 overflow-x-auto print:overflow-visible">
        <table className="w-full border-collapse text-left text-[13px]">
          <thead>
            <tr className="border-b border-border-strong text-[11.5px] text-text-secondary">
              <th scope="col" className="w-6 py-1.5 pr-2 font-medium">№</th>
              <th scope="col" className="py-1.5 pr-3 font-medium">{t("colProvision")}</th>
              <th scope="col" className="py-1.5 pr-3 font-medium">{t("colResult")}</th>
              <th scope="col" className="py-1.5 font-medium">{t("colSource")}</th>
            </tr>
          </thead>
          <tbody>
            {rep.rows.map((r, i) => (
              <Row key={`${i}-${r.label}`} row={r} n={i + 1} lang={lang} />
            ))}
          </tbody>
        </table>
      </div>

      {anyLater ? <p className="np-muted mt-3 text-[12px] text-text-secondary">{t("laterNote")}</p> : null}
      {anyQualifier ? <p className="np-muted mt-2 text-[12px] text-text-secondary">{t("qualifierNote")}</p> : null}
      {rep.unread.length ? (
        <div className="np-keep mt-4 text-[12.5px]">
          <p className="font-medium">{t("unread", { count: rep.unread.length })}</p>
          <p className="np-muted text-text-secondary">{t("unreadDetail")}</p>
          <ul className="mt-1 font-mono text-[11.5px]">
            {rep.unread.map((u, i) => (
              <li key={`${i}-${u}`}>{u}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {rep.truncated ? <p className="np-muted mt-3 text-[12px] text-text-secondary">{t("truncated")}</p> : null}
      {rep.afterAsOf ? <p className="np-muted mt-3 text-[12px] text-text-secondary">{tc("afterAsOf", { date: formatDate(rep.asOf, lang) })}</p> : null}

      <p className="np-keep np-box mt-5 rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-3 text-[12.5px]">{t("disclaimer")}</p>

      <footer className="np-keep np-muted mt-4 space-y-1.5 text-[11.5px] text-text-secondary">
        {rep.coverage.length ? (
          <p>
            {t("coverage", { acts: coverageLine(rep, t, lang) })} <a href={rep.coverageUrl} className="mc-link">{bare(rep.coverageUrl)}</a>
          </p>
        ) : null}
        <p>
          {t("permalink")}:{" "}
          <a href={rep.permalink} className="break-all font-mono text-[10px]">{bare(rep.permalink)}</a>
        </p>
        <p>{t("reportFooter")}</p>
      </footer>
    </article>
  );
}

function Row({ row: r, n, lang }: { row: ReportRow; n: number; lang: Lang }) {
  const t = useTranslations("decree");
  const tc = useTranslations("check");
  const meta = [r.role ? t(`role.${r.role}`) : "", r.count > 1 ? t("times", { count: r.count }) : ""].filter(Boolean).join(" · ");
  return (
    <tr className="border-b border-border align-top" data-status={r.status}>
      <td className="py-2.5 pr-2 font-mono text-[11.5px] tabular text-text-tertiary">{n}</td>
      <td className="py-2.5 pr-3">
        {r.provisionUrl ? (
          <a href={r.provisionUrl} className="font-medium">{r.label}</a>
        ) : (
          <span className="font-medium">{r.label}</span>
        )}
        {meta ? <p className="np-muted mt-0.5 text-[11.5px] text-text-tertiary">{meta}</p> : null}
      </td>
      <td className="py-2.5 pr-3">
        <span className="inline-flex items-baseline gap-2">
          <StateMark state={r.status === "ok" ? "ok" : r.status === "defect" ? "defect" : "signal"} label="" />
          <span>{outcomeLine(r.outcome, t, tc, lang)}</span>
        </span>
        {r.version ? <p className="np-muted mt-0.5 text-[11.5px] text-text-secondary">{versionLine(r.version, t, lang)}</p> : null}
        {r.later.map((x) => (
          <p key={x.when} className="mt-0.5 text-[11.5px]">{laterLine(x, t, tc, lang)}</p>
        ))}
        {r.outcome.type === "verdict" && !r.certified ? <p className="np-muted mt-0.5 text-[11px] text-text-tertiary">{tc("uncertified")}</p> : null}
      </td>
      <td className="py-2.5 text-[12px]">
        {r.source ? (
          <p>
            {r.source.role === "version" ? t("versionSource") : t("actSource")}{" "}
            {r.source.url ? (
              <a href={r.source.url} className="mc-link" rel="noopener nofollow">{formatDv(r.source.dv, lang)}</a>
            ) : (
              formatDv(r.source.dv, lang)
            )}
          </p>
        ) : null}
        {r.source?.url ? <p className="np-muted hidden break-all font-mono text-[9px] print:block">{bare(r.source.url)}</p> : null}
        {r.theorem ? (
          <p className="mt-1">
            {tc("kernelChecked")}: <code className="break-all font-mono text-[10.5px]" title={`${r.theorem.lemma} · Lean ${r.theorem.lean}`}>{r.theorem.id}</code>
          </p>
        ) : null}
        {r.findingUrl ? (
          <p className="mt-1 break-all font-mono text-[10.5px]">
            <a href={r.findingUrl}>{bare(r.findingUrl)}</a>
          </p>
        ) : null}
      </td>
    </tr>
  );
}
