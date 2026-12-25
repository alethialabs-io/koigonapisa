// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as pkijs from "pkijs";
import { personKey } from "@/lib/lawyer-crypto";
import { describe, expect, it } from "vitest";
import {
  KEP_MAX_BYTES,
  NonceLedger,
  OCSP_MAX_BYTES,
  holderName,
  kepCode,
  kepPdf,
  kepStatement,
  ocspAnswer,
  ocspStatus,
  pdfShowsStatement,
  signatureOnlyUpdate,
  verifyKep,
  type KepChallenge,
  type RevocationCheck,
  type TrustedList,
} from "@/lib/lawyer-kep";

const dir = path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures", "kep");
const file = (n: string) => new Uint8Array(readFileSync(path.join(dir, n)));
const challenge = JSON.parse(readFileSync(path.join(dir, "challenge.json"), "utf8")) as KepChallenge;
const trustedPath = path.join(dir, "trusted-list.json");
// read lazily: make.py writes it after the statement fixtures (step 3)
const trusted = (existsSync(trustedPath) ? JSON.parse(readFileSync(trustedPath, "utf8")) : { services: [] }) as TrustedList;
const now = new Date(challenge.issued + 2 * 60_000);
const good: RevocationCheck = async () => "good";
const check = (n: string | Uint8Array, opts: { c?: KepChallenge; at?: Date; revocation?: RevocationCheck; tl?: TrustedList } = {}) =>
  verifyKep(typeof n === "string" ? file(n) : n, opts.c ?? challenge, { trusted: opts.tl ?? trusted, now: opts.at ?? now, revocation: opts.revocation ?? good });
const flip = (b: Uint8Array, i: number) => {
  b[i] = b[i]! ^ 0x01;
};
const pem = (n: string) => {
  const b64 = readFileSync(path.join(dir, n), "utf8").replace(/-----[A-Z ]+-----/g, "").replace(/\s+/g, "");
  return pkijs.Certificate.fromBER(Buffer.from(b64, "base64"));
};

describe("the statement", () => {
  it.runIf(process.env.KEP_FIXTURES)("writes the statement fixtures (make.py, step 2)", () => {
    writeFileSync(path.join(dir, "statement.txt"), kepStatement(challenge));
    writeFileSync(path.join(dir, "statement.pdf"), kepPdf(challenge));
  });

  it("is the same text and PDF every time for one challenge", () => {
    expect(kepStatement(challenge)).toBe(readFileSync(path.join(dir, "statement.txt"), "utf8"));
    expect(Buffer.from(kepPdf(challenge)).equals(readFileSync(path.join(dir, "statement.pdf")))).toBe(true);
  });

  it("names the person, the register, the number and the code", () => {
    const s = kepStatement(challenge);
    expect(s).toContain(`Име: ${challenge.name}`);
    expect(s).toContain("Единен регистър на адвокатите");
    expect(s).toContain(`Номер: ${challenge.number}`);
    expect(s).toContain(`Код: ${kepCode(challenge.nonce)}`);
    expect(kepCode("3f9a1c20b7")).toBe("3F9A-1C20-B7");
  });
});

describe("verifyKep: accepted", () => {
  for (const n of ["good.p7s", "good-detached.p7s", "good-pem.p7s", "good.pdf", "rewrite-full.pdf", "rewrite-objstm.pdf", "intermediate.p7s"]) {
    it(n, async () => {
      const r = await check(n);
      expect(r).toEqual({ ok: true, name: "Anna Petrova Ivanova", tsp: "Test QTSP" });
      // the made-up ЕГН in the certificate's serialNumber never comes back
      expect(JSON.stringify(r)).not.toContain("1234567890");
    });
  }

  it("keys the person from the certificate's personal number, which never comes back in clear", async () => {
    const seen: string[] = [];
    const r = await verifyKep(file("good.p7s"), challenge, {
      trusted,
      now,
      revocation: good,
      person: (serial, name) => {
        seen.push(serial);
        return personKey(serial, name, "a-secret-a-secret-a-secret-a-secret!");
      },
    });
    expect(seen).toEqual(["PNOBG-1234567890"]);
    expect(r.ok && r.person).toMatch(/^H-[0-9a-f]{16}$/);
    expect(JSON.stringify(r)).not.toContain("1234567890");
  });

  it("a base64 text of the signature", async () => {
    expect((await check(new TextEncoder().encode(Buffer.from(file("good.p7s")).toString("base64")))).ok).toBe(true);
  });
});

/** `pdf` with an incremental update appended, as a signing service adds after signing. */
const withUpdate = (pdf: Uint8Array, body: string) => {
  const update = new TextEncoder().encode(`\r\n${body}\nxref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 1 /Prev 0 >>\nstartxref\n${pdf.length + 2}\n%%EOF\n`);
  const out = new Uint8Array(pdf.length + update.length);
  out.set(pdf);
  out.set(update, pdf.length);
  return out;
};
const DSS = "17 0 obj\n<< /Certs [18 0 R] /OCSPs [19 0 R] >>\nendobj\n1 0 obj\n<< /Type /Catalog /DSS 17 0 R >>\nendobj";
const DOC_TIMESTAMP =
  "20 0 obj\n<< /Type /DocTimeStamp /Filter /Adobe.PPKLite /SubFilter /ETSI.RFC3161 /ByteRange [0 10 20 999999] /Contents <00> >>\nendobj";

describe("verifyKep: data a signing service adds after signing", () => {
  it("a Document Security Store appended after the signature (Evrotrust, PAdES-LT)", async () => {
    for (const n of ["good.pdf", "rewrite-full.pdf", "rewrite-objstm.pdf"]) {
      const r = await check(withUpdate(file(n), DSS));
      expect(r.ok, n).toBe(true);
    }
  });

  it("a document timestamp appended after the signature (PAdES-LTA): the first signature is checked", async () => {
    expect((await check(withUpdate(withUpdate(file("good.pdf"), DSS), DOC_TIMESTAMP))).ok).toBe(true);
  });

  it("the text of a re-saved PDF is read from the signed revision only, never from what was added", async () => {
    const f = file("rewrite-full.pdf");
    let read: Uint8Array | undefined;
    const pdfText = async (b: Uint8Array) => {
      read = b;
      return true;
    };
    expect((await verifyKep(withUpdate(f, DSS), challenge, { trusted, now, revocation: good, pdfText })).ok).toBe(true);
    expect(read?.length).toBe(f.length);
  });

  it("refused: the signed part changed, even with an update after it", async () => {
    const pdf = file("good.pdf");
    const changed = pdf.slice();
    flip(changed, pdf.length - 10);
    expect(await check(withUpdate(changed, DSS))).toEqual({ ok: false, reason: "signature" });
  });

  it("refused: bytes after the signature that are not an incremental update", async () => {
    const pdf = file("good.pdf");
    const junk = new Uint8Array(pdf.length + 6);
    junk.set(pdf);
    junk.set(new TextEncoder().encode("\nhello"), pdf.length);
    expect(await check(junk)).toEqual({ ok: false, reason: "format" });
  });

  it("refused: the content of another challenge, with an update after it", async () => {
    expect(await check(withUpdate(file("good.pdf"), DSS), { c: { ...challenge, nonce: "00000000000000000000" } })).toEqual({
      ok: false,
      reason: "content",
    });
  });
});

describe("verifyKep: refused", () => {
  it("another text", async () => expect(await check("wrong-content.p7s")).toEqual({ ok: false, reason: "content" }));

  it("the right file for another challenge (code)", async () => {
    expect(await check("good.p7s", { c: { ...challenge, nonce: "00000000000000000000" } })).toEqual({ ok: false, reason: "content" });
    expect(await check("good.pdf", { c: { ...challenge, nonce: "00000000000000000000" } })).toEqual({ ok: false, reason: "content" });
  });

  it("a PDF a signing tool rewrote, for another challenge", async () => {
    for (const n of ["rewrite-full.pdf", "rewrite-objstm.pdf"]) {
      expect(await check(n, { c: { ...challenge, nonce: "00000000000000000000" } }), n).toEqual({ ok: false, reason: "content" });
      expect(await check(n, { c: { ...challenge, number: "1100099999" } }), n).toEqual({ ok: false, reason: "content" });
    }
  });

  it("a rewritten PDF with bytes after its signature", async () => {
    const f = file("rewrite-full.pdf");
    const longer = new Uint8Array(f.length + 3);
    longer.set(f);
    longer.set([0x25, 0x25, 0x0a], f.length);
    expect(await check(longer)).toEqual({ ok: false, reason: "format" });
  });

  it("the right file for another person or number", async () => {
    expect((await check("good.p7s", { c: { ...challenge, number: "1100099999" } })).ok).toBe(false);
    expect((await check("good-detached.p7s", { c: { ...challenge, name: "Борис Иванов" } })).ok).toBe(false);
  });

  it("a certificate that expired", async () => expect(await check("expired.p7s")).toEqual({ ok: false, reason: "expired" }));
  it("a certificate that is not qualified", async () => expect(await check("not-qualified.p7s")).toEqual({ ok: false, reason: "not-qualified" }));
  it("a qualified seal, not a signature", async () => expect(await check("seal.p7s")).toEqual({ ok: false, reason: "not-qualified" }));
  it("a CA no trusted list names", async () => expect(await check("untrusted.p7s")).toEqual({ ok: false, reason: "untrusted" }));
  it("an empty trusted list", async () => expect(await check("good.p7s", { tl: { services: [] } })).toEqual({ ok: false, reason: "untrusted" }));

  it("a CA the list does not grant for e-signatures", async () => {
    const tl = { services: trusted.services.map((s) => ({ ...s, forESig: false })) };
    expect(await check("good.p7s", { tl })).toEqual({ ok: false, reason: "untrusted" });
  });

  it("a SHA-1 digest", async () => expect(await check("weak-digest.p7s")).toEqual({ ok: false, reason: "signature" }));
  it("a key that may not sign documents", async () => expect(await check("no-keyusage.p7s")).toEqual({ ok: false, reason: "key-usage" }));
  it("a file over 5 MB", async () => expect(await check(new Uint8Array(KEP_MAX_BYTES + 1))).toEqual({ ok: false, reason: "too-large" }));
  it("an empty file or garbage", async () => {
    expect(await check(new Uint8Array())).toEqual({ ok: false, reason: "format" });
    expect(await check(new TextEncoder().encode("hello"))).toEqual({ ok: false, reason: "format" });
    expect(await check("statement.pdf")).toEqual({ ok: false, reason: "format" });
  });

  it("after the challenge expired, or before it was issued", async () => {
    expect(await check("good.p7s", { at: new Date(challenge.expires + 1) })).toEqual({ ok: false, reason: "time" });
    expect(await check("good.p7s", { c: { ...challenge, issued: challenge.issued + 3_600_000, expires: challenge.expires + 3_600_000 } })).toEqual({
      ok: false,
      reason: "time",
    });
  });

  it("a signature that was changed", async () => {
    const f = file("good.p7s");
    flip(f, f.length - 5);
    expect((await check(f)).ok).toBe(false);
  });

  it("a signed PDF changed inside the signed bytes, or with another first part", async () => {
    const pdf = file("good.pdf");
    const changed = pdf.slice();
    flip(changed, pdf.length - 10);
    expect(await check(changed)).toEqual({ ok: false, reason: "signature" });
    const other = pdf.slice();
    flip(other, 20);
    expect((await check(other)).ok).toBe(false);
  });

  it("a revoked certificate, or no answer about it", async () => {
    expect(await check("good.p7s", { revocation: async () => "revoked" })).toEqual({ ok: false, reason: "revoked" });
    expect(await check("good.p7s", { revocation: async () => "unknown" })).toEqual({ ok: false, reason: "revocation-unavailable" });
  });
});

describe("OCSP answers", () => {
  const ca = () => pem("ca.pem");
  const signer = () => pem("signer.pem");
  it("signed by the CA with no certificate attached, by name or by key", async () => {
    expect(await ocspAnswer(file("ocsp-nocerts.der"), signer(), ca(), now)).toBe("good");
    expect(await ocspAnswer(file("ocsp-nocerts-keyid.der"), signer(), ca(), now)).toBe("good");
    // the same answer checked against another „issuer“: not its signature, not its name
    expect(await ocspAnswer(file("ocsp-nocerts.der"), signer(), signer(), now)).toBe("unknown");
  });
  it("good and revoked, signed by the CA", async () => {
    expect(await ocspAnswer(file("ocsp-good.der"), signer(), ca(), now)).toBe("good");
    expect(await ocspAnswer(file("ocsp-revoked.der"), signer(), ca(), now)).toBe("revoked");
  });
  it("about another certificate, stale, or garbage: unknown", async () => {
    expect(await ocspAnswer(file("ocsp-good.der"), ca(), ca(), now)).toBe("unknown");
    expect(await ocspAnswer(file("ocsp-good.der"), signer(), ca(), new Date(Date.UTC(2040, 0, 1)))).toBe("unknown");
    expect(await ocspAnswer(new Uint8Array([1, 2, 3]), signer(), ca(), now)).toBe("unknown");
  });
  it("signed by someone other than the CA: unknown", async () => {
    expect(await ocspAnswer(file("ocsp-good.der"), signer(), signer(), now)).toBe("unknown");
  });
});

describe("the holder's name", () => {
  it("the fuller of CN and givenName + surname, never the serialNumber", () => {
    expect(holderName(pem("signer.pem"))).toBe("Anna Petrova Ivanova");
  });
  it("a certificate that names a pseudonym is refused", async () => {
    expect(await check("pseudonym.p7s")).toEqual({ ok: false, reason: "name" });
  });
});

describe("replays", () => {
  it("a code works once until it expires", () => {
    const l = new NonceLedger();
    expect(l.use("a", 1000, 0)).toBe(true);
    expect(l.use("a", 1000, 10)).toBe(false);
    expect(l.use("b", 1000, 10)).toBe(true);
    // forgotten after expiry; by then the sealed token has expired too
    expect(l.use("a", 3000, 2000)).toBe(true);
  });
});

describe("the only network request: OCSP, after the chain, to a checked public address", () => {
  const publicIp = async () => ["93.184.216.34"];
  type Req = NonNullable<Parameters<typeof ocspStatus>[3]>["request"];
  const answering = (calls: { url: string; address: string }[], body: Uint8Array | undefined): Req =>
    (async (url: URL, address: string) => {
      calls.push({ url: url.toString(), address });
      return { status: 200, body };
    }) as Req;

  it("asks the URL in the validated certificate, at the address it checked", async () => {
    const calls: { url: string; address: string }[] = [];
    expect(await ocspStatus(pem("signer.pem"), pem("ca.pem"), now, { request: answering(calls, file("ocsp-good.der")), resolve: publicIp })).toBe("good");
    expect(calls).toEqual([{ url: "http://ocsp.test.invalid/", address: "93.184.216.34" }]);
  });

  it("never to a private, loopback, link-local or IPv4-carrying address", async () => {
    for (const ip of ["127.0.0.1", "10.1.2.3", "192.168.0.1", "169.254.169.254", "172.20.0.1", "::1", "fd00::1", "::ffff:127.0.0.1", "::ffff:7f00:1", "::7f00:1", "2002:7f00:1::1", "64:ff9b::a00:1"]) {
      const calls: { url: string; address: string }[] = [];
      expect(await ocspStatus(pem("signer.pem"), pem("ca.pem"), now, { request: answering(calls, file("ocsp-good.der")), resolve: async () => [ip] }), ip).toBe("unknown");
      expect(calls).toHaveLength(0);
    }
  });

  it("an answer over the cap (no body) is no answer", async () => {
    expect(await ocspStatus(pem("signer.pem"), pem("ca.pem"), now, { request: answering([], undefined), resolve: publicIp })).toBe("unknown");
    expect(OCSP_MAX_BYTES).toBe(64 * 1024);
  });

  it("is not made for a certificate that failed an earlier check", async () => {
    let asked = 0;
    const spy: RevocationCheck = async () => {
      asked++;
      return "good";
    };
    for (const n of ["untrusted.p7s", "expired.p7s", "not-qualified.p7s", "wrong-content.p7s", "no-keyusage.p7s", "weak-digest.p7s", "pseudonym.p7s"]) {
      expect((await check(n, { revocation: spy })).ok).toBe(false);
    }
    expect(asked).toBe(0);
    expect((await check("good.p7s", { revocation: spy })).ok).toBe(true);
    expect(asked).toBe(1);
  });
});

describe("PDF.js reads a re-saved PDF only after the signature and certificate have passed", () => {
  it("not for a PDF whose signature is broken; once for a good one", async () => {
    let reads = 0;
    const pdfText = async () => {
      reads++;
      return true;
    };
    const broken = file("rewrite-full.pdf");
    flip(broken, broken.length - 40);
    const r = await verifyKep(broken, challenge, { trusted, now, revocation: good, pdfText });
    expect(r.ok).toBe(false);
    expect(reads).toBe(0);
    expect((await verifyKep(file("rewrite-full.pdf"), challenge, { trusted: { services: [] }, now, revocation: good, pdfText })).ok).toBe(false);
    expect(reads).toBe(0);
    expect((await verifyKep(file("rewrite-full.pdf"), challenge, { trusted, now, revocation: good, pdfText })).ok).toBe(true);
    expect(reads).toBe(1);
    // our own PDF signed in place needs no reading at all
    expect((await verifyKep(file("good.pdf"), challenge, { trusted, now, revocation: good, pdfText })).ok).toBe(true);
    expect(reads).toBe(1);
  });

  it("in a worker that gives up: a timeout is a refusal", async () => {
    expect(await pdfShowsStatement(file("rewrite-full.pdf"), challenge, 1)).toBe(false);
    expect(await pdfShowsStatement(file("rewrite-full.pdf"), challenge)).toBe(true);
    expect(await pdfShowsStatement(new TextEncoder().encode("%PDF-1.7 garbage"), challenge)).toBe(false);
  });
});

describe("what lies between our PDF and its signature (signed, but not by the statement)", () => {
  const latin = (b: Uint8Array) => Buffer.from(b).toString("latin1");
  const enc = (s: string) => Uint8Array.from(Buffer.from(s, "latin1"));

  it("a signature-only update, as good.pdf has: our PDF as it is", () => {
    const f = latin(file("good.pdf"));
    const ours = kepPdf(challenge).length;
    const b = Number(/\/ByteRange\s*\[\s*0\s+(\d+)/.exec(f)![1]);
    expect(signatureOnlyUpdate(f.slice(ours, b))).toBe(true);
  });

  it("an update that replaces the page, its content, its font, or redefines our objects: read as rewritten", () => {
    const sig = "7 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /ByteRange [0 1 2 3] /Contents ";
    for (const evil of [
      "3 0 obj\n<< /Type /Page /Parent 2 0 R /Contents 8 0 R >>\nendobj\n",
      "8 0 obj\n<< /Length 20 >>\nstream\nBT (other) Tj ET\nendstream\nendobj\n",
      "5 0 obj\n<< /Length 0 >>\nendobj\n",
      "4 1 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Differences [65 /B] >> >>\nendobj\n",
      "9 0 obj\n<< /Ty#70e /Pag#65 >>\nendobj\n",
      "1 0 obj\n<< /Type /Catalog /Pages 10 0 R >>\nendobj\n",
      "1 0 obj\n<< /Type /Catalog /Pages 2 0 R /OCProperties 11 0 R >>\nendobj\n",
      "1 0 obj\n<< /Type /Catalog /Pages 2 0 R /OpenAction 12 0 R >>\nendobj\n",
      "12 0 obj\n<< /Type /XObject /Contents 13 0 R >>\nendobj\n",
    ]) {
      expect(signatureOnlyUpdate(evil + sig), evil).toBe(false);
    }
    // the placeholder's /Contents only as the last token, once
    expect(signatureOnlyUpdate(`${sig}<00> /Contents `)).toBe(false);
    expect(signatureOnlyUpdate("7 0 obj\n<< /Contents <00> /Type /Sig >>")).toBe(false);
    // a new catalog that names our pages, with an AcroForm: still only a signature
    expect(signatureOnlyUpdate(`1 0 obj\n<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [8 0 R] /SigFlags 3 >> >>\nendobj\n8 0 obj\n<< /FT /Sig /V 7 0 R /T (Sig1) >>\nendobj\n${sig}`)).toBe(true);
  });

  it("an injected /ByteRange in data appended after the signed revision: refused", async () => {
    const good = latin(file("good.pdf"));
    const update = "\n99 0 obj\n<< /ByteRange [0 10 20 5] >>\nendobj\nxref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 100 >>\nstartxref\n123\n%%EOF\n";
    expect(await check(enc(good + update))).toEqual({ ok: false, reason: "format" });
  });

  it("a signed revision whose signature gap is not hex, behind an appended update: refused", async () => {
    const head = "%PDF-1.7\n1 0 obj\n<< /Type /Sig /ByteRange [0 BBBBBBBBBB CCCCCCCCCC DDDDDDDDDD] /Contents ";
    const gap = "<zzzz>";
    const tail = " >>\nendobj\nstartxref\n9\n%%EOF\n";
    const b = head.length;
    const c = b + gap.length;
    const d = tail.length;
    let rev = head + gap + tail;
    rev = rev.replace("BBBBBBBBBB", String(b).padStart(10, "0")).replace("CCCCCCCCCC", String(c).padStart(10, "0")).replace("DDDDDDDDDD", String(d).padStart(10, "0"));
    const appended = "2 0 obj\n<< >>\nendobj\nstartxref\n1\n%%EOF\n";
    expect(await check(enc(rev + appended))).toEqual({ ok: false, reason: "format" });
  });
});
