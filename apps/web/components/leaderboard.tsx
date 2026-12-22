// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { ActSummary } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { actHeadline } from "@/lib/buckets";
import { formatDv } from "@/lib/format";
import { totals, type ActCol } from "@/lib/leaderboard";
import type { Lang } from "@/lib/trust";
import { EmptyState, SortHeader } from "./list-ui";

/**
 * The act table (/aktove): one page of rows, sortable by header links, with a totals row over every
 * act the filters let through (not only this page). The act column stays put when the table scrolls
 * sideways on a phone.
 */
export async function Leaderboard({
  rows,
  matched,
  cols,
  sort,
  sortHref,
  clearHref,
  lang,
}: {
  rows: ActSummary[];
  /** Every act that matches the filters, for the totals row. */
  matched: ActSummary[];
  cols: ActCol[];
  sort: { col: ActCol; dir: 1 | -1 };
  sortHref: (col: ActCol, dir: 1 | -1) => string;
  /** Where „Изчистете филтрите“ goes when nothing matches. */
  clearHref?: string;
  lang: Lang;
}) {
  const t = await getTranslations("acts");
  const tt = await getTranslations("tier");
  const tl = await getTranslations("list");
  const sum = totals(matched);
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
  const num = (c: ActCol) => c !== "act" && c !== "lastDv" && c !== "consolidation";
  // A total over curated and automatic acts together is not the corpus figure: it says so, quietly.
  const mixed = matched.some((a) => a.curation === "automatic") && matched.some((a) => a.curation !== "automatic");

  return (
    <div className="overflow-x-auto">
      <table className="ui-table min-w-[760px]">
        <thead className="sticky top-12 z-[var(--z-sticky-head)] bg-background">
          <tr className="border-b border-border">
            {cols.map((c) => {
              const active = sort.col === c;
              const next: 1 | -1 = active ? ((-sort.dir) as 1 | -1) : c === "act" ? 1 : -1;
              return (
                <th
                  key={c}
                  scope="col"
                  aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                  className={`${num(c) ? "!text-right" : ""} ${c === "act" ? "sticky left-0 bg-background" : ""}`}
                >
                  <SortHeader label={label[c]} active={active} dir={sort.dir} href={sortHref(c, next)} numeric={num(c)} title={tl("sortBy", { col: label[c] })} />
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((a) => (
            <tr key={a.slug} className="group">
              {cols.map((c) => {
                if (c === "act")
                  return (
                    <td key={c} className="sticky left-0 bg-background group-hover:bg-surface-muted">
                      <Link href={`/akt/${a.slug}`} className="hover:underline">
                        <span className="font-medium">{a.short}</span>{" "}
                        <span className="text-text-secondary">{lang === "en" ? (a.titleEn ?? a.title) : a.title}</span>
                      </Link>
                      {a.status === "repealed" ? <span className="ui-badge ml-2">{t("repealedAct")}</span> : null}
                      {a.curation === "automatic" ? <span className="ui-badge ml-2">{t("automatic")}</span> : null}
                      {a.partial ? <span className="ui-badge ml-2">{t("partialLabel")}</span> : null}
                    </td>
                  );
                if (c === "lastDv")
                  return (
                    <td key={c} className="whitespace-nowrap font-mono text-[12px] tabular text-text-secondary" title={formatDv(a.lastAmended, lang)}>
                      {lang === "bg" ? `бр. ${a.lastAmended.number}/${a.lastAmended.year}` : `No. ${a.lastAmended.number}/${a.lastAmended.year}`}
                    </td>
                  );
                if (c === "consolidation")
                  return (
                    <td key={c} className="whitespace-nowrap font-mono text-[12px] text-text-secondary">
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
                  <td key={c} className={`num ${findings && v === 0 ? "zero" : ""}`}>
                    {findings && typeof v === "number" && v > 0 ? (
                      <Link href={`/akt/${a.slug}#findings`} className="hover:underline">{v}</Link>
                    ) : (v ?? "–")}
                  </td>
                );
              })}
            </tr>
          ))}
          {rows.length === 0 ? <EmptyState colSpan={cols.length} clearHref={clearHref} /> : null}
        </tbody>
        {matched.length > 1 ? (
          <tfoot>
            <tr className="border-t border-border text-text-secondary">
              {cols.map((c) => (
                <td key={c} className={`${num(c) ? "num" : ""} ${c === "act" ? "sticky left-0 bg-background t-label" : ""}`}>
                  {c === "act" ? (mixed ? t("totalMixed") : t("total")) : c === "references" || c === "proven" || c === "probable" || c === "signal" ? sum[c] : ""}
                </td>
              ))}
            </tr>
          </tfoot>
        ) : null}
      </table>
    </div>
  );
}
