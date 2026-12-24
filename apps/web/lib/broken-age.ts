// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";

const YEAR_MS = 365.25 * 24 * 3600 * 1000;

/**
 * How long the dead references have been dead on `asOf`: the median and the oldest, in years,
 * and how many are dead for over ten years. Counts the findings a lawyer may still overturn
 * („Вероятно“) and those confirmed; „За проверка“ is left out, as in every headline count.
 */
export function brokenAge(findings: readonly Finding[], asOf: string): { median: number; max: number; overTen: number; count: number } | null {
  const end = Date.parse(asOf);
  const years = findings
    .filter((f) => f.tier === "proven" || f.tier === "probable")
    .map((f) => f.brokenSince?.date)
    .filter((d): d is string => typeof d === "string")
    .map((d) => (end - Date.parse(d)) / YEAR_MS)
    .filter((y) => y >= 0)
    .sort((a, b) => a - b);
  if (years.length === 0) return null;
  const mid = years.length >> 1;
  const median = years.length % 2 ? years[mid]! : (years[mid - 1]! + years[mid]!) / 2;
  return { median, max: years[years.length - 1]!, overTen: years.filter((y) => y > 10).length, count: years.length };
}
