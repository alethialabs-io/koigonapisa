#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: CC0-1.0
"""Test fixtures for the КЕП sign-in (apps/web/tests/lawyer-kep.test.ts). Test keys only: these
certificates chain to a test CA that only the test trusted list trusts.

Needs OpenSSL 3.4 or newer (-not_before / -not_after). Two steps, because the statement's
exact bytes come from the site's own code:

    python3 make.py challenge        # writes challenge.json (times: now)
    KEP_FIXTURES=1 pnpm --filter web exec vitest run tests/lawyer-kep.test.ts -t "writes the statement"
    uv run --no-project --with pikepdf python make.py sign   # keys, certificates, signatures, OCSP

What it makes, all signing statement.txt (or statement.pdf) unless said otherwise:

    good.p7s            qualified signer, attached content
    good-detached.p7s   the same, detached
    good-pem.p7s        the same, PEM
    good.pdf            statement.pdf signed in place (PAdES, incremental)
    rewrite-full.pdf    statement.pdf re-serialised by a signing tool, signature inside
    rewrite-objstm.pdf  statement.pdf re-serialised into object streams, then signed
    intermediate.p7s    signer under an intermediate CA, intermediate in the file
    wrong-content.p7s   signs another text
    expired.p7s         signer certificate expired in 2021
    not-qualified.p7s   no QC statements
    seal.p7s            QcType eseal, not esign
    untrusted.p7s       qualified, but from a CA no trusted list names
    no-keyusage.p7s     key usage keyCertSign only
    weak-digest.p7s     the good signer, but SHA-1
    pseudonym.p7s       a qualified certificate that names a pseudonym (2.5.4.65)
    ocsp-good.der / ocsp-revoked.der   answers about the good signer, signed by the test CA
    ocsp-nocerts.der / ocsp-nocerts-keyid.der   „good“, signed by the CA with no certificate
                        attached, the responder named by name / by key
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPENSSL = os.environ.get("OPENSSL", "openssl")
NAME = "Анна Петрова Иванова"

QC = """
[qcs_esign]
s1 = SEQUENCE:qc_compliance
s2 = SEQUENCE:qc_type_esign
[qcs_eseal]
s1 = SEQUENCE:qc_compliance
s2 = SEQUENCE:qc_type_eseal
[qc_compliance]
id = OID:0.4.0.1862.1.1
[qc_type_esign]
id = OID:0.4.0.1862.1.6
types = SEQUENCE:qc_types_esign
[qc_types_esign]
t1 = OID:0.4.0.1862.1.6.1
[qc_type_eseal]
id = OID:0.4.0.1862.1.6
types = SEQUENCE:qc_types_eseal
[qc_types_eseal]
t1 = OID:0.4.0.1862.1.6.2
"""

EXT = {
    "ca": "basicConstraints = critical, CA:true\nkeyUsage = critical, keyCertSign, cRLSign\nsubjectKeyIdentifier = hash\n",
    "leaf": (
        "basicConstraints = critical, CA:false\nkeyUsage = critical, digitalSignature, nonRepudiation\n"
        "authorityInfoAccess = OCSP;URI:http://ocsp.test.invalid\n1.3.6.1.5.5.7.1.3 = ASN1:SEQUENCE:qcs_esign\n"
    ),
    "plain": "basicConstraints = critical, CA:false\nkeyUsage = critical, digitalSignature, nonRepudiation\n",
    "seal": (
        "basicConstraints = critical, CA:false\nkeyUsage = critical, digitalSignature, nonRepudiation\n"
        "1.3.6.1.5.5.7.1.3 = ASN1:SEQUENCE:qcs_eseal\n"
    ),
    "nokeyusage": (
        "basicConstraints = critical, CA:false\nkeyUsage = critical, keyCertSign\n"
        "1.3.6.1.5.5.7.1.3 = ASN1:SEQUENCE:qcs_esign\n"
    ),
}


def run(*args: str, input: bytes | None = None) -> bytes:
    return subprocess.run([OPENSSL, *args], check=True, capture_output=True, input=input).stdout


def tmp(name: str) -> str:
    return str(HERE / ".work" / name)


def key(name: str) -> str:
    run("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", tmp(f"{name}.key"))
    return tmp(f"{name}.key")


def extfile(kind: str) -> str:
    p = tmp(f"{kind}.ext")
    Path(p).write_text(f"[ext]\n{EXT[kind]}{QC}")
    return p


def root(name: str, subj: str) -> str:
    k = key(name)
    run("req", "-x509", "-new", "-key", k, "-subj", subj, "-not_before", "20250101000000Z", "-not_after", "20450101000000Z",
        "-extensions", "ext", "-config", extfile("ca"), "-out", tmp(f"{name}.pem"), "-sha256")
    return tmp(f"{name}.pem")


def issue(name: str, subj: str, kind: str, ca: str, start="20250101000000Z", end="20400101000000Z") -> str:
    k = key(name)
    run("req", "-new", "-key", k, "-subj", subj, "-utf8", "-out", tmp(f"{name}.csr"))
    run("x509", "-req", "-in", tmp(f"{name}.csr"), "-CA", f"{ca}.pem", "-CAkey", tmp(f"{Path(ca).name}.key"), "-set_serial",
        str(int.from_bytes(secrets.token_bytes(8), "big")), "-not_before", start, "-not_after", end, "-extfile", extfile(kind),
        "-extensions", "ext", "-out", tmp(f"{name}.pem"), "-sha256")
    return tmp(f"{name}.pem")


def person(cn="Anna Petrova Ivanova", gn="Anna", sn="Ivanova", extra="") -> str:
    # serialNumber carries a made-up ЕГН: the tests check it never comes back. The CN has the
    # middle name that givenName leaves out, as many Bulgarian certificates do.
    return f"/C=BG/CN={cn}/GN={gn}/SN={sn}/serialNumber=PNOBG-1234567890{extra}"


def cms(signer: str, content: Path, out: str, *, detach=False, pem=False, chain: list[str] = (), md="sha256") -> None:
    args = ["cms", "-sign", "-binary", "-md", md, "-signer", f"{signer}.pem", "-inkey", f"{signer}.key",
            "-in", str(content), "-outform", "PEM" if pem else "DER", "-out", str(HERE / out)]
    if not detach:
        args.append("-nodetach")
    for c in chain:
        args += ["-certfile", f"{c}.pem"]
    run(*args)


def pades(signer: str, pdf: Path, out: str) -> None:
    """statement.pdf with one signature appended as an incremental update."""
    original = pdf.read_bytes()
    hole = 16384
    head = original
    obj_off = len(head)
    obj = (
        b"7 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /ETSI.CAdES.detached "
        b"/ByteRange [0 ********** ********** **********] /Contents <" + b"0" * hole + b"> >>\nendobj\n"
    )
    prev = int(original.rsplit(b"startxref\n", 1)[1].split(b"\n")[0])
    xref_off = obj_off + len(obj)
    tail = (
        b"xref\n0 1\n0000000000 65535 f \n7 1\n" + f"{obj_off:010d} 00000 n \n".encode()
        + f"trailer\n<< /Size 8 /Root 1 0 R /Info 6 0 R /Prev {prev} >>\nstartxref\n{xref_off}\n%%EOF\n".encode()
    )
    doc = bytearray(head + obj + tail)
    start = doc.index(b"/Contents <") + len(b"/Contents ")
    end = start + hole + 2
    br = f"0 {start} {end} {len(doc) - end}".encode()
    placeholder = b"0 ********** ********** **********"
    doc[doc.index(placeholder):doc.index(placeholder) + len(placeholder)] = br.ljust(len(placeholder))
    signed = bytes(doc[:start] + doc[end:])
    Path(tmp("pdf-signed.bin")).write_bytes(signed)
    der = run("cms", "-sign", "-binary", "-md", "sha256", "-signer", f"{signer}.pem", "-inkey", f"{signer}.key",
              "-in", tmp("pdf-signed.bin"), "-outform", "DER")
    hexsig = der.hex().encode()
    assert len(hexsig) <= hole
    doc[start + 1:start + 1 + len(hexsig)] = hexsig
    (HERE / out).write_bytes(bytes(doc))


def fill(signer: str, doc: bytearray) -> bytes:
    """Writes ByteRange and the signature into a document with a placeholder signature."""
    import re
    start = doc.index(b"/Contents <") + len(b"/Contents ")
    end = doc.index(b">", start) + 1
    m = re.search(rb"\[\s*0 9999999999 9999999999 9999999999\s*\]", doc)
    br = f"[0 {start} {end} {len(doc) - end}]".encode()
    doc[m.start():m.end()] = br.ljust(m.end() - m.start())
    Path(tmp("pdf-signed.bin")).write_bytes(bytes(doc[:start] + doc[end:]))
    der = run("cms", "-sign", "-binary", "-md", "sha256", "-signer", f"{signer}.pem", "-inkey", f"{signer}.key",
              "-in", tmp("pdf-signed.bin"), "-outform", "DER")
    hexsig = der.hex().encode()
    assert len(hexsig) <= end - start - 2
    doc[start + 1:start + 1 + len(hexsig)] = hexsig
    return bytes(doc)


def rewritten(signer: str, pdf: Path) -> None:
    """What signing tools that rewrite the file produce (needs pikepdf, i.e. qpdf):

    rewrite-full.pdf    re-serialised by qpdf with the signature inside (no incremental update),
                        content stream recompressed
    rewrite-objstm.pdf  re-serialised into object streams and an xref stream, then signed as an
                        incremental update
    """
    import pikepdf
    from pikepdf import Array, Dictionary, Name, String

    def sig_dict():
        return Dictionary(Type=Name.Sig, Filter=Name("/Adobe.PPKLite"), SubFilter=Name("/ETSI.CAdES.detached"),
                          ByteRange=Array([0, 9999999999, 9999999999, 9999999999]), Contents=String(b"\0" * 8192))

    with pikepdf.open(pdf) as doc:
        sig = doc.make_indirect(sig_dict())
        field = doc.make_indirect(Dictionary(FT=Name.Sig, T=String("Signature1"), V=sig, Type=Name.Annot,
                                             Subtype=Name.Widget, Rect=Array([0, 0, 0, 0]), P=doc.pages[0].obj))
        doc.Root.AcroForm = Dictionary(Fields=Array([field]), SigFlags=3)
        doc.pages[0].obj.Annots = Array([field])
        doc.save(tmp("full.pdf"), object_stream_mode=pikepdf.ObjectStreamMode.disable, compress_streams=True,
                 stream_decode_level=pikepdf.StreamDecodeLevel.generalized, recompress_flate=True, static_id=True)
    (HERE / "rewrite-full.pdf").write_bytes(fill(signer, bytearray(Path(tmp("full.pdf")).read_bytes())))

    with pikepdf.open(pdf) as doc:
        doc.save(tmp("objstm.pdf"), object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True,
                 recompress_flate=True, static_id=True)
    with pikepdf.open(tmp("objstm.pdf")) as saved:
        root = saved.Root.objgen[0]
        size = int(saved.trailer.Size)
    base = Path(tmp("objstm.pdf")).read_bytes()
    prev = int(base.rsplit(b"startxref", 1)[1].split()[0])
    obj = (f"{size} 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /ETSI.CAdES.detached "
           f"/ByteRange [0 9999999999 9999999999 9999999999] /Contents <{'0' * 16384}> >>\nendobj\n").encode()
    xref = len(base) + len(obj)
    tail = (f"xref\n0 1\n0000000000 65535 f \n{size} 1\n{len(base):010d} 00000 n \n"
            f"trailer\n<< /Size {size + 1} /Root {root} 0 R /Prev {prev} >>\nstartxref\n{xref}\n%%EOF\n").encode()
    (HERE / "rewrite-objstm.pdf").write_bytes(fill(signer, bytearray(base + obj + tail)))


def ocsp(ca: str, leaf: str, status: str, out: str, *extra: str) -> None:
    serial = run("x509", "-in", f"{leaf}.pem", "-noout", "-serial").decode().strip().split("=")[1]
    subject = run("x509", "-in", f"{leaf}.pem", "-noout", "-subject", "-nameopt", "compat").decode().strip().split("=", 1)[1]
    line = f"V\t400101000000Z\t\t{serial}\tunknown\t{subject}\n" if status == "good" else \
        f"R\t400101000000Z\t250601000000Z\t{serial}\tunknown\t{subject}\n"
    Path(tmp("index.txt")).write_text(line)
    run("ocsp", "-issuer", f"{ca}.pem", "-cert", f"{leaf}.pem", "-no_nonce", "-reqout", tmp("req.der"))
    run("ocsp", "-index", tmp("index.txt"), "-rsigner", f"{ca}.pem", "-rkey", f"{ca}.key", "-CA", f"{ca}.pem",
        "-reqin", tmp("req.der"), "-respout", str(HERE / out), "-ndays", "3650", *extra)


def challenge() -> None:
    issued = int(time.time() * 1000) - 60_000
    c = {"v": 1, "nonce": secrets.token_hex(10), "issued": issued, "expires": issued + 30 * 60_000,
         "name": NAME, "route": "advocate", "number": "1100012345"}
    (HERE / "challenge.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n")


def sign() -> None:
    (HERE / ".work").mkdir(exist_ok=True)
    txt, pdf = HERE / "statement.txt", HERE / "statement.pdf"
    w = lambda n: tmp(n)  # noqa: E731
    root("ca", "/C=BG/O=Test QTSP/CN=Test Qualified CA")
    root("rogue", "/C=BG/O=Not On Any List/CN=Rogue CA")
    issue("inter", "/C=BG/O=Test QTSP/CN=Test Operational CA", "ca", w("ca"))
    issue("signer", person(), "leaf", w("ca"))
    issue("signer2", person(), "leaf", w("inter"))
    issue("old", person(), "leaf", w("ca"), "20200101000000Z", "20210101000000Z")
    issue("plain", person(), "plain", w("ca"))
    issue("seal", "/C=BG/O=Some Company/CN=Some Company Seal", "seal", w("ca"))
    issue("rogue-signer", person(), "leaf", w("rogue"))
    issue("noku", person(), "nokeyusage", w("ca"))
    issue("pseudo", person(extra="/pseudonym=Anna2026"), "leaf", w("ca"))
    other = HERE / ".work" / "other.txt"
    other.write_text(txt.read_text(encoding="utf-8").replace("Код:", "Код: 0000"), encoding="utf-8")

    cms(w("signer"), txt, "good.p7s")
    cms(w("signer"), txt, "good-detached.p7s", detach=True)
    cms(w("signer"), txt, "good-pem.p7s", pem=True)
    pades(w("signer"), pdf, "good.pdf")
    rewritten(w("signer"), pdf)
    cms(w("signer2"), txt, "intermediate.p7s", chain=[w("inter")])
    cms(w("signer"), other, "wrong-content.p7s")
    cms(w("old"), txt, "expired.p7s")
    cms(w("plain"), txt, "not-qualified.p7s")
    cms(w("seal"), txt, "seal.p7s")
    cms(w("rogue-signer"), txt, "untrusted.p7s")
    cms(w("noku"), txt, "no-keyusage.p7s")
    cms(w("signer"), txt, "weak-digest.p7s", md="sha1")
    cms(w("pseudo"), txt, "pseudonym.p7s")
    ocsp(w("ca"), w("signer"), "good", "ocsp-good.der")
    ocsp(w("ca"), w("signer"), "revoked", "ocsp-revoked.der")
    ocsp(w("ca"), w("signer"), "good", "ocsp-nocerts.der", "-resp_no_certs")
    ocsp(w("ca"), w("signer"), "good", "ocsp-nocerts-keyid.der", "-resp_no_certs", "-resp_key_id")

    der = lambda p: base64.b64encode(run("x509", "-in", f"{p}.pem", "-outform", "DER")).decode()  # noqa: E731
    tl = {"services": [{"tsp": "Test QTSP", "service": "Test Qualified CA", "forESig": True, "certs": [der(w("ca"))]}]}
    (HERE / "trusted-list.json").write_text(json.dumps(tl, indent=1) + "\n")
    (HERE / "ca.pem").write_bytes(Path(f"{w('ca')}.pem").read_bytes())
    (HERE / "signer.pem").write_bytes(Path(f"{w('signer')}.pem").read_bytes())
    for f in (HERE / ".work").iterdir():
        f.unlink()
    (HERE / ".work").rmdir()


if __name__ == "__main__":
    {"challenge": challenge, "sign": sign}[sys.argv[1]]()
