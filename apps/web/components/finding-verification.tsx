// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";

/**
 * The slot for the lawyer-verification flow (docs/DESIGN.md „Slots for the lawyer-verification
 * lane“): it sits on the finding page between the cite box and the community opinions. Renders
 * nothing until that lane fills it; „Потвърдено от юрист“ stays the only tier a lawyer can set.
 */
export function FindingVerification(props: { finding: Finding }) {
  void props;
  return null;
}
