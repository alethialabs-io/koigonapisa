// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { ago, authorName, blocks, type Author, type Node, type Post, type Thread, type ThreadSummary } from "@/lib/forum";
import { flag, moderateAction, submitReply, upvote } from "@/app/[locale]/forum/actions";

/** Dense, text-first lists (docs/FORUM.md): one line per thread, nested replies, no avatars. */

const tiny = "text-[12.5px] text-text-tertiary";
const linkBtn = "text-[12.5px] text-text-tertiary hover:text-text-primary underline-offset-2 hover:underline";

export async function Byline({ author, created, now }: { author: Author; created: number; now: number }) {
  const t = await getTranslations("forum");
  const age = ago(created, now);
  return (
    <span className={tiny}>
      <span className="text-text-secondary">{author.id === "koigonapisa" ? t("site") : authorName(author)}</span>
      {author.lawyer ? (
        <span title={t("lawyerTitle")} className="ml-1 rounded-sm border border-border-strong px-1 text-[11px] uppercase tracking-wide text-text-primary">
          {t("lawyer")}
        </span>
      ) : null}{" "}
      · {t(`ago.${age.key}`, { n: age.n })}
    </span>
  );
}

export function Text({ body }: { body: string }) {
  return (
    <div className="space-y-2 text-[14.5px] leading-relaxed break-words">
      {blocks(body).map((b, i) => {
        const parts = b.parts.map((p, j) =>
          p.t === "link" ? (
            <a key={j} href={p.href} rel="nofollow ugc noopener noreferrer" target="_blank" className="mc-link">
              {p.s}
            </a>
          ) : (
            <span key={j} className="whitespace-pre-line">{p.s}</span>
          ),
        );
        return b.t === "quote" ? (
          <blockquote key={i} className="border-l-2 border-border-strong pl-3 text-text-secondary">{parts}</blockquote>
        ) : (
          <p key={i}>{parts}</p>
        );
      })}
    </div>
  );
}

function UpvoteButton({ thread, post, back, label }: { thread: string; post?: string; back: string; label: string }) {
  return (
    <form action={upvote} className="inline">
      <input type="hidden" name="thread" value={thread} />
      {post ? <input type="hidden" name="post" value={post} /> : null}
      <input type="hidden" name="back" value={back} />
      <button type="submit" aria-label={label} title={label} className="px-1 text-[11px] leading-none text-text-tertiary hover:text-text-primary">
        ▲
      </button>
    </form>
  );
}

/** One line of the list: rank, ▲, title (and domain), then points, author, age, comments. */
export async function ThreadLine({ t: th, rank, now, back, signedIn }: { t: ThreadSummary; rank: number; now: number; back: string; signedIn: boolean }) {
  const t = await getTranslations("forum");
  const href = th.problem ? `/forum/problem/${th.problem}` : `/forum/t/${th.id}`;
  let domain = "";
  if (th.url) {
    try {
      domain = new URL(th.url).hostname.replace(/^www\./, "");
    } catch {
      domain = "";
    }
  }
  return (
    <li className="flex gap-2 py-1.5">
      <span className="w-7 flex-none text-right font-mono text-[13px] tabular text-text-tertiary">{rank}.</span>
      <span className="w-4 flex-none pt-0.5">{signedIn ? <UpvoteButton thread={th.id} back={back} label={t("upvote")} /> : null}</span>
      <div className="min-w-0">
        <p className="text-[15px] leading-snug">
          {th.url ? (
            <a href={th.url} rel="nofollow ugc noopener noreferrer" className="hover:underline">{th.title}</a>
          ) : (
            <Link href={href} className="hover:underline">{th.title}</Link>
          )}
          {domain ? <span className={`ml-1.5 ${tiny}`}>({domain})</span> : null}
        </p>
        <p className="mt-0.5">
          <span className={tiny}>{t("points", { n: th.points })} · </span>
          <Byline author={th.author} created={th.created} now={now} />
          <span className={tiny}> · </span>
          <Link href={href} className={linkBtn}>{t("comments", { n: th.comments })}</Link>
        </p>
      </div>
    </li>
  );
}

export async function ReplyForm({ thread, problem, parent, compact = false }: { thread: string; problem?: string; parent?: string; compact?: boolean }) {
  const t = await getTranslations("forum");
  return (
    <form action={submitReply} className="space-y-2">
      <input type="hidden" name="thread" value={thread} />
      {problem ? <input type="hidden" name="problem" value={problem} /> : null}
      {parent ? <input type="hidden" name="parent" value={parent} /> : null}
      <textarea
        name="body"
        required
        minLength={2}
        maxLength={4000}
        rows={compact ? 3 : 5}
        aria-label={t("bodyField")}
        className="w-full max-w-2xl rounded-md border border-input bg-transparent px-3 py-2 text-[14px]"
      />
      <button type="submit" className="ui-btn ui-btn--secondary">{t(parent ? "reply" : "post")}</button>
    </form>
  );
}

function ModButtons({ thread, post, hidden, back, t }: { thread: string; post?: string; hidden: boolean; back: string; t: (k: "hide" | "show" | "delete") => string }) {
  return (
    <>
      {(hidden ? ["show", "delete"] : ["hide", "delete"]).map((a) => (
        <form key={a} action={moderateAction} className="inline">
          <input type="hidden" name="thread" value={thread} />
          {post ? <input type="hidden" name="post" value={post} /> : null}
          <input type="hidden" name="back" value={back} />
          <input type="hidden" name="action" value={a} />
          <button type="submit" className={`ml-2 ${linkBtn}`}>{t(a as "hide")}</button>
        </form>
      ))}
    </>
  );
}

/** Replies, nested; each can be folded (a <details>, no script). */
export async function PostTree({
  nodes,
  thread,
  problem,
  now,
  back,
  viewer,
}: {
  nodes: Node[];
  thread: Thread;
  problem?: string;
  now: number;
  back: string;
  viewer?: { id: string; maintainer: boolean };
}) {
  const t = await getTranslations("forum");
  const one = async (n: Node): Promise<React.ReactNode> => {
    const p: Post = n.post;
    const gone = p.deleted || (p.hidden && !viewer?.maintainer);
    return (
      <li key={p.id} id={p.id} className="scroll-mt-20">
        <details open className="group">
          <summary className="flex cursor-pointer list-none items-center gap-1 marker:hidden">
            {viewer && viewer.id !== p.author.id && !gone ? <UpvoteButton thread={thread.id} post={p.id} back={`${back}#${p.id}`} label={t("upvote")} /> : <span className="w-4" />}
            <Byline author={p.author} created={p.created} now={now} />
            <span className={`ml-1 ${tiny}`}>· {t("points", { n: p.points })}</span>
            <span className={`ml-1 ${tiny} group-open:hidden`}>[+]</span>
            <span className={`ml-1 ${tiny} hidden group-open:inline`}>[–]</span>
          </summary>
          <div className="mt-1 pl-5">
            {gone ? <p className={tiny}>{p.deleted ? t("deleted") : t("hidden")}</p> : <Text body={p.body} />}
            <div className="mt-1">
              {viewer && !gone ? (
                <details className="inline-block">
                  <summary className={`cursor-pointer list-none ${linkBtn}`}>{t("reply")}</summary>
                  <div className="mt-2">
                    <ReplyForm thread={thread.id} problem={problem} parent={p.id} compact />
                  </div>
                </details>
              ) : null}
              {viewer && !gone && viewer.id !== p.author.id ? (
                <form action={flag} className="ml-3 inline">
                  <input type="hidden" name="thread" value={thread.id} />
                  <input type="hidden" name="post" value={p.id} />
                  <input type="hidden" name="back" value={`${back}#${p.id}`} />
                  <button type="submit" className={linkBtn}>{t("report")}</button>
                </form>
              ) : null}
              {viewer?.maintainer && !p.deleted ? <ModButtons thread={thread.id} post={p.id} hidden={Boolean(p.hidden)} back={back} t={t} /> : null}
            </div>
            {n.children.length ? <ul className="mt-3 space-y-3 border-l border-border pl-3">{await Promise.all(n.children.map(one))}</ul> : null}
          </div>
        </details>
      </li>
    );
  };
  return <ul className="space-y-4">{await Promise.all(nodes.map(one))}</ul>;
}

export { ModButtons };
