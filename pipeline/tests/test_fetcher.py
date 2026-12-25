# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import json

import httpx
import pytest

from murtvi.sources.fetcher import Fetcher, MissingRawError, json_body
from murtvi.sources.http import FetchError, PoliteClient
from murtvi.store import RawStore, sha256_hex


def make(tmp_path, handler, refresh=False):
    c = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda s: None,
                     respect_robots=False)  # fmt: skip
    return Fetcher(RawStore(tmp_path / "raw"), tmp_path / "manifests", c, refresh=refresh)


def test_fetch_once_then_cached(tmp_path):
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, content=b"<p>x</p>", headers={"content-type": "text/html"})

    f = make(tmp_path, handler)
    a = f.get("https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=1")
    b = make(tmp_path, handler).get("https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=1")
    assert not a.cached and b.cached and a.sha256 == b.sha256 == sha256_hex(b"<p>x</p>")
    assert len(calls) == 1
    line = json.loads((tmp_path / "manifests" / "dv.jsonl").read_text().splitlines()[0])
    assert set(line) == {"url", "method", "body_sha256", "fetched_at", "status",
                         "content_type", "sha256", "size"}  # fmt: skip
    assert line["size"] == 8 and line["content_type"] == "text/html"
    make(tmp_path, handler, refresh=True).get(
        "https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=1"
    )
    assert len(calls) == 2


def test_post_body_is_part_of_the_key(tmp_path):
    bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content)
        assert request.headers["content-type"] == "application/json"
        return httpx.Response(200, json=[])

    f = make(tmp_path, handler)
    url = "https://www.parliament.bg/api/v1/fn-acts/1"
    f.post_json(url, {})
    f.post_json(url, {"search": 1, "A_ns_id": {"id": 51}})
    f.post_json(url, {"A_ns_id": {"id": 51}, "search": 1})  # same canonical body → cached
    assert bodies == [b"{}", b'{"A_ns_id":{"id":51},"search":1}']
    entry = f.manifest_for(url).lookup("POST", url, sha256_hex(json_body({})))
    assert entry is not None


def test_missing_raw_bytes_never_trigger_a_silent_refetch(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x")

    url = "https://www.constcourt.bg/bg/act-1"
    f = make(tmp_path, handler)
    digest = f.get(url).sha256
    f.store.path_for(digest).unlink()
    with pytest.raises(MissingRawError):
        make(tmp_path, handler).get(url)


def test_refetch_missing_fetches_what_the_store_lacks(tmp_path):
    """A CI runner has the committed manifests but no raw store: refetch_missing fetches again."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(200, content=b"x")

    url = "https://dv.parliament.bg/DVWeb/materiali.faces?idObj=1"
    f = make(tmp_path, handler)
    digest = f.get(url).sha256
    f.store.path_for(digest).unlink()
    g = make(tmp_path, handler)
    g.refetch_missing = True
    got = g.get(url)
    assert not got.cached and got.content == b"x" and len(calls) == 2
    assert g.get(url).cached  # the bytes are back; no third request
    assert len(calls) == 2


def test_http_errors_are_not_recorded(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    f = make(tmp_path, handler)
    with pytest.raises(FetchError):
        f.get("https://www.constcourt.bg/bg/act-999999")
    assert not (tmp_path / "manifests" / "constcourt.jsonl").exists()


def test_refetch_missing_from_the_environment(tmp_path, monkeypatch):
    """export builds its own Fetcher: the CI switch must reach every fetcher."""
    monkeypatch.setenv("MURTVI_REFETCH_MISSING", "1")
    assert make(tmp_path, lambda r: httpx.Response(200)).refetch_missing
    monkeypatch.delenv("MURTVI_REFETCH_MISSING")
    assert not make(tmp_path, lambda r: httpx.Response(200)).refetch_missing
