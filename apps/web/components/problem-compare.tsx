// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { DayLink } from "@/components/day";
import { formatDate, formatDv } from "@/lib/format";
import type { ProblemView } from "@/lib/problem";
import type { Lang } from "@/lib/trust";

/** A long provision text, cut to a few lines; the whole text is one click away on its page. */
const CLAMP = "line-clamp-4";

/**
 * The problem in its words (docs/DESIGN.md „Problem page“): the citing text with the words that
 * point nowhere marked, beside what they point to and, after a renumbering, where the text the
 * legislator meant sits now. Server-rendered for the finding's day.
 */
export async function ProblemCompare({ view, lang, actShort }: { view: ProblemView; lang: Lang; actShort: (label: string) => string }) {
  const t = await getTranslations("finding");
  const { citing, target, intended } = view;
  const ex = citing.excerpt;
  const stateLine = (() => {
    const since = target.since ? formatDate(target.since, lang) : "";
    const dv = target.cause?.dv ? ` (${formatDv(target.cause.dv, lang)})` : "";
    switch (target.state) {
      case "never":
        return t("targetNever");
      case "repealed":
        return t("targetRepealed", { date: since }) + dv;
      case "voided":
        return t("targetVoided", { date: since }) + dv;
      case "pending":
        return t("targetPending", { date: since });
      default:
        return intended ? t("targetOther") : t("targetLive");
    }
  })();
  return (
    <div className={`mt-4 grid gap-px overflow-hidden rounded-lg border border-border bg-border ${intended ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
      <section aria-labelledby="pc-citing" className="bg-surface p-4">
        <h2 id="pc-citing" className="t-meta text-text-tertiary">{t("textTitle")}</h2>
        <p className="mt-1 t-label font-medium">
          <DayLink href={citing.href} className="mc-link">{actShort(citing.label)}</DayLink>
        </p>
        {ex ? (
          <p className="mt-2 t-copy">
            {ex.before}
            {ex.match ? (
              <mark className="bg-surface-sunken px-0.5 font-medium text-text-primary underline decoration-dashed underline-offset-4">{ex.match}</mark>
            ) : null}
            {ex.after}
          </p>
        ) : (
          <p className="mt-2 t-label text-text-secondary">{t("noText")}</p>
        )}
      </section>
      <section aria-labelledby="pc-target" className="bg-surface p-4">
        <h2 id="pc-target" className="t-meta text-text-tertiary">{t("pointsTo")}</h2>
        <p className="mt-1 t-label font-medium">
          {target.href && target.state !== "never" ? <DayLink href={target.href} className="mc-link">{actShort(target.label)}</DayLink> : actShort(target.label)}
        </p>
        <p className="mt-2 t-label text-text-secondary">{stateLine}</p>
        {target.text && target.state !== "never" ? <p className={`mt-1 t-copy text-text-secondary ${CLAMP}`}>{target.text}</p> : null}
        {target.state === "never" && target.href ? (
          <p className="mt-1 t-label">
            <DayLink href={target.href} className="mc-link">{t("nearest")}</DayLink>
          </p>
        ) : null}
      </section>
      {intended ? (
        <section aria-labelledby="pc-intended" className="bg-surface p-4">
          <h2 id="pc-intended" className="t-meta text-text-tertiary">{t("shouldPoint")}</h2>
          <p className="mt-1 t-label font-medium">
            <DayLink href={intended.href} className="mc-link">{actShort(intended.label)}</DayLink>
          </p>
          <p className="mt-2 t-label text-text-secondary">{t("intendedLine")}</p>
          {intended.text ? <p className={`mt-1 t-copy text-text-secondary ${CLAMP}`}>{intended.text}</p> : null}
        </section>
      ) : null}
    </div>
  );
}
