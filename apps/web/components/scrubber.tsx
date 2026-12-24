// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { ChevronLeft, ChevronRight, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { formatDate, formatDv } from "@/lib/format";
import { stepStop, stopIndexAt, type Stop } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { useDay } from "./day";
import { yearTicks } from "@/lib/year-ticks";

export interface ScrubberLabels {
  label: string;
  prev: string;
  next: string;
  today: string;
  hint: string;
  asOf: string;
  noIssue: string;
  inForce: string; // contains {date}
  open: string;
  close: string;
}

function isTyping(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false;
  if (el.isContentEditable) return true;
  const tag = el.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  return tag === "INPUT" && (el as HTMLInputElement).type !== "range";
}

/**
 * Bottom-docked time-travel scrubber over ДВ issues. Snaps to `stops`; ←/→ step one issue,
 * Shift+←/→ one year. Writes `?den=` without a server round trip.
 */
export function Scrubber({ stops, lang, labels }: { stops: Stop[]; lang: Lang; labels: ScrubberLabels }) {
  const { day, asOf, setDay } = useDay();
  const idx = stopIndexAt(stops, day);
  const current = stops[idx];
  const dayRef = useRef(day);
  useEffect(() => {
    dayRef.current = day;
  }, [day]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      if (e.altKey || e.metaKey || e.ctrlKey || isTyping(e.target)) return;
      if (e.target instanceof HTMLInputElement && e.target.type === "range") return; // handled below
      e.preventDefault();
      setDay(stepStop(stops, dayRef.current, e.key === "ArrowRight" ? 1 : -1, e.shiftKey).day);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [stops, setDay]);

  const onRangeKey = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    setDay(stepStop(stops, day, e.key === "ArrowRight" ? 1 : -1, e.shiftKey).day);
  };

  const describe = (s: Stop | undefined) => {
    if (!s) return "";
    const head = s.dv ? formatDv(s.dv, lang) : labels.noIssue;
    return `${head} · ${labels.inForce.replace("{date}", formatDate(s.day, lang))}`;
  };

  const years = yearTicks(stops.map((s) => s.day));
  // On a phone the track is a quarter as wide: only labels four times as far apart show.
  const coarse = new Set(yearTicks(stops.map((s) => s.day), 0.2).map((t) => t.i));

  const [open, setOpen] = useState(false);
  const prevBtn = (
    <button
      type="button"
      onClick={() => setDay(stepStop(stops, day, -1).day)}
      aria-label={labels.prev}
      title={labels.prev}
      className="flex size-8 flex-none items-center justify-center rounded-sm border border-border hover:bg-surface-muted"
    >
      <ChevronLeft className="size-4" aria-hidden="true" />
    </button>
  );
  const nextBtn = (
    <button
      type="button"
      onClick={() => setDay(stepStop(stops, day, 1).day)}
      aria-label={labels.next}
      title={labels.next}
      className="flex size-8 flex-none items-center justify-center rounded-sm border border-border hover:bg-surface-muted"
    >
      <ChevronRight className="size-4" aria-hidden="true" />
    </button>
  );
  return (
    <>
      <div aria-hidden="true" className={open ? "h-28" : "h-14"} />
      <section
        aria-label={labels.label}
        className="fixed inset-x-0 bottom-0 z-[var(--z-sticky-bar)] border-t border-border bg-[color-mix(in_oklch,var(--background)_92%,transparent)] backdrop-blur-[10px]"
      >
        <div className="vx-wrap flex flex-col gap-2 py-2.5">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {open ? null : prevBtn}
            <p className="text-[13px] tabular text-text-primary" aria-live="polite">
              <span className="font-medium">{formatDate(day, lang)}</span>
              <span className="text-text-tertiary"> · {day === asOf ? labels.asOf : describe(current)}</span>
            </p>
            {open ? null : nextBtn}
            <span className="ml-auto flex items-center gap-2">
              {day !== asOf ? (
                <button
                  type="button"
                  onClick={() => setDay(asOf)}
                  className="flex h-8 flex-none items-center gap-1.5 rounded-sm border border-border px-2.5 text-[12.5px] hover:bg-surface-muted"
                >
                  <RotateCcw className="size-3.5" aria-hidden="true" />
                  {labels.today}
                </button>
              ) : null}
              <button
                type="button"
                aria-expanded={open}
                onClick={() => setOpen((o) => !o)}
                className="flex h-8 flex-none items-center rounded-sm border border-border px-2.5 text-[12.5px] hover:bg-surface-muted"
              >
                {open ? labels.close : labels.open}
              </button>
            </span>
          </div>
          {open ? (
            <div className="flex items-center gap-2">
              {prevBtn}
              <div className="relative flex-1">
                <input
                  type="range"
                  min={0}
                  max={Math.max(0, stops.length - 1)}
                  step={1}
                  value={idx}
                  onChange={(e) => setDay(stops[Number(e.target.value)]!.day)}
                  onKeyDown={onRangeKey}
                  aria-label={labels.label}
                  aria-valuetext={`${formatDate(day, lang)} · ${describe(current)}`}
                  className="h-6 w-full cursor-pointer accent-[var(--ink)]"
                />
                <div aria-hidden="true" className="pointer-events-none relative mx-[8px] h-4">
                  {years.map(({ i, y }) => (
                    <span
                      key={`${y}-${i}`}
                      className={`absolute top-0 -translate-x-1/2 font-mono text-[10px] text-text-tertiary${coarse.has(i) ? "" : " hidden sm:block"}`}
                      style={{ left: `${stops.length > 1 ? (i / (stops.length - 1)) * 100 : 0}%` }}
                    >
                      {y}
                    </span>
                  ))}
                </div>
              </div>
              {nextBtn}
            </div>
          ) : null}
        </div>
      </section>
    </>
  );
}

