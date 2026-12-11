// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";

/** Every page says plainly what this site is not (#99). Not dismissable: it is a notice. */
export async function OfficialNotice() {
  const t = await getTranslations("meta");
  return (
    <div role="note" className="border-b border-border bg-surface-sunken print:border-0">
      <p className="vx-wrap py-1.5 text-center text-[12px] leading-snug text-text-secondary">
        {t("notOfficial")}{" "}
        <a href="https://dv.parliament.bg" className="mc-link whitespace-nowrap" rel="noopener">
          {t("notOfficialSource")}
        </a>
        .
      </p>
    </div>
  );
}
