// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Kernel-checked timelines (`data/export/timelines/<act>.json`, written by `murtvi certify`).
 *
 * For every unit, a Lean theorem fixes the table of verdicts at day 0 and at every breakpoint,
 * and `Murtvi.timeline_at` proves that the entry with the latest day not after `d` *is* the
 * verdict on day `d`. Looking a day up here therefore reads a kernel-checked fact.
 */

import type { CheckVerdict } from "./check";

export interface KernelTimelineUnit {
  unit: string;
  theorem: string;
  /** [ISO day, verdict] where verdict is "ok", "inactive", "outOfScope" or "defect:<kind>". */
  timeline: [string, string][];
}

export interface KernelTimelineFile {
  act: string;
  lean: string;
  checked: string;
  lemma: string;
  units: KernelTimelineUnit[];
}

const KIND: Record<string, CheckVerdict> = {
  ok: "ok",
  "defect:actRepealed": "act-repealed",
  "defect:dangling": "dangling",
  "defect:repealed": "repealed",
  "defect:voided": "ks-voided",
  "defect:pending": "pending",
  "defect:absent": "absent",
  "defect:ambiguous": "ambiguous",
};

/** The kernel verdict on `day`: the last entry whose day is not after it (`Timeline.at`). */
export function kernelVerdictAt(u: KernelTimelineUnit, day: string): CheckVerdict | undefined {
  let best: [string, string] | undefined;
  for (const e of u.timeline) if (e[0] <= day && (!best || e[0] >= best[0])) best = e;
  return best ? KIND[best[1]] : undefined;
}

export interface KernelIndex {
  file: KernelTimelineFile;
  bySlug: Map<string, KernelTimelineUnit>;
}

export function indexTimeline(file: KernelTimelineFile): KernelIndex {
  return { file, bySlug: new Map(file.units.map((u) => [u.unit, u])) };
}
