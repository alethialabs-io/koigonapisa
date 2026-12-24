// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Year labels under the scrubber: the first stop of each year, thinned so that no two labels
 * sit closer than `minGap` of the track (early years have few ДВ stops and crowd together).
 * The latest year always shows.
 */
export function yearTicks(days: string[], minGap = 0.05): { i: number; y: string }[] {
  const n = Math.max(days.length - 1, 1);
  const firsts = days.map((d, i) => ({ i, y: d.slice(0, 4) })).filter((x, k, arr) => k === 0 || arr[k - 1]!.y !== x.y);
  const out: { i: number; y: string }[] = [];
  for (const t of firsts) {
    const last = out[out.length - 1];
    if (!last || (t.i - last.i) / n >= minGap) out.push(t);
    else if (t === firsts[firsts.length - 1]) out[out.length - 1] = t;
  }
  return out;
}
