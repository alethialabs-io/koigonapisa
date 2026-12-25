// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { cookies } from "next/headers";
import type { IdentityInput, Route, VerdictInput } from "./lawyer";
import { lawyerSecret, seal, same, unseal } from "./lawyer-crypto";
import { KEP_TTL, type KepChallenge } from "./lawyer-kep";
import { accountSession, lawyerNow, revoked } from "./accounts";

export interface Session {
  id: string;
  route: Route;
}

/** The КЕП statement's token: what is being signed, who says they sign it, the answer waiting. */
export interface KepToken {
  challenge: KepChallenge;
  identity: IdentityInput;
  verdict?: VerdictInput;
  /** The account signed in when the sign-in started: the only one the КЕП may join (accounts.ts). */
  by?: string;
}

/** Binds a КЕП statement to the browser that asked for it: a signed file alone signs nobody in. */
export const KEP_COOKIE = "kn_kep";

export async function bindKep(nonce: string, secret: string): Promise<void> {
  (await cookies()).set(KEP_COOKIE, seal({ nonce }, "kep-bind", secret, KEP_TTL), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: KEP_TTL / 1000,
  });
}

/** Whether this browser asked for the statement with `nonce`. */
export async function boundKep(nonce: string, secret: string): Promise<boolean> {
  const raw = (await cookies()).get(KEP_COOKIE)?.value;
  const data = raw ? unseal<{ nonce: string }>(raw, "kep-bind", secret) : undefined;
  return Boolean(data && same(data.nonce, nonce));
}

export async function unbindKep(): Promise<void> {
  (await cookies()).delete(KEP_COOKIE);
}

/**
 * The maintainer's approval link: the pseudonym, the route, a name only if the lawyer opted in,
 * and what waits for the approval: the answer and the КЕП holder's key. After the approval the
 * lawyer signs in again with the same КЕП (lawyer.ts kepSignIn: `returning`).
 */
export interface ApproveToken {
  id: string;
  route: Route;
  name?: string;
  holder?: string;
  verdict?: VerdictInput;
}

/**
 * The signed-in lawyer: an account session that a КЕП made a lawyer's (accounts.ts). Any other
 * session (a reader's account) is not a lawyer's, and can't answer as one. A revoked lawyer has no
 * session; `fresh` also checks that the account still carries the link (before filing an answer).
 */
export async function currentSession(opts: { fresh?: boolean } = {}): Promise<Session | undefined> {
  const s = await accountSession();
  if (opts.fresh) return lawyerNow(s);
  return s?.l && s.r && !revoked(s.l) ? { id: s.l, route: s.r } : undefined;
}

/** What the approval link holds, for the maintainer's page. */
export function peekApproveToken(t: string): ApproveToken | undefined {
  const secret = lawyerSecret();
  return secret ? unseal<ApproveToken>(t, "approve", secret) : undefined;
}
