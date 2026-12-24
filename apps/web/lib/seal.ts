// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Sealed tokens and keyed hashes (docs/REVIEW-LAWYERS.md §4): AES-256-GCM sealed JSON with a
 * purpose and an expiry, and the keyed hash that recognises a КЕП holder. Node only, no Next.js,
 * imports with their `.ts` extension: the КЕП gateway (kep-gateway/) runs it with Node's type
 * stripping too.
 */

import { createCipheriv, createDecipheriv, createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { nameKeys } from "./lawyer-names.ts";

export type Purpose =
  | "email"
  | "session-v2"
  | "approve"
  | "grant"
  | "kep"
  | "kep-bind"
  /** The card route: the main site's request to the gateway, and the gateway's answer (kep-tls.ts). */
  | "kep-tls-req"
  | "kep-tls"
  | "kep-tls-state"
  /** The card route's outcome, shown on the page the browser lands on. */
  | "kep-result"
  /** An account's session (accounts.ts), and a passkey ceremony's challenge. */
  | "account-v1"
  | "webauthn";

/** A key for `label`, derived from `secret`. */
export const sealKey = (secret: string, label: string) => createHash("sha256").update(`${label}\u0000${secret}`).digest();

/** A usable secret: at least 32 characters. */
export function lawyerSecret(env: NodeJS.ProcessEnv = process.env): string | undefined {
  const s = env.LAWYER_SECRET;
  return s && s.length >= 32 ? s : undefined;
}

/** Seal `payload` for `purpose`, valid for `ttlMs`. */
export function seal(payload: object, purpose: Purpose, secret: string, ttlMs: number, now = Date.now()): string {
  const iv = randomBytes(12);
  const c = createCipheriv("aes-256-gcm", sealKey(secret, "seal"), iv);
  c.setAAD(Buffer.from(purpose));
  const body = Buffer.from(JSON.stringify({ p: payload, x: now + ttlMs }), "utf8");
  const ct = Buffer.concat([c.update(body), c.final()]);
  return Buffer.concat([iv, c.getAuthTag(), ct]).toString("base64url");
}

/** The payload of a token sealed for `purpose`, or undefined (tampered, other purpose, expired). */
export function unseal<T>(token: string, purpose: Purpose, secret: string, now = Date.now()): T | undefined {
  try {
    const raw = Buffer.from(token, "base64url");
    if (raw.length < 29) return undefined;
    const d = createDecipheriv("aes-256-gcm", sealKey(secret, "seal"), raw.subarray(0, 12));
    d.setAAD(Buffer.from(purpose));
    d.setAuthTag(raw.subarray(12, 28));
    const body = JSON.parse(Buffer.concat([d.update(raw.subarray(28)), d.final()]).toString("utf8")) as { p: T; x: number };
    return typeof body.x === "number" && body.x > now ? body.p : undefined;
  } catch {
    return undefined;
  }
}

/**
 * The person behind a КЕП, as the registry may keep it: `H-` and sixteen hex digits of an HMAC
 * (its own key, derived from LAWYER_SECRET) of the certificate's personal number (the subject's
 * serialNumber, `PNOBG-<ЕГН>`) together with the holder's name as lawyer-names.ts compares it.
 * Computed in memory during the check; the number itself is never logged, stored or returned,
 * and nobody can test a guessed ЕГН against the hash without the secret. Two people who share a
 * name get different keys; one person keeps the key across certificates with the same number.
 */
export function personKey(serialNumber: string, name: string, secret: string): string {
  const mac = createHmac("sha256", sealKey(secret, "person"))
    .update(`${serialNumber.trim().toUpperCase()}\n${nameKeys(name).join(" ")}`)
    .digest("hex");
  return `H-${mac.slice(0, 16)}`;
}

/** Constant-time string equality. */
export function same(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

