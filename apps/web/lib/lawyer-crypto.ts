// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The lawyer channel's secrets (docs/REVIEW-LAWYERS.md §3), with one server secret,
 * LAWYER_SECRET, and no database:
 *
 * - **Sealed tokens.** The email link, the session cookie and the maintainer's approval link
 *   are AES-256-GCM sealed JSON with a purpose and an expiry. Nobody can read or forge them
 *   without the secret, so the name, number and email in an email link stay private even in
 *   server logs.
 * - **Pseudonymous ids.** `L-` and ten hex digits of an HMAC of the route and the register
 *   number: the same lawyer gets the same id on every device (two „independent“ confirmations
 *   can't come from one person), and nobody can work back from the id to the number. Rotating
 *   the secret changes every id: don't.
 * - **Fingerprint.** What a verdict rests on, exactly as pipeline/src/murtvi/export/aireview.py
 *   computes it, so a verdict on a reading the export has since changed stops counting.
 *
 * Node only (node:crypto): import it from server code.
 */

import { createCipheriv, createDecipheriv, createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import type { Finding, Unit } from "@murtvi/schema";
import { nearestUnit, normalizeNumber, versionAt, type Route } from "./lawyer";
import { nameKeys } from "./lawyer-names";

export type Purpose = "email" | "session-v2" | "approve" | "grant" | "kep" | "kep-bind";

const key = (secret: string, label: string) => createHash("sha256").update(`${label}\u0000${secret}`).digest();

/** A usable secret: at least 32 characters. */
export function lawyerSecret(env: NodeJS.ProcessEnv = process.env): string | undefined {
  const s = env.LAWYER_SECRET;
  return s && s.length >= 32 ? s : undefined;
}

/** Seal `payload` for `purpose`, valid for `ttlMs`. */
export function seal(payload: object, purpose: Purpose, secret: string, ttlMs: number, now = Date.now()): string {
  const iv = randomBytes(12);
  const c = createCipheriv("aes-256-gcm", key(secret, "seal"), iv);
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
    const d = createDecipheriv("aes-256-gcm", key(secret, "seal"), raw.subarray(0, 12));
    d.setAAD(Buffer.from(purpose));
    d.setAuthTag(raw.subarray(12, 28));
    const body = JSON.parse(Buffer.concat([d.update(raw.subarray(28)), d.final()]).toString("utf8")) as { p: T; x: number };
    return typeof body.x === "number" && body.x > now ? body.p : undefined;
  } catch {
    return undefined;
  }
}

/** The lawyer's pseudonymous id (module doc). */
export function lawyerId(route: Route, number: string, secret: string): string {
  const mac = createHmac("sha256", key(secret, "id")).update(`${route}:${normalizeNumber(number)}`).digest("hex");
  return `L-${mac.slice(0, 10)}`;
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
  const mac = createHmac("sha256", key(secret, "person"))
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

const sha256 = (s: string) => createHash("sha256").update(s, "utf8").digest("hex");

type Version = Unit["versions"][number];

function textKey(v: Version | undefined): string {
  if (!v) return "";
  if (v.text !== undefined && v.text !== null) return sha256(v.text);
  return v.textSha256 ?? "";
}

/**
 * aireview.fingerprint: the finding's kind and target, the citing unit's text on the finding's
 * day and the target unit's (or nearest ancestor's) versions, hashed. Keys sorted, no spaces,
 * as Python's json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False).
 */
export function fingerprint(
  f: Pick<Finding, "asOf" | "kind" | "tgt">,
  srcUnit: Pick<Unit, "versions"> | undefined,
  tgtUnit: Pick<Unit, "slug" | "versions"> | undefined,
): string {
  const citing = srcUnit ? versionAt(srcUnit.versions, f.asOf) : undefined;
  const payload = {
    at: tgtUnit ? tgtUnit.slug : null,
    citing: textKey(citing),
    kind: f.kind,
    target: tgtUnit ? tgtUnit.versions.map((v) => [v.span.from, v.span.to ?? null, v.status, textKey(v)]) : [],
    tgt: `${f.tgt.act}/${f.tgt.slug}`,
  };
  return sha256(JSON.stringify(payload)).slice(0, 16);
}

/** The fingerprint of a finding from its acts' units (`unitsOf(act)`: slug → unit). */
export function findingFingerprint(
  f: Pick<Finding, "asOf" | "kind" | "tgt" | "src">,
  unitsOf: (act: string) => ReadonlyMap<string, Unit> | undefined,
): string {
  const src = unitsOf(f.src.act)?.get(f.src.slug);
  const tgtUnits = unitsOf(f.tgt.act);
  return fingerprint(f, src, tgtUnits ? nearestUnit(tgtUnits, f.tgt.slug) : undefined);
}
