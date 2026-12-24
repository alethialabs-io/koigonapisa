# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Content-addressed raw store (``data/raw/``, gitignored) and JSONL fetch manifests
(``data/manifests/``, committed).

Every byte we read from an official source is stored once under its sha256, and
every fetch is recorded as one manifest line. The manifest is the reproducibility
contract: a URL already listed is never fetched again unless ``refresh=True``.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class RawStore:
    """Immutable blobs at ``<root>/<aa>/<bb>/<sha256>``."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, digest: str) -> Path:
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"not a sha256 hex digest: {digest!r}")
        return self.root / digest[:2] / digest[2:4] / digest

    def has(self, digest: str) -> bool:
        return self.path_for(digest).is_file()

    def put(self, data: bytes) -> str:
        digest = sha256_hex(data)
        target = self.path_for(digest)
        if target.is_file():
            return digest
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            os.replace(tmp, target)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return digest

    def get(self, digest: str) -> bytes:
        data = self.path_for(digest).read_bytes()
        if sha256_hex(data) != digest:
            raise OSError(f"raw store corruption: {digest}")
        return data


class ManifestEntry(BaseModel):
    """One fetch. ``body_sha256`` is the sha256 of the request body (POST), else null."""

    model_config = ConfigDict(extra="forbid")

    url: str
    method: str
    body_sha256: str | None = None
    fetched_at: str
    status: int
    content_type: str | None = None
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size: int

    @property
    def key(self) -> tuple[str, str, str | None]:
        return (self.method.upper(), self.url, self.body_sha256)


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Manifest:
    """Append-only JSONL manifest. The latest entry for a key wins."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._index: dict[tuple[str, str, str | None], ManifestEntry] | None = None

    def entries(self) -> list[ManifestEntry]:
        if not self.path.is_file():
            return []
        out = []
        with self.path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    out.append(ManifestEntry.model_validate_json(line))
        return out

    def _idx(self) -> dict[tuple[str, str, str | None], ManifestEntry]:
        if self._index is None:
            self._index = {e.key: e for e in self.entries()}
        return self._index

    def lookup(self, method: str, url: str, body_sha256: str | None = None) -> ManifestEntry | None:
        return self._idx().get((method.upper(), url, body_sha256))

    def append(self, entry: ManifestEntry) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(entry.model_dump(), ensure_ascii=False, separators=(",", ":"))
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        self._idx()[entry.key] = entry


__all__ = ["Manifest", "ManifestEntry", "RawStore", "sha256_hex", "utc_now"]
