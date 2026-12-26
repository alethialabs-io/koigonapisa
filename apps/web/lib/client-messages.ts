// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The message namespaces every page sends to the browser. The checkers' copy (check, decree) is
 * sent only by their pages, through components/scoped-messages.tsx. `account` is the profile
 * dialog in the top bar.
 */
export const CLIENT_NAMESPACES = ["nav", "status", "tier", "kind", "act", "acts", "inspector", "finding", "review", "scrubber", "changes", "account"];
