// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";

export default async function NotFound() {
  const t = await getTranslations("pages.notFound");
  const nav = await getTranslations("nav");
  return (
    <div className="vx-wrap py-24">
      <p className="vx-eyebrow">404</p>
      <h1 className="mt-2 text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-prose text-text-secondary">{t("text")}</p>
      <p className="mt-6">
        <Link href="/" className="mc-link">{nav("home")}</Link>
      </p>
    </div>
  );
}
