// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { ActSummary } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { actHeadline } from "@/lib/buckets";
import { formatDv } from "@/lib/format";
import { totals, type ActCol } from "@/lib/leaderboard";
import type { Lang } from "@/lib/trust";
import { SortHeader } from "./list-ui";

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
  lang,
}: {
  rows: ActSummary[];
  /** Every act that matches the filters, for the totals row. */
  matched: ActSummary[];
  cols: ActCol[];
  sort: { col: ActCol; dir: 1 | -1 };
  sortHref: (col: ActCol, dir: 1 | -1) => string;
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
  const cell = "px-3 py-2.5 first:pl-0 last:pr-0";

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse text-[14px]">
        <thead className="sticky top-0 z-10 bg-background">
          <tr className="border-b border-border">
            {cols.map((c) => {
              const active = sort.col === c;
              const next: 1 | -1 = active ? ((-sort.dir) as 1 | -1) : c === "act" ? 1 : -1;
              return (
                <th
                  key={c}
                  scope="col"
                  aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                  className={`${cell} whitespace-nowrap font-normal ${num(c) ? "text-right" : "text-left"} ${c === "act" ? "sticky left-0 bg-background" : ""}`}
                >
                  <SortHeader label={label[c]} active={active} dir={sort.dir} href={sortHref(c, next)} numeric={num(c)} title={tl("sortBy", { col: label[c] })} />
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((a) => (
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
          {rows.length === 0 ? (
            <tr>
              <td colSpan={cols.length} className="py-6 text-center text-text-secondary">{tl("empty")}</td>
            </tr>
          ) : null}
        </tbody>
        {matched.length > 1 ? (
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
  );
}
