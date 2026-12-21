// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Link, usePathname } from "@/i18n/navigation";

export interface NavItem {
  href: string;
  label: string;
  /** Other paths that belong to the same section. */
  also: string[];
}

/** Whether `pathname` is inside the section `item` stands for. Pure, for the tests. */
export function inSection(pathname: string, item: Pick<NavItem, "href" | "also">): boolean {
  return [item.href, ...item.also].some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/** The navigation links, the current section marked (primary colour, underline, aria-current). */
export function NavLinks({ items, className = "" }: { items: NavItem[]; className?: string }) {
  const pathname = usePathname();
  return (
    <>
      {items.map((i) => {
        const here = inSection(pathname, i);
        return (
          <Link
            key={i.href}
            href={i.href}
            aria-current={here ? "page" : undefined}
            className={`${className} underline-offset-[6px] transition-colors ${here ? "text-text-primary underline decoration-1" : "text-text-secondary hover:text-text-primary"}`}
          >
            {i.label}
          </Link>
        );
      })}
    </>
  );
}
