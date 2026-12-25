// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { createHash, X509Certificate } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as asn1js from "asn1js";
import * as pkijs from "pkijs";
import { describe, expect, it } from "vitest";
import { checkClientCert, type RevocationCheck, type TrustedList } from "@/lib/kep-cert";
import { TLS_ASSERTION_TTL, clientCaHints, gateway, gatewaySecret, gatewayUrl, parseXfcc, readAssertion, xfccFromPeer, type GatewayEnv, type TlsAssertion } from "@/lib/kep-tls";
import { seal, unseal } from "@/lib/seal";

const dir = path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures", "kep");
const trusted = JSON.parse(readFileSync(path.join(dir, "trusted-list.json"), "utf8")) as TrustedList;
const signerPem = readFileSync(path.join(dir, "signer.pem"), "utf8").trim();
const derOf = (pem: string) => Buffer.from(pem.replace(/-----[A-Z ]+-----/g, "").replace(/\s+/g, ""), "base64");
const toPem = (der: Uint8Array) => `-----BEGIN CERTIFICATE-----\n${Buffer.from(der).toString("base64").match(/.{1,64}/g)!.join("\n")}\n-----END CERTIFICATE-----`;
const cert = (der: Uint8Array) => pkijs.Certificate.fromBER(Buffer.from(der));
const NOW = new Date("2026-12-24T10:00:00Z");
const good: RevocationCheck = async () => "good";

/** The certificates inside a fixture .p7s (signer first, then the rest). */
function certsOf(name: string): Uint8Array[] {
  const asn = asn1js.fromBER(readFileSync(path.join(dir, name)));
  const sd = new pkijs.SignedData({ schema: new pkijs.ContentInfo({ schema: asn.result }).content });
  const all = (sd.certificates ?? []).filter((c): c is pkijs.Certificate => c instanceof pkijs.Certificate);
  const isCA = (c: pkijs.Certificate) => Boolean((c.extensions?.find((e) => e.extnID === "2.5.29.19")?.parsedValue as pkijs.BasicConstraints | undefined)?.cA);
  return [...all.filter((c) => !isCA(c)), ...all.filter(isCA)].map((c) => new Uint8Array(c.toSchema().toBER(false)));
}

/** An XFCC header as the ingress writes it: Hash, the PEM certificate, optionally a chain. */
function xfcc(der: Uint8Array, opts: { chain?: Uint8Array[]; hash?: string; flat?: boolean } = {}): string {
  // Envoy URL-encodes the PEM; a flat PEM (no line breaks) is read too
  const q = (s: string) => `"${opts.flat ? s.replace(/\n/g, "") : encodeURIComponent(s)}"`;
  const hash = opts.hash ?? createHash("sha256").update(der).digest("hex");
  return `Hash=${hash};Cert=${q(toPem(der))}${opts.chain ? `;Chain=${q(opts.chain.map(toPem).join("\n"))}` : ""};`;
}

const signer = derOf(signerPem);

describe("parseXfcc: one certificate the ingress forwarded, nothing a client added", () => {
  it("reads the certificate, URL-encoded or flat PEM", () => {
    for (const h of [xfcc(signer), xfcc(signer, { flat: true })]) {
      const r = parseXfcc(h);
      expect(r.ok).toBe(true);
      if (r.ok) expect(Buffer.from(r.leaf.toSchema().toBER(false)).equals(signer)).toBe(true);
    }
  });

  it("reads the chain", () => {
    const [leaf, ...rest] = certsOf("intermediate.p7s");
    const r = parseXfcc(xfcc(leaf!, { chain: rest }));
    expect(r.ok && r.pool.length).toBe(rest.length);
  });

  it("missing or empty: refused", () => {
    expect(parseXfcc(undefined)).toEqual({ ok: false, reason: "missing" });
    expect(parseXfcc("")).toEqual({ ok: false, reason: "missing" });
    expect(parseXfcc("Hash=abc;")).toEqual({ ok: false, reason: "missing" });
    expect(parseXfcc([])).toEqual({ ok: false, reason: "missing" });
  });

  it("two elements (a client's header with the ingress's appended), or two header lines: refused", () => {
    const forged = xfcc(derOf(toPem(certsOf("expired.p7s")[0]!)));
    expect(parseXfcc(`${forged},${xfcc(signer)}`)).toEqual({ ok: false, reason: "ambiguous" });
    expect(parseXfcc(`${xfcc(signer)}, ${forged}`)).toEqual({ ok: false, reason: "ambiguous" });
    expect(parseXfcc([xfcc(signer), forged])).toEqual({ ok: false, reason: "ambiguous" });
    // two Cert fields in one element, or two certificates in one Cert
    expect(parseXfcc(`${xfcc(signer)}Cert="${encodeURIComponent(toPem(signer))}"`).ok).toBe(false);
    const hash = createHash("sha256").update(signer).digest("hex");
    expect(parseXfcc(`Hash=${hash};Cert="${encodeURIComponent(toPem(signer) + toPem(signer))}"`)).toEqual({ ok: false, reason: "ambiguous" });
  });

  it("a comma inside a quoted value is not a second element; a subject's RFC 2253 escapes are fine", () => {
    expect(parseXfcc(`${xfcc(signer)}Subject="CN=a,O=b"`).ok).toBe(true);
    expect(parseXfcc(`${xfcc(signer)}Subject="CN=Ivan,O=Firm\\, Ltd,OU=a\\"b"`).ok).toBe(true);
    // but not in the certificate itself
    expect(parseXfcc(`${xfcc(signer)}By="a\\,b"`).ok).toBe(false);
  });

  it("a Hash that is not the certificate's, broken quotes, garbage: refused", () => {
    expect(parseXfcc(xfcc(signer, { hash: "0".repeat(64) }))).toEqual({ ok: false, reason: "malformed" });
    expect(parseXfcc('Cert="-----BEGIN CERTIFICATE-----abc').ok).toBe(false);
    expect(parseXfcc('Hash=00;Cert="-----BEGIN CERTIFICATE-----%0Anot*base64%0A-----END CERTIFICATE-----"')).toEqual({ ok: false, reason: "malformed" });
    expect(parseXfcc('Hash=00;Cert="-----BEGIN CERTIFICATE-----%0AAAAA%0A-----END CERTIFICATE-----"')).toEqual({ ok: false, reason: "malformed" });
  });

  it("no Hash, an unknown key, a stray quote or backslash: refused (no smuggling past the ingress's element)", () => {
    expect(parseXfcc(`Cert="${encodeURIComponent(toPem(signer))}"`)).toEqual({ ok: false, reason: "malformed" });
    expect(parseXfcc(`${xfcc(signer)}Evil=1`)).toEqual({ ok: false, reason: "malformed" });
    expect(parseXfcc(`${xfcc(signer)}By="a\\"b"`).ok).toBe(false);
    // a client's element that opens a quote to swallow the comma and the ingress's own element
    const victim = xfcc(signer);
    const ingress = xfcc(new Uint8Array(derOf(toPem(certsOf("expired.p7s")[0]!))));
    expect(parseXfcc(`${victim}Subject="x,${ingress}`).ok).toBe(false);
    expect(parseXfcc(`${victim}Subject="x\\",${ingress}`).ok).toBe(false);
    expect(parseXfcc("x".repeat(70_000))).toEqual({ ok: false, reason: "malformed" });
  });
});

describe("checkClientCert: the signed file's certificate checks, for a card", () => {
  const check = (der: Uint8Array, o: { tl?: TrustedList; now?: Date; revocation?: RevocationCheck; pool?: Uint8Array[] } = {}) =>
    checkClientCert(cert(der), (o.pool ?? []).map(cert), { trusted: o.tl ?? trusted, now: o.now ?? NOW, revocation: o.revocation ?? good });

  it("a qualified certificate from a trusted CA: the name, and the personal number for keying only", async () => {
    expect(await check(signer)).toEqual({ ok: true, name: "Anna Petrova Ivanova", tsp: "Test QTSP", serial: "PNOBG-1234567890" });
  });

  it("through an intermediate from the chain", async () => {
    const [leaf, ...rest] = certsOf("intermediate.p7s");
    expect((await check(leaf!, { pool: rest })).ok).toBe(true);
    expect(await check(leaf!)).toEqual({ ok: false, reason: "untrusted" });
  });

  it("not on the trusted list: refused, and OCSP is never asked", async () => {
    let asked = false;
    const r = await check(signer, { tl: { services: [] }, revocation: async () => ((asked = true), "good") });
    expect(r).toEqual({ ok: false, reason: "untrusted" });
    expect(asked).toBe(false);
    expect(await check(certsOf("untrusted.p7s")[0]!)).toEqual({ ok: false, reason: "untrusted" });
  });

  it("expired, not yet valid: refused", async () => {
    expect(await check(signer, { now: new Date("2041-01-01T00:00:00Z") })).toEqual({ ok: false, reason: "expired" });
    expect(await check(signer, { now: new Date("2024-06-01T00:00:00Z") })).toEqual({ ok: false, reason: "expired" });
    expect((await check(certsOf("expired.p7s")[0]!)).ok).toBe(false);
  });

  it("revoked, or the revocation status unknown: refused", async () => {
    expect(await check(signer, { revocation: async () => "revoked" })).toEqual({ ok: false, reason: "revoked" });
    expect(await check(signer, { revocation: async () => "unknown" })).toEqual({ ok: false, reason: "revocation-unavailable" });
  });

  it("not qualified, a seal, no key usage, a pseudonym: refused", async () => {
    expect(await check(certsOf("not-qualified.p7s")[0]!)).toEqual({ ok: false, reason: "not-qualified" });
    expect(await check(certsOf("seal.p7s")[0]!)).toEqual({ ok: false, reason: "not-qualified" });
    expect(await check(certsOf("no-keyusage.p7s")[0]!)).toEqual({ ok: false, reason: "key-usage" });
    expect(await check(certsOf("pseudonym.p7s")[0]!)).toEqual({ ok: false, reason: "name" });
  });
});

describe("the gateway", () => {
  const SECRET = "gateway-secret-gateway-secret-000000000";
  const MAIN = "https://zakon.example.invalid";
  const nonce = "0123456789abcdef0123";
  const t0 = NOW.getTime();
  const env = (o: Partial<GatewayEnv> = {}): GatewayEnv => ({ secret: SECRET, main: MAIN, trusted, allow: () => true, revocation: good, now: () => t0, ...o });
  const r = (n = nonce, secret = SECRET, at = t0) => new URL(gatewayUrl("https://kep.example.invalid", n, "STATE_token-1", secret, at)).searchParams.get("r")!;
  const get = (url: string, x?: string | string[], e = env()) => gateway({ method: "GET", url, xfcc: x, client: "1.2.3.4" }, e);
  const answerOf = (body: string, secret = SECRET, at = t0) => unseal<TlsAssertion>(/name="a" value="([^"]+)"/.exec(body)![1]!, "kep-tls", secret, at);

  it("a valid request and certificate: a page that posts the sealed answer and the main site's state back", async () => {
    const res = await get(`/?r=${r()}&s=STATE_token-1`, xfcc(signer));
    expect(res.status).toBe(200);
    expect(res.body).toContain(`action="${MAIN}/api/lawyer/kep-tls"`);
    expect(res.body).toContain('name="s" value="STATE_token-1"');
    expect(res.headers["Content-Security-Policy"]).toContain(`form-action ${MAIN}`);
    expect(res.headers["Content-Security-Policy"]).toContain("frame-ancestors 'none'");
    expect(res.headers["Cache-Control"]).toBe("no-store");
    expect(answerOf(res.body)).toEqual({ v: 1, nonce, ok: true, name: "Anna Petrova Ivanova", tsp: "Test QTSP", serial: "PNOBG-1234567890" });
    // nothing in clear: the personal number travels only sealed
    expect(res.body).not.toContain("1234567890");
    expect(res.body).not.toContain("Anna");
  });

  it("no certificate, or a header a client added: the answer says so, and carries no name", async () => {
    for (const x of [undefined, `${xfcc(signer)},${xfcc(signer)}`, [xfcc(signer), xfcc(signer)]]) {
      const res = await get(`/?r=${r()}&s=S`, x);
      expect(answerOf(res.body)).toEqual({ v: 1, nonce, ok: false, reason: "no-certificate" });
    }
  });

  it("a certificate the checks refuse: the reason, no name", async () => {
    const res = await get(`/?r=${r()}&s=S`, xfcc(signer), env({ revocation: async () => "revoked" }));
    expect(answerOf(res.body)).toEqual({ v: 1, nonce, ok: false, reason: "revoked" });
  });

  it("no request from the main site, a forged one, an expired one, a bad state: 400, no answer", async () => {
    for (const url of ["/", `/?s=S`, `/?r=${r()}`, `/?r=${r(nonce, "another-secret-another-secret-0000000")}&s=S`, `/?r=${r(nonce, SECRET, t0 - 11 * 60_000)}&s=S`, `/?r=${r()}&s=<script>`, `/?r=${r("../x")}&s=S`]) {
      const res = await get(url, xfcc(signer));
      expect(res.status, url).toBe(400);
      expect(res.body).not.toContain('name="a"');
    }
  });

  it("the main site's state token cannot be used as the request (another key)", async () => {
    const s = seal({ v: 1, nonce }, "kep-tls-req", "lawyer-secret-lawyer-secret-0000000000", 60_000, t0);
    expect((await get(`/?r=${s}&s=S`, xfcc(signer))).status).toBe(400);
  });

  it("rate-limited per address", async () => {
    const res = await get(`/?r=${r()}&s=S`, xfcc(signer), env({ allow: () => false }));
    expect(res.status).toBe(429);
  });

  it("health, the header check, 404, no POST", async () => {
    expect((await get("/healthz")).status).toBe(200);
    expect(JSON.parse((await get("/xfcc", [xfcc(signer), "x"])).body)).toEqual({ lines: 2, elements: 2, cert: false });
    expect((await get("/xfcc", xfcc(signer))).body).not.toContain("BEGIN");
    expect((await get("/other")).status).toBe(404);
    expect((await gateway({ method: "POST", url: "/", xfcc: undefined, client: "x" }, env())).status).toBe(405);
  });

  it("the answer: only the gateway's key opens it, only as an answer, only for two minutes", async () => {
    const res = await get(`/?r=${r()}&s=S`, xfcc(signer));
    const a = /name="a" value="([^"]+)"/.exec(res.body)![1]!;
    expect(readAssertion(a, SECRET, t0 + 1000)?.ok).toBe(true);
    expect(readAssertion(a, SECRET, t0 + TLS_ASSERTION_TTL + 1)).toBeUndefined();
    expect(readAssertion(a, "another-secret-another-secret-0000000", t0)).toBeUndefined();
    expect(readAssertion(r(), SECRET, t0)).toBeUndefined();
    expect(readAssertion("not a token!", SECRET, t0)).toBeUndefined();
    expect(readAssertion(seal({ v: 1, nonce, ok: true }, "kep-tls", SECRET, 60_000, t0), SECRET, t0)).toBeUndefined();
  });

  it("the gateway's secret: 32+ characters, never the lawyer secret", () => {
    expect(gatewaySecret({ KEP_GATEWAY_SECRET: "short" } as unknown as NodeJS.ProcessEnv)).toBeUndefined();
    expect(gatewaySecret({ KEP_GATEWAY_SECRET: SECRET, LAWYER_SECRET: SECRET } as unknown as NodeJS.ProcessEnv)).toBeUndefined();
    expect(gatewaySecret({ KEP_GATEWAY_SECRET: SECRET } as unknown as NodeJS.ProcessEnv)).toBe(SECRET);
  });
});

describe("TLS in the gateway itself: the handshake's certificate, the CA names it asks for", () => {
  it("writes the handshake's certificate as the header gateway reads", () => {
    const [leaf, ...rest] = certsOf("intermediate.p7s");
    const r = parseXfcc(xfccFromPeer(leaf!, [leaf!, ...rest]));
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(Buffer.from(r.leaf.toSchema().toBER(false)).equals(Buffer.from(leaf!))).toBe(true);
      expect(r.pool.length).toBe(rest.length);
    }
    expect(parseXfcc(xfccFromPeer(signer)).ok).toBe(true);
  });

  it("no certificate in the handshake: missing", () => {
    expect(xfccFromPeer(undefined)).toBeUndefined();
    expect(xfccFromPeer(new Uint8Array())).toBeUndefined();
    expect(parseXfcc(xfccFromPeer(undefined))).toEqual({ ok: false, reason: "missing" });
  });

  it("at most five chain certificates", () => {
    const [leaf, ca] = certsOf("intermediate.p7s");
    const r = parseXfcc(xfccFromPeer(leaf!, Array.from({ length: 9 }, () => ca!)));
    expect(r.ok && r.pool.length).toBe(5);
  });

  it("the CA names: every e-signature service certificate of the trusted list, once, nothing else", () => {
    const hints = clientCaHints(trusted);
    const expected = new Set(trusted.services.filter((s) => s.forESig).flatMap((s) => s.certs));
    expect(hints.length).toBe(expected.size);
    for (const h of hints) expect(expected.has(derOf(h).toString("base64"))).toBe(true);
    const real = JSON.parse(readFileSync(path.join(dir, "..", "..", "..", "data", "kep-trusted-list.json"), "utf8")) as TrustedList;
    const names = clientCaHints(real).map((h) => new X509Certificate(h).subject).join("\n");
    for (const tsp of ["Evrotrust", "B-Trust", "InfoNotary"]) expect(names).toContain(tsp);
  });
});
