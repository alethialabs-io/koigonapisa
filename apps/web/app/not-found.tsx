// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";

/** Fallback for paths outside any locale (the localized one is app/[locale]/not-found.tsx). */
export default function GlobalNotFound() {
  return (
    <html lang="bg">
      <body style={{ fontFamily: "system-ui, sans-serif", padding: 48 }}>
        <h1>Тази страница не води никъде</h1>
        <p>
          <Link href="/">koigonapisa.bg</Link>
        </p>
      </body>
    </html>
  );
}
