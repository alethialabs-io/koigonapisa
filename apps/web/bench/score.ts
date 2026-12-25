// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { BenchItem, Status } from "./items";

export interface Answer {
  id: string;
  condition: string;
  model: string;
  /** null when the reply had no parsable STATUS line, or the request failed. */
  status: Status | null;
  error?: string;
}

const STATUSES: Status[] = ["in_force", "repealed", "voided", "never_existed"];

/** The last „STATUS: …“ line of a reply. */
export function parseStatus(text: string): Status | null {
  const all = [...text.matchAll(/STATUS:\s*(in_force|repealed|voided|never_existed)\b/gi)];
  const last = all.at(-1)?.[1]?.toLowerCase();
  return last && (STATUSES as string[]).includes(last) ? (last as Status) : null;
}

export interface Score {
  condition: string;
  model: string;
  n: number;
  accuracy: number;
  /** Said "in force" (or another status) for a provision that never existed. */
  hallucinated: number;
  /** Called a repealed or voided provision in force. */
  staleInForce: number;
  unparsed: number;
  byClass: Record<Status, { n: number; correct: number }>;
}

export function score(items: BenchItem[], answers: Answer[]): Score[] {
  const truth = new Map(items.map((i) => [i.id, i.truth]));
  const groups = new Map<string, Answer[]>();
  for (const a of answers) groups.set(`${a.model}\u0000${a.condition}`, [...(groups.get(`${a.model}\u0000${a.condition}`) ?? []), a]);
  return [...groups.values()].map((as) => {
    const byClass = Object.fromEntries(STATUSES.map((s) => [s, { n: 0, correct: 0 }])) as Score["byClass"];
    let correct = 0;
    let hallucinated = 0;
    let staleInForce = 0;
    let unparsed = 0;
    for (const a of as) {
      const t = truth.get(a.id);
      if (!t) continue;
      byClass[t].n++;
      if (a.status === null) unparsed++;
      if (a.status === t) {
        correct++;
        byClass[t].correct++;
      }
      if (t === "never_existed" && a.status !== null && a.status !== "never_existed") hallucinated++;
      if ((t === "repealed" || t === "voided") && a.status === "in_force") staleInForce++;
    }
    return { condition: as[0]!.condition, model: as[0]!.model, n: as.length, accuracy: as.length ? correct / as.length : 0, hallucinated, staleInForce, unparsed, byClass };
  });
}

export function scoreMarkdown(scores: Score[]): string {
  const pct = (x: number) => `${(100 * x).toFixed(1)}%`;
  const rows = scores.map(
    (s) =>
      `| ${s.model} | ${s.condition} | ${s.n} | ${pct(s.accuracy)} | ${STATUSES.map((c) => `${s.byClass[c].correct}/${s.byClass[c].n}`).join(" | ")} | ${s.hallucinated} | ${s.staleInForce} | ${s.unparsed} |`,
  );
  return [
    "| model | condition | n | accuracy | in force | repealed | voided | never existed | invented called real | stale called in force | unparsed |",
    "|---|---|---|---|---|---|---|---|---|---|---|",
    ...rows,
  ].join("\n");
}
