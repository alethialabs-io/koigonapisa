// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { DisplayName, ThreadInput, blocks, front, newest, problemThreadId, safeBack, score, tree, type Post, type ThreadSummary } from "@/lib/forum";

const jar = new Map<string, string>();
vi.mock("server-only", () => ({}));
const registry: Record<string, { revoked?: boolean }> = {};
vi.mock("@/lib/lawyer-data", () => ({ REGISTRY: registry }));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (k: string) => (jar.has(k) ? { value: jar.get(k)! } : undefined),
    set: (k: string, v: string) => void jar.set(k, v),
    delete: (k: string) => void jar.delete(k),
  }),
  headers: async () => new Headers({ "x-forwarded-for": "1.2.3.4" }),
}));

const SECRET = "test-secret-test-secret-test-secret-0000";
const dir = mkdtempSync(path.join(tmpdir(), "kn-forum-"));
beforeAll(() => {
  process.env.LAWYER_SECRET = SECRET;
  process.env.ACCOUNTS_DIR = dir;
  process.env.LAWYER_DRY_RUN = dir;
  process.env.FORUM_MAINTAINERS = "U-aaaaaaaaaa";
});
afterAll(() => rmSync(dir, { recursive: true, force: true }));
beforeEach(async () => {
  jar.clear();
  (await import("@/lib/forum-store"))._resetForumCache();
});

const H = 3_600_000;
const line = (id: string, points: number, hoursAgo: number, now: number, hidden = false): ThreadSummary => ({ id, title: id, author: { id: "U-0000000000" }, created: now - hoursAgo * H, points, comments: 0, ...(hidden ? { hidden } : {}) });

describe("the rules", () => {
  it("ranks by points decaying with age, like Hacker News", () => {
    const now = 10_000 * H;
    expect(score(10, now, now)).toBeGreaterThan(score(10, now - 10 * H, now));
    expect(score(50, now - 5 * H, now)).toBeGreaterThan(score(5, now - 5 * H, now));
    const order = front([line("old-big", 100, 48, now), line("new-small", 5, 1, now), line("gone", 1000, 1, now, true)], now).map((t) => t.id);
    expect(order).toEqual(["new-small", "old-big"]);
    expect(newest([line("a", 1, 5, now), line("b", 1, 1, now)]).map((t) => t.id)).toEqual(["b", "a"]);
  });

  it("nests replies, best first; an orphan hangs from the thread", () => {
    const p = (id: string, parent: string | undefined, points: number, created: number): Post => ({ id, ...(parent ? { parent } : {}), author: { id: "U-0000000000" }, body: "x", created, points });
    const t = tree([p("a", undefined, 1, 1), p("b", undefined, 5, 2), p("c", "a", 1, 3), p("d", "missing", 1, 4)]);
    expect(t.map((n) => n.post.id)).toEqual(["b", "a", "d"]);
    expect(t[1]!.children.map((n) => n.post.id)).toEqual(["c"]);
  });

  it("text is plain: http(s) links and „>“ quotes only, never HTML or other schemes", () => {
    const b = blocks("Вижте https://dv.parliament.bg/x.\n\n> цитат\n> още\n\n<script>alert(1)</script> javascript:alert(1) data:text/html,x");
    expect(b[0]).toEqual({ t: "p", parts: [{ t: "text", s: "Вижте " }, { t: "link", href: "https://dv.parliament.bg/x", s: "https://dv.parliament.bg/x" }, { t: "text", s: "." }] });
    expect(b[1]!.t).toBe("quote");
    expect(b[2]).toEqual({ t: "p", parts: [{ t: "text", s: "<script>alert(1)</script> javascript:alert(1) data:text/html,x" }] });
  });

  it("a thread's link must be http(s); titles and names have limits; no one may take a pseudonym's shape", () => {
    expect(ThreadInput.safeParse({ title: "Заглавие", url: "javascript:alert(1)", body: "" }).success).toBe(false);
    expect(ThreadInput.safeParse({ title: "Заглавие", url: "https://example.org", body: "" }).success).toBe(true);
    expect(ThreadInput.safeParse({ title: "x", body: "текст" }).success).toBe(false);
    expect(DisplayName.safeParse("Мария Петрова").success).toBe(true);
    for (const bad of ["U-1234567890", "L-abc", "<b>", "x"]) expect(DisplayName.safeParse(bad).success, bad).toBe(false);
  });

  it("a form may only return to the forum", () => {
    expect(safeBack("/forum/t/t-0123456789ab#c-0123456789ab")).toBe("/forum/t/t-0123456789ab#c-0123456789ab");
    for (const bad of ["https://evil.example", "//evil.example", "/forum/../profil", "/vhod", "/forum?e=x"]) expect(safeBack(bad)).toBe("/forum");
  });
});

/** Signs in as a fresh account (in the store), optionally a lawyer. */
async function as(id: string, opts: { lawyer?: boolean; name?: string; created?: string } = {}) {
  const { seal } = await import("@/lib/seal");
  const { store } = await import("@/lib/store");
  const s = store()!;
  const cur = await s.get(`accounts/${id}.json`);
  await s.put(`accounts/${id}.json`, { v: 1, id, created: opts.created ?? "2026-01-01", passkeys: [], ...(opts.lawyer ? { lawyer: { id: "L-0000000001", route: "advocate", since: "2026-12-24" } } : {}), ...(opts.name ? { name: opts.name } : {}) }, cur?.sha, "test");
  jar.set("kn_session", seal({ a: id, ...(opts.lawyer ? { l: "L-0000000001", r: "advocate" } : {}) }, "account-v1", SECRET, 60_000));
  (await import("@/lib/forum-store"))._resetForumCache();
}

describe("the forum's server side", () => {
  it("signed out: nothing can be written", async () => {
    const f = await import("@/lib/forum-store");
    expect(await f.createThread({ title: "Заглавие тук", body: "текст" })).toEqual({ ok: false, reason: "signed-out" });
    expect(await f.vote("t-0123456789ab")).toEqual({ ok: false, reason: "signed-out" });
    expect(await f.report("t-0123456789ab")).toEqual({ ok: false, reason: "signed-out" });
    // a forged session cookie is nobody
    const { seal } = await import("@/lib/seal");
    jar.set("kn_session", seal({ a: "U-bbbbbbbbbb" }, "account-v1", "x".repeat(40), 60_000));
    expect(await f.createThread({ title: "Заглавие тук", body: "текст" })).toEqual({ ok: false, reason: "signed-out" });
  });

  it("a thread, replies, nested replies, the lawyer mark, the chosen name", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-1111111111", { name: "Мария" });
    const t = await f.createThread({ title: "Първа тема", body: "Текст" });
    if (!t.ok) throw new Error(t.reason);
    await as("U-2222222222", { lawyer: true });
    const r = await f.reply({ thread: t.value, body: "Отговор от юрист" });
    if (!r.ok) throw new Error(r.reason);
    const r2 = await f.reply({ thread: t.value, parent: r.value, body: "Вложен" });
    expect(r2.ok).toBe(true);
    const th = (await f.getThread(t.value))!;
    expect(th.author).toEqual({ id: "U-1111111111", name: "Мария" });
    expect(th.posts[0]!.author).toEqual({ id: "U-2222222222", lawyer: true });
    expect(th.posts[1]!.parent).toBe(r.value);
    const idx = await f.forumIndex();
    expect(idx.threads.find((x) => x.id === t.value)?.comments).toBe(2);
    // a reply to a post that isn't there, or to another thread's: refused
    expect(await f.reply({ thread: t.value, parent: "c-000000000000", body: "x x" })).toEqual({ ok: false, reason: "invalid" });
  });

  it("one point per account, never for one's own", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-3333333333");
    const t = await f.createThread({ title: "Тема за точки", body: "x" });
    if (!t.ok) throw new Error();
    expect(await f.vote(t.value)).toEqual({ ok: false, reason: "forbidden" });
    await as("U-4444444444");
    expect(await f.vote(t.value)).toEqual({ ok: true, value: 2 });
    expect(await f.vote(t.value)).toEqual({ ok: true, value: 2 });
    expect((await f.getThread(t.value))!.points).toBe(2);
  });

  it("three reports hide a post; only a maintainer shows, hides or deletes", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-5555555555");
    const t = await f.createThread({ title: "Тема за сигнали", body: "x" });
    if (!t.ok) throw new Error();
    const r = await f.reply({ thread: t.value, body: "лош текст" });
    if (!r.ok) throw new Error();
    for (const who of ["U-6666666661", "U-6666666662", "U-6666666663"]) {
      await as(who);
      expect((await f.report(t.value, r.value)).ok).toBe(true);
    }
    expect((await f.getThread(t.value))!.posts[0]!.hidden).toBe(true);
    expect(await f.moderate(t.value, r.value, "delete")).toEqual({ ok: false, reason: "forbidden" });
    await as("U-aaaaaaaaaa");
    expect((await f.moderate(t.value, r.value, "delete")).ok).toBe(true);
    const p = (await f.getThread(t.value))!.posts[0]!;
    expect(p.deleted).toBe(true);
    expect(p.body).toBe("");
    expect(readFileSync(path.join(dir, "forum", `${t.value}.json`), "utf8")).not.toContain("лош текст");
  });

  it("fresh accounts can't hide anything by reporting; a problem's own thread can't be reported", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-9999999990");
    const t = await f.createThread({ title: "Тема за нови", body: "x" });
    if (!t.ok) throw new Error();
    const today = new Date().toISOString().slice(0, 10);
    for (const who of ["U-9999999991", "U-9999999992", "U-9999999993"]) {
      await as(who, { created: today });
      expect((await f.report(t.value)).ok).toBe(true);
    }
    expect((await f.getThread(t.value))!.hidden).toBeFalsy();
    const tid = problemThreadId("kz-chl-1");
    await as("U-9999999994");
    expect((await f.reply({ thread: tid, body: "Въпрос" }, { id: "kz-chl-1", title: "чл. 1 → чл. 2" })).ok).toBe(true);
    expect(await f.report(tid)).toEqual({ ok: false, reason: "not-found" });
  });

  it("a revoked lawyer's posts carry no mark", async () => {
    const f = await import("@/lib/forum-store");
    registry["L-0000000001"] = { revoked: true };
    await as("U-9999999995", { lawyer: true });
    expect((await f.me())!.author.lawyer).toBeUndefined();
    delete registry["L-0000000001"];
  });

  it("a problem's thread is made by its first reply, under the problem's fixed id", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-7777777777");
    const tid = problemThreadId("zpp-chl-6--r1");
    const r = await f.reply({ thread: tid, body: "Защо?" }, { id: "zpp-chl-6--r1", title: "чл. 6 → чл. 7" });
    expect(r.ok).toBe(true);
    expect((await f.getThread(tid))!.problem).toBe("zpp-chl-6--r1");
    // the problem's id can't be pointed at another thread
    expect(await f.reply({ thread: tid, body: "x x" }, { id: "other", title: "x" })).toEqual({ ok: false, reason: "invalid" });
    // and without the problem, an unknown thread is not made
    expect(await f.reply({ thread: "t-0123456789ab", body: "x x" })).toEqual({ ok: false, reason: "not-found" });
  });

  it("rate limits: a few threads an hour per account", async () => {
    const f = await import("@/lib/forum-store");
    await as("U-8888888888");
    const got = [];
    for (let i = 0; i < 4; i++) got.push((await f.createThread({ title: `Тема номер ${i}`, body: "x" })).ok);
    expect(got).toEqual([true, true, true, false]);
  });
});
