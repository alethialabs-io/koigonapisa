// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { cookies } from "next/headers";
import type { IdentityInput, Route, VerdictInput } from "./lawyer";
import { lawyerSecret, seal, unseal } from "./lawyer-crypto";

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

/** The maintainer's approval link: the pseudonym, the route, a name only if the lawyer opted in. */
export interface ApproveToken {
  id: string;
  route: Route;
  name?: string;
}

/** The signed-in lawyer, from the sealed session cookie. */
export async function currentSession(): Promise<Session | undefined> {
  const secret = lawyerSecret();
  if (!secret) return undefined;
  const raw = (await cookies()).get(SESSION_COOKIE)?.value;
  return raw ? unseal<Session>(raw, "session", secret) : undefined;
}

export async function startSession(s: Session, secret: string): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, seal(s, "session", secret, SESSION_TTL), {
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
