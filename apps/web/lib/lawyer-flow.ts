// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { headers } from "next/headers";
import type { Unit } from "@murtvi/schema";
import trustedList from "@/data/kep-trusted-list.json";
import { getAct, getFinding } from "./data";
import { SITE_URL } from "./format";
import { ROUTE_REGISTER_BG, ROUTE_REGISTER_URL, adjudicating, registryIssue, verdictIssue, type VerdictInput, type VerdictRecord } from "./lawyer";
import { findingFingerprint, lawyerId, lawyerSecret, seal, unseal } from "./lawyer-crypto";
import { decisionFor } from "./lawyer-data";
import { KEP_MAX_BYTES, NonceLedger, verifyKep, type KepFailure, type TrustedList } from "./lawyer-kep";
import { namesMatch } from "./lawyer-names";
import { lookupRoute, registerLookup, type RegisterAnswer } from "./lawyer-register";
import { boundKep, startSession, unbindKep, type ApproveToken, type KepToken } from "./lawyer-session";
import { fileIssue, issuesConfigured, mailConfigured, sendMail, teamAddresses } from "./lawyer-transport";
import { createRateLimiter } from "./review";

/**
 * The lawyer channel's server steps shared by the server actions (app/[locale]/za-yuristi/
 * actions.ts) and the КЕП upload route (app/api/lawyer/kep/route.ts). Not a "use server"
 * module: nothing here is callable from the browser except through those two.
 */

export const APPROVE_TTL = 30 * 24 * 60 * 60 * 1000;

/** КЕП statements per address: as many as the email path allows mails. */
export const kepLimiter = createRateLimiter({ limit: 5, windowMs: 60 * 60 * 1000 });
/** КЕП uploads per address: a few tries for each statement. */
const kepUploadLimiter = createRateLimiter({ limit: 20, windowMs: 60 * 60 * 1000 });
/** Statements already used to sign in on this instance (lawyer-kep.ts). */
const kepLedger = new NonceLedger();
const TRUSTED = trustedList as TrustedList & { issued?: string; nextUpdate?: string };

let warnedStale = false;
/**
 * The trusted list is refreshed weekly (trusted-list workflow); a failed refresh opens an issue
 * and the site keeps the last good list. Past the list's own next-update date it is stale: say so
 * in the server log (once per process), and go on using it.
 */
function warnIfStale(now = Date.now()): void {
  const next = TRUSTED.nextUpdate ? Date.parse(TRUSTED.nextUpdate) : NaN;
  if (warnedStale || !(next < now)) return;
  warnedStale = true;
  console.warn(`kep: the Bulgarian Trusted List (issued ${TRUSTED.issued}) was due for an update on ${TRUSTED.nextUpdate}; check the trusted-list workflow`);
}

export async function clientIp(): Promise<string> {
  const h = await headers();
  return (h.get("x-forwarded-for") ?? "").split(",")[0]?.trim() || h.get("x-real-ip") || "unknown";
}

export type KepState =
  | { status: "idle" }
  | { status: "filed"; id: string; url?: string; number?: number; verified: boolean }
  | { status: "refused"; reason: KepFailure | "replay" | "name-mismatch" | "no-file" }
  | { status: "expired" }
  | { status: "rate-limited" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

function unitsOf(act: string): Map<string, Unit> | undefined {
  const a = getAct(act);
  return a ? new Map(a.units.map((u) => [u.slug, u])) : undefined;
}

/** The public record of a verdict; the third lawyer's flag is decided here, not by the form. */
function record(v: VerdictInput, reviewer: string): VerdictRecord | undefined {
  const f = getFinding(v.finding);
  if (!f) return undefined;
  return {
    v: 1,
    finding: f.id,
    fingerprint: findingFingerprint(f, unitsOf),
    kind: f.kind,
    tgt: `${f.tgt.act}/${f.tgt.slug}`,
    reviewer,
    verdict: v.verdict,
    classification: v.classification ?? null,
    note: v.note ?? "",
    conflict: v.conflict,
    adjudicates: adjudicating(decisionFor(f.id), reviewer),
  };
}

export async function fileVerdict(v: VerdictInput, reviewer: string, token: string | undefined): Promise<{ url: string; number: number } | undefined> {
  const rec = record(v, reviewer);
  if (!rec) return undefined;
  return fileIssue(verdictIssue(rec, getFinding(v.finding), SITE_URL), token);
}

const REGISTER_ANSWER_BG: Record<RegisterAnswer, string> = {
  listed: "името от КЕП е вписано под номера",
  "not-listed": "името от КЕП НЕ е намерено под номера",
  unavailable: "регистърът не отговори или няма търсене по номер",
};

/**
 * Step 2 of a КЕП sign-in: the signed statement. Checked in memory (lawyer-kep.ts), then one
 * register lookup; a match verifies advocates and notaries at once, anything else goes to a
 * maintainer. The file, the certificate and its serialNumber (the ЕГН) are never kept or logged.
 */
export async function submitKep(form: FormData): Promise<KepState> {
  const secret = lawyerSecret();
  const token = process.env.GITHUB_REVIEW_TOKEN;
  if (!secret || !issuesConfigured()) return { status: "not-configured" };
  if (!kepUploadLimiter.check(await clientIp())) return { status: "rate-limited" };
  const raw = form.get("t");
  const data = typeof raw === "string" ? unseal<KepToken>(raw, "kep", secret) : undefined;
  if (!data) return { status: "expired" };
  const { challenge, identity, verdict } = data;
  if (!(await boundKep(challenge.nonce, secret))) return { status: "expired" };
  const upload = form.get("file");
  if (!(upload instanceof File) || upload.size === 0) return { status: "refused", reason: "no-file" };
  if (upload.size > KEP_MAX_BYTES) return { status: "refused", reason: "too-large" };

  warnIfStale();
  const result = await verifyKep(new Uint8Array(await upload.arrayBuffer()), challenge, { trusted: TRUSTED });
  if (!result.ok) return { status: "refused", reason: result.reason };
  // the name typed is the name the team sees and, if asked, the site shows: it must be the КЕП's
  if (!namesMatch(result.name, identity.name) && !namesMatch(identity.name, result.name)) return { status: "refused", reason: "name-mismatch" };
  if (!kepLedger.use(challenge.nonce, challenge.expires)) return { status: "refused", reason: "replay" };
  await unbindKep();

  const id = lawyerId(identity.route, identity.number, secret);
  await startSession({ id, route: identity.route }, secret);
  const answer: RegisterAnswer = lookupRoute(identity.route) ? await registerLookup(identity.route, identity.number, result.name) : "unavailable";
  const verified = answer === "listed";
  try {
    if (verified) {
      await fileIssue(registryIssue({ v: 1, id, route: identity.route, by: "kep", ...(identity.publicName ? { name: identity.name } : {}) }, SITE_URL), token);
    } else {
      const team = teamAddresses();
      if (team.length && mailConfigured()) {
        const approve = `${SITE_URL}/za-yuristi/odobri?t=${seal(
          { id, route: identity.route, ...(identity.publicName ? { name: identity.name } : {}) } satisfies ApproveToken,
          "approve",
          secret,
          APPROVE_TTL,
        )}`;
        await sendMail({
          to: team,
          ...(identity.email ? { replyTo: identity.email } : {}),
          subject: `Юрист с КЕП за проверка: ${id}`,
          text: [
            "Лични данни, само за екипа. Не ги публикувайте.",
            "",
            `Име (въведено): ${identity.name}`,
            `Име в КЕП: ${result.name} (${result.tsp})`,
            `Регистър: ${ROUTE_REGISTER_BG[identity.route]}`,
            `Номер: ${identity.number}`,
            `Автоматична справка: ${REGISTER_ANSWER_BG[answer]}`,
            `Имейл: ${identity.email ?? "не е посочен"}`,
            `Да бъде посочен публично: ${identity.publicName ? "да" : "не"}`,
            `Псевдоним: ${id}`,
            "",
            "Самоличността е доказана с КЕП. Проверете в регистъра",
            `${ROUTE_REGISTER_URL[identity.route] ? `(${ROUTE_REGISTER_URL[identity.route]}) ` : ""}дали този човек е вписан под номера, и одобрете:`,
            approve,
          ].join("\n"),
        });
      }
    }
    const issue = verdict ? await fileVerdict(verdict, id, token) : undefined;
    return { status: "filed", id, verified, ...(issue ? { url: issue.url, number: issue.number } : {}) };
  } catch {
    return { status: "upstream-error" };
  }
}
