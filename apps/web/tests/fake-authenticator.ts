// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** A software passkey for the tests: makes registrations and assertions as a browser would. */

import { createHash, generateKeyPairSync, randomBytes, sign, type KeyObject } from "node:crypto";

type Cbor = number | string | Uint8Array | Cbor[] | Map<Cbor, Cbor>;

function head(major: number, n: number): number[] {
  if (n < 24) return [(major << 5) | n];
  if (n < 256) return [(major << 5) | 24, n];
  if (n < 65536) return [(major << 5) | 25, n >> 8, n & 255];
  return [(major << 5) | 26, (n >>> 24) & 255, (n >> 16) & 255, (n >> 8) & 255, n & 255];
}

export function encodeCbor(v: Cbor): Uint8Array {
  const out: number[] = [];
  const go = (x: Cbor) => {
    if (typeof x === "number") out.push(...(x >= 0 ? head(0, x) : head(1, -1 - x)));
    else if (typeof x === "string") {
      const b = Buffer.from(x, "utf8");
      out.push(...head(3, b.length), ...b);
    } else if (x instanceof Uint8Array) out.push(...head(2, x.length), ...x);
    else if (Array.isArray(x)) {
      out.push(...head(4, x.length));
      x.forEach(go);
    } else {
      out.push(...head(5, x.size));
      for (const [k, val] of x) {
        go(k);
        go(val);
      }
    }
  };
  go(v);
  return Uint8Array.from(out);
}

const b64u = (b: Uint8Array | Buffer) => Buffer.from(b).toString("base64url");

export class FakeAuthenticator {
  readonly credId = randomBytes(32);
  private key: KeyObject;
  private pub: KeyObject;
  counter: number;

  readonly kind: "es256" | "ed25519";
  constructor(kind: "es256" | "ed25519" = "es256", counter = 0) {
    this.kind = kind;
    this.counter = counter;
    const pair = kind === "es256" ? generateKeyPairSync("ec", { namedCurve: "P-256" }) : generateKeyPairSync("ed25519");
    this.key = pair.privateKey;
    this.pub = pair.publicKey;
  }

  private cose(): Map<Cbor, Cbor> {
    const jwk = this.pub.export({ format: "jwk" }) as { x: string; y?: string };
    const m = new Map<Cbor, Cbor>();
    if (this.kind === "es256") {
      m.set(1, 2).set(3, -7).set(-1, 1).set(-2, Buffer.from(jwk.x, "base64url")).set(-3, Buffer.from(jwk.y!, "base64url"));
    } else m.set(1, 1).set(3, -8).set(-1, 6).set(-2, Buffer.from(jwk.x, "base64url"));
    return m;
  }

  private authData(rpId: string, flags: number, attested: boolean): Buffer {
    const parts = [createHash("sha256").update(rpId).digest(), Buffer.from([flags]), Buffer.alloc(4)];
    parts[2]!.writeUInt32BE(this.counter);
    if (attested) {
      const len = Buffer.alloc(2);
      len.writeUInt16BE(this.credId.length);
      parts.push(Buffer.alloc(16), len, this.credId, Buffer.from(encodeCbor(this.cose())));
    }
    return Buffer.concat(parts);
  }

  create(o: { challenge: string; origin: string; rpId: string; type?: string; flags?: number }) {
    const clientDataJSON = Buffer.from(JSON.stringify({ type: o.type ?? "webauthn.create", challenge: o.challenge, origin: o.origin, crossOrigin: false }));
    const att = new Map<Cbor, Cbor>().set("fmt", "none").set("attStmt", new Map()).set("authData", this.authData(o.rpId, o.flags ?? 0x45, true));
    return { id: b64u(this.credId), clientDataJSON: b64u(clientDataJSON), attestationObject: b64u(encodeCbor(att)) };
  }

  get(o: { challenge: string; origin: string; rpId: string; userHandle?: string; type?: string; flags?: number; bump?: boolean }) {
    if (o.bump !== false && this.counter > 0) this.counter++;
    const clientDataJSON = Buffer.from(JSON.stringify({ type: o.type ?? "webauthn.get", challenge: o.challenge, origin: o.origin }));
    const ad = this.authData(o.rpId, o.flags ?? 0x05, false);
    const data = Buffer.concat([ad, createHash("sha256").update(clientDataJSON).digest()]);
    const signature = this.kind === "es256" ? sign("sha256", data, this.key) : sign(null, data, this.key);
    return { id: b64u(this.credId), clientDataJSON: b64u(clientDataJSON), authenticatorData: b64u(ad), signature: b64u(signature), userHandle: o.userHandle ?? null };
  }
}
