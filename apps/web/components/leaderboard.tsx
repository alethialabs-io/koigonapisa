// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import type { ActSummary } from "@murtvi/schema";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Link } from "@/i18n/navigation";
import { actHeadline } from "@/lib/buckets";
import { formatDv } from "@/lib/format";
import { actColumns, filterActs, sortActs, totals, type ActCol } from "@/lib/leaderboard";
import type { Lang } from "@/lib/trust";

/**
 * The act table: filterable, sortable on every column, with a totals row. The act column stays
 * put when the table scrolls sideways on a phone; columns without data (Λ before the labyrinth
 * metric is computed) are left out instead of showing a column of dashes.
 */
export function Leaderboard({ rows, lang }: { rows: ActSummary[]; lang: Lang }) {
  const t = useTranslations("acts");
  const tt = useTranslations("tier");
  const [sort, setSort] = useState<{ col: ActCol; dir: 1 | -1 }>({ col: "probable", dir: -1 });
  const [q, setQ] = useState("");
  const shown = useMemo(() => sortActs(filterActs(rows, q, lang), sort.col, sort.dir), [rows, q, lang, sort]);
  const sum = totals(shown);
  const label: Record<ActCol, string> = {
    act: t("act"),
    references: t("references"),
    proven: tt("proven"),
    probable: tt("probable"),
    signal: tt("signal"),
    median: t("lambdaMedian"),
    p90: t("lambdaP90"),
    lastDv: t("lastDv"),
    consolidation: t("consolidation"),
  };
  const cols = actColumns(rows);
  const num = (c: ActCol) => c !== "act" && c !== "lastDv" && c !== "consolidation";
  const cell = "px-3 py-2.5 first:pl-0 last:pr-0";

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-[13px] text-text-secondary">
          <span className="sr-only">{t("filter")}</span>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("filterPlaceholder")}
            className="h-9 w-64 rounded-md border border-border bg-surface px-3 text-[14px] text-text-primary placeholder:text-text-tertiary focus:border-text-secondary focus:outline-none"
          />
        </label>
        <p className="font-mono text-[12px] tabular text-text-tertiary" aria-live="polite">
          {t("shown", { n: shown.length, total: rows.length })}
        </p>
      </div>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-[14px]">
          <caption className="sr-only">{t("caption")}</caption>
          <thead className="sticky top-0 z-10 bg-background">
            <tr className="border-b border-border">
              {cols.map((c) => {
                const active = sort.col === c;
                const Icon = active ? (sort.dir === 1 ? ArrowUp : ArrowDown) : ArrowUpDown;
                return (
                  <th
                    key={c}
                    scope="col"
                    aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                    className={`${cell} whitespace-nowrap font-normal ${num(c) ? "text-right" : "text-left"} ${c === "act" ? "sticky left-0 bg-background" : ""}`}
                  >
                    <button
                      type="button"
                      onClick={() => setSort((s) => ({ col: c, dir: s.col === c ? ((-s.dir) as 1 | -1) : c === "act" ? 1 : -1 }))}
                      className={`vx-eyebrow inline-flex items-center gap-1.5 hover:text-text-primary ${num(c) ? "flex-row-reverse" : ""} ${active ? "!text-text-primary" : ""}`}
                    >
                      <span>{label[c]}</span>
                      <Icon className={`size-3 shrink-0 ${active ? "" : "opacity-40"}`} aria-hidden="true" />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {shown.map((a) => (
              <tr key={a.slug} className="group border-b border-border-faint hover:bg-surface-muted">
                {cols.map((c) => {
                  if (c === "act")
                    return (
                      <td key={c} className={`${cell} sticky left-0 bg-background group-hover:bg-surface-muted`}>
                        <Link href={`/akt/${a.slug}`} className="hover:underline">
                          <span className="font-medium">{a.short}</span>{" "}
                          <span className="text-text-secondary">{lang === "en" ? (a.titleEn ?? a.title) : a.title}</span>
                        </Link>
                        {a.status === "repealed" ? <span className="ml-2 font-mono text-[10.5px] uppercase text-text-tertiary">{t("repealedAct")}</span> : null}
                        {a.curation === "automatic" ? <span className="ml-2 font-mono text-[10.5px] uppercase text-text-tertiary">{t("automatic")}</span> : null}
                        {a.partial ? <span className="ml-2 font-mono text-[10.5px] uppercase text-text-tertiary">{t("partialLabel")}</span> : null}
                      </td>
                    );
                  if (c === "lastDv")
                    return (
                      <td key={c} className={`${cell} whitespace-nowrap font-mono text-[12px] tabular text-text-secondary`} title={formatDv(a.lastAmended, lang)}>
                        {lang === "bg" ? `бр. ${a.lastAmended.number}/${a.lastAmended.year}` : `No. ${a.lastAmended.number}/${a.lastAmended.year}`}
                      </td>
                    );
                  if (c === "consolidation")
                    return (
                      <td key={c} className={`${cell} whitespace-nowrap font-mono text-[12px] text-text-secondary`}>
                        {t(a.consolidation)}
                      </td>
                    );
                  const v =
                    c === "references" ? a.health.references
                    : c === "median" ? a.health.labyrinth?.median
                    : c === "p90" ? a.health.labyrinth?.p90
                    : c === "signal" ? actHeadline(a).signals
                    : a.health.findings[c];
                  const findings = c === "proven" || c === "probable" || c === "signal";
                  return (
                    <td key={c} className={`${cell} text-right font-mono tabular ${findings && v === 0 ? "text-text-tertiary" : ""}`}>
                      {findings && typeof v === "number" && v > 0 ? (
                        <Link href={`/akt/${a.slug}#findings`} className="hover:underline">{v}</Link>
                      ) : (v ?? "–")}
                    </td>
                  );
                })}
              </tr>
            ))}
            {shown.length === 0 ? (
              <tr>
                <td colSpan={cols.length} className="py-6 text-center text-text-secondary">{t("noMatch")}</td>
              </tr>
            ) : null}
          </tbody>
          {shown.length > 1 ? (
            <tfoot>
              <tr className="border-t border-border font-mono tabular text-text-secondary">
                {cols.map((c) => (
                  <td key={c} className={`${cell} ${num(c) ? "text-right" : ""} ${c === "act" ? "sticky left-0 bg-background vx-eyebrow" : ""}`}>
                    {c === "act" ? t("total") : c === "references" || c === "proven" || c === "probable" || c === "signal" ? sum[c] : ""}
                  </td>
                ))}
              </tr>
            </tfoot>
          ) : null}
        </table>
      </div>
    </div>
  );
}
