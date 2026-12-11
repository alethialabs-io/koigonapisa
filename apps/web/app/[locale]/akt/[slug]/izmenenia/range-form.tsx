// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

const input =
  "vx-clamp mt-1 block h-10 border border-input bg-background px-3 font-mono text-[13px] tabular outline-none focus-visible:border-text-primary";

/** Two dates to compare; a plain GET form, so it works without JavaScript. */
export async function RangeForm({ lang, slug, from, to }: { lang: Lang; slug: string; from?: string; to?: string }) {
  const t = await getTranslations("changes");
  return (
    <form method="get" action={localePath(lang, `/akt/${slug}/izmenenia/mezhdu`)} className="mt-6 flex flex-wrap items-end gap-3 print:hidden">
      <label>
        <span className="vx-eyebrow">{t("fromLabel")}</span>
        <input type="date" name="ot" defaultValue={from} required className={input} />
      </label>
      <label>
        <span className="vx-eyebrow">{t("toLabel")}</span>
        <input type="date" name="do" defaultValue={to} required className={input} />
      </label>
      <button type="submit" className="vx-clamp inline-flex h-10 items-center border border-input px-4 text-[13px] font-medium hover:bg-surface-muted">
        {t("compare")}
      </button>
    </form>
  );
}
