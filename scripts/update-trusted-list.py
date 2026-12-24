#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Refresh the qualified CAs a lawyer's КЕП may chain to (docs/REVIEW-LAWYERS.md §3).

Usage: uv run --no-project --with signxml==5.6.1 --with lxml python scripts/update-trusted-list.py \
           [--out apps/web/data/kep-trusted-list.json]

1. Downloads the EU List of Trusted Lists (LOTL) and verifies its XML signature against the
   Commission's LOTL signing certificates. The starting set is pinned in
   scripts/data/lotl-signers.pem (as announced in the Official Journal). When the Commission
   rotates its keys it publishes „pivot“ LOTLs (listed in the LOTL's SchemeInformationURI, see
   ec.europa.eu/tools/lotl/pivot-lotl-explanation.html): each pivot is signed by keys already
   trusted and names the next ones. The script walks the pivots oldest first and takes a pivot's
   keys only when that pivot's signature verifies with keys it already trusts (ETSI TS 119 615),
   so a rotation keeps working without a commit. A LOTL no trusted key signed stops the job.
2. Takes the Bulgarian pointer from the verified LOTL: the address of the Bulgarian Trusted List
   and the certificates allowed to sign it.
3. Downloads the Bulgarian Trusted List and verifies its XML signature against those
   certificates. A list signed by anyone else stops the job.
4. Writes every „CA/QC“ service whose current status is „granted“, with its certificates, to
   the output file. The site trusts nothing else (lib/lawyer-kep.ts).

Exit status: 0 written (or unchanged), 1 a signature did not verify or the data is wrong.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding
from lxml import etree
from signxml import XMLVerifier

LOTL = "https://ec.europa.eu/tools/lotl/eu-lotl.xml"
ROOT = Path(__file__).resolve().parent.parent
PINNED = ROOT / "scripts" / "data" / "lotl-signers.pem"
OUT = ROOT / "apps" / "web" / "data" / "kep-trusted-list.json"
NS = {"t": "http://uri.etsi.org/02231/v2#", "ds": "http://www.w3.org/2000/09/xmldsig#"}
CA_QC = "http://uri.etsi.org/TrstSvc/Svctype/CA/QC"
GRANTED = "http://uri.etsi.org/TrstSvc/TrustedList/Svcstatus/granted"
FOR_ESIG = "http://uri.etsi.org/TrstSvc/TrustedList/SvcInfoExt/ForeSignatures"
UA = "Mozilla/5.0 (compatible; koigonapisa-trusted-list/1)"


def fetch(url: str, tries: int = 3) -> bytes:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/xml, */*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))
    raise AssertionError("unreachable")


def pem_certs(path: Path) -> list[x509.Certificate]:
    return x509.load_pem_x509_certificates(path.read_bytes())


def verify(xml: bytes, signers: list[x509.Certificate], what: str, refs: int = 2) -> etree._Element:
    """The signed root of ``xml``, verified against one of ``signers``; raises otherwise."""
    last: Exception | None = None
    for cert in signers:
        try:
            # a trusted list signs the whole document and its XAdES signed properties
            results = XMLVerifier().verify(xml, x509_cert=cert.public_bytes(Encoding.PEM), expect_references=refs)
            signed = results[0].signed_xml
            if signed is None or etree.QName(signed).localname != "TrustServiceStatusList":
                raise ValueError("the signature does not cover the list")
            return signed
        except Exception as e:  # noqa: BLE001 - try the next allowed signer
            last = e
    raise SystemExit(f"{what}: signature not verified ({last})")


def self_pointer_certs(lotl: etree._Element) -> list[x509.Certificate]:
    """The certificates a LOTL names for signing the LOTL itself (its pointer to eu-lotl.xml)."""
    for p in lotl.iterfind(".//t:OtherTSLPointer", NS):
        if (p.findtext("t:TSLLocation", namespaces=NS) or "").strip() == LOTL:
            return [x509.load_der_x509_certificate(base64.b64decode(c.text.strip())) for c in p.iterfind(".//t:X509Certificate", NS)]
    return []


def pivots(unverified_lotl: bytes) -> list[str]:
    """The pivot LOTLs the current LOTL lists, oldest first (their number is the sequence)."""
    root = etree.fromstring(unverified_lotl)
    urls = {u.text.strip() for u in root.iterfind(".//t:SchemeInformationURI/t:URI", NS) if u.text}
    found = [u for u in urls if re.fullmatch(r"https://ec\.europa\.eu/tools/lotl/eu-lotl-pivot-(\d+)\.xml", u)]
    return sorted(found, key=lambda u: int(re.search(r"(\d+)\.xml$", u).group(1)))


def lotl_keys(unverified_lotl: bytes, pinned: list[x509.Certificate], get=None, refs: int = 2) -> list[x509.Certificate]:
    """The pinned keys plus every key a pivot introduced, each pivot verified with keys already trusted."""
    get = get or fetch
    trusted = list(pinned)
    for url in pivots(unverified_lotl):
        try:
            signed = verify(get(url), trusted, f"pivot {url}", refs)
        except SystemExit:
            continue  # signed by keys we never trusted: it adds nothing
        for c in self_pointer_certs(signed):
            if c not in trusted:
                trusted.append(c)
    return trusted


def bg_pointer(lotl: etree._Element) -> tuple[str, list[x509.Certificate]]:
    for p in lotl.iterfind(".//t:OtherTSLPointer", NS):
        territory = p.findtext(".//t:SchemeTerritory", namespaces=NS)
        mime = p.findtext(".//{*}MimeType")
        if territory == "BG" and mime == "application/vnd.etsi.tsl+xml":
            loc = p.findtext("t:TSLLocation", namespaces=NS) or ""
            certs = [x509.load_der_x509_certificate(base64.b64decode(c.text.strip())) for c in p.iterfind(".//t:X509Certificate", NS)]
            if loc.startswith("https://") and certs:
                return loc, certs
    raise SystemExit("LOTL: no Bulgarian XML pointer")


def services(tl: etree._Element) -> list[dict]:
    out = []
    for tsp in tl.iterfind(".//t:TrustServiceProvider", NS):
        tsp_name = tsp.findtext("t:TSPInformation/t:TSPName/t:Name[@xml:lang='en']", namespaces={**NS, "xml": "http://www.w3.org/XML/1998/namespace"}) or tsp.findtext("t:TSPInformation/t:TSPName/t:Name", namespaces=NS)
        for s in tsp.iterfind("t:TSPServices/t:TSPService", NS):
            si = s.find("t:ServiceInformation", NS)
            if si.findtext("t:ServiceTypeIdentifier", namespaces=NS) != CA_QC:
                continue
            if si.findtext("t:ServiceStatus", namespaces=NS) != GRANTED:
                continue
            extra = [u.text for u in si.iterfind(".//t:AdditionalServiceInformation/t:URI", NS)]
            certs = sorted({c.text.strip().replace("\n", "") for c in si.iterfind("t:ServiceDigitalIdentity//t:X509Certificate", NS)})
            if not certs:
                continue
            for c in certs:  # parse once: refuse to write anything that is not a certificate
                x509.load_der_x509_certificate(base64.b64decode(c))
            out.append({
                "tsp": (tsp_name or "").strip(),
                "service": (si.findtext("t:ServiceName/t:Name", namespaces=NS) or "").strip(),
                "since": si.findtext("t:StatusStartingTime", namespaces=NS),
                # no AdditionalServiceInformation: the CA is not limited to one kind of certificate
                "forESig": FOR_ESIG in extra or not extra,
                "certs": certs,
            })
    return sorted(out, key=lambda s: (s["tsp"], s["service"], s["certs"][0]))


def self_test() -> int:
    """Offline: a key rotation through a pivot is followed; a pivot from an unknown key is not."""
    import datetime

    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from signxml.xades import XAdESSigner

    def key_and_cert(cn: str):
        k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
        now = datetime.datetime.now(datetime.timezone.utc)
        c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
             .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
             .not_valid_after(now + datetime.timedelta(days=30)).sign(k, hashes.SHA256()))
        return k, c

    def lotl_doc(next_keys: list[x509.Certificate], pivot_urls: list[str], signer) -> bytes:
        t = NS["t"]
        root = etree.Element(f"{{{t}}}TrustServiceStatusList", nsmap={None: t}, Id="lotl")
        si = etree.SubElement(root, f"{{{t}}}SchemeInformation")
        uris = etree.SubElement(si, f"{{{t}}}SchemeInformationURI")
        for u in pivot_urls:
            etree.SubElement(uris, f"{{{t}}}URI").text = u
        ptrs = etree.SubElement(si, f"{{{t}}}PointersToOtherTSL")
        ptr = etree.SubElement(ptrs, f"{{{t}}}OtherTSLPointer")
        ids = etree.SubElement(ptr, f"{{{t}}}ServiceDigitalIdentities")
        for c in next_keys:
            d = etree.SubElement(etree.SubElement(ids, f"{{{t}}}ServiceDigitalIdentity"), f"{{{t}}}DigitalId")
            etree.SubElement(d, f"{{{t}}}X509Certificate").text = base64.b64encode(c.public_bytes(Encoding.DER)).decode()
        etree.SubElement(ptr, f"{{{t}}}TSLLocation").text = LOTL
        k, c = signer
        signed = XAdESSigner(signature_algorithm="rsa-sha256").sign(root, key=k, cert=[c])
        return etree.tostring(signed)

    old, new, rogue = key_and_cert("old"), key_and_cert("new"), key_and_cert("rogue")
    url = "https://ec.europa.eu/tools/lotl/eu-lotl-pivot-400.xml"
    pivot = lotl_doc([new[1]], [], old)
    current = lotl_doc([new[1]], [url], new)
    keys = lotl_keys(current, [old[1]], get=lambda u: pivot, refs=3)  # signxml's XAdES adds a KeyInfo reference
    verify(current, keys, "rotated LOTL", 3)  # raises SystemExit if not followed
    try:
        verify(current, lotl_keys(current, [old[1]], get=lambda u: lotl_doc([new[1]], [], rogue), refs=3), "rogue pivot", 3)
    except SystemExit:
        pass
    else:
        raise SystemExit("self-test: a pivot from an unknown key was followed")
    try:
        verify(current, [old[1]], "no pivot", 3)
    except SystemExit:
        pass
    else:
        raise SystemExit("self-test: a LOTL from a new key verified without a pivot")
    print("self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--self-test", action="store_true", help="check the pivot logic offline and exit")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    raw = fetch(LOTL)
    lotl = verify(raw, lotl_keys(raw, pem_certs(PINNED)), "LOTL")
    url, signers = bg_pointer(lotl)
    tl = verify(fetch(url), signers, "BG trusted list")
    svc = services(tl)
    if not svc:
        raise SystemExit("BG trusted list: no granted CA/QC service")
    data = {
        "source": url,
        "issued": tl.findtext("t:SchemeInformation/t:ListIssueDateTime", namespaces=NS),
        "nextUpdate": tl.findtext("t:SchemeInformation/t:NextUpdate/t:dateTime", namespaces=NS),
        "sequence": int(tl.findtext("t:SchemeInformation/t:TSLSequenceNumber", namespaces=NS) or 0),
        "signers": sorted(hashlib.sha256(c.public_bytes(Encoding.DER)).hexdigest() for c in signers),
        "services": svc,
    }
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if args.out.exists() and args.out.read_text(encoding="utf-8") == text:
        print("unchanged")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {len(svc)} services, list #{data['sequence']} of {data['issued']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
