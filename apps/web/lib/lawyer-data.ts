// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import registryRaw from "../../../data/reviews/lawyers.json";
import verdictsRaw from "../../../data/reviews/lawyer-verdicts.json";
import { automaticActs, getAllFindings, getGraph } from "./data";
import { citedByAct, countable, decide, lawyerQueue, type Decision, type LawyerQueueItem, type StoredLawyer, type StoredVerdict } from "./lawyer";

/**
 * The lawyers' verdicts and the checked lawyers, as scripts/collect-reviews.py last wrote them
 * (data/reviews, public, pseudonymous). Read at build time, never from GitHub per request: a new
 * verdict shows after the daily collection and the next deploy. The export applies the same
 * rule to the tiers (docs/REVIEW-LAWYERS.md).
 */
export const REGISTRY = (registryRaw as { lawyers: Record<string, StoredLawyer> }).lawyers;
const VERDICTS = (verdictsRaw as { verdicts: StoredVerdict[] }).verdicts;

const byFinding = new Map<string, StoredVerdict[]>();
for (const v of VERDICTS) {
  const list = byFinding.get(v.finding) ?? [];
  list.push(v);
  byFinding.set(v.finding, list);
}

/** Every verdict given on a finding, verified or not (for the third lawyer to read). */
export function verdictsFor(findingId: string): StoredVerdict[] {
  return byFinding.get(findingId) ?? [];
}

/** The finding's status from the verified lawyers' verdicts. */
export function decisionFor(findingId: string, registry: Record<string, StoredLawyer> = REGISTRY): Decision {
  return decide(countable(verdictsFor(findingId), registry));
}

/** How many lawyers are checked, and how many of them agreed to be named, with the names. */
export function acknowledged(registry: Record<string, StoredLawyer> = REGISTRY): { count: number; names: string[] } {
  const live = Object.values(registry).filter((r) => !r.revoked);
  return { count: live.length, names: live.flatMap((r) => (r.name ? [r.name] : [])).sort((a, b) => a.localeCompare(b, "bg")) };
}

/** The lawyers' queue now (lib/lawyer.ts lawyerQueue): curated, oldest and most-cited first. */
export function queue(): LawyerQueueItem[] {
  return lawyerQueue(getAllFindings(), (id) => decisionFor(id), {
    automatic: automaticActs(),
    citedBy: citedByAct(getGraph().nodes),
  });
}
