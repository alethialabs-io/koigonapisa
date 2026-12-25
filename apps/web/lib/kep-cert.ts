// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The certificate checks a КЕП sign-in rests on, shared by the signed-file route (lawyer-kep.ts
 * verifyKep) and the card route (kep-tls.ts, run by the small gateway in kep-gateway/): the chain
 * to a CA on the Bulgarian Trusted List, validity, key usage, the qualified-certificate
 * statements, the holder's name and the OCSP status (docs/REVIEW-LAWYERS.md §3).
 *
 * No Next.js, no path aliases, imports with their `.ts` extension: the gateway runs this file
 * with Node's own type stripping (kep-gateway/Dockerfile). Nothing here logs or stores anything.
 */

import { createHash } from "node:crypto";
import * as asn1js from "asn1js";
import * as pkijs from "pkijs";
import { pinnedRequest, publicTarget, type Resolve } from "./safe-fetch.ts";

/** Clock skew allowed between us and the signer's device. */
export const SKEW = 5 * 60 * 1000;

export const OID = {
  signedData: "1.2.840.113549.1.7.2",
  data: "1.2.840.113549.1.7.1",
  signingTime: "1.2.840.113549.1.9.5",
  keyUsage: "2.5.29.15",
  basicConstraints: "2.5.29.19",
  aia: "1.3.6.1.5.5.7.1.1",
  ocsp: "1.3.6.1.5.5.7.48.1",
  qcStatements: "1.3.6.1.5.5.7.1.3",
  qcCompliance: "0.4.0.1862.1.1",
  qcType: "0.4.0.1862.1.6",
  qcTypeEsign: "0.4.0.1862.1.6.1",
  cn: "2.5.4.3",
  givenName: "2.5.4.42",
  surname: "2.5.4.4",
  pseudonym: "2.5.4.65",
  serialNumber: "2.5.4.5",
} as const;

export interface TrustedService {
  tsp: string;
  service: string;
  forESig: boolean;
  /** Base64 DER. */
  certs: string[];
}

export interface TrustedList {
  services: TrustedService[];
}

export type RevocationStatus = "good" | "revoked" | "unknown";
export type RevocationCheck = (cert: pkijs.Certificate, issuer: pkijs.Certificate, now: Date) => Promise<RevocationStatus>;

export type KepFailure =
  | "too-large"
  | "format"
  | "content"
  | "signature"
  | "untrusted"
  | "expired"
  | "time"
  | "key-usage"
  | "not-qualified"
  | "revoked"
  | "revocation-unavailable"
  | "name";

// --------------------------------------------------------------------------- certificates

export function ext(cert: pkijs.Certificate, oid: string): pkijs.Extension | undefined {
  return cert.extensions?.find((e) => e.extnID === oid);
}

export function validAt(cert: pkijs.Certificate, t: Date): boolean {
  return cert.notBefore.value.getTime() <= t.getTime() && t.getTime() <= cert.notAfter.value.getTime();
}

export function isCA(cert: pkijs.Certificate): boolean {
  const bc = ext(cert, OID.basicConstraints)?.parsedValue as pkijs.BasicConstraints | undefined;
  return Boolean(bc?.cA);
}

/** digitalSignature (bit 0) or nonRepudiation (bit 1); no key usage at all is a refusal. */
export function signsDocuments(cert: pkijs.Certificate): boolean {
  const ku = ext(cert, OID.keyUsage)?.parsedValue as asn1js.BitString | undefined;
  const first = ku?.valueBlock.valueHexView[0];
  return first !== undefined && (first & 0xc0) !== 0;
}

/** An intermediate may sign certificates: keyCertSign (bit 5), when it states a key usage at all. */
export function signsCertificates(cert: pkijs.Certificate): boolean {
  const ku = ext(cert, OID.keyUsage)?.parsedValue as asn1js.BitString | undefined;
  if (!ku) return true;
  const first = ku.valueBlock.valueHexView[0];
  return first !== undefined && (first & 0x04) !== 0;
}

/** QcCompliance and QcType esign (ETSI EN 319 412-5). */
export function qualifiedForESig(cert: pkijs.Certificate): boolean {
  const e = ext(cert, OID.qcStatements);
  if (!e) return false;
  const parsed = asn1js.fromBER(e.extnValue.valueBlock.valueHexView);
  if (parsed.offset === -1 || !(parsed.result instanceof asn1js.Sequence)) return false;
  let compliance = false;
  let esign = false;
  for (const st of parsed.result.valueBlock.value) {
    if (!(st instanceof asn1js.Sequence)) continue;
    const [id, info] = st.valueBlock.value;
    if (!(id instanceof asn1js.ObjectIdentifier)) continue;
    const oid = id.valueBlock.toString();
    if (oid === OID.qcCompliance) compliance = true;
    if (oid === OID.qcType && info instanceof asn1js.Sequence) {
      esign = info.valueBlock.value.some((t) => t instanceof asn1js.ObjectIdentifier && t.valueBlock.toString() === OID.qcTypeEsign);
    }
  }
  return compliance && esign;
}

/** The holder's name: the fuller of givenName + surname and CN. Reads no other attribute. */
export function holderName(cert: pkijs.Certificate): string | undefined {
  const pick = (oid: string) =>
    cert.subject.typesAndValues
      .filter((tv) => tv.type === oid)
      .map((tv) => String((tv.value as { valueBlock: { value: unknown } }).valueBlock.value ?? "").trim())
      .filter(Boolean)
      .join(" ");
  const words = (s: string) => s.replace(/\s+/g, " ").trim();
  const given = pick(OID.givenName);
  const surname = pick(OID.surname);
  const parts = given && surname ? words(`${given} ${surname}`) : "";
  const cn = words(pick(OID.cn));
  // the fuller of the two: a CN often carries the middle name that givenName leaves out
  const count = (s: string) => (s ? s.split(" ").length : 0);
  const name = count(cn) > count(parts) ? cn : parts || cn;
  return name.length >= 3 && name.length <= 200 ? name : undefined;
}

/** The subject's serialNumber (2.5.4.5): only for keying the person, in memory (verifyKep). */
export function subjectSerial(cert: pkijs.Certificate): string | undefined {
  const tv = cert.subject.typesAndValues.find((x) => x.type === OID.serialNumber);
  const v = tv ? String((tv.value as { valueBlock: { value: unknown } }).valueBlock.value ?? "").trim() : "";
  return v || undefined;
}

/** Whether the certificate names a pseudonym (2.5.4.65) instead of, or beside, the holder. */
export function hasPseudonym(cert: pkijs.Certificate): boolean {
  return cert.subject.typesAndValues.some((tv) => tv.type === OID.pseudonym);
}

export interface Anchor {
  cert: pkijs.Certificate;
  service: TrustedService;
}

export function anchorsOf(tl: TrustedList): Anchor[] {
  const out: Anchor[] = [];
  for (const service of tl.services) {
    if (!service.forESig) continue;
    for (const b64 of service.certs) {
      try {
        out.push({ cert: pkijs.Certificate.fromBER(Buffer.from(b64, "base64")), service });
      } catch {
        // an unreadable entry trusts nothing
      }
    }
  }
  return out;
}

async function signedBy(cert: pkijs.Certificate, issuer: pkijs.Certificate): Promise<boolean> {
  if (!cert.issuer.isEqual(issuer.subject)) return false;
  try {
    return await cert.verify(issuer);
  } catch {
    return false;
  }
}

/** The chain from `leaf` to a trusted CA, issuer by issuer; intermediates only from the file. */
export async function chain(
  leaf: pkijs.Certificate,
  pool: pkijs.Certificate[],
  anchors: Anchor[],
  now: Date,
): Promise<{ anchor: Anchor; issuer: pkijs.Certificate } | KepFailure> {
  let cur = leaf;
  let leafIssuer: pkijs.Certificate | undefined;
  for (let depth = 0; depth < 4; depth++) {
    for (const a of anchors) {
      if (await signedBy(cur, a.cert)) {
        if (!validAt(a.cert, now)) return "expired";
        return { anchor: a, issuer: leafIssuer ?? a.cert };
      }
    }
    let next: pkijs.Certificate | undefined;
    for (const c of pool) {
      if (c !== cur && isCA(c) && signsCertificates(c) && (await signedBy(cur, c))) {
        next = c;
        break;
      }
    }
    if (!next) return "untrusted";
    if (!validAt(next, now)) return "expired";
    leafIssuer ??= next;
    cur = next;
  }
  return "untrusted";
}

// --------------------------------------------------------------------------- revocation

export function ocspUrl(cert: pkijs.Certificate): string | undefined {
  const aia = ext(cert, OID.aia)?.parsedValue as pkijs.InfoAccess | undefined;
  const d = aia?.accessDescriptions.find((x) => x.accessMethod === OID.ocsp && x.accessLocation.type === 6);
  const url = d ? String(d.accessLocation.value) : undefined;
  return url && /^https?:\/\//i.test(url) ? url : undefined;
}

/** OCSP answers are a few kilobytes; anything over this is not one. */
export const OCSP_MAX_BYTES = 64 * 1024;
const OCSP_TIMEOUT = 10_000;

/**
 * The certificate's status from its CA's OCSP responder. Called only after the chain has been
 * validated to a trusted-list CA (verifyKep), so the URL comes from a certificate a qualified CA
 * signed; even so it must be http(s) on a default port to a public address (never private,
 * loopback or link-local: safe-fetch.ts), sent to the very address checked (no second DNS
 * answer), no redirects, 10 s, at most 64 KB. The answer counts
 * only when it is signed by the CA or a responder the CA delegated (`id-kp-OCSPSigning`), is
 * about this certificate, and is fresh. Anything else is `unknown`, which refuses the sign-in.
 */
export async function ocspStatus(
  cert: pkijs.Certificate,
  issuer: pkijs.Certificate,
  now: Date,
  deps: { request?: typeof pinnedRequest; resolve?: Resolve } = {},
): Promise<RevocationStatus> {
  const raw = ocspUrl(cert);
  const target = raw ? await publicTarget(raw, deps.resolve) : undefined;
  if (!target) return "unknown";
  try {
    const req = new pkijs.OCSPRequest();
    await req.createForCertificate(cert, { hashAlgorithm: "SHA-1", issuerCertificate: issuer });
    const res = await (deps.request ?? pinnedRequest)(
      target.url,
      target.address,
      {
        method: "POST",
        headers: { "Content-Type": "application/ocsp-request", "User-Agent": "koigonapisa-kep/1" },
        body: new Uint8Array(req.toSchema(true).toBER(false)),
      },
      OCSP_MAX_BYTES,
      OCSP_TIMEOUT,
    );
    if (res.status !== 200 || !res.body) return "unknown";
    return await ocspAnswer(res.body, cert, issuer, now);
  } catch {
    return "unknown";
  }
}

const HASHES: Record<string, string> = {
  "1.3.14.3.2.26": "SHA-1",
  "2.16.840.1.101.3.4.2.1": "SHA-256",
  "2.16.840.1.101.3.4.2.2": "SHA-384",
  "2.16.840.1.101.3.4.2.3": "SHA-512",
};

/**
 * Whether the answer is signed for `issuer`: by the CA itself (named by name or key, with or
 * without its certificate attached), or by a responder the CA delegated (pkijs checks that the
 * attached responder certificate chains to the CA and carries id-kp-OCSPSigning).
 */
async function ocspSignedFor(basic: pkijs.BasicOCSPResponse, issuer: pkijs.Certificate): Promise<boolean> {
  if (basic.certs && basic.certs.length) return basic.verify({ trustedCerts: [issuer], issuerCerts: [issuer] });
  // no certificates attached (allowed by RFC 6960): only the CA's own key can have signed it
  const rid: unknown = basic.tbsResponseData.responderID;
  const issuerKey = issuer.subjectPublicKeyInfo.subjectPublicKey.valueBlock.valueHexView;
  const byName = rid instanceof pkijs.RelativeDistinguishedNames && rid.isEqual(issuer.subject);
  const byKey =
    rid instanceof asn1js.OctetString && Buffer.from(rid.valueBlock.valueHexView).equals(createHash("sha1").update(issuerKey).digest());
  if (!byName && !byKey) return false;
  return pkijs
    .getCrypto(true)
    .verifyWithPublicKey(basic.tbsResponseData.tbsView.slice(), basic.signature, issuer.subjectPublicKeyInfo, basic.signatureAlgorithm);
}

/** Reads an OCSP response (ocspStatus). */
export async function ocspAnswer(der: Uint8Array, cert: pkijs.Certificate, issuer: pkijs.Certificate, now: Date): Promise<RevocationStatus> {
  try {
    const resp = pkijs.OCSPResponse.fromBER(der.slice().buffer);
    if (resp.responseStatus.valueBlock.valueDec !== 0 || !resp.responseBytes) return "unknown";
    const basic = pkijs.BasicOCSPResponse.fromBER(resp.responseBytes.response.valueBlock.valueHexView.slice().buffer);
    if (!(await ocspSignedFor(basic, issuer))) return "unknown";
    const mine: pkijs.SingleResponse[] = [];
    for (const r of basic.tbsResponseData.responses) {
      const hash = HASHES[r.certID.hashAlgorithm.algorithmId];
      if (!hash) continue;
      const id = new pkijs.CertID();
      await id.createForCertificate(cert, { hashAlgorithm: hash, issuerCertificate: issuer });
      if (r.certID.isEqual(id)) mine.push(r);
    }
    if (mine.length !== 1) return "unknown";
    const r = mine[0]!;
    const t = now.getTime();
    if (r.thisUpdate.getTime() > t + SKEW) return "unknown";
    if (r.nextUpdate ? r.nextUpdate.getTime() < t - SKEW : r.thisUpdate.getTime() < t - 24 * 60 * 60 * 1000) return "unknown";
    const tag = r.certStatus.idBlock.tagNumber;
    return tag === 0 ? "good" : tag === 1 ? "revoked" : "unknown";
  } catch {
    return "unknown";
  }
}

// --------------------------------------------------------------------------- a client certificate

/** What the card route learns from a certificate: the name, the CA, and the personal number for keying only. */
export type ClientCertResult = { ok: true; name: string; tsp: string; serial?: string } | { ok: false; reason: KepFailure };

/**
 * The checks of a signed file, steps 4–8, for a certificate the browser presented in the TLS
 * handshake (the card route): it chains to a trusted-list CA (intermediates only from `pool`),
 * is valid now, may sign, is qualified for e-signatures, names a person (no pseudonym) and is
 * not revoked (OCSP, asked only after everything else held). The TLS handshake itself proved
 * that the browser holds the key. `serial` (the subject's serialNumber, `PNOBG-…`) is returned
 * only so the caller can key the person (seal.ts personKey) and must never be logged or stored.
 */
export async function checkClientCert(
  leaf: pkijs.Certificate,
  pool: pkijs.Certificate[],
  opts: { trusted: TrustedList; now?: Date; revocation?: RevocationCheck },
): Promise<ClientCertResult> {
  const fail = (reason: KepFailure): ClientCertResult => ({ ok: false, reason });
  const now = opts.now ?? new Date();
  if (!validAt(leaf, now)) return fail("expired");
  if (isCA(leaf) || !signsDocuments(leaf)) return fail("key-usage");
  if (!qualifiedForESig(leaf)) return fail("not-qualified");
  const path = await chain(leaf, pool.filter((c) => c !== leaf), anchorsOf(opts.trusted), now);
  if (typeof path === "string") return fail(path);
  if (hasPseudonym(leaf)) return fail("name");
  const name = holderName(leaf);
  if (!name) return fail("name");
  const status = await (opts.revocation ?? ((c, i, t) => ocspStatus(c, i, t)))(leaf, path.issuer, now);
  if (status === "revoked") return fail("revoked");
  if (status !== "good") return fail("revocation-unavailable");
  const serial = subjectSerial(leaf);
  return { ok: true, name, tsp: path.anchor.service.tsp, ...(serial ? { serial } : {}) };
}
