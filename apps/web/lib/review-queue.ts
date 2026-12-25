// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";

/** A finding a lawyer can review: anything not yet „Потвърдено от юрист“. */
export interface QueueItem {
  finding: Finding;
  opinions: number;
}

const TIER_ORDER: Record<string, number> = { probable: 0, signal: 1 };

/**
 * The order a reviewer meets the open findings in: „Вероятно“ before „За проверка“, the
 * ones with fewest opinions first (so a first round spreads over every finding), then corpus
 * order of the act and the finding id, so the queue is the same for everyone. `act` narrows it
 * to one act, for an invitation to someone who works with that act.
 */
export function reviewQueue(
  findings: readonly Finding[],
  opinionCount: (id: string) => number,
  actOrder: readonly string[],
  act?: string,
): QueueItem[] {
  const rank = new Map(actOrder.map((s, i) => [s, i]));
  return findings
    .filter((f) => f.tier in TIER_ORDER && (!act || f.act === act))
    .map((finding) => ({ finding, opinions: opinionCount(finding.id) }))
    .sort(
      (a, b) =>
        (TIER_ORDER[a.finding.tier] ?? 9) - (TIER_ORDER[b.finding.tier] ?? 9) ||
        a.opinions - b.opinions ||
        (rank.get(a.finding.act) ?? 1e9) - (rank.get(b.finding.act) ?? 1e9) ||
        a.finding.id.localeCompare(b.finding.id),
    );
}

/** The item after `id` in the queue; the first one when `id` is not in it; none at the end. */
export function nextInQueue(queue: readonly QueueItem[], id: string): QueueItem | undefined {
  const i = queue.findIndex((q) => q.finding.id === id);
  return i < 0 ? queue[0] : queue[i + 1];
}

/** Open findings per act, in corpus order, for the act filter. */
export function queueActs(queue: readonly QueueItem[], actOrder: readonly string[]): { act: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const q of queue) counts.set(q.finding.act, (counts.get(q.finding.act) ?? 0) + 1);
  return actOrder.filter((a) => counts.has(a)).map((act) => ({ act, count: counts.get(act)! }));
}
