// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { randomBytes } from "node:crypto";
import { accountSession, current, currentAccount, revoked } from "./accounts";
import { SITE_URL } from "./format";
import {
  FORUM_LIMITS,
  HIDE_AFTER_REPORTS,
  ReplyInput,
  ThreadInput,
  depthOf,
  isThreadId,
  problemThreadId,
  summary,
  threadId,
  type Author,
  type ForumIndex,
  type Post,
  type Thread,
} from "./forum";
import { mailConfigured, sendMail, teamAddresses } from "./lawyer-transport";
import { createRateLimiter } from "./review";
import { store, update, type Store } from "./store";

/**
 * The forum's server side (docs/FORUM.md): threads as `forum/<id>.json` and the front page's list
 * as `forum/index.json` in the private store (store.ts), with a short in-memory cache. Every
 * write needs a signed-in account; votes, posts and reports are rate-limited per account;
 * maintainers (FORUM_MAINTAINERS, account ids) hide and delete. Nothing personal is shown: the
 * pseudonym, or the name the author chose to show, and the verified-lawyer mark.
 */

const INDEX = "forum/index.json";
const threadKey = (id: string) => `forum/${id}.json`;
const CACHE_MS = 15_000;

/** The store takes a few hundred writes an hour (docs/FORUM.md): the forum keeps to its share, per instance. */
const budget = createRateLimiter({ limit: 40, windowMs: 60 * 1000 });
/** A thread's file stays well under the contents API's 1 MB. */
const MAX_THREAD_BYTES = 700_000;
/** The lists keep the newest threads; older ones stay readable at their address. */
const MAX_INDEX = 3000;

/** Every forum write of one account, together: an hour's share of the budget. */
const perAccount = createRateLimiter({ limit: 60, windowMs: 60 * 60 * 1000 });

const limits = {
  thread: createRateLimiter({ limit: 3, windowMs: 60 * 60 * 1000 }),
  post: createRateLimiter({ limit: 20, windowMs: 60 * 60 * 1000 }),
  vote: createRateLimiter({ limit: 120, windowMs: 60 * 60 * 1000 }),
  report: createRateLimiter({ limit: 20, windowMs: 60 * 60 * 1000 }),
};

const cache = new Map<string, { at: number; value: unknown }>();
async function cached<T>(key: string, load: () => Promise<T>): Promise<T> {
  const hit = cache.get(key);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.value as T;
  const value = await load();
  cache.set(key, { at: Date.now(), value });
  if (cache.size > 500) cache.delete(cache.keys().next().value!);
  return value;
}
const forget = (...keys: string[]) => keys.forEach((k) => cache.delete(k));

export function forumMaintainers(env: NodeJS.ProcessEnv = process.env): Set<string> {
  return new Set((env.FORUM_MAINTAINERS ?? "").split(",").map((s) => s.trim()).filter((s) => /^U-[0-9a-f]{10}$/.test(s)));
}

export async function forumIndex(): Promise<ForumIndex> {
  const s = store();
  if (!s) return { v: 1, threads: [] };
  return cached(INDEX, async () => (await s.get<ForumIndex>(INDEX))?.data ?? { v: 1, threads: [] });
}

export async function getThread(id: string): Promise<Thread | undefined> {
  const s = store();
  if (!s || !isThreadId(id)) return undefined;
  return cached(threadKey(id), async () => (await s.get<Thread>(threadKey(id)))?.data);
}

/** Who is acting: the account, its chosen name and its lawyer mark. */
export async function me(): Promise<{ author: Author; maintainer: boolean; created: string } | undefined> {
  const session = await accountSession();
  if (!session?.a) return undefined;
  const account = await currentAccount();
  // a session from before a passkey was removed writes nothing
  if (!account || !current(session, account)) return undefined;
  return {
    author: { id: account.id, ...(account.name ? { name: account.name } : {}), ...(account.lawyer && !revoked(account.lawyer.id) ? { lawyer: true } : {}) },
    maintainer: forumMaintainers().has(account.id),
    created: account.created,
  };
}

export type ForumResult<T = undefined> = { ok: true; value: T } | { ok: false; reason: "signed-out" | "invalid" | "rate-limited" | "not-found" | "not-configured" | "forbidden" | "full" | "upstream-error" };

async function saveIndex(s: Store, t: Thread): Promise<void> {
  await update<ForumIndex>(
    s,
    INDEX,
    (cur) => {
      const list = (cur?.threads ?? []).filter((x) => x.id !== t.id);
      const all = [summary(t), ...list];
      return { v: 1, threads: all.length > MAX_INDEX ? [...all].sort((a, b) => b.created - a.created).slice(0, MAX_INDEX) : all };
    },
    `forum: ${t.id}`,
  );
  forget(INDEX, threadKey(t.id));
}

async function guarded<T>(fn: () => Promise<ForumResult<T>>): Promise<ForumResult<T>> {
  try {
    return await fn();
  } catch {
    return { ok: false, reason: "upstream-error" };
  }
}

/** A new thread. */
export async function createThread(input: { title: string; url?: string; body: string }): Promise<ForumResult<string>> {
  const s = store();
  if (!s) return { ok: false, reason: "not-configured" };
  const who = await me();
  if (!who) return { ok: false, reason: "signed-out" };
  const parsed = ThreadInput.safeParse(input);
  if (!parsed.success || (!parsed.data.url && !parsed.data.body)) return { ok: false, reason: "invalid" };
  if (!limits.thread.check(who.author.id) || !perAccount.check(who.author.id) || !budget.check("forum")) return { ok: false, reason: "rate-limited" };
  return guarded(async () => {
    const id = threadId(randomBytes(8));
    const { title, url, body } = parsed.data;
    const t: Thread = { v: 1, id, title, ...(url ? { url } : {}), body, author: who.author, created: Date.now(), points: 1, posts: [], voters: { t: [who.author.id] } };
    await s.put(threadKey(id), t, undefined, `forum: new ${id}`);
    await saveIndex(s, t);
    return { ok: true, value: id };
  });
}

/**
 * A reply, to a thread or to a post in it. `problem`: the thread of a problem, made by its first
 * reply with the problem's own title.
 */
export async function reply(input: { thread: string; parent?: string; body: string }, problem?: { id: string; title: string }): Promise<ForumResult<string>> {
  const s = store();
  if (!s) return { ok: false, reason: "not-configured" };
  const who = await me();
  if (!who) return { ok: false, reason: "signed-out" };
  const parsed = ReplyInput.safeParse(input);
  if (!parsed.success) return { ok: false, reason: "invalid" };
  if (problem && parsed.data.thread !== problemThreadId(problem.id)) return { ok: false, reason: "invalid" };
  if (!limits.post.check(who.author.id) || !perAccount.check(who.author.id) || !budget.check("forum")) return { ok: false, reason: "rate-limited" };
  return guarded(async () => {
    const post: Post = { id: `c-${randomBytes(6).toString("hex")}`, ...(parsed.data.parent ? { parent: parsed.data.parent } : {}), author: who.author, body: parsed.data.body, created: Date.now(), points: 1 };
    let refused: "not-found" | "full" | "invalid" | undefined;
    const t = await update<Thread>(
      s,
      threadKey(parsed.data.thread),
      (cur) => {
        const base: Thread | undefined =
          cur ??
          (problem
            ? { v: 1, id: parsed.data.thread, title: problem.title.slice(0, FORUM_LIMITS.title), body: "", problem: problem.id, author: { id: "koigonapisa" }, created: Date.now(), points: 1, posts: [], voters: { t: [] } }
            : undefined);
        if (!base || base.deleted) return (refused = "not-found"), undefined;
        if (base.posts.length >= FORUM_LIMITS.posts) return (refused = "full"), undefined;
        if (post.parent && !base.posts.some((p) => p.id === post.parent && !p.deleted)) return (refused = "invalid"), undefined;
        if (depthOf(base.posts, post.parent) >= FORUM_LIMITS.depth) return (refused = "invalid"), undefined;
        const next = { ...base, posts: [...base.posts, post], voters: { ...base.voters, [post.id]: [who.author.id] } };
        if (JSON.stringify(next).length > MAX_THREAD_BYTES) return (refused = "full"), undefined;
        return next;
      },
      `forum: reply ${parsed.data.thread}`,
    );
    if (refused || !t) return { ok: false, reason: refused ?? "not-found" };
    await saveIndex(s, t);
    return { ok: true, value: post.id };
  });
}

/** A point for a thread or a post; once per account, not for one's own. */
export async function vote(thread: string, post?: string): Promise<ForumResult<number>> {
  const s = store();
  if (!s) return { ok: false, reason: "not-configured" };
  const who = await me();
  if (!who) return { ok: false, reason: "signed-out" };
  if (!isThreadId(thread) || (post !== undefined && !/^c-[0-9a-f]{12}$/.test(post))) return { ok: false, reason: "invalid" };
  if (!limits.vote.check(who.author.id) || !perAccount.check(who.author.id) || !budget.check("forum")) return { ok: false, reason: "rate-limited" };
  return guarded(async () => {
    let points = 0;
    let refused: "not-found" | "forbidden" | undefined;
    const t = await update<Thread>(
      s,
      threadKey(thread),
      (cur) => {
        if (!cur || cur.deleted) return (refused = "not-found"), undefined;
        const key = post ?? "t";
        const target = post ? cur.posts.find((p) => p.id === post && !p.deleted) : cur;
        if (!target) return (refused = "not-found"), undefined;
        if (target.author.id === who.author.id) return (refused = "forbidden"), undefined;
        const voters = cur.voters[key] ?? [];
        if (voters.includes(who.author.id)) return (points = target.points), undefined;
        points = target.points + 1;
        const voted = { ...cur.voters, [key]: [...voters, who.author.id] };
        const next = post
          ? { ...cur, posts: cur.posts.map((p) => (p.id === post ? { ...p, points } : p)), voters: voted }
          : { ...cur, points, voters: voted };
        // a full thread keeps its points as they are
        return JSON.stringify(next).length > MAX_THREAD_BYTES ? ((refused = "forbidden"), undefined) : next;
      },
      `forum: vote ${thread}`,
    );
    if (refused) return { ok: false, reason: refused };
    if (t) await saveIndex(s, t);
    return { ok: true, value: points };
  });
}

/** A report: the team hears of it; enough reports hide the post until a maintainer looks. */
export async function report(thread: string, post?: string): Promise<ForumResult> {
  const s = store();
  if (!s) return { ok: false, reason: "not-configured" };
  const who = await me();
  if (!who) return { ok: false, reason: "signed-out" };
  if (!isThreadId(thread) || (post !== undefined && !/^c-[0-9a-f]{12}$/.test(post))) return { ok: false, reason: "invalid" };
  if (!limits.report.check(who.author.id) || !perAccount.check(who.author.id) || !budget.check("forum")) return { ok: false, reason: "rate-limited" };
  const established = Boolean(who.created) && who.created < new Date(Date.now() - 24 * 3_600_000).toISOString().slice(0, 10);
  return guarded(async () => {
    let refused = false;
    const t = await update<Thread>(
      s,
      threadKey(thread),
      (cur) => {
        if (!cur) return (refused = true), undefined;
        // a problem's own thread has no author to report; its replies can be reported
        if (!post && cur.problem) return (refused = true), undefined;
        const mark = <T extends { reports?: string[]; hidden?: boolean }>(x: T): T => {
          const reports = [...new Set([...(x.reports ?? []), who.author.id])];
          // only accounts older than a day hide anything: fresh accounts can't gang up
          const weighty = established ? [...new Set([...(x.reports ?? []).filter((r) => !r.startsWith("~")), who.author.id])] : [];
          const all = established ? reports : [...new Set([...(x.reports ?? []), `~${who.author.id}`])];
          return { ...x, reports: all.slice(0, 200), ...(weighty.length >= HIDE_AFTER_REPORTS ? { hidden: true } : {}) };
        };
        if (post) {
          if (!cur.posts.some((p) => p.id === post)) return (refused = true), undefined;
          return { ...cur, posts: cur.posts.map((p) => (p.id === post ? mark(p) : p)) };
        }
        return mark(cur);
      },
      `forum: report ${thread}`,
    );
    if (refused || !t) return { ok: false, reason: "not-found" };
    await saveIndex(s, t);
    const team = teamAddresses();
    if (team.length && mailConfigured()) {
      await sendMail({
        to: team,
        subject: `Форум: сигнал ${thread}${post ? ` / ${post}` : ""}`,
        text: [`Сигнал от ${who.author.id}.`, `${SITE_URL}/forum/t/${thread}${post ? `#${post}` : ""}`, "", "Скрийте или изтрийте, ако е нужно."].join("\n"),
      }).catch(() => undefined);
    }
    return { ok: true, value: undefined };
  });
}

export type Moderation = "hide" | "show" | "delete";

/** A maintainer hides, shows again, or deletes (the text is removed from the store). */
export async function moderate(thread: string, post: string | undefined, action: Moderation): Promise<ForumResult> {
  const s = store();
  if (!s) return { ok: false, reason: "not-configured" };
  const who = await me();
  if (!who) return { ok: false, reason: "signed-out" };
  if (!who.maintainer) return { ok: false, reason: "forbidden" };
  if (!isThreadId(thread) || (post !== undefined && !/^c-[0-9a-f]{12}$/.test(post))) return { ok: false, reason: "invalid" };
  return guarded(async () => {
    const apply = <T extends { body: string; hidden?: boolean; deleted?: boolean; reports?: string[] }>(x: T): T =>
      action === "delete" ? { ...x, body: "", deleted: true, hidden: true } : action === "hide" ? { ...x, hidden: true } : { ...x, hidden: false, reports: [] };
    let missing = false;
    const t = await update<Thread>(
      s,
      threadKey(thread),
      (cur) => {
        if (!cur) return (missing = true), undefined;
        if (post) {
          if (!cur.posts.some((p) => p.id === post)) return (missing = true), undefined;
          return { ...cur, posts: cur.posts.map((p) => (p.id === post ? apply(p) : p)) };
        }
        const next = apply(cur);
        if (action !== "delete") return next;
        const { url: _gone, ...rest } = next;
        void _gone;
        return { ...rest, title: "[изтрито]" };
      },
      `forum: ${action} ${thread}`,
    );
    if (missing || !t) return { ok: false, reason: "not-found" };
    await saveIndex(s, t);
    return { ok: true, value: undefined };
  });
}

/** For the tests: forget the cache. */
export function _resetForumCache(): void {
  cache.clear();
}

/** The time a page is rendered at (ages, ranking): one clock per request. */
export async function renderTime(): Promise<number> {
  return Date.now();
}
