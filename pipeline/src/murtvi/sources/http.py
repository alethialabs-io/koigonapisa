# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Polite HTTP client for official sources.

Etiquette, enforced here rather than by convention:

* a fixed, generic User-Agent naming the project (:data:`USER_AGENT`);
* at most one request per host every ``min_interval`` seconds (default 2 s,
  i.e. ≤ 0.5 req/s), including robots.txt and retries; ``MURTVI_MIN_INTERVAL`` raises the
  default (runners of one sharded job share the budget: docs/SCALE.md);
* robots.txt is fetched once per host and honored (404 → no restrictions,
  unreachable/5xx → everything disallowed, per RFC 9309);
* bounded retries with exponential backoff on connection errors, 429 and 5xx,
  honoring a numeric ``Retry-After``;
* hosts in :data:`BLOCKED_HOSTS` (lex.bg and every subdomain) are refused before
  any socket is opened. Commercial consolidations are never ingested.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "koigonapisa/0.1 (+https://github.com/alethialabs-io/koigonapisa)"
ROBOTS_AGENT = "koigonapisa"

#: Never contacted, under any flag. See docs/RESEARCH.md §4 (robots + database right).
BLOCKED_HOSTS: tuple[str, ...] = ("lex.bg",)


class BlockedHostError(RuntimeError):
    """Raised for any URL on a blocked host (lex.bg)."""


class RobotsDisallowedError(RuntimeError):
    """Raised when robots.txt disallows the URL for our agent."""


class FetchError(RuntimeError):
    """Raised when a request still fails after all retries."""


def ensure_allowed_host(url: str) -> str:
    """Return the lowercased host, or raise :class:`BlockedHostError`."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError(f"URL has no host: {url!r}")
    for blocked in BLOCKED_HOSTS:
        if host == blocked or host.endswith("." + blocked):
            raise BlockedHostError(f"refusing to contact {host}: blocked source ({blocked})")
    return host


class PoliteClient:
    def __init__(
        self,
        *,
        min_interval: float | None = None,
        max_retries: int = 4,
        backoff: float = 2.0,
        timeout: float = 90.0,
        respect_robots: bool = True,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        floor = float(os.environ.get("MURTVI_MIN_INTERVAL") or 0)
        self.min_interval = max(floor, 2.0 if min_interval is None else min_interval)
        self.max_retries = max_retries
        self.backoff = backoff
        self.respect_robots = respect_robots
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}
        self.requests_sent = 0
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "bg,en;q=0.5"},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- rate limiting -------------------------------------------------------------

    def _wait_turn(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            delay = last + self.min_interval - self._clock()
            if delay > 0:
                self._sleep(delay)
        self._last[host] = self._clock()

    def _send(
        self, host: str, request: httpx.Request, *, follow_redirects: bool = True
    ) -> httpx.Response:
        """One rate-limited send with retries. Redirect targets are re-checked."""
        attempt = 0
        while True:
            self._wait_turn(host)
            self.requests_sent += 1
            try:
                response = self._http.send(request, follow_redirects=follow_redirects)
            except httpx.TransportError as exc:
                if attempt >= self.max_retries:
                    raise FetchError(f"{request.method} {request.url}: {exc}") from exc
                self._sleep(self.backoff * 2**attempt)
                attempt += 1
                continue
            for hop in [*response.history, response]:
                ensure_allowed_host(str(hop.url))
            if response.status_code == 429 or response.status_code >= 500:
                if attempt >= self.max_retries:
                    return response
                retry_after = response.headers.get("Retry-After", "")
                delay = float(retry_after) if retry_after.isdigit() else self.backoff * 2**attempt
                self._sleep(delay)
                attempt += 1
                continue
            return response

    # -- robots ---------------------------------------------------------------------

    def _robots_for(self, url: str, host: str) -> RobotFileParser:
        if host in self._robots:
            return self._robots[host]
        parts = urlsplit(url)
        robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        parser = RobotFileParser(robots_url)
        try:
            resp = self._send(host, self._http.build_request("GET", robots_url))
        except FetchError:
            parser.parse(["User-agent: *", "Disallow: /"])
        else:
            if resp.status_code >= 500:
                parser.parse(["User-agent: *", "Disallow: /"])
            elif resp.status_code >= 400:
                parser.parse([])
            else:
                parser.parse(resp.text.splitlines())
        self._robots[host] = parser
        return parser

    def allowed_by_robots(self, url: str) -> bool:
        host = ensure_allowed_host(url)
        return self._robots_for(url, host).can_fetch(ROBOTS_AGENT, url)

    # -- public ---------------------------------------------------------------------

    def request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        session: httpx.Cookies | None = None,
        follow_redirects: bool = True,
    ) -> httpx.Response:
        host = ensure_allowed_host(url)
        if self.respect_robots and not self._robots_for(url, host).can_fetch(ROBOTS_AGENT, url):
            raise RobotsDisallowedError(f"robots.txt disallows {url}")
        # Stateless on purpose: the ДВ TOC (a JSF page) keeps the *first* idObj of a
        # session and serves that issue's materials for every later idObj (observed
        # 2026-12-10). Cookies are merged into the request when it is built, so the jar is
        # emptied before that. The one exception is an explicit ``session``: the pages of a
        # ДВ table of contents after the first are JSF postbacks that need the session of
        # the GET that served page 1 (:func:`murtvi.sources.dv.fetch_issue_all`). Its cookies
        # are sent with the request and updated from the response, and live only in it.
        self._http.cookies.clear()
        request = self._http.build_request(
            method, url, content=content, headers=headers, cookies=session
        )
        response = self._send(host, request, follow_redirects=follow_redirects)
        if session is not None:
            session.extract_cookies(response)
        self._http.cookies.clear()
        return response


__all__ = [
    "BLOCKED_HOSTS",
    "USER_AGENT",
    "BlockedHostError",
    "FetchError",
    "PoliteClient",
    "RobotsDisallowedError",
    "ensure_allowed_host",
]
