// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { defineRouting } from "next-intl/routing";

/** Bulgarian only (#100), without a prefix. English pages were retired; proxy.ts redirects /en/*. */
export const routing = defineRouting({
  locales: ["bg"],
  defaultLocale: "bg",
  localePrefix: "as-needed",
  localeDetection: false,
});

export type Locale = (typeof routing.locales)[number];
