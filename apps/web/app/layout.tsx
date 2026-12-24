// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import "./globals.css";

/** The document shell lives in app/[locale]/layout.tsx so <html lang> follows the locale. */
export default function RootLayout({ children }: { children: ReactNode }) {
  return children;
}
