// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { mkdirSync, readdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { IssueDraft } from "./lawyer";
import { createGithubIssue } from "./review-transport";

/**
 * Email for the lawyer channel, through Amazon SES (the SDK the review form already uses).
 * Configured by SES_REGION and LAWYER_MAIL_FROM (or REVIEW_NOTIFY_FROM), plus the usual AWS
 * credentials in the environment; the team's private copy goes to REVIEW_NOTIFY_TO
 * (docs/REVIEW-LAWYERS.md §5, owner setup).
 *
 * LAWYER_DRY_RUN=<dir> (previews and local runs only; never set in production) writes every
 * mail and issue as a JSON file in that folder instead of sending it, so the whole flow can be
 * walked and screenshotted without SES or GitHub.
 */

export function dryRunDir(env: NodeJS.ProcessEnv = process.env): string | undefined {
  return env.LAWYER_DRY_RUN || undefined;
}

function dryWrite(kind: "mail" | "issue", payload: object): number {
  const dir = dryRunDir()!;
  mkdirSync(dir, { recursive: true });
  const n = readdirSync(dir).length + 1;
  writeFileSync(path.join(dir, `${String(n).padStart(3, "0")}-${kind}.json`), JSON.stringify(payload, null, 2));
  return n;
}

/** Files a public issue (or, in a dry run, writes it down). */
export async function fileIssue(draft: IssueDraft, token: string | undefined): Promise<{ number: number; url: string }> {
  if (dryRunDir()) {
    const n = dryWrite("issue", draft);
    return { number: n, url: `https://github.com/alethialabs-io/koigonapisa/issues?dry-run=${n}` };
  }
  if (!token) throw new Error("no GitHub token");
  return createGithubIssue(draft, token);
}

/** Whether issues can be filed: a token, or a dry run. */
export function issuesConfigured(env: NodeJS.ProcessEnv = process.env): boolean {
  return Boolean(env.GITHUB_REVIEW_TOKEN || dryRunDir(env));
}

export interface Mail {
  to: string[];
  subject: string;
  text: string;
  replyTo?: string;
}

export function mailConfigured(env: NodeJS.ProcessEnv = process.env): boolean {
  return Boolean(dryRunDir(env) || (env.SES_REGION && (env.LAWYER_MAIL_FROM || env.REVIEW_NOTIFY_FROM)));
}

/** The team's private addresses, or none. */
export function teamAddresses(env: NodeJS.ProcessEnv = process.env): string[] {
  if (dryRunDir(env) && !env.REVIEW_NOTIFY_TO) return ["team@example.invalid"];
  return (env.REVIEW_NOTIFY_TO ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

/** Sends one mail. Throws when SES refuses it or is not configured. */
export async function sendMail(mail: Mail): Promise<void> {
  if (dryRunDir()) {
    dryWrite("mail", mail);
    return;
  }
  const region = process.env.SES_REGION;
  const from = process.env.LAWYER_MAIL_FROM || process.env.REVIEW_NOTIFY_FROM;
  if (!region || !from) throw new Error("mail not configured");
  const { SESv2Client, SendEmailCommand } = await import("@aws-sdk/client-sesv2");
  await new SESv2Client({ region }).send(
    new SendEmailCommand({
      FromEmailAddress: from,
      Destination: { ToAddresses: mail.to },
      ...(mail.replyTo ? { ReplyToAddresses: [mail.replyTo] } : {}),
      Content: {
        Simple: {
          Subject: { Data: mail.subject, Charset: "UTF-8" },
          Body: { Text: { Data: mail.text, Charset: "UTF-8" } },
        },
      },
    }),
  );
}
