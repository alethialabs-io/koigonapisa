# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Cache-first fetching: manifest lookup → raw store, else polite request → store + manifest."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from murtvi.sources.http import FetchError, PoliteClient, ensure_allowed_host
from murtvi.store import Manifest, ManifestEntry, RawStore, sha256_hex, utc_now

#: Manifest file (``data/manifests/<name>.jsonl``) per source host.
SOURCE_NAMES: dict[str, str] = {
    "www.parliament.bg": "parliament",
    "parliament.bg": "parliament",
    "dv.parliament.bg": "dv",
    "www.constcourt.bg": "constcourt",
    "constcourt.bg": "constcourt",
}


class MissingRawError(FileNotFoundError):
    """The manifest lists the URL but its bytes are not in the local raw store."""


@dataclass(frozen=True)
class Fetched:
    entry: ManifestEntry
    content: bytes
    cached: bool

    @property
    def sha256(self) -> str:
        return self.entry.sha256

    @property
    def content_type(self) -> str | None:
        return self.entry.content_type


def json_body(payload: dict[str, Any]) -> bytes:
    """Canonical JSON request body, so equal payloads hash equally."""
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


class Fetcher:
    def __init__(
        self,
        store: RawStore,
        manifests_dir: Path,
        client: PoliteClient | None = None,
        *,
        refresh: bool = False,
        refetch_missing: bool = False,
    ) -> None:
        self.store = store
        self.manifests_dir = manifests_dir
        self._client = client
        self.refresh = refresh
        #: Fetch again when the manifest lists a URL whose bytes are not in the store (a CI
        #: runner has the committed manifests but no data/raw). Off by default: locally a
        #: missing byte is a broken store and must not be papered over silently. CI runners
        #: set MURTVI_REFETCH_MISSING=1, which turns it on for every fetcher.
        self.refetch_missing = refetch_missing or os.environ.get("MURTVI_REFETCH_MISSING") == "1"
        self._manifests: dict[str, Manifest] = {}

    @property
    def client(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient()
        return self._client

    def manifest_for(self, url: str) -> Manifest:
        host = ensure_allowed_host(url)
        name = SOURCE_NAMES.get(host) or host.replace(".", "-")
        if name not in self._manifests:
            self._manifests[name] = Manifest(self.manifests_dir / f"{name}.jsonl")
        return self._manifests[name]

    def fetch(
        self,
        method: str,
        url: str,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
        session: httpx.Cookies | None = None,
        fresh: bool = False,
    ) -> Fetched:
        """Cache-first fetch. With a ``session`` the request is always sent (a session
        cannot be replayed from the store) and its response is stored and pinned as usual.
        ``fresh``: send it even when stored (the page has changed since); the new response
        is pinned in place of the old."""
        ensure_allowed_host(url)
        if urlsplit(url).scheme not in ("http", "https"):
            raise ValueError(f"unsupported URL scheme: {url!r}")
        method = method.upper()
        body_sha = sha256_hex(body) if body is not None else None
        manifest = self.manifest_for(url)
        if not self.refresh and not fresh and session is None:
            hit = manifest.lookup(method, url, body_sha)
            if hit is not None and not self.store.has(hit.sha256):
                if not self.refetch_missing:
                    raise MissingRawError(
                        f"{url} is in {manifest.path.name} (sha256 {hit.sha256}) but its bytes "
                        "are not in data/raw. Restore the raw store, or pass --refresh to "
                        "fetch again."
                    )
                hit = None
            if hit is not None:
                return Fetched(hit, self.store.get(hit.sha256), cached=True)
        headers = {"Content-Type": content_type} if content_type else None
        resp = self.client.request(method, url, content=body, headers=headers, session=session)
        if resp.status_code >= 400:
            raise FetchError(f"{method} {url} → HTTP {resp.status_code}")
        data = resp.content
        digest = self.store.put(data)
        entry = ManifestEntry(
            url=url,
            method=method,
            body_sha256=body_sha,
            fetched_at=utc_now(),
            status=resp.status_code,
            content_type=resp.headers.get("content-type"),
            sha256=digest,
            size=len(data),
        )
        manifest.append(entry)
        return Fetched(entry, data, cached=False)

    def cached(self, method: str, url: str, body: bytes | None = None) -> Fetched | None:
        """The stored response for this request, or ``None``; never sends anything."""
        if self.refresh:
            return None
        body_sha = sha256_hex(body) if body is not None else None
        hit = self.manifest_for(url).lookup(method.upper(), url, body_sha)
        if hit is None or not self.store.has(hit.sha256):
            return None
        return Fetched(hit, self.store.get(hit.sha256), cached=True)

    def get(self, url: str, *, fresh: bool = False) -> Fetched:
        return self.fetch("GET", url, fresh=fresh)

    def post_json(self, url: str, payload: dict[str, Any]) -> Fetched:
        return self.fetch("POST", url, body=json_body(payload), content_type="application/json")


__all__ = ["Fetched", "Fetcher", "MissingRawError", "json_body"]
