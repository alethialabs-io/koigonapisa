// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";

/** Persistent banner whenever Index.demo is true. Not dismissible: the data is fictional. */
export async function DemoBanner() {
  const t = await getTranslations("demo");
  return (
    <div role="note" className="border-b border-border-strong bg-surface-sunken" data-demo-banner>
      <div className="vx-wrap flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
        <span className="mc-dot mc-dot--signal" aria-hidden="true" />
        <strong className="font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-text-primary">{t("banner")}</strong>
        <span className="text-[13px] text-text-secondary">{t("detail")}</span>
      </div>
    </div>
  );
}
