// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { encodeCbor, FakeAuthenticator } from "./fake-authenticator";

const jar = new Map<string, string>();
let n = 0;
vi.mock("server-only", () => ({}));
const registry: Record<string, { revoked?: boolean }> = {};
vi.mock("@/lib/lawyer-data", () => ({ REGISTRY: registry }));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (k: string) => (jar.has(k) ? { value: jar.get(k)! } : undefined),
    set: (k: string, v: string) => void jar.set(k, v),
    delete: (k: string) => void jar.delete(k),
  }),
  headers: async () => new Headers({ "x-forwarded-for": `10.1.${Math.floor(++n / 250)}.${n % 250}` }),
}));

const SECRET = "test-secret-test-secret-test-secret-0000";
const ORIGIN = "https://zakon.example.invalid";
const RP = "zakon.example.invalid";
const dir = mkdtempSync(path.join(tmpdir(), "kn-accounts-"));
beforeAll(() => {
  process.env.LAWYER_SECRET = SECRET;
  process.env.ACCOUNTS_DIR = dir;
  process.env.WEBAUTHN_ORIGIN = ORIGIN;
});
afterAll(() => rmSync(dir, { recursive: true, force: true }));
beforeEach(() => jar.clear());

const A = () => import("@/lib/accounts");
const W = () => import("@/lib/webauthn");

/** Options from the server, then the authenticator's answer to them. */
async function challenge(kind: "create" | "login" | "add"): Promise<string> {
  const r = await (await A()).passkeyOptions(kind);
  if (!r.ok) throw new Error(r.reason);
  return r.options.challenge as string;
}

async function signUp(auth = new FakeAuthenticator()) {
  const { registerPasskey } = await A();
  const c = await challenge("create");
  const r = await registerPasskey("create", auth.create({ challenge: c, origin: ORIGIN, rpId: RP }));
  if (!r.ok) throw new Error(r.reason);
  return { auth, account: r.account };
}

const handle = (account: string) => Buffer.from(account).toString("base64url");

describe("webauthn: our own checks", () => {
  const e = { challenge: "c-1", origin: ORIGIN, rpId: RP };

  it("a registration and a sign-in, ES256 and Ed25519", async () => {
    const { verifyRegistration, verifyAssertion } = await W();
    for (const kind of ["es256", "ed25519"] as const) {
      const a = new FakeAuthenticator(kind);
      const r = verifyRegistration(a.create(e), e);
      expect(r.ok).toBe(true);
      if (!r.ok) continue;
      expect(verifyAssertion(a.get(e), r, e)).toMatchObject({ ok: true });
    }
  });

  it("refuses another challenge, origin, RP ID, ceremony type, a cross-origin frame, no user presence", async () => {
    const { verifyRegistration, verifyAssertion } = await W();
    const a = new FakeAuthenticator();
    expect(verifyRegistration(a.create({ ...e, challenge: "other" }), e)).toEqual({ ok: false, reason: "challenge" });
    expect(verifyRegistration(a.create({ ...e, origin: "https://evil.example" }), e)).toEqual({ ok: false, reason: "origin" });
    expect(verifyRegistration(a.create({ ...e, rpId: "evil.example" }), e)).toEqual({ ok: false, reason: "rp" });
    expect(verifyRegistration(a.create({ ...e, type: "webauthn.get" }), e)).toEqual({ ok: false, reason: "type" });
    expect(verifyRegistration(a.create({ ...e, flags: 0x44 }), e)).toEqual({ ok: false, reason: "presence" });
    expect(verifyRegistration(a.create({ ...e, flags: 0x41 }), e)).toEqual({ ok: false, reason: "verification" });
    const reg = verifyRegistration(a.create(e), e);
    if (!reg.ok) throw new Error();
    expect(verifyAssertion(a.get({ ...e, challenge: "x" }), reg, e)).toEqual({ ok: false, reason: "challenge" });
    expect(verifyAssertion(a.get({ ...e, origin: "http://zakon.example.invalid" }), reg, e)).toEqual({ ok: false, reason: "origin" });
    expect(verifyAssertion(a.get({ ...e, rpId: "example.invalid" }), reg, e)).toEqual({ ok: false, reason: "rp" });
    expect(verifyAssertion(a.get({ ...e, type: "webauthn.create" }), reg, e)).toEqual({ ok: false, reason: "type" });
    expect(verifyAssertion(a.get({ ...e, flags: 0x04 }), reg, e)).toEqual({ ok: false, reason: "presence" });
    expect(verifyAssertion(a.get({ ...e, flags: 0x01 }), reg, e)).toEqual({ ok: false, reason: "verification" });
    const cross = a.get(e);
    cross.clientDataJSON = Buffer.from(JSON.stringify({ type: "webauthn.get", challenge: e.challenge, origin: ORIGIN, crossOrigin: true })).toString("base64url");
    expect(verifyAssertion(cross, reg, e)).toEqual({ ok: false, reason: "origin" });
  });

  it("refuses a signature by another key, or over other data", async () => {
    const { verifyRegistration, verifyAssertion } = await W();
    const a = new FakeAuthenticator();
    const b = new FakeAuthenticator();
    const reg = verifyRegistration(a.create(e), e);
    if (!reg.ok) throw new Error();
    expect(verifyAssertion({ ...b.get(e), id: reg.id }, reg, e)).toEqual({ ok: false, reason: "signature" });
    const g = a.get(e);
    const ad = Buffer.from(g.authenticatorData, "base64url");
    ad[33] = 0x7f; // the counter, after signing
    expect(verifyAssertion({ ...g, authenticatorData: ad.toString("base64url") }, reg, e)).toEqual({ ok: false, reason: "signature" });
  });

  it("a counter that did not grow (a cloned key, a replayed assertion) is refused", async () => {
    const { verifyRegistration, verifyAssertion } = await W();
    const a = new FakeAuthenticator("es256", 10);
    const reg = verifyRegistration(a.create(e), e);
    if (!reg.ok) throw new Error();
    const first = a.get(e);
    const ok = verifyAssertion(first, reg, e);
    expect(ok).toMatchObject({ ok: true, signCount: 11 });
    expect(verifyAssertion(first, { ...reg, signCount: 11 }, e)).toEqual({ ok: false, reason: "counter" });
  });

  it("garbage is refused, never thrown", async () => {
    const { verifyRegistration, verifyAssertion, decodeCbor } = await W();
    expect(verifyRegistration({ id: "x", clientDataJSON: "!!", attestationObject: "" }, e).ok).toBe(false);
    const a = new FakeAuthenticator();
    const c = a.create(e);
    expect(verifyRegistration({ ...c, attestationObject: Buffer.from(encodeCbor(new Map([["fmt", "none"]]))).toString("base64url") }, e)).toEqual({ ok: false, reason: "format" });
    expect(verifyRegistration({ ...c, id: "AAAA" }, e)).toEqual({ ok: false, reason: "format" });
    expect(verifyAssertion({ ...a.get(e), authenticatorData: "AAAA" }, { publicKey: "AAAA", alg: -7, signCount: 0 }, e).ok).toBe(false);
    expect(() => decodeCbor(Uint8Array.from([0x9f]))).toThrow(); // indefinite length
    expect(() => decodeCbor(Uint8Array.from([0x5a, 0xff, 0xff, 0xff, 0xff]))).toThrow(); // longer than the buffer
  });

  it("an RSA key under 2048 bits is refused", async () => {
    const { coseKey } = await W();
    const m = new Map<unknown, unknown>([[1, 3], [3, -257], [-1, new Uint8Array(128).fill(1)], [-2, Uint8Array.from([1, 0, 1])]]);
    expect(() => coseKey(m as never)).toThrow();
  });
});

describe("accounts: passkeys", () => {
  it("making an account: a pseudonym and a public key, nothing else; signed in", async () => {
    const { account } = await signUp();
    expect(account).toMatch(/^U-[0-9a-f]{10}$/);
    const stored = JSON.parse(readFileSync(path.join(dir, "accounts", `${account}.json`), "utf8"));
    expect(Object.keys(stored).sort()).toEqual(["created", "id", "passkeys", "v"]);
    expect(stored.passkeys).toHaveLength(1);
    expect((await (await A()).accountSession())?.a).toBe(account);
  });

  it("signing in: the user handle names the account; the challenge is used once", async () => {
    const { auth, account } = await signUp();
    jar.clear();
    const { loginPasskey, accountSession } = await A();
    const c = await challenge("login");
    const cookie = jar.get("kn_wa")!;
    const assertion = auth.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle(account) });
    expect(await loginPasskey(assertion)).toEqual({ ok: true, account });
    expect((await accountSession())?.a).toBe(account);
    // the same assertion again, even with the challenge cookie put back: refused
    jar.clear();
    expect(await loginPasskey(assertion)).toEqual({ ok: false, reason: "expired" });
    jar.set("kn_wa", cookie);
    expect(await loginPasskey(assertion)).toEqual({ ok: false, reason: "expired" });
    expect(await accountSession()).toBeUndefined();
  });

  it("a challenge for one ceremony can't finish another; none at all is refused", async () => {
    const { loginPasskey, registerPasskey } = await A();
    const auth = new FakeAuthenticator();
    const c = await challenge("login");
    expect(await registerPasskey("create", auth.create({ challenge: c, origin: ORIGIN, rpId: RP }))).toEqual({ ok: false, reason: "expired" });
    expect(await loginPasskey(auth.get({ challenge: "nothing", origin: ORIGIN, rpId: RP, userHandle: handle("U-0000000000") }))).toEqual({ ok: false, reason: "expired" });
  });

  it("a key that isn't the account's, an unknown account, a bad handle: refused", async () => {
    const { auth, account } = await signUp();
    const other = new FakeAuthenticator();
    jar.clear();
    const { loginPasskey } = await A();
    let c = await challenge("login");
    expect(await loginPasskey({ ...other.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle(account) }), id: auth.get({ challenge: c, origin: ORIGIN, rpId: RP }).id })).toEqual({ ok: false, reason: "signature" });
    c = await challenge("login");
    expect(await loginPasskey(other.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle(account) }))).toEqual({ ok: false, reason: "unknown" });
    c = await challenge("login");
    expect(await loginPasskey(auth.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle("U-ffffffffff") }))).toEqual({ ok: false, reason: "unknown" });
    c = await challenge("login");
    expect(await loginPasskey(auth.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle("../../etc") }))).toEqual({ ok: false, reason: "unknown" });
  });

  it("adding a passkey needs the signed-in account", async () => {
    const { registerPasskey, passkeyOptions } = await A();
    jar.clear();
    expect(await passkeyOptions("add")).toEqual({ ok: false, reason: "unknown" });
    const { account } = await signUp();
    const c = await challenge("add");
    expect(await registerPasskey("add", new FakeAuthenticator("ed25519").create({ challenge: c, origin: ORIGIN, rpId: RP }))).toEqual({ ok: true, account });
    const stored = JSON.parse(readFileSync(path.join(dir, "accounts", `${account}.json`), "utf8"));
    expect(stored.passkeys).toHaveLength(2);
    // signed out between options and finish: refused
    const c2 = await challenge("add");
    const { endSession } = await A();
    const wa = jar.get("kn_wa")!;
    await endSession();
    jar.set("kn_wa", wa);
    expect(await registerPasskey("add", new FakeAuthenticator().create({ challenge: c2, origin: ORIGIN, rpId: RP }))).toEqual({ ok: false, reason: "expired" });
  });

  it("a counter that grew is written back", async () => {
    const { auth, account } = await signUp(new FakeAuthenticator("es256", 3));
    jar.clear();
    const { loginPasskey } = await A();
    const c = await challenge("login");
    expect((await loginPasskey(auth.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle(account) }))).ok).toBe(true);
    expect(JSON.parse(readFileSync(path.join(dir, "accounts", `${account}.json`), "utf8")).passkeys[0].signCount).toBe(4);
  });

  it("deleting an account removes its record and holder index and ends the session", async () => {
    const { account } = await signUp();
    const { signInLawyer, deleteAccount, accountSession } = await A();
    await signInLawyer({ id: "L-00000000aa", route: "advocate", holder: "H-aaaaaaaaaaaaaaaa" }, SECRET, account);
    expect(existsSync(path.join(dir, "holders", "H-aaaaaaaaaaaaaaaa.json"))).toBe(true);
    expect(await deleteAccount()).toBe(true);
    expect(existsSync(path.join(dir, "accounts", `${account}.json`))).toBe(false);
    expect(existsSync(path.join(dir, "holders", "H-aaaaaaaaaaaaaaaa.json"))).toBe(false);
    expect(await accountSession()).toBeUndefined();
  });
});

describe("accounts: the lawyer link comes only from a КЕП sign-in", () => {
  it("a signed-in reader who passes the КЕП check becomes a lawyer, and the holder finds them next time", async () => {
    const { account } = await signUp();
    const { signInLawyer, accountSession, accountOfHolder } = await A();
    const s = await signInLawyer({ id: "L-1111111111", route: "notary", holder: "H-1111111111111111" }, SECRET, account);
    expect(s).toEqual({ a: account, g: 1, l: "L-1111111111", r: "notary" });
    expect(await accountSession()).toEqual(s);
    expect((await accountOfHolder("H-1111111111111111"))?.id).toBe(account);
  });

  it("a signed-in account that did not start the КЕП sign-in (a shared browser) is never linked", async () => {
    const { account } = await signUp();
    const { signInLawyer, accountOfHolder } = await A();
    const s = await signInLawyer({ id: "L-4444444444", route: "advocate", holder: "H-4444444444444444" }, SECRET, undefined);
    expect(s.a).not.toBe(account);
    expect((await accountOfHolder("H-4444444444444444"))?.id).toBe(s.a);
    // nor one that already carries another lawyer's link
    jar.clear();
    const other = await signUp();
    await signInLawyer({ id: "L-5555555555", route: "advocate", holder: "H-5555555555555555" }, SECRET, other.account);
    const again = await signInLawyer({ id: "L-6666666666", route: "advocate", holder: "H-6666666666666666" }, SECRET, other.account);
    expect(again.a).not.toBe(other.account);
  });

  it("a stale holder index (the account now carries another link) leads nowhere", async () => {
    const { account } = await signUp();
    const { signInLawyer, accountOfHolder } = await A();
    await signInLawyer({ id: "L-7777777777", route: "advocate", holder: "H-7777777777777777" }, SECRET, account);
    expect((await accountOfHolder("H-7777777777777777"))?.id).toBe(account);
    // the account's link changed by other means; the index still names it
    const file = path.join(dir, "accounts", `${account}.json`);
    const a = JSON.parse(readFileSync(file, "utf8"));
    a.lawyer.holder = "H-8888888888888888";
    writeFileSync(file, JSON.stringify(a));
    expect(await accountOfHolder("H-7777777777777777")).toBeUndefined();
    // and a second lawyer's КЕП never takes over an account that carries another lawyer's link
    const s = await signInLawyer({ id: "L-8888888888", route: "advocate", holder: "H-9898989898989898" }, SECRET, account);
    expect(s.a).not.toBe(account);
  });

  it("a revoked lawyer: no lawyer powers from a passkey, an old cookie, or a stale link", async () => {
    const { auth, account } = await signUp();
    const { signInLawyer, loginPasskey, lawyerNow, accountSession } = await A();
    await signInLawyer({ id: "L-9999999999", route: "advocate", holder: "H-9999999999999999" }, SECRET, account);
    const { currentSession } = await import("@/lib/lawyer-session");
    expect(await currentSession({ fresh: true })).toEqual({ id: "L-9999999999", route: "advocate" });
    registry["L-9999999999"] = { revoked: true };
    expect(await currentSession()).toBeUndefined();
    expect(await currentSession({ fresh: true })).toBeUndefined();
    jar.clear();
    const c = await challenge("login");
    expect((await loginPasskey(auth.get({ challenge: c, origin: ORIGIN, rpId: RP, userHandle: handle(account) }))).ok).toBe(true);
    expect((await accountSession())?.l).toBeUndefined();
    delete registry["L-9999999999"];
    // a cookie that names a link the account no longer has
    const { seal } = await import("@/lib/seal");
    jar.set("kn_session", seal({ a: account, l: "L-0000000bad", r: "advocate" }, "account-v1", SECRET, 60_000));
    expect(await lawyerNow(await accountSession())).toBeUndefined();
  });

  it("removing a passkey ends the lawyer powers of every other session of the account", async () => {
    const { account } = await signUp();
    const { signInLawyer, removePasskey, lawyerNow, accountSession } = await A();
    await signInLawyer({ id: "L-1212121212", route: "advocate", holder: "H-1212121212121212" }, SECRET, account);
    const other = jar.get("kn_session")!; // a session elsewhere (a borrowed device)
    expect(await lawyerNow(await accountSession())).toBeTruthy();
    const second = new FakeAuthenticator();
    const c = await challenge("add");
    expect((await (await A()).registerPasskey("add", second.create({ challenge: c, origin: ORIGIN, rpId: RP }))).ok).toBe(true);
    expect(await removePasskey(second.get({ challenge: "x", origin: ORIGIN, rpId: RP }).id)).toBe(true);
    expect(await lawyerNow(await accountSession())).toBeTruthy(); // this session goes on
    jar.set("kn_session", other);
    expect(await lawyerNow(await accountSession())).toBeUndefined();
  });

  it("two lawyers' КЕП without a personal number never share an account", async () => {
    const { account } = await signUp();
    const { signInLawyer } = await A();
    await signInLawyer({ id: "L-1313131313", route: "advocate" }, SECRET, account);
    const s = await signInLawyer({ id: "L-1414141414", route: "advocate" }, SECRET, account);
    expect(s.a).not.toBe(account);
  });

  it("a passkey can be removed", async () => {
    const { auth, account } = await signUp();
    const { removePasskey } = await A();
    const id = auth.get({ challenge: "x", origin: ORIGIN, rpId: RP }).id;
    expect(await removePasskey(id)).toBe(true);
    expect(JSON.parse(readFileSync(path.join(dir, "accounts", `${account}.json`), "utf8")).passkeys).toHaveLength(0);
  });

  it("no account yet: one is made for the КЕП holder", async () => {
    const { signInLawyer } = await A();
    const s = await signInLawyer({ id: "L-2222222222", route: "advocate", holder: "H-2222222222222222" }, SECRET);
    expect(s.a).toMatch(/^U-/);
    expect(s.l).toBe("L-2222222222");
  });

  it("a holder whose КЕП already belongs to another account goes to that account", async () => {
    const { signInLawyer } = await A();
    const first = await signInLawyer({ id: "L-3333333333", route: "advocate", holder: "H-3333333333333333" }, SECRET);
    jar.clear();
    await signUp();
    const again = await signInLawyer({ id: "L-3333333333", route: "advocate", holder: "H-3333333333333333" }, SECRET);
    expect(again.a).toBe(first.a);
  });

  it("the store refuses keys outside its folders", async () => {
    const { store } = await import("@/lib/store");
    await expect(store()!.get("accounts/../../x.json")).rejects.toThrow();
    await expect(store()!.put("secrets/x.json", {}, undefined, "x")).rejects.toThrow();
  });

  it("nothing in the store holds an email or a name", () => {
    const all = readdirSync(path.join(dir, "accounts")).map((f) => readFileSync(path.join(dir, "accounts", f), "utf8")).join("\n");
    expect(all).not.toMatch(/@|email|name/i);
  });
});

describe("the passkey route", () => {
  const post = async (body: unknown, headers: Record<string, string> = { origin: ORIGIN, "content-type": "application/json" }) => {
    const { POST } = await import("@/app/api/account/passkey/route");
    return POST(new Request(`${ORIGIN}/api/account/passkey`, { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body), headers }));
  };

  it("same origin only (CSRF), JSON only, small bodies only", async () => {
    expect((await post({ step: "options", kind: "login" }, { "content-type": "application/json" })).status).toBe(403);
    expect((await post({ step: "options", kind: "login" }, { origin: "https://evil.example", "content-type": "application/json" })).status).toBe(403);
    expect((await post({ step: "options", kind: "login" }, { origin: ORIGIN, "content-type": "text/plain" })).status).toBe(400);
    expect((await post("x".repeat(20_000))).status).toBe(413);
    expect((await post({ step: "nope" })).status).toBe(400);
    const ok = await post({ step: "options", kind: "login" });
    expect(ok.status).toBe(200);
    expect((await ok.json()).options.rpId).toBe(RP);
  });

  it("a whole sign-up through the route", async () => {
    const res = await post({ step: "options", kind: "create" });
    const { options } = await res.json();
    const cred = new FakeAuthenticator().create({ challenge: options.challenge, origin: ORIGIN, rpId: RP });
    const done = await (await post({ step: "create", kind: "create", credential: cred })).json();
    expect(done.ok).toBe(true);
  });
});
