// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";

const RANK: Record<Finding["tier"], number> = { proven: 0, probable: 0, signal: 1 };

/**
 * The home page's „Последни неработещи препратки“: the newest breaks, „Потвърдено от юрист“ and
 * „Вероятно“ before „За проверка“, at most `perAct` from one act so one law's run of signals does
 * not fill the list. Pure; ties go by id so the list is stable.
 */
export function pickLatest(findings: Finding[], limit = 6, perAct = 2): Finding[] {
  const sorted = findings
    .filter((f) => f.brokenSince)
    .sort((a, b) => RANK[a.tier] - RANK[b.tier] || b.brokenSince!.date.localeCompare(a.brokenSince!.date) || a.id.localeCompare(b.id));
  const per = new Map<string, number>();
  const out: Finding[] = [];
  for (const f of sorted) {
    const n = per.get(f.act) ?? 0;
    if (n >= perAct) continue;
    per.set(f.act, n + 1);
    out.push(f);
    if (out.length >= limit) break;
  }
  return out;
}
