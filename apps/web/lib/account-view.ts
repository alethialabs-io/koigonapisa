// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Account, AccountSession } from "./accounts";

/**
 * The profile dialog in the top bar (components/account/account-menu.tsx) and the JSON it reads
 * from /api/account. It replaced the /profil and /vhod pages (26.12): a link to `#profil` on any
 * page opens it, and the old URLs redirect to `/#profil` (lib/redirects.ts).
 */

/** The fragment that opens the dialog. */
export const ACCOUNT_HASH = "#profil";

/** Whether a location fragment asks for the dialog (`#profil`, or the old `#vhod`). */
export const opensAccount = (hash: string) => hash === ACCOUNT_HASH || hash === "#vhod";

export type AccountView =
  | { signedIn: false; configured: boolean }
  | {
      signedIn: true;
      configured: boolean;
      /** The account id (`U-…`); absent for a КЕП session with no store behind it. */
      id?: string;
      /** The lawyer pseudonym, when a КЕП made this account a lawyer's. */
      lawyer?: string;
      name?: string;
      passkeys: { id: string; created: string }[];
      /** The forum name field is shown only when the forum is on. */
      forum: boolean;
    };

/** What the dialog may show of a session and its record: never a public key, a holder or a generation. */
export function accountView(session: AccountSession | undefined, account: Account | undefined, opts: { configured: boolean; forum: boolean }): AccountView {
  if (!session) return { signedIn: false, configured: opts.configured };
  return {
    signedIn: true,
    configured: opts.configured,
    ...(session.a ? { id: session.a } : {}),
    ...(session.l ? { lawyer: session.l } : {}),
    ...(account?.name ? { name: account.name } : {}),
    passkeys: (account?.passkeys ?? []).map((p) => ({ id: p.id, created: p.created })),
    forum: opts.forum && Boolean(session.a),
  };
}

/** The letter in the avatar: the chosen name's first, else none (the dialog shows an icon). */
export function avatarLetter(view: AccountView | undefined): string | undefined {
  if (!view?.signedIn || !view.name) return undefined;
  const first = [...view.name.trim()][0];
  return first ? first.toLocaleUpperCase("bg-BG") : undefined;
}

/** `2026-12-24` → `24.12.2026`. */
export const bgDate = (iso: string) => iso.slice(0, 10).split("-").reverse().join(".");
