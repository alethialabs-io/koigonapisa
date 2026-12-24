// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The site is Bulgarian only (#100). Old English URLs (`/en`, `/en/akt/…`, `/en/akt/x.md`)
 * redirect permanently to the same Bulgarian path, so shared links keep working.
 */
export function englishRedirect(pathname: string): string | null {
  if (pathname === "/en") return "/";
  if (pathname.startsWith("/en/")) return pathname.slice(3);
  return null;
}
