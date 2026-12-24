// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { randomBytes } from "node:crypto";
import { z } from "zod";
import { cookies } from "next/headers";
import { getFinding } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { parseLawyerForm, registryIssue, type LawyerErrors } from "@/lib/lawyer";
import { lawyerId, lawyerSecret, seal, unseal } from "@/lib/lawyer-crypto";
import { KEP_TTL, kepCode, kepPdf, kepStatement, type KepChallenge } from "@/lib/lawyer-kep";
import {
  SESSION_COOKIE,
  bindKep,
  currentSession,
  startSession,
  type ApproveToken,
  type EmailToken,
  type GrantToken,
  type KepToken,
} from "@/lib/lawyer-session";
import { fileIssue, issuesConfigured, mailConfigured, sendMail } from "@/lib/lawyer-transport";
import { REGISTRY } from "@/lib/lawyer-data";
import { askMaintainer, clientIp, fileVerdict, kepLimiter, startCardKep } from "@/lib/lawyer-flow";
import { redirect } from "next/navigation";
import { lookupRoute } from "@/lib/lawyer-register";
import { createRateLimiter } from "@/lib/review";

const EMAIL_TTL = 24 * 60 * 60 * 1000;
const GRANT_TTL = 7 * EMAIL_TTL;

export type { KepState } from "@/lib/lawyer-flow";

export type VerdictState =
  | { status: "idle" }
  | { status: "filed"; url: string; number: number }
  | { status: "check-email"; email: string }
  /** The number is already verified for someone: only a КЕП can sign in under it. */
  | { status: "use-kep" }
  /** The card route: the browser goes to the КЕП gateway (lib/kep-tls.ts). */
  | { status: "card"; url: string }
  /** Step 2 of a КЕП sign-in: sign this statement and upload it. */
  | { status: "kep"; token: string; statement: string; pdf: string; code: string; expires: number }
  | { status: "invalid"; errors: LawyerErrors; values: Record<string, string> }
  | { status: "rate-limited" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

export type ConfirmState =
  | { status: "idle" }
  | { status: "done"; id: string; issueUrl?: string; finding?: string }
  /** Confirmed; the team checks the number before anything counts. */
  | { status: "pending" }
  | { status: "use-kep" }
  | { status: "expired" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

export type ApproveState = { status: "idle" } | { status: "approved"; url: string; id: string } | { status: "expired" } | { status: "upstream-error" };

const mailLimiter = createRateLimiter({ limit: 5, windowMs: 60 * 60 * 1000 });
const verdictLimiter = createRateLimiter({ limit: 60, windowMs: 60 * 60 * 1000 });

/**
 * „Вход с КЕП“ for a lawyer the registry already knows: to the gateway, which asks the browser for
 * the card's certificate. A holder nobody verified yet lands on the outcome page, which says so.
 */
export async function cardSignIn(): Promise<void> {
  const started = await startCardKep(undefined, undefined);
  if (!("url" in started)) redirect(`/za-yuristi/vhod?e=${started.status}`);
  redirect(started.url);
}

export async function signOut(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}

function echo(form: FormData): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of form.entries()) if (k !== "website" && !k.startsWith("$") && typeof v === "string") out[k] = v.slice(0, 2000);
  return out;
}

/** „Изпратете“ on a finding: filed at once for a signed-in lawyer, else confirmed by email first. */
export async function submitVerdict(_prev: VerdictState, form: FormData): Promise<VerdictState> {
  const session = await currentSession();
  const parsed = parseLawyerForm(form, !session);
  if (!parsed.ok) return { status: "invalid", errors: parsed.errors, values: echo(form) };
  if (!getFinding(parsed.verdict.finding)) return { status: "invalid", errors: { finding: "finding" }, values: echo(form) };
  const honeypot = form.get("website");
  if (typeof honeypot === "string" && honeypot.trim()) return session ? { status: "filed", url: "", number: 0 } : { status: "check-email", email: "" };

  const secret = lawyerSecret();
  const token = process.env.GITHUB_REVIEW_TOKEN;
  if (!secret || !issuesConfigured()) return { status: "not-configured" };

  if (session) {
    if (!verdictLimiter.check(session.id)) return { status: "rate-limited" };
    try {
      const issue = await fileVerdict(parsed.verdict, session.id, token);
      return issue ? { status: "filed", ...issue } : { status: "upstream-error" };
    } catch {
      return { status: "upstream-error" };
    }
  }

  const identity = parsed.identity!;
  if (parsed.how === "card") {
    if (!lookupRoute(identity.route) && !identity.email) return { status: "invalid", errors: { email: "too_small" }, values: echo(form) };
    const started = await startCardKep(identity, parsed.verdict);
    return "url" in started ? { status: "card", url: started.url } : started;
  }
  if (parsed.how === "kep") {
    // no register to look the number up in: a maintainer checks, and writes to this address
    if (!lookupRoute(identity.route) && !identity.email) return { status: "invalid", errors: { email: "too_small" }, values: echo(form) };
    if (!kepLimiter.check(await clientIp())) return { status: "rate-limited" };
    const now = Date.now();
    const challenge: KepChallenge = {
      v: 1,
      nonce: randomBytes(10).toString("hex"),
      issued: now,
      expires: now + KEP_TTL,
      name: identity.name,
      route: identity.route,
      number: identity.number,
    };
    const token = seal({ challenge, identity, verdict: parsed.verdict } satisfies KepToken, "kep", secret, KEP_TTL, now);
    await bindKep(challenge.nonce, secret);
    return {
      status: "kep",
      token,
      statement: kepStatement(challenge),
      pdf: Buffer.from(kepPdf(challenge)).toString("base64"),
      code: kepCode(challenge.nonce),
      expires: challenge.expires,
    };
  }
  if (!mailConfigured() || !identity.email) return { status: "not-configured" };
  // a number already verified for someone: an email can't claim it, only that person's КЕП can
  if (REGISTRY[lawyerId(identity.route, identity.number, secret)]) return { status: "use-kep" };
  if (!mailLimiter.check(await clientIp()) || !mailLimiter.check(identity.email.toLowerCase())) return { status: "rate-limited" };
  const link = `${SITE_URL}/za-yuristi/potvardi?t=${seal({ identity, verdict: parsed.verdict } satisfies EmailToken, "email", secret, EMAIL_TTL)}`;
  try {
    await sendMail({
      to: [identity.email!],
      subject: "Потвърдете имейла си – koigonapisa.bg",
      text: [
        `Здравейте, ${identity.name},`,
        "",
        "Отворете тази връзка, за да потвърдите имейла си и да изпратите отговора си:",
        link,
        "",
        "Връзката важи 24 часа. Ако не сте вие, просто не правете нищо.",
        "",
        "koigonapisa.bg",
      ].join("\n"),
    });
  } catch {
    return { status: "upstream-error" };
  }
  return { status: "check-email", email: identity.email };
}

/**
 * The email link's button. An email proves only access to a mailbox, never who holds a register
 * number: no session yet, nothing public. The team gets the details and an approval link, which
 * carries the answer; it is filed, and the lawyer gets a sign-in link, only on approval.
 */
export async function confirmEmail(_prev: ConfirmState, form: FormData): Promise<ConfirmState> {
  const secret = lawyerSecret();
  if (!secret || !issuesConfigured()) return { status: "not-configured" };
  const raw = form.get("t");
  const data = typeof raw === "string" ? unseal<EmailToken>(raw, "email", secret) : undefined;
  if (!data) return { status: "expired" };
  const { identity, verdict } = data;
  const id = lawyerId(identity.route, identity.number, secret);
  if (REGISTRY[id]) return { status: "use-kep" };
  try {
    await askMaintainer({ id, identity, verdict, taken: false }, secret);
    return { status: "pending" };
  } catch {
    return { status: "upstream-error" };
  }
}

/** The sign-in link a lawyer gets after the approval: start the session under their number. */
export async function signInWithGrant(_prev: ConfirmState, form: FormData): Promise<ConfirmState> {
  const secret = lawyerSecret();
  if (!secret) return { status: "not-configured" };
  const raw = form.get("t");
  const data = typeof raw === "string" ? unseal<GrantToken>(raw, "grant", secret) : undefined;
  if (!data) return { status: "expired" };
  await startSession({ id: data.id, route: data.route }, secret);
  return { status: "done", id: data.id };
}

/**
 * The maintainer's link: the lawyer is in the register. Record it publicly by pseudonym, file the
 * answer that waited, and send the sign-in link to the address the maintainer entered after
 * confirming it through the register's contact details (none entered: no link).
 */
export async function approveLawyer(_prev: ApproveState, form: FormData): Promise<ApproveState> {
  const secret = lawyerSecret();
  const token = process.env.GITHUB_REVIEW_TOKEN;
  const raw = form.get("t");
  const data = secret && typeof raw === "string" ? unseal<ApproveToken>(raw, "approve", secret) : undefined;
  if (!secret || !data || !issuesConfigured()) return { status: "expired" };
  try {
    const issue = await fileIssue(
      registryIssue(
        { v: 1, id: data.id, route: data.route, by: "maintainer", ...(data.name ? { name: data.name } : {}), ...(data.holder ? { holder: data.holder } : {}) },
        SITE_URL,
      ),
      token,
    );
    if (data.verdict) await fileVerdict(data.verdict, data.id, token);
    // the sign-in link goes only to the address the maintainer confirmed through the register's
    // contact details, never to an address someone typed into the form
    const confirmed = z.email().max(254).safeParse(String(form.get("email") ?? "").trim());
    if (confirmed.success && mailConfigured()) {
      const link = `${SITE_URL}/za-yuristi/potvardi?g=${seal({ id: data.id, route: data.route } satisfies GrantToken, "grant", secret, GRANT_TTL)}`;
      await sendMail({
        to: [confirmed.data],
        subject: "Проверени сте – koigonapisa.bg",
        text: [
          "Здравейте,",
          "",
          "Проверихме номера ви в регистъра. Отговорът ви е записан.",
          "Влезте от тази връзка, за да отговаряте с едно натискане:",
          link,
          "",
          "Връзката важи 7 дни.",
          "",
          "koigonapisa.bg",
        ].join("\n"),
      });
    }
    return { status: "approved", url: issue.url, id: data.id };
  } catch {
    return { status: "upstream-error" };
  }
}
