// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Passkeys (WebAuthn Level 2), checked on our own server with node:crypto: no identity provider,
 * no library. Registration asks for no attestation (`attestation: "none"`), so it reads only the
 * new credential's id and public key from the authenticator data; sign-in checks the assertion
 * against the stored public key. Both check the challenge (single use, from a sealed cookie), the
 * origin, the RP ID hash, and the user-presence and user-verification flags. Pure: the caller supplies what is expected.
 */

import { createHash, createPublicKey, verify, type KeyObject } from "node:crypto";

// --------------------------------------------------------------------------- CBOR (RFC 8949), what WebAuthn uses

type Cbor = number | bigint | string | Uint8Array | boolean | null | undefined | Cbor[] | Map<Cbor, Cbor>;

/** Decodes one CBOR item; `end` is where it stopped. Definite lengths only, depth and size bounded. */
export function decodeCbor(buf: Uint8Array, start = 0, depth = 0): { value: Cbor; end: number } {
  if (depth > 16) throw new Error("cbor: too deep");
  let p = start;
  const need = (n: number) => {
    if (p + n > buf.length) throw new Error("cbor: truncated");
  };
  need(1);
  const ib = buf[p++]!;
  const major = ib >> 5;
  const info = ib & 0x1f;
  const arg = (): number => {
    if (info < 24) return info;
    const n = info === 24 ? 1 : info === 25 ? 2 : info === 26 ? 4 : info === 27 ? 8 : -1;
    if (n < 0) throw new Error("cbor: indefinite or reserved");
    need(n);
    let v = 0;
    for (let i = 0; i < n; i++) v = v * 256 + buf[p++]!;
    if (!Number.isSafeInteger(v)) throw new Error("cbor: too large");
    return v;
  };
  switch (major) {
    case 0:
      return { value: arg(), end: p };
    case 1:
      return { value: -1 - arg(), end: p };
    case 2: {
      const n = arg();
      need(n);
      return { value: buf.slice(p, p + n), end: p + n };
    }
    case 3: {
      const n = arg();
      need(n);
      return { value: new TextDecoder("utf-8", { fatal: true }).decode(buf.subarray(p, p + n)), end: p + n };
    }
    case 4: {
      const n = arg();
      if (n > 1024) throw new Error("cbor: too long");
      const out: Cbor[] = [];
      for (let i = 0; i < n; i++) {
        const r = decodeCbor(buf, p, depth + 1);
        out.push(r.value);
        p = r.end;
      }
      return { value: out, end: p };
    }
    case 5: {
      const n = arg();
      if (n > 1024) throw new Error("cbor: too long");
      const out = new Map<Cbor, Cbor>();
      for (let i = 0; i < n; i++) {
        const k = decodeCbor(buf, p, depth + 1);
        const v = decodeCbor(buf, k.end, depth + 1);
        if (out.has(k.value)) throw new Error("cbor: duplicate key");
        out.set(k.value, v.value);
        p = v.end;
      }
      return { value: out, end: p };
    }
    case 7:
      if (info === 20) return { value: false, end: p };
      if (info === 21) return { value: true, end: p };
      if (info === 22) return { value: null, end: p };
      if (info === 23) return { value: undefined, end: p };
      throw new Error("cbor: unsupported simple value");
    default:
      throw new Error("cbor: unsupported type");
  }
}

// --------------------------------------------------------------------------- keys

export const ALGS = { ES256: -7, EdDSA: -8, RS256: -257 } as const;
export type Alg = (typeof ALGS)[keyof typeof ALGS];

const b64u = (b: Uint8Array) => Buffer.from(b).toString("base64url");

/** A COSE public key (RFC 9053) as a Node key: EC2 P-256 (ES256), OKP Ed25519 (EdDSA), RSA (RS256). */
export function coseKey(m: Map<Cbor, Cbor>): { key: KeyObject; alg: Alg } {
  const kty = m.get(1);
  const alg = m.get(3);
  const bytes = (k: number) => {
    const v = m.get(k);
    if (!(v instanceof Uint8Array)) throw new Error("cose: missing parameter");
    return v;
  };
  if (kty === 2 && alg === ALGS.ES256 && m.get(-1) === 1) {
    const x = bytes(-2);
    const y = bytes(-3);
    if (x.length !== 32 || y.length !== 32) throw new Error("cose: bad point");
    return { key: createPublicKey({ key: { kty: "EC", crv: "P-256", x: b64u(x), y: b64u(y) }, format: "jwk" }), alg: ALGS.ES256 };
  }
  if (kty === 1 && alg === ALGS.EdDSA && m.get(-1) === 6) {
    const x = bytes(-2);
    if (x.length !== 32) throw new Error("cose: bad key");
    return { key: createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: b64u(x) }, format: "jwk" }), alg: ALGS.EdDSA };
  }
  if (kty === 3 && alg === ALGS.RS256) {
    const n = bytes(-1);
    if (n.length < 256) throw new Error("cose: RSA key under 2048 bits");
    return { key: createPublicKey({ key: { kty: "RSA", n: b64u(n), e: b64u(bytes(-2)) }, format: "jwk" }), alg: ALGS.RS256 };
  }
  throw new Error("cose: unsupported key");
}

/** The stored form of a public key: SPKI DER, base64url. */
export const spki = (k: KeyObject) => (k.export({ type: "spki", format: "der" }) as Buffer).toString("base64url");
const fromSpki = (s: string) => createPublicKey({ key: Buffer.from(s, "base64url"), format: "der", type: "spki" });

// --------------------------------------------------------------------------- the checks

export interface Expected {
  /** The challenge we issued (base64url), single use. */
  challenge: string;
  /** The site's origin, e.g. https://zakon.alethialabs.io. */
  origin: string;
  /** The RP ID, the site's host name. */
  rpId: string;
}

export type WebAuthnFailure = "format" | "type" | "challenge" | "origin" | "rp" | "presence" | "verification" | "key" | "signature" | "counter";
type Fail = { ok: false; reason: WebAuthnFailure };
const fail = (reason: WebAuthnFailure): Fail => ({ ok: false, reason });

const FLAG_UP = 0x01;
const FLAG_UV = 0x04;
const FLAG_AT = 0x40;
const FLAG_ED = 0x80;

function clientData(raw: string, type: "webauthn.create" | "webauthn.get", e: Expected): Fail | { hash: Buffer } {
  let buf: Buffer;
  let cd: { type?: unknown; challenge?: unknown; origin?: unknown; crossOrigin?: unknown };
  try {
    buf = Buffer.from(raw, "base64url");
    cd = JSON.parse(buf.toString("utf8"));
  } catch {
    return fail("format");
  }
  if (cd.type !== type) return fail("type");
  if (typeof cd.challenge !== "string" || cd.challenge !== e.challenge) return fail("challenge");
  if (cd.origin !== e.origin || cd.crossOrigin === true) return fail("origin");
  return { hash: createHash("sha256").update(buf).digest() };
}

interface AuthData {
  rpIdHash: Uint8Array;
  flags: number;
  signCount: number;
  credentialId?: Uint8Array;
  publicKey?: Map<Cbor, Cbor>;
}

function authData(b: Uint8Array): AuthData {
  if (b.length < 37) throw new Error("authData: short");
  const flags = b[32]!;
  const signCount = Buffer.from(b.subarray(33, 37)).readUInt32BE(0);
  const out: AuthData = { rpIdHash: b.subarray(0, 32), flags, signCount };
  let p = 37;
  if (flags & FLAG_AT) {
    if (b.length < p + 18) throw new Error("authData: short");
    p += 16; // aaguid
    const len = Buffer.from(b.subarray(p, p + 2)).readUInt16BE(0);
    p += 2;
    if (len < 16 || len > 1023 || b.length < p + len) throw new Error("authData: credential id");
    out.credentialId = b.slice(p, p + len);
    p += len;
    const k = decodeCbor(b, p);
    if (!(k.value instanceof Map)) throw new Error("authData: key");
    out.publicKey = k.value;
    p = k.end;
  }
  if (flags & FLAG_ED) p = decodeCbor(b, p).end;
  if (p !== b.length) throw new Error("authData: trailing bytes");
  return out;
}

const rpHash = (rpId: string) => createHash("sha256").update(rpId).digest();
const sameBytes = (a: Uint8Array, b: Uint8Array) => a.length === b.length && Buffer.from(a).equals(Buffer.from(b));

export interface RegistrationInput {
  id: string;
  clientDataJSON: string;
  attestationObject: string;
}

export interface NewCredential {
  /** base64url. */
  id: string;
  publicKey: string;
  alg: Alg;
  signCount: number;
}

/** A new passkey: who made it is ours to trust (no attestation), but it must answer our challenge here. */
export function verifyRegistration(input: RegistrationInput, e: Expected): ({ ok: true } & NewCredential) | Fail {
  const cd = clientData(input.clientDataJSON, "webauthn.create", e);
  if ("ok" in cd) return cd;
  let ad: AuthData;
  try {
    const att = decodeCbor(Buffer.from(input.attestationObject, "base64url"));
    if (!(att.value instanceof Map) || !(att.value.get("authData") instanceof Uint8Array)) return fail("format");
    ad = authData(att.value.get("authData") as Uint8Array);
  } catch {
    return fail("format");
  }
  if (!sameBytes(ad.rpIdHash, rpHash(e.rpId))) return fail("rp");
  if (!(ad.flags & FLAG_UP)) return fail("presence");
  // the person unlocked the key (PIN, fingerprint, face): an account may carry a lawyer's powers
  if (!(ad.flags & FLAG_UV)) return fail("verification");
  if (!ad.credentialId || !ad.publicKey) return fail("format");
  if (b64u(ad.credentialId) !== input.id) return fail("format");
  let key: { key: KeyObject; alg: Alg };
  try {
    key = coseKey(ad.publicKey);
  } catch {
    return fail("key");
  }
  return { ok: true, id: b64u(ad.credentialId), publicKey: spki(key.key), alg: key.alg, signCount: ad.signCount };
}

export interface AssertionInput {
  id: string;
  clientDataJSON: string;
  authenticatorData: string;
  signature: string;
  userHandle?: string | null;
}

/**
 * A sign-in: the stored key signed our challenge for our origin and RP ID, with the user present.
 * The signature counter must grow when the authenticator keeps one (a smaller or equal value
 * suggests a cloned key); synced passkeys report 0 and are not compared.
 */
export function verifyAssertion(
  input: AssertionInput,
  stored: { publicKey: string; alg: Alg; signCount: number },
  e: Expected,
): { ok: true; signCount: number; verified: boolean } | Fail {
  const cd = clientData(input.clientDataJSON, "webauthn.get", e);
  if ("ok" in cd) return cd;
  let raw: Buffer;
  let ad: AuthData;
  try {
    raw = Buffer.from(input.authenticatorData, "base64url");
    ad = authData(raw);
  } catch {
    return fail("format");
  }
  if (!sameBytes(ad.rpIdHash, rpHash(e.rpId))) return fail("rp");
  if (!(ad.flags & FLAG_UP)) return fail("presence");
  if (!(ad.flags & FLAG_UV)) return fail("verification");
  let ok = false;
  try {
    const key = fromSpki(stored.publicKey);
    const data = Buffer.concat([raw, cd.hash]);
    const sig = Buffer.from(input.signature, "base64url");
    ok = stored.alg === ALGS.EdDSA ? verify(null, data, key, sig) : verify("sha256", data, key, sig);
  } catch {
    ok = false;
  }
  if (!ok) return fail("signature");
  if ((ad.signCount !== 0 || stored.signCount !== 0) && ad.signCount <= stored.signCount) return fail("counter");
  return { ok: true, signCount: ad.signCount, verified: Boolean(ad.flags & FLAG_UV) };
}
