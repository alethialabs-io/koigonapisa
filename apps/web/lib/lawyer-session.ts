// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { cookies } from "next/headers";
import type { IdentityInput, Route, VerdictInput } from "./lawyer";
import { lawyerSecret, seal, same, unseal } from "./lawyer-crypto";
import { KEP_TTL, type KepChallenge } from "./lawyer-kep";

/** The sealed cookie that keeps a lawyer signed in after the email link (lawyer-crypto.ts). */
export const SESSION_COOKIE = "kn_lawyer";
const SESSION_TTL = 180 * 24 * 60 * 60 * 1000;

export interface Session {
  id: string;
  route: Route;
}

/** The email link: who the lawyer says they are, and the answer waiting for the confirmation. */
export interface EmailToken {
  identity: IdentityInput;
  verdict?: VerdictInput;
}

/** The КЕП statement's token: what is being signed, who says they sign it, the answer waiting. */
export interface KepToken {
  challenge: KepChallenge;
  identity: IdentityInput;
  verdict?: VerdictInput;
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
 * and what waits for the approval: the answer and the КЕП holder's key. No email: the sign-in
 * link goes to the address the maintainer confirms (actions.ts approveLawyer).
 */
export interface ApproveToken {
  id: string;
  route: Route;
  name?: string;
  holder?: string;
  verdict?: VerdictInput;
}

/** The sign-in link a lawyer gets once a maintainer approved them. */
export interface GrantToken {
  id: string;
  route: Route;
}

export function peekGrantToken(t: string): GrantToken | undefined {
  const secret = lawyerSecret();
  return secret ? unseal<GrantToken>(t, "grant", secret) : undefined;
}

/** The signed-in lawyer, from the sealed session cookie. */
export async function currentSession(): Promise<Session | undefined> {
  const secret = lawyerSecret();
  if (!secret) return undefined;
  const raw = (await cookies()).get(SESSION_COOKIE)?.value;
  return raw ? unseal<Session>(raw, "session-v2", secret) : undefined;
}

export async function startSession(s: Session, secret: string): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, seal(s, "session-v2", secret, SESSION_TTL), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: SESSION_TTL / 1000,
  });
}

/** What the email link holds, to show before the button (the lawyer's own data, to themselves). */
export function peekEmailToken(t: string): { name: string; finding?: string } | undefined {
  const secret = lawyerSecret();
  const data = secret ? unseal<EmailToken>(t, "email", secret) : undefined;
  return data ? { name: data.identity.name, ...(data.verdict ? { finding: data.verdict.finding } : {}) } : undefined;
}

/** What the approval link holds, for the maintainer's page. */
export function peekApproveToken(t: string): ApproveToken | undefined {
  const secret = lawyerSecret();
  return secret ? unseal<ApproveToken>(t, "approve", secret) : undefined;
}
