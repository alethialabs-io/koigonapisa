// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Anchor, Cause, Finding, Unit } from "@murtvi/schema";
import { childUnits, findReference, getAct } from "./data";
import { causeLabel, formatDate, formatDv } from "./format";
import { nearestUnit, versionAt } from "./lawyer";
import { dvIssueUrl } from "./legal/check";
import { plainFinding } from "./plain";

/** The ДВ archive, for an issue whose page id we don't hold. */
export const DV_HOME = "https://dv.parliament.bg/DVWeb/broeveList.faces";

export interface HistoryRow {
  from: string;
  to?: string;
  status: Unit["versions"][number]["status"];
  cause: string;
  dv?: { label: string; url: string };
  by?: string;
}

/** Everything a lawyer needs to judge a finding, on one page (docs/REVIEW-LAWYERS.md §1). */
export interface Dossier {
  finding: Finding;
  /** The finding in plain Bulgarian; the question is „Вярно ли е това към {date}?“. */
  claim: string;
  date: string;
  citing: { label: string; quote?: string; text?: string };
  target: { label: string; exact: boolean; rows: HistoryRow[] };
  kernel?: { theorem: string; statement: string };
  anchors: Anchor[];
}

function row(v: Unit["versions"][number]): HistoryRow {
  const c: Cause = v.cause;
  const url = c.dv ? (dvIssueUrl(c.dv) ?? DV_HOME) : undefined;
  return {
    from: formatDate(v.span.from, "bg"),
    ...(v.span.to ? { to: formatDate(v.span.to, "bg") } : {}),
    status: v.status,
    cause: causeLabel(c.type, "bg") + (c.ruling ? ` (${c.ruling})` : ""),
    ...(c.dv && url ? { dv: { label: formatDv(c.dv, "bg"), url } } : {}),
    ...(c.by ? { by: c.by.label } : {}),
  };
}

/** The citing provision's text on the day: its own, or its parts' when it has none of its own. */
function citingText(act: string, slug: string, day: string): string | undefined {
  const a = getAct(act);
  const unit = a?.units.find((u) => u.slug === slug);
  if (!a || !unit) return undefined;
  const own = versionAt(unit.versions, day)?.text;
  if (own) return own;
  const parts = childUnits(a, slug)
    .map((c) => {
      const t = versionAt(c.versions, day)?.text;
      return t ? `${c.label}. ${t}` : undefined;
    })
    .filter(Boolean);
  return parts.length ? parts.join("\n") : undefined;
}

export function buildDossier(f: Finding): Dossier {
  const ref = findReference(f.reference);
  const tgtAct = getAct(f.tgt.act);
  const units = new Map((tgtAct?.units ?? []).map((u) => [u.slug, u]));
  const unit = nearestUnit(units, f.tgt.slug);
  const kernel = f.proof
    ? { theorem: f.proof.theorem, statement: f.proof.statement }
    : ref?.kernel?.theorem
      ? { theorem: `${ref.kernel.theorem} [${ref.kernel.index ?? 0}]`, statement: ref.kernel.verdict ?? "" }
      : undefined;
  return {
    finding: f,
    claim: plainFinding(f, "bg").what,
    date: formatDate(f.asOf, "bg"),
    citing: { label: f.src.label, ...(ref?.quote ? { quote: ref.quote } : {}), text: citingText(f.src.act, f.src.slug, f.asOf) },
    target: {
      label: unit?.label ?? f.tgt.label,
      exact: unit?.slug === f.tgt.slug,
      rows: (unit?.versions ?? []).map(row),
    },
    ...(kernel ? { kernel } : {}),
    anchors: f.anchors,
  };
}
