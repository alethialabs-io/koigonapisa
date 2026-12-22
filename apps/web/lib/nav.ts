// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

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
  /** A place that exists only once its lane ships it. */
  enabled?: boolean;
}

export const PLACES: Place[] = [
  { key: "acts", href: "/aktove", also: ["/akt", "/nahodka"], primary: true },
  { key: "committees", href: "/komisii", primary: true },
  { key: "coverage", href: "/pokritie", primary: true },
  { key: "check", href: "/proveri", primary: true },
  // Slot for the lawyer-verification lane: give it its route and set `enabled: true`; it then shows
  // after „Проверка“ in the bar, in the phone menu and in the palette.
  { key: "verify", href: "/proverka-ot-yurist", primary: true, enabled: false },
  { key: "method", href: "/metodologia", also: ["/popravki"], primary: true },
  { key: "data", href: "/danni", primary: true },
  { key: "about", href: "/za-proekta" },
  { key: "corrections", href: "/popravki" },
  { key: "review", href: "/pregled" },
  { key: "join", href: "/vklyuchete-se" },
  { key: "support", href: "/podkrepa" },
];

export function places(filter: (p: Place) => boolean = () => true): Place[] {
  return PLACES.filter((p) => p.enabled !== false && filter(p));
}

/** Whether `pathname` is inside the section `item` stands for. */
export function inSection(pathname: string, item: Pick<NavItem, "href" | "also">): boolean {
  return [item.href, ...item.also].some((p) => pathname === p || pathname.startsWith(`${p}/`));
}
