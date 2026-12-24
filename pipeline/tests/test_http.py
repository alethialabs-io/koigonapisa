# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""HTTP etiquette: blocked hosts, robots, rate limit, retries. No network."""

from __future__ import annotations

import itertools

import httpx
import pytest

from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import (
    USER_AGENT,
    BlockedHostError,
    FetchError,
    PoliteClient,
    RobotsDisallowedError,
    ensure_allowed_host,
)
from murtvi.store import RawStore


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.now += s


def client(handler, clock: FakeClock | None = None, **kw) -> PoliteClient:
    clock = clock or FakeClock()
    return PoliteClient(transport=httpx.MockTransport(handler), clock=clock, sleep=clock.sleep,
                        **kw)  # fmt: skip


def ok_robots(request: httpx.Request) -> httpx.Response | None:
    if request.url.path == "/robots.txt":
        return httpx.Response(200, text="User-agent: *\nDisallow: /control/\n")
    return None


@pytest.mark.parametrize(
    "url",
    ["https://lex.bg/laws/ldoc/1", "http://www.lex.bg/", "https://LEX.BG./x", "https://a.b.lex.bg"],
)
def test_lex_bg_is_hard_blocked_before_any_request(url):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    with pytest.raises(BlockedHostError):
        ensure_allowed_host(url)
    with pytest.raises(BlockedHostError):
        client(handler).request("GET", url)
    with pytest.raises(BlockedHostError):
        Fetcher(
            RawStore(__import__("pathlib").Path("/nonexistent")),
            __import__("pathlib").Path("/nonexistent"),
            client(handler),
        ).get(url)
    assert calls == []


def test_lookalike_hosts_are_not_blocked():
    assert ensure_allowed_host("https://alex.bg/") == "alex.bg"
    assert ensure_allowed_host("https://lex.bg.example.org/") == "lex.bg.example.org"


def test_redirect_to_blocked_host_is_refused():
    def handler(request: httpx.Request) -> httpx.Response:
        if (r := ok_robots(request)) is not None:
            return r
        if request.url.host == "www.parliament.bg":
            return httpx.Response(302, headers={"Location": "https://lex.bg/laws"})
        return httpx.Response(200, text="consolidated")

    with pytest.raises(BlockedHostError):
        client(handler, respect_robots=False).request("GET", "https://www.parliament.bg/x")


def test_user_agent_and_robots_disallow():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["User-Agent"])
        return ok_robots(request) or httpx.Response(200, text="ok")

    c = client(handler)
    assert c.request("GET", "https://www.constcourt.bg/bg/act-1").text == "ok"
    with pytest.raises(RobotsDisallowedError):
        c.request("GET", "https://www.constcourt.bg/control/panel")
    assert set(seen) == {USER_AGENT}
    assert "koigonapisa" in USER_AGENT and "github.com/alethialabs-io" in USER_AGENT


def test_robots_404_allows_and_5xx_disallows():
    def h404(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text="ok")

    assert client(h404).request("GET", "https://dv.parliament.bg/DVWeb/x").status_code == 200

    def h503(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(RobotsDisallowedError):
        client(h503, max_retries=0).request("GET", "https://dv.parliament.bg/DVWeb/x")


def test_rate_limit_is_per_host_at_most_half_a_request_per_second():
    clock = FakeClock()
    stamps: dict[str, list[float]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        stamps.setdefault(request.url.host, []).append(clock.now)
        return ok_robots(request) or httpx.Response(200)

    c = client(handler, clock)
    for _ in range(3):
        c.request("GET", "https://dv.parliament.bg/a")
        c.request("GET", "https://www.constcourt.bg/b")
    for host_stamps in stamps.values():
        gaps = [b - a for a, b in itertools.pairwise(host_stamps)]
        assert gaps and min(gaps) >= 2.0
    # Interleaving two hosts does not double the wait.
    assert max(clock.sleeps) <= 2.0


def test_retries_with_backoff_then_success():
    clock = FakeClock()
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise httpx.ConnectError("refused")
        if attempts["n"] == 2:
            return httpx.Response(503)
        if attempts["n"] == 3:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, text="ok")

    c = client(handler, clock, backoff=2.0)
    assert c.request("GET", "https://dv.parliament.bg/x").text == "ok"
    assert attempts["n"] == 4
    assert 7.0 in clock.sleeps and 2.0 in clock.sleeps and 4.0 in clock.sleeps


def test_retries_exhausted_raise():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        raise httpx.ConnectError("refused")

    with pytest.raises(FetchError):
        client(handler, max_retries=2).request("GET", "https://dv.parliament.bg/x")
