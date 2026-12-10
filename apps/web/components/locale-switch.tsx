// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useLocale } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";

/** Switches bg ⇄ en on the same page. */
export function LocaleSwitch({ label, text }: { label: string; text: string }) {
  const locale = useLocale();
  const pathname = usePathname();
  const other = locale === "bg" ? "en" : "bg";
  return (
    <Link
      href={pathname}
      locale={other}
      hrefLang={other}
      aria-label={label}
      className="font-mono text-[11px] uppercase tracking-[0.12em] text-text-secondary hover:text-text-primary"
    >
      {text}
    </Link>
  );
}
