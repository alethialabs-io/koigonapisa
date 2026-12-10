// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import type { ActSummary } from "@murtvi/schema";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Link } from "@/i18n/navigation";
import { formatDv } from "@/lib/format";
import type { Lang } from "@/lib/trust";

type Col = "act" | "health" | "references" | "proven" | "probable" | "signal" | "median" | "p90" | "lastDv";

const value = (a: ActSummary, c: Col): number | string => {
  switch (c) {
    case "act":
      return a.short;
    case "health":
      return a.health.score;
    case "references":
      return a.health.references;
    case "proven":
    case "probable":
    case "signal":
      return a.health.findings[c];
    case "median":
      return a.health.labyrinth?.median ?? 0;
    case "p90":
      return a.health.labyrinth?.p90 ?? 0;
    case "lastDv":
      return a.lastAmended.date;
  }
};

/** Sortable act-health leaderboard. Numerals are mono and tabular. */
export function Leaderboard({ rows, lang }: { rows: ActSummary[]; lang: Lang }) {
  const t = useTranslations("acts");
  const tt = useTranslations("tier");
  const [sort, setSort] = useState<{ col: Col; dir: 1 | -1 }>({ col: "health", dir: 1 });
  const sorted = [...rows].sort((a, b) => {
    const x = value(a, sort.col);
    const y = value(b, sort.col);
    return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
  });
  const cols: { col: Col; label: string; title?: string; num?: boolean }[] = [
    { col: "act", label: t("act") },
    { col: "health", label: t("health"), title: t("healthLabel"), num: true },
    { col: "references", label: t("references"), num: true },
    { col: "proven", label: tt("proven"), num: true },
    { col: "probable", label: tt("probable"), num: true },
    { col: "signal", label: tt("signal"), num: true },
    { col: "median", label: t("lambdaMedian"), num: true },
    { col: "p90", label: t("lambdaP90"), num: true },
    { col: "lastDv", label: t("lastDv") },
  ];
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[860px] text-[14px]">
        <caption className="sr-only">{t("caption")}</caption>
        <thead>
          <tr className="border-b border-border text-left">
            {cols.map((c) => {
              const active = sort.col === c.col;
              const Icon = active ? (sort.dir === 1 ? ArrowUp : ArrowDown) : ArrowUpDown;
              return (
                <th
                  key={c.col}
                  scope="col"
                  aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                  className={`py-2 ${c.num ? "text-right" : ""}`}
                >
                  <button
                    type="button"
                    title={c.title}
                    onClick={() => setSort((s) => ({ col: c.col, dir: s.col === c.col ? ((-s.dir) as 1 | -1) : 1 }))}
                    className={`vx-eyebrow inline-flex items-center gap-1 hover:text-text-primary ${active ? "!text-text-primary" : ""}`}
                  >
                    {c.label}
                    <Icon className="size-3" aria-hidden="true" />
                  </button>
                </th>
              );
            })}
            <th scope="col" className="vx-eyebrow py-2 text-right font-medium">{t("consolidation")}</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((a) => (
            <tr key={a.slug} className="border-b border-border-faint hover:bg-surface-muted">
              <td className="py-2.5 pr-4">
                <Link href={`/akt/${a.slug}`} className="hover:underline">
                  <span className="font-medium">{a.short}</span>{" "}
                  <span className="text-text-secondary">{lang === "en" ? (a.titleEn ?? a.title) : a.title}</span>
                </Link>
                {a.status === "repealed" ? <span className="ml-2 font-mono text-[10.5px] uppercase text-text-tertiary">{t("repealedAct")}</span> : null}
              </td>
              <td className="py-2.5 text-right font-mono tabular font-medium">{a.health.score}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.references}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.findings.proven}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.findings.probable}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.findings.signal}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.labyrinth?.median ?? "–"}</td>
              <td className="py-2.5 text-right font-mono tabular">{a.health.labyrinth?.p90 ?? "–"}</td>
              <td className="py-2.5 pl-4 font-mono text-[12px] tabular text-text-secondary">{formatDv(a.lastAmended, lang)}</td>
              <td className="py-2.5 text-right font-mono text-[12px] text-text-secondary">{t(a.consolidation)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
