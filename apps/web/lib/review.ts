// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Legal review channel (BLUEPRINT §4.1): validation, rate limiting and the public GitHub issue
 * body. Pure and unit-tested; transport lives in review-transport.ts. The reviewer's email is
 * accepted for a private reply and is never part of anything this module renders.
 */

import { z } from "zod";

export const LIMITS = {
  target: 200,
  reasoning: 8000,
  reasoningMin: 20,
  sources: 4000,
  name: 120,
  role: 120,
  email: 254,
} as const;

export const VERDICTS = ["confirm", "dispute", "unclear"] as const;
export type Verdict = (typeof VERDICTS)[number];

const trimmed = (max: number) => z.string().trim().max(max);
const optional = (max: number) =>
  trimmed(max)
    .optional()
    .transform((v) => (v ? v : undefined));

export const ReviewInput = z.object({
  verdict: z.enum(VERDICTS),
  target: trimmed(LIMITS.target).min(1).regex(/^[a-z0-9][a-z0-9_\-/]*$/, "target"),
  reasoning: trimmed(LIMITS.reasoning).min(LIMITS.reasoningMin),
  sources: optional(LIMITS.sources),
  name: optional(LIMITS.name),
  role: optional(LIMITS.role),
  email: z
    .string()
    .trim()
    .max(LIMITS.email)
    .optional()
    .transform((v) => (v ? v : undefined))
    .pipe(z.email().optional()),
  /** Honeypot. Humans never see it; anything in it marks the submission as automated. */
  website: z.string().max(500).optional(),
});
export type ReviewInput = z.infer<typeof ReviewInput>;

export type FieldErrors = Partial<Record<keyof ReviewInput, string>>;

/** Read and validate a FormData submission. */
export function parseReview(form: FormData): { ok: true; data: ReviewInput } | { ok: false; errors: FieldErrors } {
  const get = (k: string) => {
    const v = form.get(k);
    return typeof v === "string" ? v : undefined;
  };
  const res = ReviewInput.safeParse({
    verdict: get("verdict"),
    target: get("target"),
    reasoning: get("reasoning") ?? "",
    sources: get("sources"),
    name: get("name"),
    role: get("role"),
    email: get("email"),
    website: get("website"),
  });
  if (res.success) return { ok: true, data: res.data };
  const errors: FieldErrors = {};
  for (const issue of res.error.issues) {
    const key = issue.path[0] as keyof ReviewInput | undefined;
    if (key && !errors[key]) errors[key] = issue.code;
  }
  return { ok: false, errors };
}

export function isBot(data: Pick<ReviewInput, "website">): boolean {
  return Boolean(data.website && data.website.trim() !== "");
}

/** Fixed-window per-key limiter, in memory (per server instance). */
export function createRateLimiter(opts: { limit: number; windowMs: number; now?: () => number }) {
  const hits = new Map<string, { count: number; reset: number }>();
  const now = opts.now ?? Date.now;
  return {
    /** Records a hit; returns false when the key is over its limit for the window. */
    check(key: string): boolean {
      const t = now();
      const cur = hits.get(key);
      if (!cur || t >= cur.reset) {
        hits.set(key, { count: 1, reset: t + opts.windowMs });
        if (hits.size > 10_000) for (const [k, v] of hits) if (t >= v.reset) hits.delete(k);
        return true;
      }
      cur.count += 1;
      return cur.count <= opts.limit;
    },
  };
}

/** Neutralise Markdown/HTML that could ping people or break the issue layout. */
function fence(text: string): string {
  return text.replace(/@/g, "@​").replace(/```/g, "ˋˋˋ");
}

const VERDICT_TITLE: Record<Verdict, string> = {
  confirm: "Потвърждение / Confirm",
  dispute: "Оспорване / Dispute",
  unclear: "Неясно / Unclear",
};

export interface IssueDraft {
  title: string;
  body: string;
  labels: string[];
}

/**
 * The public GitHub issue for a review. Includes the target's JSON (so the trail is
 * auditable) and NEVER the email address.
 */
export function buildIssue(input: Omit<ReviewInput, "email" | "website"> & { email?: string }, targetJson: unknown, siteUrl: string): IssueDraft {
  const who = [input.name, input.role].filter(Boolean).map((s) => fence(s!)).join(", ");
  const body = [
    `**Присъда / Verdict:** \`${input.verdict}\``,
    `**Обект / Target:** \`${input.target}\``,
    `**Рецензент / Reviewer:** ${who || "анонимен / anonymous"}`,
    "",
    "### Правни мотиви / Legal reasoning",
    "",
    fence(input.reasoning),
    "",
    ...(input.sources ? ["### Източници / Sources", "", fence(input.sources), ""] : []),
    "### Обект (JSON към момента на прегледа) / Target JSON at review time",
    "",
    "```json",
    JSON.stringify(targetJson ?? { id: input.target, note: "not found in the current export" }, null, 2),
    "```",
    "",
    `Подадено през ${siteUrl}/pregled. Имейлът на рецензента, ако е посочен, не се публикува.`,
    `Submitted via ${siteUrl}/pregled. The reviewer's email, if given, is never published.`,
  ].join("\n");
  return {
    title: `[${VERDICT_TITLE[input.verdict]}] ${input.target}`,
    body,
    labels: ["legal-review", input.verdict],
  };
}
