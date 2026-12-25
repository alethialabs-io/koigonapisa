// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { FORUM_LIMITS, front, newest } from "@/lib/forum";
import { forumIndex, me, renderTime } from "@/lib/forum-store";
import { ThreadLine } from "./forum-ui";

/** „Водещи“ (time-decayed score) or „Нови“, 30 a page, `?str=` pages. */
export async function ForumList({ mode, page, error }: { mode: "top" | "new"; page: number; error?: string }) {
  const t = await getTranslations("forum");
  const now = await renderTime();
  const index = await forumIndex();
  const who = await me();
  const all = mode === "top" ? front(index.threads, now) : newest(index.threads);
  const per = FORUM_LIMITS.perPage;
  const items = all.slice((page - 1) * per, page * per);
  const base = mode === "top" ? "/forum" : "/forum/novi";
  const back = page > 1 ? `${base}?str=${page}` : base;
  const tab = (href: string, label: string, on: boolean) => (
    <Link href={href} aria-current={on ? "page" : undefined} className={on ? "font-medium text-text-primary" : "text-text-secondary hover:text-text-primary"}>
      {label}
    </Link>
  );
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <div className="flex flex-wrap items-baseline gap-x-5 gap-y-2">
        <h1 className="t-title tracking-tight">{t("title")}</h1>
        <nav className="flex gap-4 text-[14px]" aria-label={t("title")}>
          {tab("/forum", t("top"), mode === "top")}
          {tab("/forum/novi", t("new"), mode === "new")}
          {who ? tab("/forum/novo", t("submit"), false) : null}
        </nav>
      </div>
      {error && t.has(`errors.${error}`) ? <p role="alert" className="mt-3 text-[14px]">{t(`errors.${error}` as "errors.invalid")}</p> : null}
      {!who ? (
        <p className="mt-2 text-[13px] text-text-secondary">
          {t("signIn")} <Link href="/vhod" className="mc-link">{t("signInLink")}</Link>
        </p>
      ) : null}
      {items.length ? (
        <ol className="mt-6 max-w-3xl">
          {items.map((th, i) => (
            <ThreadLine key={th.id} t={th} rank={(page - 1) * per + i + 1} now={now} back={back} signedIn={Boolean(who)} />
          ))}
        </ol>
      ) : (
        <p className="mt-8 text-text-secondary">{t("empty")}</p>
      )}
      <div className="mt-6 flex gap-5 text-[14px]">
        {page > 1 ? <Link href={page === 2 ? base : `${base}?str=${page - 1}`} className="mc-link">{t("prev")}</Link> : null}
        {all.length > page * per ? <Link href={`${base}?str=${page + 1}`} className="mc-link">{t("next")}</Link> : null}
      </div>
    </Container>
  );
}
