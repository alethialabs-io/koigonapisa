// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { FORUM_LIMITS, forumOn } from "@/lib/forum";
import { me } from "@/lib/forum-store";
import { one, type RawQuery } from "@/lib/list-query";
import { submitThread } from "../actions";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("forum");
  return { title: t("submit"), robots: { index: false } };
}

const field = "mt-1.5 w-full max-w-2xl rounded-md border border-input bg-transparent px-3 text-[14px]";

export default async function NewThreadPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<RawQuery> }) {
  if (!forumOn()) notFound();
  const { locale } = await params;
  setRequestLocale(locale);
  if (!(await me())) redirect("/forum#profil");
  const t = await getTranslations("forum");
  const e = one((await searchParams).e, 30);
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <h1 className="t-title tracking-tight">{t("submit")}</h1>
      {e && t.has(`errors.${e}`) ? <p role="alert" className="mt-3 text-[14px]">{t(`errors.${e}` as "errors.invalid")}</p> : null}
      <form action={submitThread} className="mt-6 space-y-5">
        <label className="block text-[14px] font-medium">
          {t("titleField")}
          <input name="title" required minLength={5} maxLength={FORUM_LIMITS.title} className={`${field} h-9`} />
        </label>
        <label className="block text-[14px] font-medium">
          {t("urlField")}
          <input name="url" type="url" maxLength={FORUM_LIMITS.url} className={`${field} h-9`} />
        </label>
        <label className="block text-[14px] font-medium">
          {t("bodyField")}
          <textarea name="body" rows={8} maxLength={FORUM_LIMITS.body} aria-describedby="body-hint" className={`${field} py-2`} />
        </label>
        <p id="body-hint" className="text-[12.5px] text-text-tertiary">{t("bodyHint")}</p>
        <button type="submit" className="ui-btn ui-btn--primary">{t("post")}</button>
      </form>
    </Container>
  );
}
