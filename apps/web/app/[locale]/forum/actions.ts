// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use server";

import { redirect } from "next/navigation";
import { getFinding } from "@/lib/data";
import { forumOn, problemThreadId, safeBack } from "@/lib/forum";
import { createThread, moderate, reply, report, vote, type Moderation } from "@/lib/forum-store";

/**
 * The forum's forms (lib/forum-store.ts does the work and the checks). Server actions: Next
 * accepts them only from the site's own origin. Each ends in a redirect (no JavaScript needed).
 */

const str = (f: FormData, k: string) => {
  const v = f.get(k);
  return typeof v === "string" ? v : "";
};
const withError = (back: string, reason: string) => `${back.split("#")[0]!.split("?")[0]}?e=${reason}`;

export async function submitThread(form: FormData): Promise<void> {
  if (!forumOn()) redirect("/");
  const r = await createThread({ title: str(form, "title"), url: str(form, "url"), body: str(form, "body") });
  redirect(r.ok ? `/forum/t/${r.value}` : withError("/forum/novo", r.reason));
}

export async function submitReply(form: FormData): Promise<void> {
  if (!forumOn()) redirect("/");
  const finding = str(form, "problem");
  const f = finding ? getFinding(finding) : undefined;
  const thread = f ? problemThreadId(f.id) : str(form, "thread");
  const page = f ? `/forum/problem/${f.id}` : `/forum/t/${thread}`;
  const r = await reply({ thread, parent: str(form, "parent"), body: str(form, "body") }, f ? { id: f.id, title: `${f.src.label} → ${f.tgt.label}` } : undefined);
  redirect(r.ok ? `${page}#${r.value}` : withError(page, r.reason));
}

export async function upvote(form: FormData): Promise<void> {
  if (!forumOn()) redirect("/");
  const back = safeBack(str(form, "back"));
  const post = str(form, "post");
  const r = await vote(str(form, "thread"), post || undefined);
  redirect(r.ok ? back : withError(back, r.reason));
}

export async function flag(form: FormData): Promise<void> {
  if (!forumOn()) redirect("/");
  const back = safeBack(str(form, "back"));
  const post = str(form, "post");
  const r = await report(str(form, "thread"), post || undefined);
  redirect(r.ok ? back : withError(back, r.reason));
}

export async function moderateAction(form: FormData): Promise<void> {
  if (!forumOn()) redirect("/");
  const back = safeBack(str(form, "back"));
  const action = str(form, "action");
  if (action !== "hide" && action !== "show" && action !== "delete") redirect(back);
  const post = str(form, "post");
  const r = await moderate(str(form, "thread"), post || undefined, action as Moderation);
  redirect(r.ok ? back : withError(back, r.reason));
}
