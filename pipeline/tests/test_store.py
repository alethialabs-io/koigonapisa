# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import pytest

from murtvi.store import Manifest, ManifestEntry, RawStore, sha256_hex, utc_now


def test_raw_store_is_content_addressed(tmp_path):
    store = RawStore(tmp_path)
    digest = store.put(b"hello")
    assert digest == sha256_hex(b"hello")
    assert store.path_for(digest) == tmp_path / digest[:2] / digest[2:4] / digest
    assert store.get(digest) == b"hello"
    assert store.put(b"hello") == digest  # idempotent
    with pytest.raises(ValueError):
        store.path_for("../etc/passwd")


def test_raw_store_detects_corruption(tmp_path):
    store = RawStore(tmp_path)
    digest = store.put(b"abc")
    store.path_for(digest).write_bytes(b"abd")
    with pytest.raises(OSError, match="corruption"):
        store.get(digest)


def entry(url: str, body: str | None = None, sha: str = "a" * 64) -> ManifestEntry:
    return ManifestEntry(url=url, method="post" if body else "GET", body_sha256=body,
                         fetched_at=utc_now(), status=200, content_type="text/html",
                         sha256=sha, size=1)  # fmt: skip


def test_manifest_append_and_lookup(tmp_path):
    path = tmp_path / "m.jsonl"
    m = Manifest(path)
    assert m.lookup("GET", "https://x/") is None
    m.append(entry("https://x/"))
    m.append(entry("https://x/", body="b" * 64, sha="c" * 64))
    m.append(entry("https://x/", sha="d" * 64))  # newer entry wins
    fresh = Manifest(path)
    assert fresh.lookup("GET", "https://x/").sha256 == "d" * 64  # type: ignore[union-attr]
    assert fresh.lookup("POST", "https://x/", "b" * 64).sha256 == "c" * 64  # type: ignore[union-attr]
    assert len(path.read_text().splitlines()) == 3
