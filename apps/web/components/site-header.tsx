// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";

const NAV = [
  ["/aktove", "acts"],
  ["/tarsene", "search"],
  ["/labirint", "graph"],
  ["/metodologia", "method"],
  ["/danni", "data"],
  ["/za-proekta", "about"],
] as const;

export async function SiteHeader() {
  const t = await getTranslations("nav");
  const m = await getTranslations("meta");
  return (
    <header className="sticky top-0 print:hidden z-[var(--z-header)] border-b border-border bg-[color-mix(in_oklch,var(--background)_88%,transparent)] backdrop-blur-[8px]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:bg-background focus:px-3 focus:py-1">
        {t("skip")}
      </a>
      <div className="vx-wrap flex h-16 items-center gap-6">
        <Link href="/" className="group flex flex-col leading-none">
          <span className="text-[17px] font-semibold tracking-[-0.02em] text-text-primary">{m("title")}</span>
        </Link>
        <nav aria-label={t("label")} className="ml-auto hidden items-center gap-5 md:flex">
          {NAV.map(([href, key]) => (
            <Link key={href} href={href} className="text-[13px] text-text-secondary transition-colors hover:text-text-primary">
              {t(key)}
            </Link>
          ))}
        </nav>
      </div>
      <nav aria-label={t("label")} className="vx-wrap flex flex-wrap gap-x-4 gap-y-1 pb-2 md:hidden">
        {NAV.map(([href, key]) => (
          <Link key={href} href={href} className="whitespace-nowrap text-[13px] text-text-secondary hover:text-text-primary">
            {t(key)}
          </Link>
        ))}
      </nav>
    </header>
  );
}
