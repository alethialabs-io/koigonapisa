// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { Geist, Geist_Mono, Space_Grotesk } from "next/font/google";

/**
 * The brand faces, with Cyrillic. @alethialabs/brand ships latin-only files, so a Bulgarian UI
 * loads Geist and Geist Mono here with the cyrillic subsets, under the very CSS variables the
 * brand tokens read (--font-geist-sans, --font-geist-mono). Space Grotesk has no Cyrillic at
 * all; it is loaded only for the Latin "Alethia Labs" lockup (--font-space-grotesk).
 */
const geistSans = Geist({
  subsets: ["latin", "cyrillic", "cyrillic-ext"],
  variable: "--font-geist-sans",
  display: "swap",
});

const geistMono = Geist_Mono({
  subsets: ["latin", "cyrillic", "cyrillic-ext"],
  variable: "--font-geist-mono",
  display: "swap",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-space-grotesk",
  display: "swap",
  preload: false,
});

export const fontVariables = `${geistSans.variable} ${geistMono.variable} ${spaceGrotesk.variable}`;
