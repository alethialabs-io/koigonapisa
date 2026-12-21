// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

export interface NavItem {
  href: string;
  label: string;
  /** Other paths that belong to the same section. */
  also: string[];
}

/** Whether `pathname` is inside the section `item` stands for. */
export function inSection(pathname: string, item: Pick<NavItem, "href" | "also">): boolean {
  return [item.href, ...item.also].some((p) => pathname === p || pathname.startsWith(`${p}/`));
}
