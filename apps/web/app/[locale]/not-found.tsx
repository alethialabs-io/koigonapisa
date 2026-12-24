// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";

export default async function NotFound() {
  const t = await getTranslations("pages.notFound");
  const nav = await getTranslations("nav");
  return (
    <div className="vx-wrap pt-6 pb-24">
      <h1 className="t-title">
        {t("title")} <span className="font-mono text-[13px] font-normal text-text-tertiary">404</span>
      </h1>
      <p className="mt-1 max-w-prose t-label text-text-secondary">{t("text")}</p>
      <form action="/tarsene" method="get" role="search" className="mt-4 flex max-w-xl gap-2">
        <label className="flex-1">
          <span className="sr-only">{nav("search")}</span>
          <input type="search" name="q" maxLength={200} placeholder={nav("search")} className="ui-input w-full" />
        </label>
        <button type="submit" className="ui-btn ui-btn--primary">{nav("search")}</button>
      </form>
      <p className="mt-4 flex gap-4 t-label">
        <Link href="/" className="mc-link">{nav("home")}</Link>
        <Link href="/aktove" className="mc-link">{nav("acts")}</Link>
      </p>
    </div>
  );
}
