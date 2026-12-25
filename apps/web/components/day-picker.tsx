// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { ChevronLeft, ChevronRight, RotateCcw } from "lucide-react";
import { useTranslations } from "next-intl";
import { formatDv } from "@/lib/format";
import { stepStop, stopIndexAt, type Stop } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { useDay } from "./day";

/**
 * The time machine as a first-class control (#146, docs/DESIGN.md „Time machine“): under an act's
 * or a provision's title, a date field, the previous and next ДВ issue, and back to the data date.
 * It writes `?den=` like the bar at the bottom, so both move together.
 */
export function DayPicker({ stops, lang }: { stops: Stop[]; lang: Lang }) {
  const t = useTranslations("act");
  const ts = useTranslations("scrubber");
  const { day, asOf, setDay } = useDay();
  const current = stops.length ? stops[stopIndexAt(stops, day)] : undefined;
  const first = stops[0]?.day;
  const btn = "ui-btn w-8 px-0 disabled:opacity-40";
  const pick = (v: string) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) return;
    setDay(v > asOf ? asOf : first && v < first ? first : v);
  };
  return (
    <div role="group" aria-label={ts("label")} className="flex flex-wrap items-center gap-2 text-[13px] print:hidden">
      <label className="ui-btn gap-2 pr-1.5 font-normal focus-within:border-text-secondary">
        <span className="text-text-secondary">{t("dayLabel")}</span>
        <input
          type="date"
          value={day}
          min={first}
          max={asOf}
          onChange={(e) => pick(e.target.value)}
          className="h-full bg-transparent font-mono text-[13px] tabular text-text-primary focus:outline-none"
        />
      </label>
      {stops.length ? (
        <>
          <button type="button" className={btn} onClick={() => setDay(stepStop(stops, day, -1).day)} disabled={day <= stops[0]!.day} aria-label={ts("prev")} title={ts("prev")}>
            <ChevronLeft className="size-4" aria-hidden="true" />
          </button>
          <button type="button" className={btn} onClick={() => setDay(stepStop(stops, day, 1).day)} disabled={day >= asOf} aria-label={ts("next")} title={ts("next")}>
            <ChevronRight className="size-4" aria-hidden="true" />
          </button>
        </>
      ) : null}
      {day !== asOf ? (
        <button type="button" onClick={() => setDay(asOf)} className="ui-btn">
          <RotateCcw className="size-3.5" aria-hidden="true" />
          {t("dayToday")}
        </button>
      ) : null}
      <span className="t-meta text-text-tertiary" aria-live="polite">
        {day === asOf ? t("dayNow") : current?.dv ? t("dayIssue", { issue: formatDv(current.dv, lang) }) : ""}
      </span>
    </div>
  );
}
