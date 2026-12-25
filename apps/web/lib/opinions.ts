// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import raw from "../../../data/reviews/opinions.json";
import type { Answer, Role, Verdict } from "./review";

/**
 * One opinion from the open review form, as given: a public GitHub issue read by
 * scripts/collect-reviews.py into data/reviews/opinions.json. Never read from GitHub at request
 * time. Opinions are not blind and do not change a finding's tier (review/README.md §7).
 */
export interface Opinion {
  issue: number;
  url: string;
  date: string;
  verdict: Verdict;
  reading: Answer;
  facts: Answer;
  role: Role;
  conflict: boolean;
}

export interface FindingOpinions {
  counts: Record<Verdict, number>;
  opinions: Opinion[];
}

const ALL = (raw as { findings: Record<string, Opinion[]> }).findings;

export function summarise(opinions: Opinion[]): FindingOpinions {
  const counts: Record<Verdict, number> = { confirm: 0, dispute: 0, unclear: 0 };
  for (const o of opinions) counts[o.verdict] += 1;
  return { counts, opinions: [...opinions].sort((a, b) => a.issue - b.issue) };
}

/** The opinions given on one finding; empty when there are none. */
export function opinionsFor(findingId: string, all: Record<string, Opinion[]> = ALL): FindingOpinions {
  return summarise(all[findingId] ?? []);
}
