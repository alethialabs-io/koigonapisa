// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Legal review channel (BLUEPRINT §4.1, review/README.md): validation, rate limiting and the
 * public GitHub issue body. Pure and unit-tested; transport lives in review-transport.ts. The
 * reviewer's email and the text of a conflict declaration are accepted for the team only and are
 * never part of anything this module renders.
 */

import { z } from "zod";

export const LIMITS = {
  target: 200,
  reasoning: 8000,
  reasoningMin: 20,
  sources: 4000,
  name: 120,
  conflictNote: 500,
  email: 254,
} as const;

/** Question 3 of the protocol (review/README.md §2). */
export const VERDICTS = ["confirm", "dispute", "unclear"] as const;
export type Verdict = (typeof VERDICTS)[number];

/** Questions 1 (reading) and 2 (facts). */
export const ANSWERS = ["yes", "no", "unclear"] as const;
export type Answer = (typeof ANSWERS)[number];

/** The reviewer's profession, as stable keys; the labels live in the messages. */
export const ROLES = ["attorney", "in-house-counsel", "magistrate", "academic", "law-student", "other"] as const;
export type Role = (typeof ROLES)[number];

/** Bulgarian role names for the public issue (the UI reads them from the messages). */
export const ROLE_BG: Record<Role, string> = {
  attorney: "адвокат",
  "in-house-counsel": "юрисконсулт",
  magistrate: "магистрат",
  academic: "преподавател/изследовател",
  "law-student": "студент по право",
  other: "друго",
};

const trimmed = (max: number) => z.string().trim().max(max);
const optional = (max: number) =>
  trimmed(max)
    .optional()
    .transform((v) => (v ? v : undefined));

/** A reason is required for a `no` to either question and for a `dispute` (README §2). */
export function needsReason(a: { reading?: string; facts?: string; verdict?: string }): boolean {
  return a.reading === "no" || a.facts === "no" || a.verdict === "dispute";
}

export const ReviewInput = z
  .object({
    reading: z.enum(ANSWERS),
    facts: z.enum(ANSWERS),
    verdict: z.enum(VERDICTS),
    target: trimmed(LIMITS.target).min(1).regex(/^[a-z0-9][a-z0-9_\-/]*$/, "target"),
    reasoning: optional(LIMITS.reasoning),
    sources: optional(LIMITS.sources),
    name: optional(LIMITS.name),
    role: z.enum(ROLES),
    conflict: z.boolean(),
    conflictNote: optional(LIMITS.conflictNote),
    email: z
      .string()
      .trim()
      .max(LIMITS.email)
      .optional()
      .transform((v) => (v ? v : undefined))
      .pipe(z.email().optional()),
    /** Honeypot. Humans never see it; anything in it marks the submission as automated. */
    website: z.string().max(500).optional(),
  })
  .superRefine((v, ctx) => {
    if (needsReason(v) && (v.reasoning ?? "").length < LIMITS.reasoningMin)
      ctx.addIssue({ code: "custom", path: ["reasoning"], message: "reasonRequired" });
    if (v.conflict && !v.conflictNote) ctx.addIssue({ code: "custom", path: ["conflictNote"], message: "required" });
  })
  // A note without the box ticked is not a declaration.
  .transform((v) => (v.conflict ? v : { ...v, conflictNote: undefined }));
export type ReviewInput = z.infer<typeof ReviewInput>;

export type FieldErrors = Partial<Record<keyof ReviewInput, string>>;

/** Read and validate a FormData submission. */
export function parseReview(form: FormData): { ok: true; data: ReviewInput } | { ok: false; errors: FieldErrors } {
  const get = (k: string) => {
    const v = form.get(k);
    return typeof v === "string" ? v : undefined;
  };
  const res = ReviewInput.safeParse({
    reading: get("reading"),
    facts: get("facts"),
    verdict: get("verdict"),
    target: get("target"),
    reasoning: get("reasoning"),
    sources: get("sources"),
    name: get("name"),
    role: get("role"),
    conflict: ["on", "yes", "true"].includes(get("conflict") ?? ""),
    conflictNote: get("conflictNote"),
    email: get("email"),
    website: get("website"),
  });
  if (res.success) return { ok: true, data: res.data };
  const errors: FieldErrors = {};
  for (const issue of res.error.issues) {
    const key = issue.path[0] as keyof ReviewInput | undefined;
    if (key && !errors[key]) errors[key] = issue.code === "custom" ? issue.message : issue.code;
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

const ANSWER_BG: Record<Answer, string> = { yes: "да", no: "не", unclear: "неясно" };

/** Precedes the machine-readable block in the issue body; scripts/collect-reviews.py looks for it. */
export const REVIEW_MARKER = "<!-- koigonapisa:review v1 -->";

/** The machine-readable answer carried by every review issue (scripts/collect-reviews.py). */
export interface ReviewRecord {
  v: 1;
  /** `f:<finding id>` for a finding, `u:<act>[/<unit>]` for a provision or an act. */
  item: string;
  verdict: Verdict;
  reading: Answer;
  facts: Answer;
  role: Role;
  conflict: boolean;
  reason: string | null;
  sources: string[];
  /** The name as given, or "anonymous". */
  reviewer: string;
}

export function reviewRecord(input: Omit<ReviewInput, "email" | "website" | "conflictNote">, isFinding: boolean): ReviewRecord {
  return {
    v: 1,
    item: `${isFinding ? "f" : "u"}:${input.target}`,
    verdict: input.verdict,
    reading: input.reading,
    facts: input.facts,
    role: input.role,
    conflict: input.conflict,
    reason: input.reasoning ?? null,
    sources: (input.sources ?? "")
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean),
    reviewer: input.name ?? "anonymous",
  };
}

/**
 * The record as a fenced JSON block. Backticks and @ are escaped as JSON \u escapes, so text a
 * reviewer typed can neither close the fence nor mention anyone, and still parses back exactly.
 */
export function recordBlock(rec: ReviewRecord): string {
  const json = JSON.stringify(rec, null, 2).replace(/`/g, "\\u0060").replace(/@/g, "\\u0040");
  return [REVIEW_MARKER, "```json", json, "```"].join("\n");
}

/** Reads the record back from an issue body; undefined when there is none or it is malformed. */
export function parseRecordBlock(body: string): ReviewRecord | undefined {
  const at = body.indexOf(REVIEW_MARKER);
  if (at < 0) return undefined;
  const m = /^\s*```json\r?\n([\s\S]*?)\r?\n```/.exec(body.slice(at + REVIEW_MARKER.length));
  if (!m) return undefined;
  try {
    const rec = JSON.parse(m[1]!) as ReviewRecord;
    if (rec?.v !== 1 || typeof rec.item !== "string" || !VERDICTS.includes(rec.verdict)) return undefined;
    return rec;
  } catch {
    return undefined;
  }
}

export interface IssueDraft {
  title: string;
  body: string;
  labels: string[];
}

/**
 * The public GitHub issue for a review: the human-readable answers, the machine-readable record
 * and the target's JSON (so the trail is auditable). NEVER the email address, and never the text
 * of a conflict declaration (README §6): only that one was declared.
 */
export function buildIssue(
  input: Omit<ReviewInput, "email" | "website"> & { email?: string },
  targetJson: unknown,
  siteUrl: string,
  opts: { isFinding?: boolean } = {},
): IssueDraft {
  const who = [input.name ? fence(input.name) : "анонимен / anonymous", ROLE_BG[input.role]].join(", ");
  const rec = reviewRecord(input, opts.isFinding ?? false);
  const body = [
    `**Обект / Target:** \`${input.target}\``,
    `**1. Прочит / Reading:** \`${input.reading}\` (${ANSWER_BG[input.reading]})`,
    `**2. Факти / Facts:** \`${input.facts}\` (${ANSWER_BG[input.facts]})`,
    `**3. Присъда / Verdict:** \`${input.verdict}\``,
    `**Рецензент / Reviewer:** ${who}`,
    `**Конфликт на интереси / Conflict of interest:** ${input.conflict ? "деклариран / declared" : "няма / none"}`,
    "",
    ...(input.reasoning ? ["### Правни мотиви / Legal reasoning", "", fence(input.reasoning), ""] : []),
    ...(input.sources ? ["### Източници / Sources", "", fence(input.sources), ""] : []),
    "### Отговор (за скриптове) / Answer (machine-readable)",
    "",
    recordBlock(rec),
    "",
    "### Обект (JSON към момента на прегледа) / Target JSON at review time",
    "",
    "```json",
    JSON.stringify(targetJson ?? { id: input.target, note: "not found in the current export" }, null, 2),
    "```",
    "",
    `Подадено през ${siteUrl}/pregled. Имейлът на рецензента и текстът на декларацията за конфликт, ако са посочени, не се публикуват.`,
    `Submitted via ${siteUrl}/pregled. The reviewer's email and the text of a conflict declaration, if given, are never published.`,
  ].join("\n");
  return {
    title: `[${VERDICT_TITLE[input.verdict]}] ${input.target}`,
    body,
    labels: ["legal-review", input.verdict],
  };
}
