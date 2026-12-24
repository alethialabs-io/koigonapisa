// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { randomBytes } from "node:crypto";
import { getFinding } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { parseLawyerForm, registryIssue, type LawyerErrors } from "@/lib/lawyer";
import { lawyerSecret, seal, unseal } from "@/lib/lawyer-crypto";
import { KEP_TTL, kepCode, kepPdf, kepStatement, type KepChallenge } from "@/lib/lawyer-kep";
import { accountSession, endSession } from "@/lib/accounts";
import { bindKep, currentSession, type ApproveToken, type KepToken } from "@/lib/lawyer-session";
import { fileIssue, issuesConfigured } from "@/lib/lawyer-transport";
import { clientIp, fileVerdict, kepLimiter, startCardKep } from "@/lib/lawyer-flow";
import { redirect } from "next/navigation";
import { lookupRoute } from "@/lib/lawyer-register";
import { createRateLimiter } from "@/lib/review";


export type { KepState } from "@/lib/lawyer-flow";

export type VerdictState =
  | { status: "idle" }
  | { status: "filed"; url: string; number: number }
  /** The card route: the browser goes to the КЕП gateway (lib/kep-tls.ts). */
  | { status: "card"; url: string }
  /** Step 2 of a КЕП sign-in: sign this statement and upload it. */
  | { status: "kep"; token: string; statement: string; pdf: string; code: string; expires: number }
  | { status: "invalid"; errors: LawyerErrors; values: Record<string, string> }
  | { status: "rate-limited" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

export type ApproveState = { status: "idle" } | { status: "approved"; url: string; id: string } | { status: "expired" } | { status: "upstream-error" };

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
  await endSession();
}

function echo(form: FormData): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of form.entries()) if (k !== "website" && !k.startsWith("$") && typeof v === "string") out[k] = v.slice(0, 2000);
  return out;
}

/**
 * „Изпратете“ on a finding: filed at once for a signed-in lawyer (an account a КЕП made a
 * lawyer's). Anyone else gives their register and number and proves them with a КЕП (card or
 * signed file); the answer waits for that. A reader's account without a КЕП can't answer.
 */
export async function submitVerdict(_prev: VerdictState, form: FormData): Promise<VerdictState> {
  const session = await currentSession({ fresh: true });
  const parsed = parseLawyerForm(form, !session);
  if (!parsed.ok) return { status: "invalid", errors: parsed.errors, values: echo(form) };
  if (!getFinding(parsed.verdict.finding)) return { status: "invalid", errors: { finding: "finding" }, values: echo(form) };
  const honeypot = form.get("website");
  if (typeof honeypot === "string" && honeypot.trim()) return { status: "filed", url: "", number: 0 };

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
    const by = (await accountSession())?.a;
    const token = seal({ challenge, identity, verdict: parsed.verdict, ...(by ? { by } : {}) } satisfies KepToken, "kep", secret, KEP_TTL, now);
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
  return { status: "invalid", errors: { finding: "finding" }, values: echo(form) };
}

/**
 * The maintainer's link: the lawyer is in the register. Record it publicly by pseudonym (with the
 * КЕП holder's key, so their next КЕП sign-in opens the session) and file the answer that waited.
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
    return { status: "approved", url: issue.url, id: data.id };
  } catch {
    return { status: "upstream-error" };
  }
}
