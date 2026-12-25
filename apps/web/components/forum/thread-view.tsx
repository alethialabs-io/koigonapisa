// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { tree, type Thread } from "@/lib/forum";
import { me, renderTime } from "@/lib/forum-store";
import { Byline, ModButtons, PostTree, ReplyForm, Text } from "./forum-ui";
import { flag } from "@/app/[locale]/forum/actions";

/** A thread: its title, text or link, and the replies as a tree; a reply box for the signed-in. */
export async function ThreadView({ thread, threadId, title, problem, back, error }: { thread?: Thread; threadId: string; title: string; problem?: string; back: string; error?: string }) {
  const t = await getTranslations("forum");
  const now = await renderTime();
  const who = await me();
  const viewer = who ? { id: who.author.id, maintainer: who.maintainer } : undefined;
  const gone = thread && (thread.deleted || (thread.hidden && !viewer?.maintainer));
  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <p className="text-[13px] text-text-secondary">
        <Link href="/forum" className="mc-link">{t("title")}</Link>
        {problem ? (
          <>
            {" · "}
            <Link href={`/nahodka/${problem}`} className="mc-link">{t("openProblem")}</Link>
          </>
        ) : null}
      </p>
      <h1 className="mt-3 max-w-3xl text-[22px] font-medium leading-snug tracking-tight">
        {gone ? t(thread?.deleted ? "deleted" : "hidden") : thread?.url ? <a href={thread.url} rel="nofollow ugc noopener noreferrer" className="hover:underline">{title}</a> : title}
      </h1>
      {thread ? (
        <p className="mt-1">
          <span className="text-[12.5px] text-text-tertiary">{t("points", { n: thread.points })} · </span>
          <Byline author={thread.author} created={thread.created} now={now} />
          {viewer && !gone && thread.author.id !== viewer.id && thread.author.id !== "koigonapisa" ? (
            <form action={flag} className="ml-3 inline">
              <input type="hidden" name="thread" value={thread.id} />
              <input type="hidden" name="back" value={back} />
              <button type="submit" className="text-[12.5px] text-text-tertiary hover:text-text-primary hover:underline">{t("report")}</button>
            </form>
          ) : null}
          {viewer?.maintainer && !thread.deleted && !thread.problem ? <ModButtons thread={thread.id} hidden={Boolean(thread.hidden)} back={back} t={t} /> : null}
        </p>
      ) : null}
      {thread && !gone && thread.body ? (
        <div className="mt-4 max-w-3xl">
          <Text body={thread.body} />
        </div>
      ) : null}
      {error && t.has(`errors.${error}`) ? <p role="alert" className="mt-4 text-[14px]">{t(`errors.${error}` as "errors.invalid")}</p> : null}
      <section className="mt-8 max-w-3xl">
        {viewer && !gone ? (
          <div className="mb-8">
            <ReplyForm thread={threadId} problem={problem} />
          </div>
        ) : !viewer ? (
          <p className="mb-6 text-[13px] text-text-secondary">
            {t("signIn")} <Link href="/vhod" className="mc-link">{t("signInLink")}</Link>
          </p>
        ) : null}
        {thread && thread.posts.length ? (
          <PostTree nodes={tree(thread.posts)} thread={thread} problem={problem} now={now} back={back} viewer={viewer} />
        ) : (
          <p className="text-text-secondary">{t("noComments")}</p>
        )}
      </section>
    </Container>
  );
}
