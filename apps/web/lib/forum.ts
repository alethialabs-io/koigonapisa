// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { createHash } from "node:crypto";
import { z } from "zod";

/**
 * The forum (docs/FORUM.md): a small text-first board in the manner of Hacker News. Threads with
 * points, nested replies, a front page ranked by a time-decayed score and a „Нови“ page; one
 * thread per problem, linked from the problem's page. Pure: the rules, the ranking, the text
 * format. Storage and the server steps live in forum-store.ts.
 */

/** Off unless NEXT_PUBLIC_FORUM=on (a build argument: the problem pages are prerendered). */
export const forumOn = (env: NodeJS.ProcessEnv = process.env) => env.NEXT_PUBLIC_FORUM === "on";

export const FORUM_LIMITS = { title: 120, body: 4000, url: 300, perPage: 30, depth: 8, posts: 2000 } as const;
/** Reports that hide a post until a maintainer looks. */
export const HIDE_AFTER_REPORTS = 3;

export interface Author {
  /** The account id (`U-…`): the pseudonym shown unless they chose a name. */
  id: string;
  /** The name they chose to show (profile), at the time of posting. */
  name?: string;
  /** A verified lawyer at the time of posting (an account a КЕП made a lawyer's). */
  lawyer?: boolean;
}

export interface Post {
  id: string;
  /** The post replied to; absent for a reply to the thread itself. */
  parent?: string;
  author: Author;
  body: string;
  created: number;
  points: number;
  hidden?: boolean;
  deleted?: boolean;
  reports?: string[];
}

export interface Thread {
  v: 1;
  id: string;
  title: string;
  /** Optional link (http/https). */
  url?: string;
  body: string;
  /** A problem's thread: the finding id. */
  problem?: string;
  author: Author;
  created: number;
  points: number;
  hidden?: boolean;
  deleted?: boolean;
  reports?: string[];
  posts: Post[];
  /** Who gave a point: the thread (`t`) and each post, by account id. Never shown. */
  voters: Record<string, string[]>;
}

/** One line of the front page. */
export interface ThreadSummary {
  id: string;
  title: string;
  url?: string;
  problem?: string;
  author: Author;
  created: number;
  points: number;
  comments: number;
  hidden?: boolean;
}

export interface ForumIndex {
  v: 1;
  threads: ThreadSummary[];
}

// --------------------------------------------------------------------------- ids

/** A new thread's id. */
export const threadId = (rand: Buffer) => `t-${rand.toString("hex").slice(0, 12)}`;
/** A problem's thread id: fixed by the finding id, so the first post makes it. */
export const problemThreadId = (finding: string) => `p-${createHash("sha256").update(finding).digest("hex").slice(0, 16)}`;
export const isThreadId = (s: string) => /^(t-[0-9a-f]{12}|p-[0-9a-f]{16})$/.test(s);

export function summary(t: Thread): ThreadSummary {
  return {
    id: t.id,
    title: t.title,
    ...(t.url ? { url: t.url } : {}),
    ...(t.problem ? { problem: t.problem } : {}),
    author: t.author,
    created: t.created,
    points: t.points,
    comments: t.posts.filter((p) => !p.deleted && !p.hidden).length,
    ...(t.hidden || t.deleted ? { hidden: true } : {}),
  };
}

// --------------------------------------------------------------------------- ranking

/** Hacker News's gravity: (points − 1) / (hours + 2)^1.8. */
export function score(points: number, created: number, now: number): number {
  const hours = Math.max(0, now - created) / 3_600_000;
  return (Math.max(0, points - 1) + 0.0001) / Math.pow(hours + 2, 1.8);
}

export function front(threads: readonly ThreadSummary[], now: number): ThreadSummary[] {
  return threads.filter((t) => !t.hidden).sort((a, b) => score(b.points, b.created, now) - score(a.points, a.created, now) || b.created - a.created);
}

export function newest(threads: readonly ThreadSummary[]): ThreadSummary[] {
  return threads.filter((t) => !t.hidden).sort((a, b) => b.created - a.created);
}

// --------------------------------------------------------------------------- replies as a tree

export interface Node {
  post: Post;
  children: Node[];
}

/** Replies as a tree, best first at each level (points, then oldest). Orphans hang from the thread. */
export function tree(posts: readonly Post[]): Node[] {
  const nodes = new Map(posts.map((p) => [p.id, { post: p, children: [] as Node[] }]));
  const roots: Node[] = [];
  for (const n of nodes.values()) {
    const parent = n.post.parent ? nodes.get(n.post.parent) : undefined;
    (parent && parent !== n ? parent.children : roots).push(n);
  }
  const sort = (list: Node[]) => {
    list.sort((a, b) => b.post.points - a.post.points || a.post.created - b.post.created);
    list.forEach((x) => sort(x.children));
  };
  sort(roots);
  return roots;
}

/** How deep a post sits (replies past the limit are refused). */
export function depthOf(posts: readonly Post[], id: string | undefined): number {
  const byId = new Map(posts.map((p) => [p.id, p]));
  let d = 0;
  for (let cur = id ? byId.get(id) : undefined; cur && d <= FORUM_LIMITS.depth + 1; cur = cur.parent ? byId.get(cur.parent) : undefined) d++;
  return d;
}

// --------------------------------------------------------------------------- the text

export type Inline = { t: "text"; s: string } | { t: "link"; href: string; s: string };
export type Block = { t: "p"; parts: Inline[] } | { t: "quote"; parts: Inline[] };

const URL_RE = /\bhttps?:\/\/[^\s<>"'()]+[^\s<>"'().,;:!?]/g;

/** http(s) links only; anything else is text. */
export function inline(s: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const m of s.matchAll(URL_RE)) {
    let ok = false;
    try {
      const u = new URL(m[0]);
      ok = u.protocol === "https:" || u.protocol === "http:";
    } catch {
      ok = false;
    }
    if (!ok) continue;
    if (m.index! > last) out.push({ t: "text", s: s.slice(last, m.index) });
    out.push({ t: "link", href: m[0], s: m[0].length > 60 ? `${m[0].slice(0, 57)}…` : m[0] });
    last = m.index! + m[0].length;
  }
  if (last < s.length) out.push({ t: "text", s: s.slice(last) });
  return out;
}

/**
 * Plain text with links and quotes: paragraphs split by a blank line, a paragraph whose lines start
 * with „>“ is a quote. No HTML, no Markdown: what is not a link is shown as typed (React escapes it).
 */
export function blocks(body: string): Block[] {
  return body
    .replace(/\r\n?/g, "\n")
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p) => {
      const lines = p.split("\n");
      if (lines.every((l) => l.startsWith(">"))) return { t: "quote" as const, parts: inline(lines.map((l) => l.replace(/^>\s?/, "")).join("\n")) };
      return { t: "p" as const, parts: inline(p) };
    });
}

// --------------------------------------------------------------------------- what may be posted

const clean = (s: string) => s.normalize("NFC").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f​-‏‪-‮⁦-⁩]/g, "");

export const ThreadInput = z.object({
  title: z.string().transform(clean).pipe(z.string().trim().min(5).max(FORUM_LIMITS.title)),
  url: z
    .string()
    .trim()
    .max(FORUM_LIMITS.url)
    .optional()
    .transform((v) => (v ? v : undefined))
    .pipe(
      z
        .string()
        .refine((v) => {
          try {
            const u = new URL(v);
            return u.protocol === "https:" || u.protocol === "http:";
          } catch {
            return false;
          }
        }, "url")
        .optional(),
    ),
  body: z.string().transform(clean).pipe(z.string().trim().max(FORUM_LIMITS.body)),
});

export const ReplyInput = z.object({
  thread: z.string().refine(isThreadId),
  parent: z
    .string()
    .regex(/^c-[0-9a-f]{12}$/)
    .optional()
    .or(z.literal("").transform(() => undefined)),
  body: z.string().transform(clean).pipe(z.string().trim().min(2).max(FORUM_LIMITS.body)),
});

/** The name shown for an author: the chosen name, else the pseudonym. */
export const authorName = (a: Author) => a.name ?? a.id;

/** A display name someone may choose: letters, digits, spaces, dots and dashes, 2–40. */
export const DisplayName = z
  .string()
  .transform(clean)
  .pipe(
    z
      .string()
      .trim()
      .min(2)
      .max(40)
      .regex(/^[\p{L}\p{N} .\-]+$/u)
      // never a pseudonym's shape: nobody may pass for another account or a lawyer's id
      .refine((v) => !/^[ULH]-/i.test(v), "pseudonym"),
  );

/** „преди 3 ч.“: the age the lists show. */
export function ago(created: number, now: number): { key: "now" | "minutes" | "hours" | "days"; n: number } {
  const m = Math.floor(Math.max(0, now - created) / 60_000);
  if (m < 1) return { key: "now", n: 0 };
  if (m < 60) return { key: "minutes", n: m };
  if (m < 48 * 60) return { key: "hours", n: Math.floor(m / 60) };
  return { key: "days", n: Math.floor(m / 1440) };
}

/** A return path a form may name: only the forum's own pages. */
export const safeBack = (s: unknown) => (typeof s === "string" && /^\/forum(\/[A-Za-z0-9_\-/]*)?(\?str=\d{1,6})?(#c-[0-9a-f]{12})?$/.test(s) ? s : "/forum");
