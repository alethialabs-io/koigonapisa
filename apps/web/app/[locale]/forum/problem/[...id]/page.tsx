// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ThreadView } from "@/components/forum/thread-view";
import { getFinding } from "@/lib/data";
import { forumOn, problemThreadId } from "@/lib/forum";
import { getThread } from "@/lib/forum-store";
import { one, type RawQuery } from "@/lib/list-query";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ id: string[] }> }): Promise<Metadata> {
  const { id } = await params;
  const f = getFinding(id.join("/"));
  const t = await getTranslations("forum");
  return { title: f ? `${t("problemTitle")}: ${f.src.label} → ${f.tgt.label}` : t("title"), robots: { index: false } };
}

/** A problem's thread: made by its first reply (lib/forum-store.ts reply). */
export default async function ProblemThreadPage({ params, searchParams }: { params: Promise<{ locale: string; id: string[] }>; searchParams: Promise<RawQuery> }) {
  if (!forumOn()) notFound();
  const { locale, id } = await params;
  setRequestLocale(locale);
  const f = getFinding(id.join("/"));
  if (!f) notFound();
  const t = await getTranslations("forum");
  const tid = problemThreadId(f.id);
  const thread = await getThread(tid);
  return (
    <ThreadView
      thread={thread}
      threadId={tid}
      title={`${t("problemTitle")}: ${f.src.label} → ${f.tgt.label}`}
      problem={f.id}
      back={`/forum/problem/${f.id}`}
      error={one((await searchParams).e, 30) || undefined}
    />
  );
}
