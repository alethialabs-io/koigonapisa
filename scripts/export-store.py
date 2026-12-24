#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The certified export lives in a GitHub release asset, not in git (docs/SCALE.md). Git
holds ``data/export.json``: which release, the tarball's sha256, and per act its file's
sha256 and finding counts, so a diff shows which acts changed.

    export-store.py fetch [--dir data/export]          download, verify, unpack
    export-store.py pack <dir> <tarball>               deterministic tar.gz of an export
    export-store.py pointer <dir> <tarball> <tag>      write data/export.json for them
    export-store.py publish <dir> <tag> [--notes …]    pack, create the release, upload,
                                                       write data/export.json (needs gh)

Standard library only; runs on any runner (and on a laptop, where nothing heavy is done:
``make fetch-export`` only downloads).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POINTER = ROOT / "data" / "export.json"
ASSET = "koigonapisa-export.tar.gz"
REPO = os.environ.get("GITHUB_REPOSITORY", "alethialabs-io/koigonapisa")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pack(src: Path, out: Path) -> None:
    """Sorted names, fixed times and owners, gzip without a timestamp: the same export
    always gives the same bytes."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with (
        out.open("wb") as f,
        gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0, compresslevel=9) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar,
    ):
        for p in sorted(src.rglob("*")):
            if not p.is_file():
                continue
            info = tarfile.TarInfo(name=f"export/{p.relative_to(src).as_posix()}")
            info.size = p.stat().st_size
            info.mtime = 1767225600  # 2026-01-01
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with p.open("rb") as fh:
                tar.addfile(info, fh)


def pointer(src: Path, tarball: Path, tag: str) -> dict[str, object]:
    index = json.loads((src / "index.json").read_text(encoding="utf-8"))
    acts: dict[str, object] = {}
    for s in index["acts"]:
        f = src / "acts" / f"{s['slug']}.json"
        acts[s["slug"]] = {
            "curation": s.get("curation", "curated"),
            "findings": s["health"]["findings"],
            "sha256": sha256(f) if f.exists() else None,
        }
    return {
        "release": tag,
        "asset": ASSET,
        "url": f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}",
        "sha256": sha256(tarball),
        "bytes": tarball.stat().st_size,
        "asOf": index["asOf"],
        "generatedAt": index["generatedAt"],
        "totals": index["totals"],
        **({"totalsAutomatic": index["totalsAutomatic"]} if "totalsAutomatic" in index else {}),
        "heldBack": len(index.get("heldBack") or []),
        "index": sha256(src / "index.json"),
        "acts": acts,
    }


def write_pointer(doc: dict[str, object], path: Path = POINTER) -> None:
    """One line per act, so a diff names the acts that changed."""
    acts = doc["acts"]
    assert isinstance(acts, dict)
    head = {k: v for k, v in doc.items() if k != "acts"}
    lines = [json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "acts": {']
    rows = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in acts.items()]
    lines.append(",\n".join(rows))
    lines.append(" }\n}\n")
    text = "\n".join(lines)
    json.loads(text)
    path.write_text(text, encoding="utf-8")


def fetch(dest: Path, path: Path = POINTER) -> int:
    if not path.exists():
        if (dest / "index.json").exists():
            print(f"no {path.name}: {dest} is still in git")
            return 0
        print(f"no {path} and no {dest}", file=sys.stderr)
        return 1
    doc = json.loads(path.read_text(encoding="utf-8"))
    index = dest / "index.json"
    if index.exists() and sha256(index) == doc["index"]:
        print(f"{dest}: already the export of {doc['release']}")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        tarball = Path(tmp) / ASSET
        req = urllib.request.Request(str(doc["url"]), headers={"User-Agent": "koigonapisa-ci"})
        with urllib.request.urlopen(req, timeout=600) as r, tarball.open("wb") as f:  # noqa: S310
            shutil.copyfileobj(r, f)
        got = sha256(tarball)
        if got != doc["sha256"]:
            print(f"{doc['url']}: sha256 {got} != {doc['sha256']}", file=sys.stderr)
            return 1
        if dest.exists():
            shutil.rmtree(dest)
        with tarfile.open(tarball, "r:gz") as tar:
            tar.extractall(Path(tmp) / "x", filter="data")
        shutil.move(str(Path(tmp) / "x" / "export"), dest)
    print(f"{dest}: the export of {doc['release']} ({doc['asOf']}, {len(doc['acts'])} acts)")
    return 0


def publish(src: Path, tag: str, notes: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tarball = Path(tmp) / ASSET
        pack(src, tarball)
        doc = pointer(src, tarball, tag)
        index = json.loads((src / "index.json").read_text(encoding="utf-8"))
        body = notes or (
            f"Certified export as of {index['asOf']}: {len(index['acts'])} acts. Not a data "
            "release (those are the data-v* tags): the store the site and CI read through "
            "data/export.json (docs/SCALE.md)."
        )
        subprocess.run(
            ["gh", "release", "create", tag, str(tarball), "--repo", REPO, "--prerelease",
             "--latest=false", "--title", f"Export {index['asOf']} ({tag})", "--notes", body],
            check=True,
        )  # fmt: skip
        write_pointer(doc)
    print(f"published {tag}: {doc['bytes']} bytes, sha256 {doc['sha256']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--dir", type=Path, default=ROOT / "data" / "export")
    f.add_argument("--pointer", type=Path, default=POINTER)
    k = sub.add_parser("pack")
    k.add_argument("src", type=Path)
    k.add_argument("out", type=Path)
    p = sub.add_parser("pointer")
    p.add_argument("src", type=Path)
    p.add_argument("tarball", type=Path)
    p.add_argument("tag")
    u = sub.add_parser("publish")
    u.add_argument("src", type=Path)
    u.add_argument("tag")
    u.add_argument("--notes", default="")
    a = ap.parse_args()
    if a.cmd == "fetch":
        return fetch(a.dir, a.pointer)
    if a.cmd == "pack":
        pack(a.src, a.out)
        return 0
    if a.cmd == "pointer":
        write_pointer(pointer(a.src, a.tarball, a.tag))
        return 0
    return publish(a.src, a.tag, a.notes)


if __name__ == "__main__":
    raise SystemExit(main())
