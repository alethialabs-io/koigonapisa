// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { Search } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { NavLinks } from "./nav-links";

/**
 * The primary navigation (docs/DESIGN.md „Header and navigation“): six places, the current one
 * marked; on a desktop „Търсене“ is a field that searches the texts of the laws (/tarsene).
 */
const NAV = [
  { href: "/aktove", key: "acts", also: ["/akt", "/komisii", "/pokritie", "/nahodka"] },
  { href: "/proveri", key: "check", also: [] },
  { href: "/tarsene", key: "search", also: [], field: true },
  { href: "/metodologia", key: "method", also: [] },
  { href: "/danni", key: "data", also: [] },
  { href: "/za-proekta", key: "about", also: [] },
] as const;

export async function SiteHeader() {
  const t = await getTranslations("nav");
  const m = await getTranslations("meta");
  const items = NAV.map((n) => ({ href: n.href, label: t(n.key), also: [...n.also], field: "field" in n }));
  return (
    <header className="sticky top-0 print:hidden z-[var(--z-header)] border-b border-border bg-[color-mix(in_oklch,var(--background)_88%,transparent)] backdrop-blur-[8px]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:bg-background focus:px-3 focus:py-1">
        {t("skip")}
      </a>
      <div className="vx-wrap flex h-14 items-center gap-6">
        <Link href="/" className="flex-none text-[16px] font-semibold tracking-[-0.02em] text-text-primary">
          {m("title")}
        </Link>
        <nav aria-label={t("label")} className="ml-auto hidden items-center gap-5 md:flex">
          <NavLinks items={items.filter((i) => !i.field)} className="text-[13px]" />
          <form action="/tarsene" method="get" role="search" className="relative">
            <label>
              <span className="sr-only">{t("searchField")}</span>
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-text-tertiary" aria-hidden="true" />
              <input
                type="search"
                name="q"
                maxLength={200}
                placeholder={t("searchField")}
                className="h-8 w-52 rounded-md border border-border bg-surface pl-8 pr-2 text-[13px] text-text-primary placeholder:text-text-tertiary focus:border-text-secondary focus:outline-none lg:w-60"
              />
            </label>
          </form>
        </nav>
      </div>
      <nav aria-label={t("label")} className="vx-wrap flex flex-wrap gap-x-4 gap-y-1 pb-2 md:hidden">
        <NavLinks items={items} className="whitespace-nowrap text-[13px]" />
      </nav>
    </header>
  );
}
