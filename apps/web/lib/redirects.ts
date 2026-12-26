// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Pages removed or merged in the overhaul (#146, docs/DESIGN.md „Redirects“). Each old URL goes
 * permanently (308) to the page that now answers the same question; the chosen day (`?den=`, or
 * the English `?day=`) comes along.
 */

const SLUG = /^[a-z0-9][a-z0-9-]*$/;
const UNIT = /^[a-z0-9][a-z0-9-]*(\/[a-z0-9][a-z0-9.-]*)+$/;

/**
 * Pages merged into another (docs/DESIGN.md „Redirects“): in the site redo, then in the 26.12
 * navigation cut (fewer pages to travel). The profile is a dialog in the top bar now: its old
 * URLs land on the home page with `#profil`, which opens it (lib/account-view.ts).
 */
export const MERGED: Record<string, string> = {
  "/prinos": "/za-proekta#zadachi",
  "/vklyuchete-se": "/za-proekta#zadachi",
  "/za-ai": "/danni#ai",
  "/profil": "/#profil",
  "/vhod": "/#profil",
};

/**
 * `/labirint?from=…` → the act (`zzd`), the provision (`zzd/chl-45`) or the finding
 * (`zzd-chl-45--r1`) it started from; anything else → /aktove. Null for other paths.
 */
export function removedPageRedirect(pathname: string, search: URLSearchParams): string | null {
  const merged = MERGED[pathname.replace(/\/+$/, "")];
  if (merged) return merged;
  if (pathname !== "/labirint" && pathname !== "/labirint/") return null;
  const from = (search.get("from") ?? "").trim().replace(/^\/+|\/+$/g, "");
  const target =
    from.includes("/") && UNIT.test(from) ? `/akt/${from}`
    : from.includes("--") && SLUG.test(from) ? `/nahodka/${from}`
    : SLUG.test(from) ? `/akt/${from}`
    : "/aktove";
  const den = search.get("den") ?? search.get("day");
  return den && /^\d{4}-\d{2}-\d{2}$/.test(den) && target !== "/aktove" ? `${target}?den=${den}` : target;
}
