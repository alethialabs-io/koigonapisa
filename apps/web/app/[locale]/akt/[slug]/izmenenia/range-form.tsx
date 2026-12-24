// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

const input =
  "ui-input mt-1 block font-mono text-[13px] tabular";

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
      <button type="submit" className="ui-btn">
        {t("compare")}
      </button>
    </form>
  );
}
