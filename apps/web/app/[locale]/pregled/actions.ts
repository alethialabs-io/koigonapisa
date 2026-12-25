// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { headers } from "next/headers";
import { getAct, getFinding, getUnit } from "@/lib/data";
import { SITE_URL } from "@/lib/format";
import { buildIssue, createRateLimiter, isBot, parseReview, type FieldErrors } from "@/lib/review";
import { createGithubIssue, notifyPrivately } from "@/lib/review-transport";

export type ReviewState =
  | { status: "idle" }
  | { status: "ok"; number: number; url: string }
  | { status: "invalid"; errors: FieldErrors; values: Record<string, string> }
  | { status: "rate-limited" }
  | { status: "not-configured" }
  | { status: "upstream-error" };

const limiter = createRateLimiter({ limit: 5, windowMs: 60 * 60 * 1000 });

/** What the review is about, as JSON for the public issue: a finding, a provision or an act. */
function targetJson(target: string): unknown {
  const finding = getFinding(target);
  if (finding) return finding;
  const [act, ...rest] = target.split("/");
  if (!act) return undefined;
  if (rest.length === 0) return getAct(act)?.summary;
  return getUnit(act, rest.join("/"));
}

/** The submitted fields, echoed back so an invalid form keeps its answers. Never the honeypot. */
function echo(form: FormData): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of form.entries()) if (k !== "website" && !k.startsWith("$") && typeof v === "string") out[k] = v.slice(0, 8000);
  return out;
}

export async function submitReview(_prev: ReviewState, form: FormData): Promise<ReviewState> {
  const parsed = parseReview(form);
  if (!parsed.ok) return { status: "invalid", errors: parsed.errors, values: echo(form) };
  const data = parsed.data;
  // A filled honeypot gets a convincing no-op, never an issue.
  if (isBot(data)) return { status: "ok", number: 0, url: "" };

  const h = await headers();
  const ip = (h.get("x-forwarded-for") ?? "").split(",")[0]?.trim() || h.get("x-real-ip") || "unknown";
  if (!limiter.check(ip)) return { status: "rate-limited" };

  const token = process.env.GITHUB_REVIEW_TOKEN;
  if (!token) return { status: "not-configured" };

  const draft = buildIssue(data, targetJson(data.target), SITE_URL, { isFinding: Boolean(getFinding(data.target)) });
  try {
    const issue = await createGithubIssue(draft, token);
    await notifyPrivately(data, issue.url);
    return { status: "ok", number: issue.number, url: issue.url };
  } catch {
    return { status: "upstream-error" };
  }
}
