// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Signing in with a КЕП (docs/REVIEW-LAWYERS.md §1, §3). The site gives the lawyer a short
 * statement with a fresh code; the lawyer signs it with their qualified electronic signature and
 * uploads the signed file. `verifyKep` accepts it only when all of this holds:
 *
 * 1. the file is at most 5 MB and is a CMS signature (.p7s, attached or detached, DER, PEM or
 *    base64) over our statement, or a signed PDF (PAdES), checked as its first signed revision:
 *    data a signing service appends later as incremental updates (a DSS, a document timestamp) is
 *    ignored, never read (pdfSignature);
 * 2. the signed content is **exactly** the statement for this challenge (its code and expiry come
 *    from a token sealed with LAWYER_SECRET): for a PDF, either our exact PDF with the signature
 *    added after it, or, when the signing tool rewrote the file, a document whose pages show the
 *    statement's lines, code included (pdfShowsStatement);
 * 3. the signature verifies (signed attributes and message digest included), with SHA-2;
 * 4. the signer's certificate chains, signature by signature, to a CA that the Bulgarian Trusted
 *    List lists as a granted „CA/QC“ service for e-signatures (apps/web/data/kep-trusted-list.json,
 *    refreshed by scripts/update-trusted-list.py after checking the list's signature);
 * 5. every certificate in the chain is valid now, and the signer's also at the claimed signing
 *    time, which must fall inside the challenge's window;
 * 6. the signer's key usage allows signatures (digitalSignature or nonRepudiation);
 * 7. the certificate is qualified for e-signatures: QcCompliance and QcType esign;
 * 8. the certificate is not revoked (OCSP, answer signed by the CA or its delegated responder).
 *    This is the only network request, made only once 1–7 hold, so a certificate no trusted CA
 *    signed never makes us fetch anything (ocspStatus for the limits on that request).
 *
 * Anything else is refused. From the certificate it returns only the holder's name (givenName
 * and surname, or CN): never the serialNumber (which carries the ЕГН as `PNOBG-…`), never the
 * certificate. With `opts.person` it also returns a keyed hash of the serialNumber and the name
 * (to recognise the same person later); the number never leaves this function. Nothing here
 * logs, stores or writes to disk.
 */

import { createHash } from "node:crypto";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";
import * as asn1js from "asn1js";
import { Worker } from "node:worker_threads";
import * as pkijs from "pkijs";
import { KEP_MAX_BYTES, ROUTE_REGISTER_BG, type Route } from "./lawyer";
import { pinnedRequest, publicTarget, type Resolve } from "./safe-fetch";

/** SHA-256, -384, -512: a SHA-1 or MD5 digest is refused. */
const STRONG_DIGESTS = new Set(["2.16.840.1.101.3.4.2.1", "2.16.840.1.101.3.4.2.2", "2.16.840.1.101.3.4.2.3"]);

export { KEP_MAX_BYTES };
/** How long a statement can be signed and uploaded. */
export const KEP_TTL = 30 * 60 * 1000;
/** Clock skew allowed between us and the signer's device. */
const SKEW = 5 * 60 * 1000;

const OID = {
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

/** What the lawyer is about to sign, sealed in the page as a token (lawyer-crypto.ts `seal`). */
export interface KepChallenge {
  v: 1;
  /** 20 hex digits, random, single use. */
  nonce: string;
  issued: number;
  expires: number;
  name: string;
  route: Route;
  number: string;
}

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

/**
 * `person`: the caller's keyed hash of the certificate's personal number and name (opts.person,
 * lawyer-crypto.ts personKey), when the certificate has a serialNumber. Never the number itself.
 */
export type KepResult = { ok: true; name: string; tsp: string; person?: string } | { ok: false; reason: KepFailure };

// --------------------------------------------------------------------------- the statement

/** The code as the lawyer sees it: the nonce in groups of four, upper case. */
export function kepCode(nonce: string): string {
  return nonce.toUpperCase().match(/.{1,4}/g)!.join("-");
}

function sofiaTime(ms: number): string {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Sofia",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(ms));
  const p = (t: string) => parts.find((x) => x.type === t)?.value ?? "";
  return `${p("day")}.${p("month")}.${p("year")} ${p("hour")}:${p("minute")}`;
}

/** The text the lawyer signs (UTF-8, LF line ends, as downloaded). */
export function kepStatement(c: KepChallenge): string {
  return [
    "koigonapisa.bg – вход за юристи",
    "Подписвам, за да вляза като:",
    `Име: ${c.name}`,
    `Регистър: ${ROUTE_REGISTER_BG[c.route]}`,
    `Номер: ${c.number}`,
    `Код: ${kepCode(c.nonce)}`,
    `Важи до: ${sofiaTime(c.expires)} ч.`,
    "",
  ].join("\n");
}

const LATIN: Record<string, string> = {
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ж: "zh", з: "z", и: "i", й: "y", к: "k", л: "l",
  м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t", у: "u", ф: "f", х: "h", ц: "ts", ч: "ch",
  ш: "sh", щ: "sht", ъ: "a", ь: "y", ю: "yu", я: "ya", "–": "-", "№": "No",
};

/** PDF's base fonts have no Cyrillic: the page shows a Latin spelling, the metadata the original. */
function latinLine(s: string): string {
  let out = "";
  for (const ch of s) {
    const lower = ch.toLowerCase();
    const t = LATIN[lower];
    const v = t === undefined ? ch : ch !== lower && t.length ? t[0]!.toUpperCase() + t.slice(1) : t;
    out += v;
  }
  return out.replace(/[^\x20-\x7e]/g, "?");
}

/** The statement's lines as the PDF page shows them (Latin letters). */
export function kepPageLines(c: KepChallenge): string[] {
  return kepStatement(c).trimEnd().split("\n").map(latinLine);
}

const pdfString = (s: string) => s.replace(/([\\()])/g, "\\$1");

function utf16Hex(s: string): string {
  let hex = "FEFF";
  for (let i = 0; i < s.length; i++) hex += s.charCodeAt(i).toString(16).padStart(4, "0").toUpperCase();
  return hex;
}

/**
 * The statement as a one-page PDF, the same bytes every time for the same challenge: the page in
 * Latin letters, the exact statement in the document's title, and the code in its keywords.
 */
export function kepPdf(c: KepChallenge): Uint8Array {
  const lines = kepPageLines(c).map(pdfString);
  const stream = ["BT", "/F1 12 Tf", "16 TL", "56 780 Td", ...lines.map((l, i) => (i === 0 ? `(${l}) Tj` : `T* (${l}) Tj`)), "ET"].join("\n");
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    `<< /Title <${utf16Hex(kepStatement(c))}> /Keywords (koigonapisa:${c.nonce}) /Producer (koigonapisa.bg) >>`,
  ];
  let out = "%PDF-1.7\n%\xe2\xe3\xcf\xd3\n";
  const offsets: number[] = [];
  objects.forEach((o, i) => {
    offsets.push(out.length);
    out += `${i + 1} 0 obj\n${o}\nendobj\n`;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const off of offsets) out += `${String(off).padStart(10, "0")} 00000 n \n`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 6 0 R /ID [<${c.nonce}> <${c.nonce}>] >>\nstartxref\n${xref}\n%%EOF\n`;
  return Uint8Array.from(out, (ch) => ch.charCodeAt(0));
}

// --------------------------------------------------------------------------- replays

/** Codes already used, until they expire (one per server instance; the cookie binds the rest). */
export class NonceLedger {
  private used = new Map<string, number>();

  /** True the first time `nonce` is used before `expires`; false after (a replay). */
  use(nonce: string, expires: number, now = Date.now()): boolean {
    for (const [n, x] of this.used) if (x <= now) this.used.delete(n);
    if (this.used.has(nonce)) return false;
    this.used.set(nonce, expires);
    return true;
  }
}

// --------------------------------------------------------------------------- the file

const enc = new TextEncoder();

function equalBytes(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a[i]! ^ b[i]!;
  return d === 0;
}

function latin1(b: Uint8Array): string {
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return s;
}

/** DER, or PEM / bare base64 of it. */
function cmsBytes(file: Uint8Array): Uint8Array | undefined {
  if (file[0] === 0x30) return file;
  const text = latin1(file).replace(/-----(BEGIN|END) [A-Z0-9 ]+-----/g, "").replace(/\s+/g, "");
  if (!text || !/^[A-Za-z0-9+/]+=*$/.test(text)) return undefined;
  const raw = Buffer.from(text, "base64");
  return raw[0] === 0x30 ? new Uint8Array(raw) : undefined;
}

/** Whether `tail` is one or more incremental updates: it ends a revision (startxref, then %%EOF). */
function isIncrementalUpdate(tail: string): boolean {
  return /startxref\s+\d+\s+%%EOF\s*$/.test(tail);
}

/**
 * A signed PDF's first signature: the earliest signed revision, its byte ranges and its CMS.
 *
 * Signing services add data after signing, as incremental updates the signature does not cover:
 * Evrotrust appends a Document Security Store (the chain and an OCSP answer, PAdES-LT), and some
 * tools a document timestamp (PAdES-LTA, a second /ByteRange). Those updates are ignored: every
 * check runs on the signed revision only (`revision`, the file's first c + d bytes), so nothing
 * added later can change what is read. What follows the revision must still be well-formed
 * incremental updates, and the revision must itself end a PDF revision (%%EOF).
 */
function pdfSignature(file: Uint8Array): { signed: Uint8Array; firstRangeEnd: number; cms: Uint8Array; revision: Uint8Array } | undefined {
  const s = latin1(file);
  const all = [...s.matchAll(/\/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]/g)].map(
    (m) => m.slice(1, 5).map(Number) as [number, number, number, number],
  );
  if (all.length === 0 || all.length > 4) return undefined;
  // the earliest revision: the signature whose ranges end first; every signature starts at 0
  if (all.some(([a]) => a !== 0)) return undefined;
  const [a, b, c, d] = all.reduce((x, y) => (y[2] + y[3] < x[2] + x[3] ? y : x));
  const end = c + d;
  if (a !== 0 || b <= 0 || c <= b || end > file.length) return undefined;
  if (end < file.length) {
    if (!/%%EOF\s*$/.test(s.slice(Math.max(0, end - 16), end))) return undefined;
    if (!isIncrementalUpdate(s.slice(end))) return undefined;
  }
  const gap = s.slice(b, c);
  if (!/^<[0-9A-Fa-f]+>$/.test(gap)) return undefined;
  const cms = new Uint8Array(Buffer.from(gap.slice(1, -1), "hex"));
  const signed = new Uint8Array(b + d);
  signed.set(file.subarray(0, b), 0);
  signed.set(file.subarray(c, end), b);
  return { signed, firstRangeEnd: b, cms, revision: file.subarray(0, end) };
}

const normal = (s: string) => s.normalize("NFC").replace(/\s+/g, " ").trim();

/** What the worker does: PDF.js reads the pages' text; the main thread compares it. */
const PDF_WORKER = `
const { parentPort, workerData } = require("node:worker_threads");
(async () => {
  const pdfjs = await import(workerData.pdf);
  globalThis.pdfjsWorker = await import(workerData.worker);
  const task = pdfjs.getDocument({ data: workerData.data, disableFontFace: true, useSystemFonts: false, useWasm: false,
    isOffscreenCanvasSupported: false, enableXfa: false, stopAtErrors: false, verbosity: 0 });
  const doc = await task.promise;
  if (doc.numPages < 1 || doc.numPages > 3) return parentPort.postMessage(null);
  const parts = [];
  for (let n = 1; n <= doc.numPages; n++) {
    const tc = await (await doc.getPage(n)).getTextContent();
    for (const item of tc.items) if ("str" in item) parts.push(item.str);
  }
  parentPort.postMessage(parts.join(" "));
})().catch(() => parentPort.postMessage(null));
`;

/**
 * Whether a PDF signed after a full rewrite still shows our statement: its pages' text contains
 * the statement's lines in order, code included. Called only after the signature, the
 * certificate and its chain have passed, and only on the PDF's signed revision, so
 * the text read is the text signed. PDF.js (6.x, no eval; no fonts, no WebAssembly) runs in a
 * worker thread with a 128 MB heap and is terminated after 10 s; any failure is a refusal.
 */
export async function pdfShowsStatement(file: Uint8Array, c: KepChallenge, timeoutMs = 10_000): Promise<boolean> {
  const want = normal(kepPageLines(c).join(" "));
  let worker: Worker;
  try {
    // resolved at run time from the server's directory (the image copies PDF.js there: Dockerfile)
    const fromCwd = createRequire(path.join(process.cwd(), "package.json"));
    worker = new Worker(PDF_WORKER, {
      eval: true,
      workerData: {
        data: file.slice(),
        pdf: pathToFileURL(fromCwd.resolve("pdfjs-dist/legacy/build/pdf.mjs")).href,
        worker: pathToFileURL(fromCwd.resolve("pdfjs-dist/legacy/build/pdf.worker.mjs")).href,
      },
      resourceLimits: { maxOldGenerationSizeMb: 128, maxYoungGenerationSizeMb: 32, stackSizeMb: 4 },
      stdout: true,
      stderr: true,
    });
  } catch {
    return false;
  }
  return new Promise<boolean>((resolve) => {
    const done = (ok: boolean) => {
      clearTimeout(timer);
      void worker.terminate();
      resolve(ok);
    };
    const timer = setTimeout(() => done(false), timeoutMs);
    worker.once("message", (text: string | null) => done(typeof text === "string" && normal(text).includes(want)));
    worker.once("error", () => done(false));
    worker.once("exit", () => done(false));
  });
}

const isPdf = (f: Uint8Array) => latin1(f.subarray(0, 5)) === "%PDF-";

// --------------------------------------------------------------------------- certificates

function ext(cert: pkijs.Certificate, oid: string): pkijs.Extension | undefined {
  return cert.extensions?.find((e) => e.extnID === oid);
}

function validAt(cert: pkijs.Certificate, t: Date): boolean {
  return cert.notBefore.value.getTime() <= t.getTime() && t.getTime() <= cert.notAfter.value.getTime();
}

function isCA(cert: pkijs.Certificate): boolean {
  const bc = ext(cert, OID.basicConstraints)?.parsedValue as pkijs.BasicConstraints | undefined;
  return Boolean(bc?.cA);
}

/** digitalSignature (bit 0) or nonRepudiation (bit 1); no key usage at all is a refusal. */
function signsDocuments(cert: pkijs.Certificate): boolean {
  const ku = ext(cert, OID.keyUsage)?.parsedValue as asn1js.BitString | undefined;
  const first = ku?.valueBlock.valueHexView[0];
  return first !== undefined && (first & 0xc0) !== 0;
}

/** QcCompliance and QcType esign (ETSI EN 319 412-5). */
function qualifiedForESig(cert: pkijs.Certificate): boolean {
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
function subjectSerial(cert: pkijs.Certificate): string | undefined {
  const tv = cert.subject.typesAndValues.find((x) => x.type === OID.serialNumber);
  const v = tv ? String((tv.value as { valueBlock: { value: unknown } }).valueBlock.value ?? "").trim() : "";
  return v || undefined;
}

/** Whether the certificate names a pseudonym (2.5.4.65) instead of, or beside, the holder. */
export function hasPseudonym(cert: pkijs.Certificate): boolean {
  return cert.subject.typesAndValues.some((tv) => tv.type === OID.pseudonym);
}

interface Anchor {
  cert: pkijs.Certificate;
  service: TrustedService;
}

function anchorsOf(tl: TrustedList): Anchor[] {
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
async function chain(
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
      if (c !== cur && isCA(c) && (await signedBy(cur, c))) {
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

function ocspUrl(cert: pkijs.Certificate): string | undefined {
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

// --------------------------------------------------------------------------- verification

function signingTimeOf(sd: pkijs.SignedData): Date | undefined | null {
  const attrs = sd.signerInfos[0]?.signedAttrs?.attributes ?? [];
  const st = attrs.filter((a) => a.type === OID.signingTime);
  if (st.length === 0) return undefined;
  if (st.length > 1) return null;
  const v = st[0]!.values[0] as asn1js.UTCTime | asn1js.GeneralizedTime | undefined;
  return v && "toDate" in v ? v.toDate() : null;
}

/**
 * Checks an uploaded signed statement (module doc). `challenge` comes from the sealed token, so
 * its code and window are ours; `now` and `revocation` are parameters for the tests.
 */
export async function verifyKep(
  file: Uint8Array,
  challenge: KepChallenge,
  opts: {
    trusted: TrustedList;
    now?: Date;
    revocation?: RevocationCheck;
    /** Keys the person from the certificate's serialNumber and name (never returned in clear). */
    person?: (serialNumber: string, name: string) => string;
    /** For the tests: what reads a re-saved PDF's text (pdfShowsStatement). */
    pdfText?: (file: Uint8Array, c: KepChallenge) => Promise<boolean>;
  },
): Promise<KepResult> {
  const fail = (reason: KepFailure): KepResult => ({ ok: false, reason });
  const now = opts.now ?? new Date();
  if (file.length > KEP_MAX_BYTES) return fail("too-large");
  if (file.length === 0) return fail("format");
  if (now.getTime() > challenge.expires || now.getTime() < challenge.issued - SKEW) return fail("time");

  // 1–2. what was signed, and is it ours
  let cmsDer: Uint8Array | undefined;
  let detached: Uint8Array | undefined;
  let mustEmbed: Uint8Array | undefined;
  let rewritten = false;
  let pdfRevision: Uint8Array | undefined;
  if (isPdf(file)) {
    const sig = pdfSignature(file);
    if (!sig) return fail("format");
    const ours = kepPdf(challenge);
    // our exact PDF with the signature appended; else a signing tool re-saved it, and the text is
    // read below, only once the signature, the certificate and its chain have passed
    rewritten = !(ours.length <= sig.firstRangeEnd && equalBytes(sig.signed.subarray(0, ours.length), ours));
    cmsDer = sig.cms;
    detached = sig.signed;
    pdfRevision = sig.revision;
  } else {
    cmsDer = cmsBytes(file);
    if (!cmsDer) return fail("format");
    mustEmbed = enc.encode(kepStatement(challenge));
  }

  let sd: pkijs.SignedData;
  try {
    const asn = asn1js.fromBER(cmsDer);
    if (asn.offset === -1) return fail("format");
    const ci = new pkijs.ContentInfo({ schema: asn.result });
    if (ci.contentType !== OID.signedData) return fail("format");
    sd = new pkijs.SignedData({ schema: ci.content });
  } catch {
    return fail("format");
  }
  if (sd.signerInfos.length !== 1) return fail("format");
  if (!STRONG_DIGESTS.has(sd.signerInfos[0]!.digestAlgorithm.algorithmId)) return fail("signature");
  if (sd.encapContentInfo.eContentType !== OID.data) return fail("content");
  const embedded = sd.encapContentInfo.eContent ? new Uint8Array(sd.encapContentInfo.eContent.getValue()) : undefined;
  if (detached) {
    if (embedded) return fail("content");
  } else if (embedded) {
    if (!equalBytes(embedded, mustEmbed!)) return fail("content");
  } else {
    detached = mustEmbed;
  }

  // 3. the signature itself
  let signer: pkijs.Certificate | null | undefined;
  try {
    const res = await sd.verify({
      signer: 0,
      ...(detached ? { data: detached.slice().buffer } : {}),
      checkChain: false,
      extendedMode: true,
    });
    if (!res.signatureVerified) return fail("signature");
    signer = res.signerCertificate;
  } catch {
    return fail("signature");
  }
  if (!signer) return fail("signature");

  // 5. times: the challenge window, the certificate now and when it signed
  const signingTime = signingTimeOf(sd);
  if (signingTime === null) return fail("time");
  if (signingTime && (signingTime.getTime() < challenge.issued - SKEW || signingTime.getTime() > now.getTime() + SKEW)) return fail("time");
  if (!validAt(signer, now) || (signingTime && !validAt(signer, signingTime))) return fail("expired");

  // 6–7. what the certificate is for
  if (isCA(signer) || !signsDocuments(signer)) return fail("key-usage");
  if (!qualifiedForESig(signer)) return fail("not-qualified");

  // 4. who issued it
  const pool = (sd.certificates ?? []).filter((c): c is pkijs.Certificate => c instanceof pkijs.Certificate);
  const path = await chain(signer, pool, anchorsOf(opts.trusted), now);
  if (typeof path === "string") return fail(path);

  // the holder: a pseudonym certificate names nobody
  if (hasPseudonym(signer)) return fail("name");
  const name = holderName(signer);
  if (!name) return fail("name");

  // 2, for a re-saved PDF: its pages must show the statement (PDF.js, in a worker with limits)
  if (rewritten && !(await (opts.pdfText ?? pdfShowsStatement)(pdfRevision ?? file, challenge))) return fail("content");

  // 8. not revoked
  const status = await (opts.revocation ?? ((c, i, t) => ocspStatus(c, i, t)))(signer, path.issuer, now);
  if (status === "revoked") return fail("revoked");
  if (status !== "good") return fail("revocation-unavailable");
  const serial = subjectSerial(signer);
  const person = serial && opts.person ? opts.person(serial, name) : undefined;
  return { ok: true, name, tsp: path.anchor.service.tsp, ...(person ? { person } : {}) };
}
