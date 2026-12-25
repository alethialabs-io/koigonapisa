// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The gateway's own server certificate when it terminates TLS itself (kep-gateway/server.ts,
 * KEP_TLS_HOSTS): a small ACME client (RFC 8555, Let's Encrypt, http-01 on port 80) and the place
 * the key and certificate are kept between restarts. No package beyond pkijs (for the CSR).
 *
 * Kept in an Azure blob container through the app's managed identity (KEP_CERT_STORE, the
 * container's URL: no key or connection string anywhere), or in a directory (KEP_CERT_DIR, tests).
 */

import { createHash, createPrivateKey, generateKeyPairSync, sign, type KeyObject, X509Certificate } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import * as asn1js from "asn1js";
import * as pkijs from "pkijs";

// --------------------------------------------------------------------------- storage

export interface Store {
  get(name: string): Promise<string | undefined>;
  put(name: string, data: string): Promise<void>;
}

export function dirStore(dir: string): Store {
  return {
    async get(name) {
      try {
        return await readFile(path.join(dir, name), "utf8");
      } catch {
        return undefined;
      }
    },
    async put(name, data) {
      await mkdir(dir, { recursive: true });
      await writeFile(path.join(dir, name), data, { mode: 0o600 });
    },
  };
}

/** A blob container, through the container app's managed identity (Storage Blob Data Contributor). */
export function blobStore(containerUrl: string, env: NodeJS.ProcessEnv = process.env): Store {
  const base = containerUrl.replace(/\/+$/, "");
  let token: { value: string; until: number } | undefined;
  async function bearer(): Promise<string> {
    if (token && token.until > Date.now() + 60_000) return token.value;
    // Container Apps and App Service: IDENTITY_ENDPOINT; Container Instances and VMs: the instance metadata service
    const endpoint = env.IDENTITY_ENDPOINT;
    const header = env.IDENTITY_HEADER;
    const q = new URLSearchParams({ resource: "https://storage.azure.com/", "api-version": endpoint && header ? "2019-08-01" : "2018-02-01" });
    if (env.KEP_IDENTITY_CLIENT_ID) q.set("client_id", env.KEP_IDENTITY_CLIENT_ID);
    const r =
      endpoint && header
        ? await fetch(`${endpoint}?${q}`, { headers: { "X-IDENTITY-HEADER": header } })
        : await fetch(`http://169.254.169.254/metadata/identity/oauth2/token?${q}`, { headers: { Metadata: "true" } });
    if (!r.ok) throw new Error(`identity: ${r.status}`);
    const j = (await r.json()) as { access_token: string; expires_on: string | number };
    token = { value: j.access_token, until: Number(j.expires_on) * 1000 };
    return token.value;
  }
  const headers = async (extra: Record<string, string> = {}) => ({ Authorization: `Bearer ${await bearer()}`, "x-ms-version": "2023-11-03", ...extra });
  return {
    async get(name) {
      const r = await fetch(`${base}/${encodeURIComponent(name)}`, { headers: await headers() });
      if (r.status === 404) return undefined;
      if (!r.ok) throw new Error(`blob get ${name}: ${r.status}`);
      return r.text();
    },
    async put(name, data) {
      const r = await fetch(`${base}/${encodeURIComponent(name)}`, {
        method: "PUT",
        headers: await headers({ "x-ms-blob-type": "BlockBlob", "Content-Type": "application/octet-stream" }),
        body: data,
      });
      if (!r.ok) throw new Error(`blob put ${name}: ${r.status}`);
    },
  };
}

// --------------------------------------------------------------------------- ACME (RFC 8555)

const b64u = (b: Buffer | Uint8Array | string) => Buffer.from(b).toString("base64url");

interface Account {
  key: KeyObject;
  jwk: { crv: string; kty: string; x: string; y: string };
  kid?: string;
}

function accountFrom(pem: string): Account {
  const key = createPrivateKey(pem);
  const { crv, kty, x, y } = key.export({ format: "jwk" }) as { crv: string; kty: string; x: string; y: string };
  return { key, jwk: { crv, kty, x, y } };
}

/** RFC 7638 thumbprint, for the http-01 key authorization. */
function thumbprint(jwk: Account["jwk"]): string {
  return b64u(createHash("sha256").update(JSON.stringify({ crv: jwk.crv, kty: jwk.kty, x: jwk.x, y: jwk.y })).digest());
}

export interface AcmeOptions {
  directory: string;
  store: Store;
  /** token -> key authorization, served on port 80 at /.well-known/acme-challenge/<token>. */
  challenges: Map<string, string>;
  log?: (msg: string) => void;
}

class Acme {
  private dir?: Record<string, string>;
  private nonce?: string;
  private account?: Account;
  private o: AcmeOptions;
  constructor(o: AcmeOptions) {
    this.o = o;
  }

  private async directory() {
    if (!this.dir) {
      const r = await fetch(this.o.directory);
      if (!r.ok) throw new Error(`acme directory: ${r.status}`);
      this.dir = (await r.json()) as Record<string, string>;
    }
    return this.dir;
  }

  private async freshNonce(): Promise<string> {
    if (this.nonce) {
      const n = this.nonce;
      this.nonce = undefined;
      return n;
    }
    const r = await fetch((await this.directory()).newNonce!, { method: "HEAD" });
    const n = r.headers.get("replay-nonce");
    if (!n) throw new Error("acme: no nonce");
    return n;
  }

  /** A signed POST (payload undefined: POST-as-GET). Retries once on badNonce. */
  async post(url: string, payload: unknown, retry = true): Promise<Response> {
    const acct = await this.acct();
    const protectedHeader: Record<string, unknown> = { alg: "ES256", nonce: await this.freshNonce(), url };
    if (acct.kid) protectedHeader.kid = acct.kid;
    else protectedHeader.jwk = acct.jwk;
    const p = b64u(JSON.stringify(protectedHeader));
    const pl = payload === undefined ? "" : b64u(JSON.stringify(payload));
    const signature = b64u(sign("sha256", Buffer.from(`${p}.${pl}`), { key: acct.key, dsaEncoding: "ieee-p1363" }));
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/jose+json" }, body: JSON.stringify({ protected: p, payload: pl, signature }) });
    const n = r.headers.get("replay-nonce");
    if (n) this.nonce = n;
    if (!r.ok) {
      const body = await r.text();
      if (retry && r.status === 400 && body.includes("badNonce")) return this.post(url, payload, false);
      throw new Error(`acme ${new URL(url).pathname}: ${r.status} ${body.slice(0, 300)}`);
    }
    return r;
  }

  private async acct(): Promise<Account> {
    if (this.account) return this.account;
    let pem = await this.o.store.get("acme-account.pem");
    if (!pem) {
      pem = generateKeyPairSync("ec", { namedCurve: "P-256" }).privateKey.export({ format: "pem", type: "pkcs8" }).toString();
      await this.o.store.put("acme-account.pem", pem);
    }
    this.account = accountFrom(pem);
    return this.account;
  }

  async register(): Promise<void> {
    const acct = await this.acct();
    if (acct.kid) return;
    const r = await this.post((await this.directory()).newAccount!, { termsOfServiceAgreed: true });
    acct.kid = r.headers.get("location") ?? undefined;
    if (!acct.kid) throw new Error("acme: no account URL");
  }

  private async poll(url: string, done: (s: string) => boolean, what: string): Promise<Record<string, unknown>> {
    for (let i = 0; i < 40; i++) {
      const j = (await (await this.post(url, undefined)).json()) as Record<string, unknown>;
      if (done(String(j.status))) return j;
      if (j.status === "invalid") throw new Error(`acme: ${what} invalid ${JSON.stringify(j).slice(0, 400)}`);
      await new Promise((res) => setTimeout(res, 1500));
    }
    throw new Error(`acme: ${what} timed out`);
  }

  /** A certificate for `host`: { key PEM, chain PEM }. */
  async issue(host: string): Promise<{ key: string; cert: string }> {
    await this.register();
    const order = await this.post((await this.directory()).newOrder!, { identifiers: [{ type: "dns", value: host }] });
    const orderUrl = order.headers.get("location")!;
    const o = (await order.json()) as { authorizations: string[]; finalize: string };
    const thumb = thumbprint((await this.acct()).jwk);
    for (const az of o.authorizations) {
      const a = (await (await this.post(az, undefined)).json()) as { status: string; challenges: { type: string; url: string; token: string }[] };
      if (a.status === "valid") continue;
      const ch = a.challenges.find((c) => c.type === "http-01");
      if (!ch) throw new Error("acme: no http-01 challenge");
      this.o.challenges.set(ch.token, `${ch.token}.${thumb}`);
      try {
        await this.post(ch.url, {});
        await this.poll(az, (s) => s === "valid", "authorization");
      } finally {
        this.o.challenges.delete(ch.token);
      }
    }
    const { privateKey } = generateKeyPairSync("ec", { namedCurve: "P-256" });
    const key = privateKey.export({ format: "pem", type: "pkcs8" }).toString();
    await this.post(o.finalize, { csr: b64u(await csr(host, privateKey)) });
    const done = await this.poll(orderUrl, (s) => s === "valid", "order");
    const cert = await (await this.post(String(done.certificate), undefined)).text();
    return { key, cert };
  }
}

/** A PKCS#10 request for one DNS name, signed with `key` (P-256). */
async function csr(host: string, key: KeyObject): Promise<Uint8Array> {
  const crypto = globalThis.crypto.subtle;
  const jwk = key.export({ format: "jwk" });
  const priv = await crypto.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const pub = await crypto.importKey("jwk", { kty: jwk.kty, crv: jwk.crv, x: jwk.x, y: jwk.y }, { name: "ECDSA", namedCurve: "P-256" }, true, ["verify"]);
  const req = new pkijs.CertificationRequest();
  req.subject.typesAndValues.push(new pkijs.AttributeTypeAndValue({ type: "2.5.4.3", value: new asn1js.Utf8String({ value: host }) }));
  await req.subjectPublicKeyInfo.importKey(pub);
  const san = new pkijs.GeneralNames({ names: [new pkijs.GeneralName({ type: 2, value: host })] });
  req.attributes = [
    new pkijs.Attribute({
      type: "1.2.840.113549.1.9.14",
      values: [new pkijs.Extensions({ extensions: [new pkijs.Extension({ extnID: "2.5.29.17", critical: false, extnValue: san.toSchema().toBER(false) })] }).toSchema()],
    }),
  ];
  await req.sign(priv, "SHA-256");
  return new Uint8Array(req.toSchema().toBER(false));
}

// --------------------------------------------------------------------------- the certificates

export interface HostCert {
  key: string;
  cert: string;
  notBefore: number;
  notAfter: number;
}

function read(json: string | undefined): HostCert | undefined {
  if (!json) return undefined;
  try {
    const { key, cert } = JSON.parse(json) as { key: string; cert: string };
    const x = new X509Certificate(cert);
    return { key, cert, notBefore: Date.parse(x.validFrom), notAfter: Date.parse(x.validTo) };
  } catch {
    return undefined;
  }
}

/** Renew once two thirds of the lifetime are gone (30 of 90 days left; works for shorter ones too). */
export const needsRenewal = (c: HostCert | undefined, now = Date.now()) => !c || now > c.notBefore + ((c.notAfter - c.notBefore) * 2) / 3;

/**
 * Keeps a certificate for each host: loads it from the store, issues or renews it when due and
 * calls `onCert` with each one in use. Checks again every 12 hours; after a failure, in 30 minutes.
 */
export function keepCertificates(
  hosts: string[],
  o: AcmeOptions,
  onCert: (host: string, c: HostCert) => void,
): { stop: () => void; ready: Promise<void>; kick: (host: string) => void } {
  const acme = new Acme(o);
  const log = o.log ?? (() => {});
  const timers = new Map<string, NodeJS.Timeout>();
  const running = new Set<string>();
  const last = new Map<string, number>();
  const name = (h: string) => `cert-${h}.json`;
  async function run(host: string): Promise<void> {
    if (running.has(host)) return;
    running.add(host);
    clearTimeout(timers.get(host));
    last.set(host, Date.now());
    let next = 12 * 60 * 60 * 1000;
    try {
      let c = read(await o.store.get(name(host)));
      if (c) onCert(host, c);
      if (needsRenewal(c)) {
        log(`acme: issuing for ${host}`);
        const fresh = await acme.issue(host);
        await o.store.put(name(host), JSON.stringify(fresh));
        c = read(JSON.stringify(fresh));
        if (!c) throw new Error("acme: unreadable certificate");
        onCert(host, c);
        log(`acme: ${host} until ${new Date(c.notAfter).toISOString()}`);
      }
    } catch (e) {
      log(`acme: ${host}: ${e instanceof Error ? e.message : String(e)}`);
      next = 30 * 60 * 1000;
    } finally {
      running.delete(host);
    }
    timers.set(host, setTimeout(() => void run(host), next).unref());
  }
  const ready = Promise.all(hosts.map(run)).then(() => {});
  return {
    ready,
    stop: () => timers.forEach(clearTimeout),
    // a visitor asked for a host that has no certificate yet (its DNS just moved here): try now, at most once a minute
    kick: (host) => {
      if (hosts.includes(host) && Date.now() - (last.get(host) ?? 0) > 60_000) void run(host);
    },
  };
}
