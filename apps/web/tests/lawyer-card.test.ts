// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { createHash } from "node:crypto";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

// the request context the server code reads, and a registry that knows one card holder
const jar = new Map<string, string>();
// a new address per request, unless a test fixes one (the rate limits)
let n = 0;
let ip: string | undefined;
vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (k: string) => (jar.has(k) ? { value: jar.get(k)! } : undefined),
    set: (k: string, v: string) => void jar.set(k, v),
    delete: (k: string) => void jar.delete(k),
  }),
  headers: async () => new Headers({ "x-forwarded-for": `6.6.6.6, ${ip ?? `10.0.${Math.floor(++n / 250)}.${n % 250}`}` }),
}));
vi.mock("next/navigation", () => ({ redirect: (u: string) => { throw Object.assign(new Error("redirect"), { url: u }); } }));
const SECRET = "test-secret-test-secret-test-secret-0000";
const GSECRET = "gateway-secret-gateway-secret-00000000";
const { lawyerId, personKey } = await import("@/lib/lawyer-crypto");
const RETURNING = lawyerId("advocate", "1100055555", SECRET);
const HOLDER = personKey("PNOBG-1234567890", "Anna Petrova Ivanova", SECRET);
const registry: Record<string, unknown> = {};
vi.mock("@/lib/lawyer-data", () => ({
  REGISTRY: registry,
  decisionFor: () => ({ status: "open", confirm: [], dispute: [], unclear: [], counted: [] }),
}));
vi.mock("@/lib/data", () => ({
  getFinding: (id: string) => (id === "f-1" ? { id: "f-1", kind: "repealed", tgt: { act: "a", slug: "s" }, src: { act: "a", slug: "s" }, asOf: "2026-01-01" } : undefined),
  getAct: () => undefined,
}));
let lookups = 0;
vi.mock("@/lib/lawyer-register", () => ({
  lookupRoute: (r: string) => r === "advocate" || r === "notary",
  registerLookup: async () => (lookups++, "listed"),
}));
// the gateway's OCSP request: the fixture certificate is „good“
vi.mock("@/lib/kep-cert", async (orig) => {
  const m = await orig<typeof import("@/lib/kep-cert")>();
  return { ...m, checkClientCert: (leaf: never, pool: never, o: Parameters<typeof m.checkClientCert>[2]) => m.checkClientCert(leaf, pool, { ...o, now: new Date("2026-12-24T10:00:00Z"), revocation: async () => "good" }) };
});

const fixtures = path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures", "kep");
const trusted = JSON.parse(readFileSync(path.join(fixtures, "trusted-list.json"), "utf8"));
const signerPem = readFileSync(path.join(fixtures, "signer.pem"), "utf8").trim();
const signerDer = Buffer.from(signerPem.replace(/-----[A-Z ]+-----/g, "").replace(/\s+/g, ""), "base64");
const XFCC = `Hash=${createHash("sha256").update(signerDer).digest("hex")};Cert="${encodeURIComponent(signerPem)}";`;

const dir = mkdtempSync(path.join(tmpdir(), "kn-card-"));
beforeAll(() => {
  process.env.LAWYER_SECRET = SECRET;
  process.env.KEP_GATEWAY_SECRET = GSECRET;
  process.env.KEP_GATEWAY_URL = "https://kep.example.invalid";
  process.env.LAWYER_DRY_RUN = dir;
  process.env.REVIEW_NOTIFY_TO = "team@example.invalid";
});
afterAll(() => rmSync(dir, { recursive: true, force: true }));
beforeEach(() => jar.clear());

const files = (kind: string) =>
  readdirSync(dir)
    .filter((f) => f.endsWith(`-${kind}.json`))
    .sort()
    .map((f) => JSON.parse(readFileSync(path.join(dir, f), "utf8")));

const identity = { name: "Анна Петрова Иванова", route: "advocate" as const, number: "1100012345", publicName: false, consent: true as const };
const verdict = { finding: "f-1", verdict: "confirm" as const, note: undefined, conflict: false };

/** Step 1 and the gateway's step 2: what the gateway's page posts back. */
async function throughGateway(id: typeof identity | undefined, xfcc: string | undefined = XFCC): Promise<{ s: string; a: string }> {
  const { startCardKep } = await import("@/lib/lawyer-flow");
  const { gateway } = await import("@/lib/kep-tls");
  const started = await startCardKep(id, id ? verdict : undefined);
  if (!("url" in started)) throw new Error(started.status);
  const url = new URL(started.url);
  expect(url.origin).toBe("https://kep.example.invalid");
  const page = await gateway({ method: "GET", url: url.pathname + url.search, xfcc, client: "x" }, { secret: GSECRET, main: "https://zakon.example.invalid", trusted, allow: () => true });
  return { s: /name="s" value="([^"]+)"/.exec(page.body)![1]!, a: /name="a" value="([^"]+)"/.exec(page.body)![1]! };
}

const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};

describe("the card route, first time: the gateway's answer, the register, the waiting answer", () => {
  it("signs in, files the registry record and the answer", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { s, a } = await throughGateway(identity);
    expect(jar.has("kn_kep")).toBe(true);
    const r = await submitCardKep(form({ s, a }));
    expect(r).toMatchObject({ status: "filed", id: lawyerId("advocate", "1100012345", SECRET), verified: true });
    expect(jar.has("kn_session")).toBe(true);
    expect(jar.has("kn_kep")).toBe(false);
    const issues = files("issue");
    expect(issues.some((i) => i.labels.includes("lawyer-registry") && i.body.includes('"by": "kep"'))).toBe(true);
    expect(issues.some((i) => i.labels.includes("lawyer-verdict"))).toBe(true);
    // the personal number never reaches anything written
    for (const i of issues) expect(JSON.stringify(i)).not.toContain("1234567890");
  });

  it("a replayed answer: refused, even with the browser's cookie put back", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { s, a } = await throughGateway(identity);
    const bind = jar.get("kn_kep")!;
    expect((await submitCardKep(form({ s, a }))).status).toBe("filed");
    jar.clear();
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "expired" });
    jar.set("kn_kep", bind);
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "refused", reason: "replay" });
    expect(jar.has("kn_session")).toBe(false);
  });

  it("another browser (no cookie, or another code's): refused, nothing filed", async () => {
    const { submitCardKep, startCardKep } = await import("@/lib/lawyer-flow");
    const before = files("issue").length;
    const { s, a } = await throughGateway(identity);
    jar.clear();
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "expired" });
    await startCardKep(identity, verdict); // this browser asked for another code
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "expired" });
    expect(files("issue")).toHaveLength(before);
  });

  it("an answer for another code, a forged answer, a swapped token: refused", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { seal } = await import("@/lib/seal");
    const one = await throughGateway(identity);
    const two = await throughGateway(identity);
    expect(await submitCardKep(form({ s: two.s, a: one.a }))).toEqual({ status: "expired" });
    const nonce = (await import("@/lib/seal")).unseal<{ nonce: string }>(two.s, "kep-tls-state", SECRET)!.nonce;
    // sealed with the lawyer secret, or for another purpose: not the gateway's
    for (const a of [
      seal({ v: 1, nonce, ok: true, name: "Anna Petrova Ivanova", tsp: "x", serial: "PNOBG-1234567890" }, "kep-tls", SECRET, 60_000),
      seal({ v: 1, nonce, ok: true, name: "Anna Petrova Ivanova", tsp: "x" }, "kep-tls-req", GSECRET, 60_000),
      "",
    ]) {
      expect(await submitCardKep(form({ s: two.s, a }))).toEqual({ status: "expired" });
    }
    expect(await submitCardKep(form({ s: two.a, a: two.a }))).toEqual({ status: "expired" });
    expect(jar.has("kn_session")).toBe(false);
  });

  it("no certificate at the gateway: the reason, no session", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { s, a } = await throughGateway(identity, "");
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "refused", reason: "no-certificate" });
    expect(jar.has("kn_session")).toBe(false);
  });

  it("a name that is not the certificate's: refused", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { s, a } = await throughGateway({ ...identity, name: "Борис Иванов Петров" });
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "refused", reason: "name-mismatch" });
    expect(jar.has("kn_session")).toBe(false);
  });

  it("not configured: no gateway secret, or the same as the lawyer secret", async () => {
    const { startCardKep } = await import("@/lib/lawyer-flow");
    process.env.KEP_GATEWAY_SECRET = SECRET;
    expect(await startCardKep(identity, verdict)).toEqual({ status: "not-configured" });
    delete process.env.KEP_GATEWAY_SECRET;
    expect(await startCardKep(identity, verdict)).toEqual({ status: "not-configured" });
    process.env.KEP_GATEWAY_SECRET = GSECRET;
  });
});

describe("the card route, returning: „Вход с КЕП“ with no form", () => {
  it("a holder the registry knows: signed in under their number", async () => {
    registry[RETURNING] = { route: "advocate", verified: "2026-12-20", by: "kep", holder: HOLDER };
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    const { s, a } = await throughGateway(undefined);
    expect(await submitCardKep(form({ s, a }))).toEqual({ status: "filed", id: RETURNING, verified: true });
    expect(jar.has("kn_session")).toBe(true);
    delete registry[RETURNING];
  });

  it("a revoked entry, or a holder nobody verified: no session", async () => {
    const { submitCardKep } = await import("@/lib/lawyer-flow");
    registry[RETURNING] = { route: "advocate", verified: "2026-12-20", by: "kep", holder: HOLDER, revoked: true };
    let t = await throughGateway(undefined);
    expect(await submitCardKep(form(t))).toEqual({ status: "unknown" });
    delete registry[RETURNING];
    t = await throughGateway(undefined);
    expect(await submitCardKep(form(t))).toEqual({ status: "unknown" });
    expect(jar.has("kn_session")).toBe(false);
  });
});

describe("the main site's return route", () => {
  const post = async (body: string, headers: Record<string, string>) => {
    const { POST } = await import("@/app/api/lawyer/kep-tls/route");
    return POST(new Request("https://zakon.example.invalid/api/lawyer/kep-tls", { method: "POST", body, headers: { "content-type": "application/x-www-form-urlencoded", ...headers } }));
  };

  it("only from the gateway's origin", async () => {
    const { s, a } = await throughGateway(identity);
    const body = new URLSearchParams({ s, a }).toString();
    expect((await post(body, {})).status).toBe(403);
    expect((await post(body, { origin: "https://zakon.example.invalid" })).status).toBe(403);
    expect((await post(body, { origin: "https://evil.example.invalid" })).status).toBe(403);
    const ok = await post(body, { origin: "https://kep.example.invalid" });
    expect(ok.status).toBe(303);
    expect(ok.headers.get("location")).toMatch(/^\/za-yuristi\/vhod\?k=/);
    expect(jar.has("kn_session")).toBe(true);
  });

  it("an X-Forwarded-Client-Cert header sent to the main site counts for nothing", async () => {
    const { lawyerSecret, unseal } = await import("@/lib/lawyer-crypto");
    const { s } = await throughGateway(identity);
    const res = await post(new URLSearchParams({ s }).toString(), { origin: "https://kep.example.invalid", "x-forwarded-client-cert": XFCC });
    expect(res.status).toBe(303);
    const k = new URL(res.headers.get("location")!, "https://x.invalid").searchParams.get("k")!;
    expect(unseal(k, "kep-result", lawyerSecret()!)).toEqual({ status: "expired" });
    expect(jar.has("kn_session")).toBe(false);
  });

  it("too large, or not a form: refused before parsing", async () => {
    expect((await post("s=" + "a".repeat(40_000), { origin: "https://kep.example.invalid" })).status).toBe(413);
    const { POST } = await import("@/app/api/lawyer/kep-tls/route");
    const res = await POST(new Request("https://zakon.example.invalid/api/lawyer/kep-tls", { method: "POST", body: "{}", headers: { origin: "https://kep.example.invalid", "content-type": "application/json" } }));
    expect(res.status).toBe(400);
  });
});

describe("rate limits", () => {
  it("starting a card sign-in: a few an hour per address", async () => {
    const { startCardKep } = await import("@/lib/lawyer-flow");
    ip = "7.7.7.7";
    const seen = [];
    for (let i = 0; i < 7; i++) seen.push("url" in (await startCardKep(identity, verdict)) ? "ok" : "limited");
    expect(seen.slice(0, 5)).toEqual(["ok", "ok", "ok", "ok", "ok"]);
    expect(seen.at(-1)).toBe("limited");
    ip = undefined;
  });
});

describe("the sign-in button", () => {
  it("goes to the gateway", async () => {
    const { cardSignIn } = await import("@/app/[locale]/za-yuristi/actions");
    const e = await cardSignIn().catch((x: { url: string }) => x);
    expect((e as { url: string }).url).toMatch(/^https:\/\/kep\.example\.invalid\/\?r=[\w-]+&s=[\w-]+$/);
  });
});
