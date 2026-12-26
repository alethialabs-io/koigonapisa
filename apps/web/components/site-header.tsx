// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { places } from "@/lib/nav";
import { AccountMenu } from "./account/account-menu";
import { PaletteButton } from "./command-palette-button";
import { NavLinks, NavMenu } from "./nav-links";

/**
 * The top bar (docs/DESIGN.md „Navigation“): 48 px, the name, the primary places, and the search
 * button that opens the command palette (⌘K), and the profile avatar (a dialog, no page). On a
 * phone: the name, search, the avatar and „Меню“.
 */
export async function SiteHeader() {
  const t = await getTranslations("nav");
  const m = await getTranslations("meta");
  const item = (p: ReturnType<typeof places>[number]) => ({ href: p.href, label: t(p.key), also: p.also ?? [] });
  const primary = places((p) => Boolean(p.primary)).map(item);
  const rest = places((p) => !p.primary).map(item);
  const labels = {
    open: t("search"),
    placeholder: t("palette.placeholder"),
    acts: t("palette.acts"),
    pages: t("palette.pages"),
    text: t("palette.text"),
    finding: t("palette.finding"),
    empty: t("palette.empty"),
    loading: t("palette.loading"),
    hint: t("palette.hint"),
    close: t("palette.close"),
  };
  return (
    <header className="sticky top-0 z-[var(--z-header)] border-b border-border bg-[color-mix(in_oklch,var(--background)_85%,transparent)] backdrop-blur-[10px] print:hidden">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-10 focus:bg-background focus:px-3 focus:py-1">
        {t("skip")}
      </a>
      <div className="vx-wrap flex h-12 items-center gap-6">
        <Link href="/" className="flex-none text-[15px] font-semibold tracking-[-0.02em] text-text-primary">
          {m("title")}
        </Link>
        <nav aria-label={t("label")} className="hidden min-w-0 items-center gap-1 lg:flex">
          <NavLinks items={primary} />
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <PaletteButton places={[...primary, ...rest].map((p) => ({ href: p.href, label: p.label }))} labels={labels} />
          <AccountMenu />
          <NavMenu label={t("menu")} groups={[primary, rest]} />
        </div>
      </div>
    </header>
  );
}
