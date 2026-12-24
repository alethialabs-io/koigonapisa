// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import type { LawyerQueueItem } from "@/lib/lawyer";
import type { Paged } from "@/lib/list-query";
import { EmptyState, Pagination } from "../list-ui";

/** One page of the lawyers' queue, as a hairline list (DESIGN.md „Lists“), with the pager. */
export async function LawyerQueueList({ paged, href }: { paged: Paged<LawyerQueueItem>; href: (page: number) => string }) {
  const t = await getTranslations("lawyers");
  const tk = await getTranslations("kind");
  const items = paged.rows;
  if (!items.length) return <EmptyState text={t("queueEmpty")} />;
  return (
    <>
      <ol className="mt-4 divide-y divide-border-faint border-y border-border text-[14px]">
        {items.map(({ finding: f, decision: d }) => (
          <li key={f.id}>
            <Link href={`/za-yuristi/proverka/${f.id}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-1 py-2.5 hover:bg-surface-muted">
              <span>{f.src.label}</span>
              <span className="text-text-tertiary">→</span>
              <span>{f.tgt.label}</span>
              <span className="ml-auto text-[12.5px] text-text-secondary">
                {d.status === "contested" ? <strong className="font-medium text-text-primary">{t("stageContested")} · </strong> : null}
                {d.status === "open" && d.confirm.length ? <strong className="font-medium text-text-primary">{t("stageOne")} · </strong> : null}
                {tk(f.kind)} · <span className="font-mono tabular">{(f.brokenSince?.date ?? f.asOf).slice(0, 4)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ol>
      <Pagination paged={paged} href={href} />
    </>
  );
}
