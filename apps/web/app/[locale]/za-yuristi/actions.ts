// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { cookies, headers } from "next/headers";
import type { Unit } from "@murtvi/schema";
import { getAct, getFinding } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import {
  ROUTE_REGISTER_BG,
  ROUTE_REGISTER_URL,
  adjudicating,
  parseLawyerForm,
  registryIssue,
  verdictIssue,
  type LawyerErrors,
  type VerdictInput,
  type VerdictRecord,
} from "@/lib/lawyer";
import { findingFingerprint, lawyerId, lawyerSecret, seal, unseal } from "@/lib/lawyer-crypto";
import { decisionFor } from "@/lib/lawyer-data";
import { SESSION_COOKIE, currentSession, startSession, type ApproveToken, type EmailToken } from "@/lib/lawyer-session";
import { fileIssue, issuesConfigured, mailConfigured, sendMail, teamAddresses } from "@/lib/lawyer-transport";
import { createRateLimiter } from "@/lib/review";

const DAY = 24 * 60 * 60 * 1000;
const EMAIL_TTL = DAY;
const APPROVE_TTL = 30 * DAY;

export type VerdictState =
  | { status: "idle" }
  | { status: "filed"; url: string; number: number }
  | { status: "check-email"; email: string }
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

async function clientIp(): Promise<string> {
  const h = await headers();
  return (h.get("x-forwarded-for") ?? "").split(",")[0]?.trim() || h.get("x-real-ip") || "unknown";
}

export async function signOut(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}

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

async function fileVerdict(v: VerdictInput, reviewer: string, token: string | undefined): Promise<{ url: string; number: number } | undefined> {
  const rec = record(v, reviewer);
  if (!rec) return undefined;
  return fileIssue(verdictIssue(rec, getFinding(v.finding), SITE_URL), token);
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
  if (!mailConfigured()) return { status: "not-configured" };
  if (!mailLimiter.check(await clientIp()) || !mailLimiter.check(identity.email.toLowerCase())) return { status: "rate-limited" };
  const link = `${SITE_URL}/za-yuristi/potvardi?t=${seal({ identity, verdict: parsed.verdict } satisfies EmailToken, "email", secret, EMAIL_TTL)}`;
  try {
    await sendMail({
      to: [identity.email],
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
