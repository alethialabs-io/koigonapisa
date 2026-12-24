// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import "server-only";
import { randomBytes } from "node:crypto";
import { cookies } from "next/headers";
import type { Route } from "./lawyer";
import { SITE_URL } from "./format";
import { REGISTRY } from "./lawyer-data";
import { NonceLedger } from "./lawyer-kep";
import { lawyerSecret, seal, unseal } from "./seal";
import { store, update, type Store } from "./store";
import { verifyAssertion, verifyRegistration, type Alg, type AssertionInput, type Expected, type RegistrationInput, type WebAuthnFailure } from "./webauthn";

/**
 * Accounts (docs/ACCOUNTS.md). Everyone may have one; it is a pseudonym (`U-` and ten hex
 * digits) with passkeys, and nothing else unless its holder connects a КЕП: then it also carries
 * the lawyer's register pseudonym (`L-…`), route and holder key. Only an account with a lawyer
 * link may answer a problem as a lawyer (za-yuristi/actions.ts submitVerdict), and only a link made
 * by a КЕП sign-in that the register or a maintainer confirmed exists (lawyer-flow.ts finishKep).
 *
 * Kept in the private store (store.ts): `accounts/<id>.json` (public keys, the lawyer link) and
 * `holders/<H-…>.json` (which account a КЕП holder's key belongs to). No email, no name.
 *
 * The session is a sealed cookie (`kn_session`, purpose account-v1, 180 days): the account id and,
 * for a lawyer, the lawyer pseudonym and route. Without a configured store a КЕП sign-in still
 * opens a lawyer session with no account, as before accounts.
 */

export const SESSION_COOKIE = "kn_session";
export const SESSION_TTL = 180 * 24 * 60 * 60 * 1000;
/** The passkey ceremony's challenge, bound to the browser for a few minutes. */
export const WEBAUTHN_COOKIE = "kn_wa";
const WEBAUTHN_TTL = 5 * 60 * 1000;
export const MAX_PASSKEYS = 10;

export interface Passkey {
  id: string;
  publicKey: string;
  alg: Alg;
  signCount: number;
  created: string;
}

export interface LawyerLink {
  id: string;
  route: Route;
  holder?: string;
  since: string;
}

export interface Account {
  v: 1;
  id: string;
  created: string;
  passkeys: Passkey[];
  lawyer?: LawyerLink;
  /** A name the holder chose to show in the forum instead of the pseudonym (opt-in). */
  name?: string;
  /** Session generation: bumped when a passkey is removed or the lawyer link changes; older sessions lose their powers. */
  gen?: number;
}

export interface AccountSession {
  /** The account, when the store is configured. */
  a?: string;
  /** The lawyer pseudonym and route, when a КЕП made this account a lawyer's. */
  l?: string;
  r?: Route;
  /** The account's session generation when this session began. */
  g?: number;
}

const today = () => new Date().toISOString().slice(0, 10);
export const newAccountId = () => `U-${randomBytes(5).toString("hex")}`;
const isAccountId = (s: unknown): s is string => typeof s === "string" && /^U-[0-9a-f]{10}$/.test(s);
const accountKey = (id: string) => `accounts/${id}.json`;
const holderKey = (h: string) => `holders/${h}.json`;

/** The origin and RP ID passkeys are bound to (WEBAUTHN_ORIGIN, WEBAUTHN_RP_ID; else the site's). */
export function relyingParty(env: NodeJS.ProcessEnv = process.env): { origin: string; rpId: string } {
  const origin = new URL(env.WEBAUTHN_ORIGIN || SITE_URL).origin;
  return { origin, rpId: env.WEBAUTHN_RP_ID || new URL(origin).hostname };
}

const cookieOptions = (maxAgeMs: number) => ({
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
  maxAge: Math.floor(maxAgeMs / 1000),
});

// --------------------------------------------------------------------------- the session

export async function accountSession(): Promise<AccountSession | undefined> {
  const secret = lawyerSecret();
  const raw = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!secret || !raw) return undefined;
  const s = unseal<AccountSession>(raw, "account-v1", secret);
  return s && (s.a || s.l) ? s : undefined;
}

export async function startAccountSession(s: AccountSession, secret: string): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, seal(s, "account-v1", secret, SESSION_TTL), cookieOptions(SESSION_TTL));
}

export async function endSession(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}

/** The session for an account; a lawyer link whose registry entry is revoked carries no powers. */
const sessionOf = (a: Account): AccountSession => ({ a: a.id, g: a.gen ?? 0, ...(a.lawyer && !revoked(a.lawyer.id) ? { l: a.lawyer.id, r: a.lawyer.route } : {}) });

/** Whether a session is still of the account's current generation. */
export const current = (session: AccountSession, a: Pick<Account, "gen">) => (session.g ?? 0) === (a.gen ?? 0);

/** Revoked in the public registry (label `revoked`, docs/REVIEW-LAWYERS.md §3). */
export function revoked(lawyer: string): boolean {
  return Boolean((REGISTRY as Record<string, { revoked?: boolean } | undefined>)[lawyer]?.revoked);
}

// --------------------------------------------------------------------------- passkeys

export type PasskeyKind = "create" | "login" | "add";

interface Challenge {
  c: string;
  k: PasskeyKind;
  /** For `add`: the account the new passkey joins. */
  a?: string;
}

/** Challenges already answered on this instance (the cookie is deleted too). */
const used = new NonceLedger();

export type PasskeyFailure = WebAuthnFailure | "expired" | "unknown" | "not-configured" | "limit" | "taken";

/**
 * The options for navigator.credentials.create / get, and the challenge bound to this browser.
 * `add` needs a signed-in account; `create` makes a new one at the end.
 */
export async function passkeyOptions(kind: PasskeyKind): Promise<{ ok: true; options: Record<string, unknown> } | { ok: false; reason: PasskeyFailure }> {
  const secret = lawyerSecret();
  if (!secret || !store()) return { ok: false, reason: "not-configured" };
  const session = await accountSession();
  if (kind === "add" && !session?.a) return { ok: false, reason: "unknown" };
  const userId = kind === "create" ? newAccountId() : kind === "add" ? session!.a! : undefined;
  const c = randomBytes(32).toString("base64url");
  (await cookies()).set(WEBAUTHN_COOKIE, seal({ c, k: kind, ...(userId ? { a: userId } : {}) } satisfies Challenge, "webauthn", secret, WEBAUTHN_TTL), cookieOptions(WEBAUTHN_TTL));
  const { rpId } = relyingParty();
  if (kind === "login") return { ok: true, options: { challenge: c, rpId, userVerification: "required", timeout: WEBAUTHN_TTL } };
  let exclude: string[] = [];
  if (kind === "add") exclude = ((await store()!.get<Account>(accountKey(userId!)))?.data.passkeys ?? []).map((p) => p.id);
  return {
    ok: true,
    options: {
      challenge: c,
      rp: { id: rpId, name: "koigonapisa.bg" },
      user: { id: Buffer.from(userId!).toString("base64url"), name: userId, displayName: userId },
      pubKeyCredParams: [
        { type: "public-key", alg: -7 },
        { type: "public-key", alg: -8 },
        { type: "public-key", alg: -257 },
      ],
      authenticatorSelection: { residentKey: "required", requireResidentKey: true, userVerification: "required" },
      attestation: "none",
      excludeCredentials: exclude.map((id) => ({ type: "public-key", id })),
      timeout: WEBAUTHN_TTL,
    },
  };
}

/** The challenge this browser was given, used once. */
async function takeChallenge(secret: string, kind: PasskeyKind): Promise<Challenge | undefined> {
  const jar = await cookies();
  const raw = jar.get(WEBAUTHN_COOKIE)?.value;
  const ch = raw ? unseal<Challenge>(raw, "webauthn", secret) : undefined;
  jar.delete(WEBAUTHN_COOKIE);
  if (!ch || ch.k !== kind || !used.use(ch.c, Date.now() + WEBAUTHN_TTL)) return undefined;
  return ch;
}

const expected = (c: string): Expected => ({ challenge: c, ...relyingParty() });

/** A new passkey: a new account (`create`) or one more for the signed-in account (`add`). */
export async function registerPasskey(kind: "create" | "add", input: RegistrationInput): Promise<{ ok: true; account: string } | { ok: false; reason: PasskeyFailure }> {
  const secret = lawyerSecret();
  const s = store();
  if (!secret || !s) return { ok: false, reason: "not-configured" };
  const ch = await takeChallenge(secret, kind);
  if (!ch || !isAccountId(ch.a)) return { ok: false, reason: "expired" };
  if (kind === "add") {
    const session = await accountSession();
    if (session?.a !== ch.a) return { ok: false, reason: "expired" };
  }
  const v = verifyRegistration(input, expected(ch.c));
  if (!v.ok) return v;
  const passkey: Passkey = { id: v.id, publicKey: v.publicKey, alg: v.alg, signCount: v.signCount, created: today() };
  let refused: PasskeyFailure | undefined;
  const account = await update<Account>(
    s,
    accountKey(ch.a),
    (cur) => {
      if (kind === "create" && cur) return (refused = "taken"), undefined;
      if (kind === "add" && !cur) return (refused = "unknown"), undefined;
      const base: Account = cur ?? { v: 1, id: ch.a!, created: today(), passkeys: [] };
      if (base.passkeys.some((p) => p.id === passkey.id)) return (refused = "taken"), undefined;
      if (base.passkeys.length >= MAX_PASSKEYS) return (refused = "limit"), undefined;
      return { ...base, passkeys: [...base.passkeys, passkey] };
    },
    kind === "create" ? "account: new" : "account: passkey added",
  );
  if (refused || !account) return { ok: false, reason: refused ?? "unknown" };
  // a lawyer session without an account (КЕП before accounts) keeps its link
  const before = await accountSession();
  let merged = account;
  if (kind === "create" && before?.l && !before.a) {
    merged = (await linkAccount(s, account.id, { id: before.l, route: before.r!, since: today() })) ?? account;
  }
  await startAccountSession(sessionOf(merged), secret);
  return { ok: true, account: account.id };
}

/** Sign-in with a passkey: the account is the credential's user handle. */
export async function loginPasskey(input: AssertionInput): Promise<{ ok: true; account: string } | { ok: false; reason: PasskeyFailure }> {
  const secret = lawyerSecret();
  const s = store();
  if (!secret || !s) return { ok: false, reason: "not-configured" };
  const ch = await takeChallenge(secret, "login");
  if (!ch) return { ok: false, reason: "expired" };
  const handle = input.userHandle ? Buffer.from(input.userHandle, "base64url").toString("utf8") : "";
  if (!isAccountId(handle)) return { ok: false, reason: "unknown" };
  const got = await s.get<Account>(accountKey(handle));
  const pk = got?.data.passkeys.find((p) => p.id === input.id);
  if (!got || !pk) return { ok: false, reason: "unknown" };
  const v = verifyAssertion(input, pk, expected(ch.c));
  if (!v.ok) return v;
  // a counter that grew is written back (synced passkeys keep 0 and cost no write)
  if (v.signCount > pk.signCount) {
    await update<Account>(
      s,
      accountKey(handle),
      (cur) => (cur ? { ...cur, passkeys: cur.passkeys.map((p) => (p.id === pk.id ? { ...p, signCount: Math.max(p.signCount, v.signCount) } : p)) } : undefined),
      "account: counter",
    );
  }
  await startAccountSession(sessionOf(got.data), secret);
  return { ok: true, account: handle };
}

// --------------------------------------------------------------------------- the lawyer link

async function linkAccount(s: Store, account: string, link: LawyerLink): Promise<Account | undefined> {
  let old: string | undefined;
  const a = await update<Account>(
    s,
    accountKey(account),
    (cur) => {
      if (!cur) return undefined;
      old = cur.lawyer?.holder;
      const changed = cur.lawyer?.id !== link.id || cur.lawyer?.holder !== link.holder;
      return { ...cur, lawyer: link, ...(changed ? { gen: (cur.gen ?? 0) + 1 } : {}) };
    },
    "account: lawyer linked",
  );
  if (!a) return undefined;
  if (link.holder) await update<{ account: string }>(s, holderKey(link.holder), () => ({ account }), "holder");
  // the account's earlier КЕП no longer leads here
  if (old && old !== link.holder) {
    const h = await s.get<{ account: string }>(holderKey(old));
    if (h && h.data.account === account) await s.del(holderKey(old), h.sha, "holder: replaced").catch(() => undefined);
  }
  return a;
}

/** The account a КЕП holder's key belongs to, if any. */
export async function accountOfHolder(holder: string): Promise<Account | undefined> {
  const s = store();
  if (!s || !/^H-[0-9a-f]{16}$/.test(holder)) return undefined;
  const h = await s.get<{ account: string }>(holderKey(holder));
  if (!h || !isAccountId(h.data.account)) return undefined;
  const a = (await s.get<Account>(accountKey(h.data.account)))?.data;
  // the index is a hint: the account must still carry this holder's link
  return a?.lawyer?.holder === holder ? a : undefined;
}

/**
 * After a КЕП sign-in the register or a maintainer confirmed (lawyer-flow.ts finishKep): the
 * lawyer link goes on the holder's own account if the КЕП has one; else on the signed-in account,
 * but only if that account started this sign-in (`startedBy`, sealed in the flow's state; the form
 * names the account it joins) and carries no other lawyer's link; else on a new account. Without
 * a store: a lawyer session with no account.
 */
export async function signInLawyer(link: { id: string; route: Route; holder?: string }, secret: string, startedBy?: string): Promise<AccountSession> {
  const s = store();
  if (!s) {
    const session = { l: link.id, r: link.route };
    await startAccountSession(session, secret);
    return session;
  }
  const full: LawyerLink = { ...link, since: today() };
  const current = await accountSession();
  const owner = link.holder ? await accountOfHolder(link.holder) : undefined;
  // the signed-in account only if it started this КЕП sign-in (the page said which account it
  // joins) and is not another lawyer's; else the КЕП's own account, or a new one
  const mine = current?.a && startedBy === current.a ? await s.get<Account>(accountKey(current.a)) : undefined;
  const same = mine?.data.lawyer && link.holder !== undefined && mine.data.lawyer.holder === link.holder && mine.data.lawyer.id === link.id;
  const joinable = mine && (!mine.data.lawyer || same) ? mine.data.id : undefined;
  let target = owner?.id ?? joinable;
  if (!target) {
    target = newAccountId();
    await s.put(accountKey(target), { v: 1, id: target, created: today(), passkeys: [] } satisfies Account, undefined, "account: new (КЕП)");
  }
  const account = await linkAccount(s, target, full);
  const session = account ? sessionOf(account) : { a: target, l: link.id, r: link.route };
  await startAccountSession(session, secret);
  return session;
}

/** The signed-in account's record. */
export async function currentAccount(): Promise<Account | undefined> {
  const s = store();
  const id = (await accountSession())?.a;
  if (!s || !isAccountId(id)) return undefined;
  return (await s.get<Account>(accountKey(id)))?.data;
}

/**
 * Deletes the signed-in account: its record and its holder index. Public records (answers under the
 * lawyer pseudonym, the registry issue) stay, as the privacy note says. Ends the session.
 */
export async function deleteAccount(): Promise<boolean> {
  const s = store();
  const id = (await accountSession())?.a;
  if (!s || !isAccountId(id)) return false;
  const got = await s.get<Account>(accountKey(id));
  if (got) {
    const holder = got.data.lawyer?.holder;
    if (holder) {
      const h = await s.get<{ account: string }>(holderKey(holder));
      if (h && h.data.account === id) await s.del(holderKey(holder), h.sha, "holder: account deleted");
    }
    await s.del(accountKey(id), got.sha, "account: deleted");
  }
  await endSession();
  return true;
}

/** Sets (or, with undefined, removes) the name shown instead of the pseudonym. */
export async function setDisplayName(name: string | undefined): Promise<boolean> {
  const s = store();
  const id = (await accountSession())?.a;
  if (!s || !isAccountId(id)) return false;
  await update<Account>(
    s,
    accountKey(id),
    (cur) => {
      if (!cur) return undefined;
      const { name: _old, ...rest } = cur;
      void _old;
      return name ? { ...rest, name } : rest;
    },
    "account: name",
  );
  return true;
}

/** Removes one of the signed-in account's passkeys (a key added from a borrowed device, say). */
export async function removePasskey(id: string): Promise<boolean> {
  const s = store();
  const account = (await accountSession())?.a;
  if (!s || !isAccountId(account) || !/^[A-Za-z0-9_-]{16,1400}$/.test(id)) return false;
  const a = await update<Account>(
    s,
    accountKey(account),
    (cur) => (cur && cur.passkeys.some((p) => p.id === id) ? { ...cur, passkeys: cur.passkeys.filter((p) => p.id !== id), gen: (cur.gen ?? 0) + 1 } : undefined),
    "account: passkey removed",
  );
  // every other session of the account is now of an older generation; this one goes on
  if (a) await startAccountSession(sessionOf(a), lawyerSecret()!);
  return Boolean(a);
}

/**
 * The lawyer behind this session, checked against the store now (for filing an answer): the
 * account must still carry the link and the registry must not have revoked it.
 */
export async function lawyerNow(session: AccountSession | undefined): Promise<{ id: string; route: Route } | undefined> {
  if (!session?.l || !session.r || revoked(session.l)) return undefined;
  const s = store();
  if (s && session.a) {
    if (!isAccountId(session.a)) return undefined;
    const a = (await s.get<Account>(accountKey(session.a)))?.data;
    if (!a || a.lawyer?.id !== session.l || !current(session, a)) return undefined;
  }
  return { id: session.l, route: session.r };
}
