// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { setRequestLocale } from "next-intl/server";
import { ThreadView } from "@/components/forum/thread-view";
import { forumOn, isThreadId } from "@/lib/forum";
import { getThread } from "@/lib/forum-store";
import { one, type RawQuery } from "@/lib/list-query";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const th = forumOn() && isThreadId(id) ? await getThread(id) : undefined;
  return { title: th && !th.hidden && !th.deleted ? th.title : "Форум", robots: { index: Boolean(th && !th.hidden && !th.deleted) } };
}

export default async function ThreadPage({ params, searchParams }: { params: Promise<{ locale: string; id: string }>; searchParams: Promise<RawQuery> }) {
  if (!forumOn()) notFound();
  const { locale, id } = await params;
  setRequestLocale(locale);
  if (!isThreadId(id)) notFound();
  const thread = await getThread(id);
  if (!thread) notFound();
  if (thread.problem) redirect(`/forum/problem/${thread.problem}`);
  return <ThreadView thread={thread} threadId={id} title={thread.title} back={`/forum/t/${id}`} error={one((await searchParams).e, 30) || undefined} />;
}
