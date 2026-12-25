// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Maps a public Markdown-twin URL to the internal route handler path, or null when the path is
 * not a twin. Pure, so it is unit-tested and shared by proxy.ts.
 *   /akt/zpp.md               → /md/bg/akt/zpp
 *   /en/akt/zpp/chl-9.md      → /md/en/akt/zpp/chl-9
 *   /nahodka/kdp-chl-14--r1.md → /md/bg/nahodka/kdp-chl-14--r1
 */
export function markdownRewrite(pathname: string): string | null {
  const m = /^(?:\/(en|bg))?\/(akt|nahodka)\/(.+)\.md$/.exec(pathname);
  if (!m) return null;
  const rest = m[3]!;
  if (!/^[a-z0-9][a-z0-9_\-/]*$/.test(rest) || rest.includes("//")) return null;
  return `/md/${m[1] ?? "bg"}/${m[2]}/${rest}`;
}
