// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { randomBytes } from "node:crypto";
import { cookies } from "next/headers";
import { getFinding } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { ROUTE_REGISTER_BG, ROUTE_REGISTER_URL, parseLawyerForm, registryIssue, type LawyerErrors } from "@/lib/lawyer";
import { lawyerId, lawyerSecret, seal, unseal } from "@/lib/lawyer-crypto";
import { KEP_TTL, kepCode, kepPdf, kepStatement, type KepChallenge } from "@/lib/lawyer-kep";
import { SESSION_COOKIE, bindKep, currentSession, startSession, type ApproveToken, type EmailToken, type KepToken } from "@/lib/lawyer-session";
import { fileIssue, issuesConfigured, mailConfigured, sendMail, teamAddresses } from "@/lib/lawyer-transport";
import { APPROVE_TTL, clientIp, fileVerdict, kepLimiter } from "@/lib/lawyer-flow";
import { createRateLimiter } from "@/lib/review";

const EMAIL_TTL = 24 * 60 * 60 * 1000;

export type { KepState } from "@/lib/lawyer-flow";

export type VerdictState =
  | { status: "idle" }
  | { status: "filed"; url: string; number: number }
  | { status: "check-email"; email: string }
  /** Step 2 of a КЕП sign-in: sign this statement and upload it. */
  | { status: "kep"; token: string; statement: string; pdf: string; code: string; expires: number }
  | { status: "invalid"; errors: LawyerErrors; values: Record<string, string> }
  | { status: "rate-limited" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

export type ConfirmState =
  | { status: "idle" }
  | { status: "done"; id: string; issueUrl?: string; finding?: string }
  | { status: "expired" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

export type ApproveState = { status: "idle" } | { status: "approved"; url: string; id: string } | { status: "expired" } | { status: "upstream-error" };

const mailLimiter = createRateLimiter({ limit: 5, windowMs: 60 * 60 * 1000 });
const verdictLimiter = createRateLimiter({ limit: 60, windowMs: 60 * 60 * 1000 });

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
  if (parsed.how === "kep") {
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

/** The email link's button: start the session, tell the team privately, file what was waiting. */
export async function confirmEmail(_prev: ConfirmState, form: FormData): Promise<ConfirmState> {
  const secret = lawyerSecret();
  const token = process.env.GITHUB_REVIEW_TOKEN;
  if (!secret || !issuesConfigured()) return { status: "not-configured" };
  const raw = form.get("t");
  const data = typeof raw === "string" ? unseal<EmailToken>(raw, "email", secret) : undefined;
  if (!data) return { status: "expired" };
  const { identity, verdict } = data;
  const id = lawyerId(identity.route, identity.number, secret);
  await startSession({ id, route: identity.route }, secret);

  const approve = `${SITE_URL}/za-yuristi/odobri?t=${seal(
    { id, route: identity.route, ...(identity.publicName ? { name: identity.name } : {}) } satisfies ApproveToken,
    "approve",
    secret,
    APPROVE_TTL,
  )}`;
  const team = teamAddresses();
  const selfCheck = identity.publicName && identity.route === "advocate";
  try {
    if (team.length && mailConfigured()) {
      await sendMail({
        to: team,
        replyTo: identity.email,
        subject: `Юрист за проверка: ${id}`,
        text: [
          "Лични данни, само за екипа. Не ги публикувайте.",
          "",
          `Име: ${identity.name}`,
          `Регистър: ${ROUTE_REGISTER_BG[identity.route]}`,
          `Номер: ${identity.number}`,
          `Имейл: ${identity.email}`,
          `Да бъде посочен публично: ${identity.publicName ? "да" : "не"}`,
          `Псевдоним: ${id}`,
          "",
          selfCheck
            ? "Автоматичната проверка в регистъра на адвокатите ще потърси номера (verify-lawyers). Одобрете ръчно само ако тя не успее."
            : `Проверете в регистъра${ROUTE_REGISTER_URL[identity.route] ? ` (${ROUTE_REGISTER_URL[identity.route]})` : ""}, че номерът е на това име, и одобрете:`,
          approve,
        ].join("\n"),
      });
    }
    if (selfCheck) {
      await fileIssue(
        registryIssue({ v: 1, id, route: identity.route, by: "register", name: identity.name, number: identity.number }, SITE_URL),
        token,
      );
    }
    const issue = verdict ? await fileVerdict(verdict, id, token) : undefined;
    return { status: "done", id, ...(issue ? { issueUrl: issue.url } : {}), ...(verdict ? { finding: verdict.finding } : {}) };
  } catch {
    return { status: "upstream-error" };
  }
}

/** The maintainer's link: the lawyer is in the register; record it publicly by pseudonym. */
export async function approveLawyer(_prev: ApproveState, form: FormData): Promise<ApproveState> {
  const secret = lawyerSecret();
  const token = process.env.GITHUB_REVIEW_TOKEN;
  const raw = form.get("t");
  const data = secret && typeof raw === "string" ? unseal<ApproveToken>(raw, "approve", secret) : undefined;
  if (!data || !issuesConfigured()) return { status: "expired" };
  try {
    const issue = await fileIssue(
      registryIssue({ v: 1, id: data.id, route: data.route, by: "maintainer", ...(data.name ? { name: data.name } : {}) }, SITE_URL),
      token,
    );
    return { status: "approved", url: issue.url, id: data.id };
  } catch {
    return { status: "upstream-error" };
  }
}
