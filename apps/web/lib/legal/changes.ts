// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Какво промени бр. N“ (#44): every provision one ДВ issue changed in an act, with the text
 * before and after and a word-level diff. A version belongs to the issue when its cause names
 * that issue; "before" is the version in force just before the first of them.
 */

import type { Act, DvIssue, Unit, Version } from "@murtvi/schema";
import { wordDiff, type DiffRun } from "./diff";

export type ChangeKind = "inserted" | "amended" | "repealed" | "voided" | "other";

export interface UnitChange {
  unit: Pick<Unit, "slug" | "label" | "path">;
  kind: ChangeKind;
  /** First day the new text applies. */
  from: string;
  before?: string;
  after?: string;
  diff: DiffRun[];
  /** The amending provision, e.g. „§ 6 от ЗИД на ЗМед (ДВ, бр. 11 от 2023 г.)“. */
  by?: string;
}

export interface IssueChanges {
  dv: DvIssue;
  change?: string;
  changes: UnitChange[];
}

export const issueKey = (dv: Pick<DvIssue, "year" | "number">) => `${dv.year}-${dv.number}`;

export function parseIssueKey(key: string): { year: number; number: number } | null {
  const m = /^(\d{4})-(\d{1,3})$/.exec(key);
  return m ? { year: Number(m[1]), number: Number(m[2]) } : null;
}

const fromIssue = (v: Version, dv: Pick<DvIssue, "year" | "number">) => v.cause.dv?.year === dv.year && v.cause.dv.number === dv.number;

function kindOf(v: Version, before: Version | undefined): ChangeKind {
  if (v.status === "repealed") return "repealed";
  if (v.status === "voided") return "voided";
  if (!before || before.status === "repealed" || !before.text) return "inserted";
  return v.text !== undefined ? "amended" : "other";
}

/** What `dv` changed in `act`, in document order; null when the act has no such issue. */
export function changesInIssue(act: Act, dv: { year: number; number: number }): IssueChanges | null {
  const entry = act.timeline.find((e) => e.dv.year === dv.year && e.dv.number === dv.number);
  const changes: UnitChange[] = [];
  for (const u of act.units) {
    if (u.path.length === 0) continue;
    const versions = [...u.versions].sort((x, y) => x.span.from.localeCompare(y.span.from));
    const mine = versions.filter((v) => fromIssue(v, dv));
    if (mine.length === 0) continue;
    const first = mine[0]!;
    const before = [...versions].reverse().find((v) => v.span.from < first.span.from && !fromIssue(v, dv));
    // A change that starts "pending" shows the text that later applies.
    const v = mine.find((x) => x.status !== "pending") ?? first;
    const kind = kindOf(v, before);
    const beforeText = before?.status === "repealed" ? undefined : before?.text;
    const afterText = v.status === "live" || v.status === "pending" ? v.text : undefined;
    // A heading-only container (an article whose text is in its paragraphs) changes through them.
    if (!beforeText && !afterText && (v.status === "live" || v.status === "pending")) continue;
    changes.push({
      unit: { slug: u.slug, label: u.label, path: u.path },
      kind,
      from: v.span.from,
      ...(beforeText ? { before: beforeText } : {}),
      ...(afterText ? { after: afterText } : {}),
      diff: wordDiff(beforeText ?? "", afterText ?? ""),
      ...(v.cause.by?.label ? { by: v.cause.by.label } : {}),
    });
  }
  const issue = entry?.dv ?? findDv(act, dv);
  return issue ? { dv: issue, ...(entry?.change ? { change: entry.change } : {}), changes } : null;
}

function findDv(act: Act, dv: { year: number; number: number }): DvIssue | undefined {
  for (const u of act.units) for (const v of u.versions) if (v.cause.dv && fromIssue(v, dv)) return v.cause.dv;
  return undefined;
}

/** Number of provisions each issue of the act changed, newest first. */
export function issueCounts(act: Act): { dv: DvIssue; change: string; count: number }[] {
  return [...act.timeline].reverse().map((e) => ({ dv: e.dv, change: e.change, count: changesInIssue(act, e.dv)?.changes.length ?? 0 }));
}
