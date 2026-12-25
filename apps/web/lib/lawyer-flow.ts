// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { headers } from "next/headers";
import type { Unit } from "@murtvi/schema";
import trustedList from "@/data/kep-trusted-list.json";
import { getAct, getFinding } from "./data";
import { SITE_URL } from "./format";
import {
  ROUTE_REGISTER_BG,
  ROUTE_REGISTER_URL,
  adjudicating,
  kepSignIn,
  registryIssue,
  verdictIssue,
  type IdentityInput,
  type Route,
  type VerdictInput,
  type VerdictRecord,
} from "./lawyer";
import { randomBytes } from "node:crypto";
import { accountOfHolder, accountSession, signInLawyer } from "./accounts";
import { findingFingerprint, lawyerId, personKey, lawyerSecret, same, seal, unseal } from "./lawyer-crypto";
import { TLS_REQUEST_TTL, gatewayOrigin, gatewaySecret, gatewayUrl, isToken, readAssertion } from "./kep-tls";
import { REGISTRY, decisionFor } from "./lawyer-data";
import { KEP_MAX_BYTES, NonceLedger, verifyKep, type KepFailure, type TrustedList } from "./lawyer-kep";
import { namesMatch } from "./lawyer-names";
import { lookupRoute, registerLookup, type RegisterAnswer } from "./lawyer-register";
import { bindKep, boundKep, unbindKep, type ApproveToken, type KepToken } from "./lawyer-session";
import { fileIssue, issuesConfigured, mailConfigured, sendMail, teamAddresses } from "./lawyer-transport";
import { ingressClient } from "./rate-limit";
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

/** The address the ingress saw (rate-limit.ts ingressClient); the КЕП and the email path both use it. */
export async function clientIp(): Promise<string> {
  const h = await headers();
  return ingressClient(h.get("x-forwarded-for"), h.get("x-real-ip"));
}

export type KepState =
  | { status: "idle" }
  | { status: "filed"; id: string; url?: string; number?: number; verified: boolean }
  /** Signed, but not yet allowed to act under the number: a maintainer checks first. */
  | { status: "pending"; email: boolean }
  | { status: "refused"; reason: KepFailure | "replay" | "name-mismatch" | "no-file" | "no-certificate" }
  /** The card route without a register number: no verified lawyer holds this КЕП yet. */
  | { status: "unknown" }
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
 * The team's private notice with the approval link. The link carries what waits for the
 * approval (the answer, the КЕП holder's key), sealed; the typed email is in the notice only.
 */
export async function askMaintainer(
  c: {
    id: string;
    identity: IdentityInput;
    verdict?: VerdictInput;
    holder?: string;
    certName?: string;
    tsp?: string;
    answer?: RegisterAnswer;
    taken?: boolean;
  },
  secret: string,
): Promise<void> {
  const team = teamAddresses();
  if (!team.length || !mailConfigured()) return;
  const { id, identity } = c;
  const approve = `${SITE_URL}/za-yuristi/odobri?t=${seal(
    {
      id,
      route: identity.route,
      ...(identity.publicName ? { name: identity.name } : {}),
      ...(c.holder ? { holder: c.holder } : {}),
      ...(c.verdict ? { verdict: c.verdict } : {}),
    } satisfies ApproveToken,
    "approve",
    secret,
    APPROVE_TTL,
  )}`;
  const kep = c.certName !== undefined;
  await sendMail({
    to: team,
    ...(identity.email ? { replyTo: identity.email } : {}),
    subject: `${c.taken ? "[ЗАЕТ НОМЕР] " : ""}${kep ? "Юрист с КЕП" : "Юрист"} за проверка: ${id}`,
    text: [
      "Лични данни, само за екипа. Не ги публикувайте.",
      "",
      `Име (въведено): ${identity.name}`,
      ...(kep ? [`Име в КЕП: ${c.certName} (${c.tsp})`] : []),
      `Регистър: ${ROUTE_REGISTER_BG[identity.route]}`,
      `Номер: ${identity.number}`,
      ...(c.answer ? [`Автоматична справка: ${REGISTER_ANSWER_BG[c.answer]}`] : []),
      ...(c.taken ? ["", "!!! ВНИМАНИЕ: ТОЗИ НОМЕР ВЕЧЕ Е ОДОБРЕН ЗА ДРУГ ЧОВЕК. Одобрете само ако сте сигурни, че е същият.", ""] : []),
      `Имейл: ${identity.email ?? "не е посочен"}`,
      `Да бъде посочен публично: ${identity.publicName ? "да" : "не"}`,
      `Псевдоним: ${id}`,
      "",
      kep
        ? "Самоличността е доказана с КЕП. Проверете в регистъра, че човекът с това пълно име е вписан под номера."
        : "Имейлът доказва само достъп до пощата. Проверете в регистъра, че номерът е на това име, и потвърдете с юриста през данните за контакт от регистъра, не през този имейл.",
      ...(ROUTE_REGISTER_URL[identity.route] ? [ROUTE_REGISTER_URL[identity.route]!] : []),
      "",
      "Одобрете едва след това (отговорът му се публикува тогава). На страницата за одобрение",
      "впишете имейла, потвърден през регистъра: само там отива връзката за вход.",
      approve,
    ].join("\n"),
  });
}

/**
 * Step 2 of a КЕП sign-in: the signed statement. Checked in memory (lawyer-kep.ts), then one
 * register lookup; a match verifies advocates and notaries at once, anything else goes to a
 * maintainer. The file, the certificate and its serialNumber (the ЕГН) are never kept or logged.
 */
export async function submitKep(form: FormData): Promise<KepState> {
  const secret = lawyerSecret();
  if (!secret || !issuesConfigured()) return { status: "not-configured" };
  if (!kepUploadLimiter.check(await clientIp())) return { status: "rate-limited" };
  const raw = form.get("t");
  const data = typeof raw === "string" ? unseal<KepToken>(raw, "kep", secret) : undefined;
  if (!data) return { status: "expired" };
  const { challenge, identity, verdict, by } = data;
  if (!(await boundKep(challenge.nonce, secret))) return { status: "expired" };
  const upload = form.get("file");
  if (!(upload instanceof File) || upload.size === 0) return { status: "refused", reason: "no-file" };
  if (upload.size > KEP_MAX_BYTES) return { status: "refused", reason: "too-large" };

  warnIfStale();
  const result = await verifyKep(new Uint8Array(await upload.arrayBuffer()), challenge, {
    trusted: TRUSTED,
    person: (serial, name) => personKey(serial, name, secret),
  });
  if (!result.ok) return { status: "refused", reason: result.reason };
  // the name typed is the name the team sees and, if asked, the site shows: it must be the КЕП's
  if (!namesMatch(result.name, identity.name) && !namesMatch(identity.name, result.name)) return { status: "refused", reason: "name-mismatch" };
  if (!kepLedger.use(challenge.nonce, challenge.expires)) return { status: "refused", reason: "replay" };
  await unbindKep();

  return finishKep({ name: result.name, tsp: result.tsp, ...(result.person ? { person: result.person } : {}) }, identity, verdict, secret, by);
}

/**
 * After a КЕП (signed file or card) proved who the person is: one register lookup; a match
 * verifies advocates and notaries at once, a returning holder signs in, anything else goes to a
 * maintainer. Shared by the file route (submitKep) and the card route (submitCardKep).
 */
async function finishKep(
  result: { name: string; tsp: string; person?: string },
  identity: IdentityInput,
  verdict: VerdictInput | undefined,
  secret: string,
  startedBy?: string,
): Promise<KepState> {
  const token = process.env.GITHUB_REVIEW_TOKEN;
  const id = lawyerId(identity.route, identity.number, secret);
  // the person (certificate's personal number and name, keyed): undefined if it has none
  const holder = result.person;
  const stored = REGISTRY[id];
  const answer: RegisterAnswer =
    stored || !lookupRoute(identity.route) ? "unavailable" : await registerLookup(identity.route, identity.number, result.name);
  const outcome = kepSignIn(stored, holder, answer);
  try {
    if (outcome === "pending") {
      // no session under this number: a maintainer checks, and the answer waits in their link
      await askMaintainer({ id, holder, identity, verdict, certName: result.name, tsp: result.tsp, answer, taken: Boolean(stored) }, secret);
      return { status: "pending", email: Boolean(identity.email) };
    }
    await signInLawyer({ id, route: identity.route, ...(holder ? { holder } : {}) }, secret, startedBy);
    if (outcome === "listed") {
      await fileIssue(
        registryIssue({ v: 1, id, route: identity.route, by: "kep", ...(holder ? { holder } : {}), ...(identity.publicName ? { name: identity.name } : {}) }, SITE_URL),
        token,
      );
    }
    const issue = verdict ? await fileVerdict(verdict, id, token) : undefined;
    return { status: "filed", id, verified: true, ...(issue ? { url: issue.url, number: issue.number } : {}) };
  } catch {
    return { status: "upstream-error" };
  }
}

/** The main site's own state for a card sign-in (`s`, kep-tls.ts): the code, and the form's details if any. */
export interface CardState {
  v: 1;
  nonce: string;
  identity?: IdentityInput;
  verdict?: VerdictInput;
  /** The account signed in when the sign-in started (accounts.ts signInLawyer). */
  by?: string;
}

/**
 * Step 1 of a card sign-in: a fresh code bound to this browser, and the gateway's address with
 * `r` and `s` (kep-tls.ts). Without `identity` it is a returning lawyer's sign-in: the КЕП
 * holder must already be in the registry.
 */
export async function startCardKep(identity: IdentityInput | undefined, verdict: VerdictInput | undefined): Promise<{ url: string } | { status: "not-configured" | "rate-limited" }> {
  const secret = lawyerSecret();
  const gsecret = gatewaySecret();
  const origin = gatewayOrigin();
  if (!secret || !gsecret || !origin || !issuesConfigured()) return { status: "not-configured" };
  if (!kepLimiter.check(await clientIp())) return { status: "rate-limited" };
  const nonce = randomBytes(10).toString("hex");
  // only a form that named the account it joins may link the КЕП to it (the returning button doesn't)
  const by = identity ? (await accountSession())?.a : undefined;
  const s = seal(
    { v: 1, nonce, ...(identity ? { identity } : {}), ...(verdict ? { verdict } : {}), ...(by ? { by } : {}) } satisfies CardState,
    "kep-tls-state",
    secret,
    TLS_REQUEST_TTL,
  );
  await bindKep(nonce, secret);
  return { url: gatewayUrl(origin, nonce, s, gsecret) };
}

/**
 * Step 3 of a card sign-in: the gateway's answer `a` and the main site's own `s`, posted by the
 * gateway's page. Both carry the code bound to this browser's cookie; the code is used once. The
 * request's headers (X-Forwarded-Client-Cert above all) are never read: only the sealed answer
 * counts, and only the gateway can seal one (KEP_GATEWAY_SECRET).
 */
export async function submitCardKep(form: FormData): Promise<KepState> {
  const secret = lawyerSecret();
  const gsecret = gatewaySecret();
  if (!secret || !gsecret || !issuesConfigured()) return { status: "not-configured" };
  if (!kepUploadLimiter.check(await clientIp())) return { status: "rate-limited" };
  const raw = form.get("s");
  const state = isToken(raw) ? unseal<CardState>(raw, "kep-tls-state", secret) : undefined;
  const answer = readAssertion(form.get("a"), gsecret);
  if (!state || !answer || !same(answer.nonce, state.nonce)) return { status: "expired" };
  if (!(await boundKep(state.nonce, secret))) return { status: "expired" };
  if (!kepLedger.use(state.nonce, Date.now() + TLS_REQUEST_TTL)) return { status: "refused", reason: "replay" };
  await unbindKep();
  if (!answer.ok) return { status: "refused", reason: answer.reason };
  const person = answer.serial ? personKey(answer.serial, answer.name, secret) : undefined;

  if (!state.identity) {
    // a returning lawyer: an account this КЕП holder linked, or the registry knows the holder
    if (!person) return { status: "unknown" };
    const linked = (await accountOfHolder(person))?.lawyer;
    const found: [string, { route: Route }] | undefined =
      linked?.holder !== undefined && same(linked.holder, person) && !REGISTRY[linked.id]?.revoked
        ? [linked.id, linked]
        : Object.entries(REGISTRY).find(([, l]) => !l.revoked && l.holder !== undefined && same(l.holder, person));
    if (!found) return { status: "unknown" };
    try {
      await signInLawyer({ id: found[0], route: found[1].route, holder: person }, secret, state.by);
    } catch {
      return { status: "upstream-error" };
    }
    return { status: "filed", id: found[0], verified: true };
  }
  const { identity, verdict } = state;
  if (!namesMatch(answer.name, identity.name) && !namesMatch(identity.name, answer.name)) return { status: "refused", reason: "name-mismatch" };
  warnIfStale();
  return finishKep({ name: answer.name, tsp: answer.tsp, ...(person ? { person } : {}) }, identity, verdict, secret, state.by);
}
