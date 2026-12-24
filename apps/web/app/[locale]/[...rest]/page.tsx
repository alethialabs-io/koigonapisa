// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { notFound } from "next/navigation";

/** Unknown paths under a locale render the localized not-found page. */
export default function CatchAll() {
  notFound();
}
