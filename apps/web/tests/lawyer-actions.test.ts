// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

// the request context the server actions read, and a registry with one verified number
const jar = new Map<string, string>();
vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (k: string) => (jar.has(k) ? { value: jar.get(k)! } : undefined),
    set: (k: string, v: string) => void jar.set(k, v),
    delete: (k: string) => void jar.delete(k),
  }),
  headers: async () => new Headers({ "x-forwarded-for": "6.6.6.6, 9.9.9.9" }),
}));
const SECRET = "test-secret-test-secret-test-secret-0000";
const { lawyerId } = await import("@/lib/lawyer-crypto");
const TAKEN = lawyerId("advocate", "1100012345", SECRET);
vi.mock("@/lib/lawyer-data", () => ({
  REGISTRY: { [TAKEN]: { route: "advocate", verified: "2026-12-20", by: "kep", holder: "H-0000000000000000" } },
  decisionFor: () => ({ status: "open", confirm: [], dispute: [], unclear: [], counted: [] }),
}));
vi.mock("@/lib/data", () => ({
  getFinding: (id: string) => (id === "f-1" ? { id: "f-1", kind: "repealed", tgt: { act: "a", slug: "s" }, src: { act: "a", slug: "s" }, asOf: "2026-01-01" } : undefined),
  getAct: () => undefined,
}));

const dir = mkdtempSync(path.join(tmpdir(), "kn-lawyer-"));
beforeAll(() => {
  process.env.LAWYER_SECRET = SECRET;
  process.env.LAWYER_DRY_RUN = dir;
  process.env.REVIEW_NOTIFY_TO = "team@example.invalid";
});
afterAll(() => rmSync(dir, { recursive: true, force: true }));

const files = (kind: string) =>
  readdirSync(dir)
    .filter((f) => f.endsWith(`-${kind}.json`))
    .sort()
    .map((f) => JSON.parse(readFileSync(path.join(dir, f), "utf8")));

const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};

describe("no email route: only a КЕП makes a lawyer", () => {
  it("an answer with `how: email` still goes to a КЕП step; nothing is mailed, nothing filed", async () => {
    const { submitVerdict } = await import("@/app/[locale]/za-yuristi/actions");
    const r = await submitVerdict(
      { status: "idle" },
      form({ finding: "f-1", verdict: "confirm", how: "email", name: "Анна Петрова Иванова", route: "advocate", number: "1100012345", email: "x@example.invalid", consent: "on" }),
    );
    expect(r.status).toBe("kep");
    expect(files("mail")).toHaveLength(0);
    expect(files("issue")).toHaveLength(0);
    expect(jar.has("kn_session")).toBe(false);
  });

  it("a reader's account (no КЕП) can't answer as a lawyer: the form asks who they are, nothing is filed", async () => {
    const { submitVerdict } = await import("@/app/[locale]/za-yuristi/actions");
    const { seal } = await import("@/lib/lawyer-crypto");
    jar.set("kn_session", seal({ a: "U-0123456789" }, "account-v1", SECRET, 60_000));
    const r = await submitVerdict({ status: "idle" }, form({ finding: "f-1", verdict: "confirm" }));
    expect(r.status).toBe("invalid");
    expect(files("issue")).toHaveLength(0);
    // a forged session (another key, another purpose) is nobody
    jar.set("kn_session", seal({ a: "U-0123456789", l: TAKEN, r: "advocate" }, "account-v1", "x".repeat(40), 60_000));
    expect((await submitVerdict({ status: "idle" }, form({ finding: "f-1", verdict: "confirm" }))).status).toBe("invalid");
    jar.set("kn_session", seal({ a: "U-0123456789", l: TAKEN, r: "advocate" }, "approve", SECRET, 60_000));
    expect((await submitVerdict({ status: "idle" }, form({ finding: "f-1", verdict: "confirm" }))).status).toBe("invalid");
    expect(files("issue")).toHaveLength(0);
    jar.clear();
  });

  it("a lawyer's session files at once, under the lawyer pseudonym", async () => {
    const { submitVerdict } = await import("@/app/[locale]/za-yuristi/actions");
    const { seal } = await import("@/lib/lawyer-crypto");
    jar.set("kn_session", seal({ a: "U-0123456789", l: TAKEN, r: "advocate" }, "account-v1", SECRET, 60_000));
    const r = await submitVerdict({ status: "idle" }, form({ finding: "f-1", verdict: "confirm" }));
    expect(r.status).toBe("filed");
    expect(files("issue").pop().body).toContain(TAKEN);
    jar.clear();
  });

  it("approval files the registry record and the waiting answer, and mails nobody", async () => {
    const { approveLawyer } = await import("@/app/[locale]/za-yuristi/actions");
    const { seal } = await import("@/lib/lawyer-crypto");
    const id = lawyerId("advocate", "1100099999", SECRET);
    const t = seal({ id, route: "advocate", holder: "H-1111111111111111", verdict: { finding: "f-1", verdict: "confirm", conflict: false } }, "approve", SECRET, 60_000);
    const before = files("mail").length;
    expect((await approveLawyer({ status: "idle" }, form({ t, email: "confirmed@example.invalid" }))).status).toBe("approved");
    expect(files("mail")).toHaveLength(before);
    const issues = files("issue");
    expect(issues.some((i) => i.labels.includes("lawyer-registry") && i.body.includes(id) && i.body.includes("H-1111111111111111"))).toBe(true);
    expect(issues.some((i) => i.labels.includes("lawyer-verdict") && i.body.includes(id))).toBe(true);
    expect(jar.size).toBe(0);
  });
});
