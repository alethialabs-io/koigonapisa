// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ForumList } from "@/components/forum/forum-list";
import { forumOn } from "@/lib/forum";
import { one, pageParam, type RawQuery } from "@/lib/list-query";
import { pageMeta } from "@/lib/meta";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("forum");
  return pageMeta({ title: `${t("title")}: ${t("new")}`, description: t("lede"), path: "/forum/novi" });
}

export default async function NewestPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<RawQuery> }) {
  if (!forumOn()) notFound();
  const { locale } = await params;
  setRequestLocale(locale);
  const sp = await searchParams;
  return <ForumList mode="new" page={pageParam(sp)} error={one(sp.e, 30) || undefined} />;
}
