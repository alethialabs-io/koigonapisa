// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { supportEnabled } from "./support";

export interface NavItem {
  href: string;
  label: string;
  /** Other paths that belong to the same section. */
  also: string[];
}

/**
 * The places of the site (docs/DESIGN.md „Navigation“), in the order of the top bar, then the
 * footer's. `key` names the label in messages `nav`. One list for the bar, the phone menu, the
 * footer and the command palette.
 */
export interface Place {
  key: string;
  href: string;
  also?: string[];
  /** In the top bar; otherwise in the footer only. */
  primary?: boolean;
  /** Set false to hide a place without removing it. */
  enabled?: boolean;
  /** Shown only while this returns true: a server-side switch, read per request. */
  when?: () => boolean;
}

export const PLACES: Place[] = [
  { key: "acts", href: "/aktove", also: ["/akt", "/nahodka"], primary: true },
  { key: "committees", href: "/komisii", primary: true },
  { key: "coverage", href: "/pokritie", primary: true },
  { key: "check", href: "/proveri", primary: true },
  // The lawyer-verification flow (lib/lawyer.ts): after „Проверка“ in the bar, the menu and the palette.
  { key: "lawyers", href: "/za-yuristi", primary: true },
  { key: "method", href: "/metodologia", also: ["/popravki"], primary: true },
  { key: "data", href: "/danni", primary: true },
  // takes in „Включете се“ (#zadachi) since 26.12
  { key: "about", href: "/za-proekta" },
  { key: "corrections", href: "/popravki" },
  { key: "review", href: "/pregled" },
  // donations: off unless SUPPORT_ENABLED=1 (lib/support.ts)
  { key: "support", href: "/podkrepa", when: supportEnabled },
  // accounts (lib/accounts.ts): no place; the avatar in the bar opens a dialog (components/account/account-menu.tsx)
  // the forum (lib/forum.ts), only when it is switched on at build time
  ...(process.env.NEXT_PUBLIC_FORUM === "on" ? [{ key: "forum", href: "/forum" }] : []),
];

export function places(filter: (p: Place) => boolean = () => true): Place[] {
  return PLACES.filter((p) => p.enabled !== false && (p.when?.() ?? true) && filter(p));
}

/** Whether `pathname` is inside the section `item` stands for. */
export function inSection(pathname: string, item: Pick<NavItem, "href" | "also">): boolean {
  return [item.href, ...item.also].some((p) => pathname === p || pathname.startsWith(`${p}/`));
}
