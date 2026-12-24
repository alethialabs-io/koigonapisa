// SPDX-FileCopyrightText: 2026 Borislav Borisov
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

import { createHash, createHmac } from "node:crypto";
import type { Finding, Unit } from "@murtvi/schema";
import { nearestUnit, normalizeNumber, versionAt, type Route } from "./lawyer";
import { sealKey } from "./seal";

export { lawyerSecret, personKey, same, seal, unseal, type Purpose } from "./seal";

/** The lawyer's pseudonymous id (module doc). */
export function lawyerId(route: Route, number: string, secret: string): string {
  const mac = createHmac("sha256", sealKey(secret, "id")).update(`${route}:${normalizeNumber(number)}`).digest("hex");
  return `L-${mac.slice(0, 10)}`;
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
