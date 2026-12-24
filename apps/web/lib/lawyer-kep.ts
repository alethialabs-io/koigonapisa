// SPDX-FileCopyrightText: 2026 Borislav Borisov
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

import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";
import * as asn1js from "asn1js";
import { Worker } from "node:worker_threads";
import * as pkijs from "pkijs";
import { KEP_MAX_BYTES, ROUTE_REGISTER_BG, type Route } from "./lawyer";
import {
  OID,
  SKEW,
  anchorsOf,
  chain,
  hasPseudonym,
  holderName,
  isCA,
  ocspStatus,
  qualifiedForESig,
  signsDocuments,
  subjectSerial,
  validAt,
  type KepFailure,
  type RevocationCheck,
  type TrustedList,
} from "./kep-cert";

export { OCSP_MAX_BYTES, hasPseudonym, holderName, ocspAnswer, ocspStatus } from "./kep-cert";
export type { KepFailure, RevocationCheck, RevocationStatus, TrustedList, TrustedService } from "./kep-cert";

/** SHA-256, -384, -512: a SHA-1 or MD5 digest is refused. */
const STRONG_DIGESTS = new Set(["2.16.840.1.101.3.4.2.1", "2.16.840.1.101.3.4.2.2", "2.16.840.1.101.3.4.2.3"]);

export { KEP_MAX_BYTES };
/** How long a statement can be signed and uploaded. */
export const KEP_TTL = 30 * 60 * 1000;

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
 * added later can change what is read. What follows the revision is not parsed: it only has to
 * end like a revision (startxref, %%EOF), and the signed revision must itself end with %%EOF.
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

/** Our PDF's objects: an update that signs it may add objects and a new catalog (1 0 obj), never these. */
const OUR_OBJECTS = /\b[2-6]\s+\d+\s+obj\b/;
/** What a signature-only update has no business carrying: pages, content, fonts, actions, layers. */
const NOT_A_SIGNATURE =
  /\bstream\b|\/Type\s*\/Pages?\b|\/Kids\b|\/MediaBox\b|\/CropBox\b|\/Resources\b|\/Font\b|\/XObject\b|\/Parent\b|\/Rotate\b|\/Encoding\b|\/Differences\b|\/OpenAction\b|\/AA\b|\/JavaScript\b|\/JS\b|\/Names\b|\/OCProperties\b|\/OC\b|\/ObjStm\b|\/XRefStm\b|\/Encrypt\b/;

/**
 * Whether the bytes between our PDF and the signature (signed, so the signer's tool wrote them, or
 * whoever prepared the file) are only a signature: the signature dictionary, its field and widget,
 * an AcroForm, a new catalog pointing at our pages, the xref and trailer. Nothing that touches a
 * page, a content stream or a font, no object of ours redefined, no escaped names, and `/Contents`
 * only once, as the signature's own placeholder right before the signature. Anything else: the
 * file is read as rewritten, and its pages' text must show the statement (pdfShowsStatement).
 */
export function signatureOnlyUpdate(update: string): boolean {
  if (OUR_OBJECTS.test(update) || NOT_A_SIGNATURE.test(update)) return false;
  // a name written with #xx escapes could spell any of the above
  if (/\/[^\s/<>[\]()]*#[0-9A-Fa-f]{2}/.test(update)) return false;
  // the catalog may name only our pages object
  for (const m of update.matchAll(/\/Pages\b([^/>]*)/g)) if (!/^\s+2\s+0\s+R\s*$/.test(m[1]!)) return false;
  const contents = [...update.matchAll(/\/Contents\b/g)];
  if (contents.length > 1) return false;
  if (contents.length === 1 && !/\/Contents\s*$/.test(update)) return false;
  return true;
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
    const page = await doc.getPage(n);
    // invisible text (render modes 3 and 7) could carry the statement under a page that shows another
    const ops = await page.getOperatorList();
    for (let i = 0; i < ops.fnArray.length; i++) {
      if (ops.fnArray[i] === pdfjs.OPS.setTextRenderingMode && (ops.argsArray[i][0] & 3) === 3) return parentPort.postMessage(null);
    }
    const [x0, y0, x1, y1] = page.view;
    const tc = await page.getTextContent();
    for (const item of tc.items) {
      if (!("str" in item)) continue;
      const [a, b, c, d, e, f] = item.transform;
      // only text on the page, at a readable size
      if (e < x0 || e > x1 || f < y0 || f > y1 || Math.hypot(c, d) < 4 || Math.hypot(a, b) < 1) continue;
      parts.push(item.str);
    }
  }
  parentPort.postMessage(parts.join(" "));
})().catch(() => parentPort.postMessage(null));
`;

/**
 * Whether a PDF signed after a full rewrite still shows our statement: its pages' text contains
 * the statement's lines in order, code included. Called only after the signature, the
 * certificate and its chain have passed, and only on the PDF's signed revision, so
 * the text read is the text signed. Only visible text counts: a page with invisible text (render
 * mode 3 or 7) is refused, and text off the page or under 4 pt is not read. Text drawn in the page's
 * own colour or covered by a shape is not detected: the signer sees the page they sign, and their
 * signing tool shows it. PDF.js (6.x, no eval; no fonts, no WebAssembly) runs in a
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
    rewritten = !(
      ours.length <= sig.firstRangeEnd &&
      equalBytes(sig.signed.subarray(0, ours.length), ours) &&
      // what lies between our PDF and the signature is signed too: it must be only the signature
      signatureOnlyUpdate(latin1(file.subarray(ours.length, sig.firstRangeEnd)))
    );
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
