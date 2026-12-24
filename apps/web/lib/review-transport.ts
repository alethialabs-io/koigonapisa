// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import type { IssueDraft, ReviewInput } from "./review";

export const REVIEW_REPO = process.env.GITHUB_REVIEW_REPO ?? "alethialabs-io/koigonapisa";

/** Files the public issue via the GitHub REST API. Throws on any non-2xx answer. */
export async function createGithubIssue(draft: IssueDraft, token: string): Promise<{ number: number; url: string }> {
  const res = await fetch(`https://api.github.com/repos/${REVIEW_REPO}/issues`, {
    method: "POST",
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${token}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
      "User-Agent": "koigonapisa-review",
    },
    body: JSON.stringify(draft),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`GitHub ${res.status}`);
  const json = (await res.json()) as { number: number; html_url: string };
  return { number: json.number, url: json.html_url };
}

/**
 * Sends the reviewer's email, reasoning and conflict declaration privately to the team through
 * Amazon SES, when SES_REGION, REVIEW_NOTIFY_TO and REVIEW_NOTIFY_FROM are configured and there
 * is something private to send. Never throws: the public issue is the record, the mail is a
 * courtesy.
 */
export async function notifyPrivately(input: ReviewInput, issueUrl: string): Promise<boolean> {
  const region = process.env.SES_REGION;
  const to = process.env.REVIEW_NOTIFY_TO;
  const from = process.env.REVIEW_NOTIFY_FROM;
  if (!region || !to || !from || (!input.email && !input.conflictNote)) return false;
  try {
    const { SESv2Client, SendEmailCommand } = await import("@aws-sdk/client-sesv2");
    const client = new SESv2Client({ region });
    await client.send(
      new SendEmailCommand({
        FromEmailAddress: from,
        Destination: { ToAddresses: to.split(",").map((s) => s.trim()) },
        ...(input.email ? { ReplyToAddresses: [input.email] } : {}),
        Content: {
          Simple: {
            Subject: { Data: `Legal review: ${input.verdict} · ${input.target}`, Charset: "UTF-8" },
            Body: {
              Text: {
                Charset: "UTF-8",
                Data: [
                  `Reviewer email (private): ${input.email ?? "-"}`,
                  `Name/role: ${[input.name, input.role].filter(Boolean).join(", ") || "-"}`,
                  `Conflict of interest (private): ${input.conflictNote ?? "none declared"}`,
                  `Public issue: ${issueUrl}`,
                  "",
                  input.reasoning ?? "",
                ].join("\n"),
              },
            },
          },
        },
      }),
    );
    return true;
  } catch {
    return false;
  }
}
