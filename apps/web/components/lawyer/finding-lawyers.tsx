// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";

const BUTTON =
  "vx-clamp inline-flex h-10 items-center border border-border-strong px-5 text-[14px] font-medium hover:bg-surface-muted";

/**
 * „Проверете като юрист“ for a finding page, and the lawyers' count once there is one (from the
 * export's `lawyers`). Slots into any finding layout.
 */
export async function FindingLawyers({ f }: { f: Pick<Finding, "id" | "lawyers" | "tier"> }) {
  const t = await getTranslations("lawyers");
  const l = f.lawyers;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      {f.tier !== "proven" ? (
        <Link href={`/za-yuristi/proverka/${f.id}`} className={BUTTON}>
          {t("action")}
        </Link>
      ) : null}
      {l ? (
        <p className="text-[13px] text-text-secondary">
          {t("findingLine", { confirm: l.confirm, dispute: l.dispute })}
          {l.names?.length ? ` ${t("findingNames", { names: l.names.join(", ") })}` : null}
        </p>
      ) : null}
    </div>
  );
}
