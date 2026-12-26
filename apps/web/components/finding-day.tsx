// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import type { Finding, Reference, Unit } from "@murtvi/schema";
import { useTranslations } from "next-intl";
import { formatDate } from "@/lib/format";
import { findingActiveAt } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { useDay } from "./day";
import { StateMark } from "./marks";

/** Whether the finding applies on the scrubbed day. */
export function FindingDayNote({ finding, reference, target, lang }: { finding: Finding; reference?: Reference; target?: Pick<Unit, "versions">; lang: Lang }) {
  const { day, asOf } = useDay();
  const t = useTranslations("finding");
  // on the data's day the page itself says it; only another chosen day needs the line
  if (!day || day === asOf) return <p aria-live="polite" className="sr-only" />;
  const active = findingActiveAt(finding, reference, target, day);
  return (
    <p className="mt-3 flex items-center gap-3 text-[13.5px]" aria-live="polite">
      <StateMark state={active ? (finding.tier === "signal" ? "signal" : "defect") : "ok"} label="" />
      <span>{active ? t("activeOnDay", { date: formatDate(day, lang) }) : t("inactiveOnDay", { date: formatDate(day, lang) })}</span>
    </p>
  );
}
