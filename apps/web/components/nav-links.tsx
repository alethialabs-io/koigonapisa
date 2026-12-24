// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Menu } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link, usePathname } from "@/i18n/navigation";
import { inSection, type NavItem } from "@/lib/nav";

/** The primary places, the current one marked (primary colour, underline, aria-current). */
export function NavLinks({ items }: { items: NavItem[] }) {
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
            className={`relative whitespace-nowrap rounded-md px-2 py-1 text-[13px] leading-5 transition-colors ${here ? "text-text-primary after:absolute after:inset-x-2 after:-bottom-[11px] after:h-px after:bg-text-primary" : "text-text-secondary hover:bg-surface-muted hover:text-text-primary"}`}
          >
            {i.label}
          </Link>
        );
      })}
    </>
  );
}

/**
 * „Меню“ below the desktop width: a disclosure with every place, primary first. A <details>, so it
 * opens without JavaScript; with it, it closes on navigation, on Esc and on a click outside.
 */
export function NavMenu({ label, groups }: { label: string; groups: NavItem[][] }) {
  const pathname = usePathname();
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.open = false;
  }, [pathname]);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    const onDoc = (e: PointerEvent) => {
      if (d.open && !d.contains(e.target as Node)) d.open = false;
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && d.open) {
        d.open = false;
        d.querySelector("summary")?.focus();
      }
    };
    document.addEventListener("pointerdown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, []);
  return (
    <details ref={ref} className="ui-ms relative lg:hidden">
      <summary className="ui-btn ui-btn--ghost" aria-label={label}>
        <Menu className="size-4" aria-hidden="true" />
        <span className="hidden sm:inline">{label}</span>
      </summary>
      <nav aria-label={label} className="ui-pop absolute right-0 top-[calc(100%+6px)] w-60 p-1">
        {groups.map((g, i) => (
          <ul key={i} className={i ? "mt-1 border-t border-border-faint pt-1" : ""}>
            {g.map((item) => {
              const here = inSection(pathname, item);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={here ? "page" : undefined}
                    className={`flex h-9 items-center rounded-[2px] px-2 text-[14px] hover:bg-surface-muted ${here ? "font-medium text-text-primary" : i ? "text-text-secondary" : "text-text-primary"}`}
                  >
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        ))}
      </nav>
    </details>
  );
}
