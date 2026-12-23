// SPDX-FileCopyrightText: 2026 Alethia Labs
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

describe("the email path never claims a verified number, and never signs in before approval", () => {
  it("a number already verified for someone: refused, use a КЕП; nothing sent", async () => {
    const { submitVerdict } = await import("@/app/[locale]/za-yuristi/actions");
    const r = await submitVerdict(
      { status: "idle" },
      form({ finding: "f-1", verdict: "confirm", how: "email", name: "Анна Петрова Иванова", route: "advocate", number: "1100012345", email: "x@example.invalid", consent: "on" }),
    );
    expect(r).toEqual({ status: "use-kep" });
    expect(files("mail")).toHaveLength(0);
  });

  it("confirming the email opens no session and files nothing: the team gets the approval link", async () => {
    const { confirmEmail } = await import("@/app/[locale]/za-yuristi/actions");
    const { seal } = await import("@/lib/lawyer-crypto");
    const identity = { name: "Борис Иванов Петров", route: "advocate", number: "1100099999", email: "typed@example.invalid", publicName: false, consent: true };
    const t = seal({ identity, verdict: { finding: "f-1", verdict: "confirm", conflict: false } }, "email", SECRET, 60_000);
    expect(await confirmEmail({ status: "idle" }, form({ t }))).toEqual({ status: "pending" });
    expect(jar.size).toBe(0);
    expect(files("issue")).toHaveLength(0);
    const team = files("mail").pop();
    expect(team.to).toEqual(["team@example.invalid"]);
    expect(team.text).toContain("/za-yuristi/odobri?t=");
    // and the same for a number that is already verified
    const taken = seal({ identity: { ...identity, number: "1100012345" } }, "email", SECRET, 60_000);
    expect(await confirmEmail({ status: "idle" }, form({ t: taken }))).toEqual({ status: "use-kep" });
  });

  it("approval sends the sign-in link only to the address the maintainer entered", async () => {
    const { approveLawyer } = await import("@/app/[locale]/za-yuristi/actions");
    const { seal } = await import("@/lib/lawyer-crypto");
    const id = lawyerId("advocate", "1100099999", SECRET);
    const t = () => seal({ id, route: "advocate", verdict: { finding: "f-1", verdict: "confirm", conflict: false } }, "approve", SECRET, 60_000);
    const before = files("mail").length;
    expect((await approveLawyer({ status: "idle" }, form({ t: t() }))).status).toBe("approved");
    expect(files("mail")).toHaveLength(before); // no address entered: no link
    expect((await approveLawyer({ status: "idle" }, form({ t: t(), email: "confirmed@example.invalid" }))).status).toBe("approved");
    const grant = files("mail").pop();
    expect(grant.to).toEqual(["confirmed@example.invalid"]);
    expect(grant.text).toContain("/za-yuristi/potvardi?g=");
    // the registry record and the waiting answer are filed on approval
    const issues = files("issue");
    expect(issues.some((i) => i.labels.includes("lawyer-registry") && i.body.includes(id))).toBe(true);
    expect(issues.some((i) => i.labels.includes("lawyer-verdict") && i.body.includes(id))).toBe(true);
  });
});
