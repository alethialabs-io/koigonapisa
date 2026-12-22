// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";

/** „Проверка“ has two tools, one tab each (docs/DESIGN.md „Tabs“); each keeps its URL. */
export async function CheckTabs({ current }: { current: "/proveri" | "/proveri/np" }) {
  const t = await getTranslations("check");
  return (
    <nav aria-label={t("tools")} className="ui-tabs mt-2 print:hidden">
      {(
        [
          ["/proveri", t("tabCitation")],
          ["/proveri/np", t("tabDecree")],
        ] as const
      ).map(([href, label]) => (
        <Link key={href} href={href} aria-current={href === current ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
