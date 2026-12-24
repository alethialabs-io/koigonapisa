# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Every issue of Държавен вестник, from its own list (``broeveList.faces``).

Observed 2026-12-15: the list shows 10 issues a page, newest first, 4,175 issues in 418
pages. Each row carries the issue number, the date and the ``idObj`` of its contents
(``materiali.faces?idObj=``) in the ``oamSubmitForm`` call of the "Съдържание" link. The
pages after the first are JSF postbacks (``broi_form:chP``) in the session of the GET that
served page 1, like the pages of an issue's contents (:func:`murtvi.sources.dv.fetch_issue_all`).

The list changes with every new issue, so it is always read afresh, in one session. A crawl
that continues an earlier one reads it again from page 1 until a page holds only issues it
already knows (:func:`update`): the issues published since are added, the rest kept.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlencode

import httpx

from murtvi.sources import dv
from murtvi.sources.fetcher import Fetcher

LIST_URL = f"{dv.BASE}/broeveList.faces"
PAGE_SIZE = 10

_ROW_RE = re.compile(
    r"\[\['broi_','(?P<n>\d+)'\],\['idObj','(?P<obj>\d+)'\],"
    r"\['date_izd_','(?P<date>\d{4}-\d{2}-\d{2})'\],\['razdel_','(?P<sec>\d+)'\]\]"
)
_TOTAL_RE = re.compile(r"Намерени резултати:\s*(\d+)")
_VIEWSTATE_RE = re.compile(
    r'name="javax\.faces\.ViewState" id="javax\.faces\.ViewState" value="([^"]*)"'
)


@dataclass(frozen=True)
class Issue:
    number: int
    year: int
    date: str
    id_obj: int
    #: "1" is the official section; the list links only to it
    section: str = "1"


def parse_list(html: str) -> tuple[list[Issue], int | None]:
    """The issues on one page of the list, and the list's total."""
    out = [
        Issue(int(m["n"]), int(m["date"][:4]), m["date"], int(m["obj"]), m["sec"])
        for m in _ROW_RE.finditer(html)
    ]
    t = _TOTAL_RE.search(html)
    return out, int(t.group(1)) if t else None


def page_body(page1: str, number: int) -> bytes:
    vs = _VIEWSTATE_RE.findall(page1)
    if not vs:
        raise ValueError("broeveList: page 1 has no ViewState")
    return urlencode(
        {
            "active_tab": "2",
            "broi_form:not_first": "1",
            "broi_form:_idJsp61": "",
            "broi_form:_idJsp67": "",
            "broi_form:_idJsp69": "",
            "broi_form:from_date": "",
            "broi_form:to_date": "",
            "broi_form:period_": "",
            "broi_form:selectPageTop": str(number),
            "broi_form:selectPage": str(number),
            "broi_form_SUBMIT": "1",
            "broi_form:_link_hidden_": "",
            "broi_form:_idcl": "broi_form:chP",
            "javax.faces.ViewState": vs[-1],
        }
    ).encode()


def crawl(fetcher: Fetcher, *, max_pages: int | None = None) -> Iterator[Issue]:
    """Every issue on the list, page by page. A page that comes back without issues (the
    session expired: observed at page 22 on 2026-12-15) is asked again in a new session."""

    def start() -> tuple[httpx.Cookies, str]:
        session = httpx.Cookies()
        first = fetcher.fetch("GET", LIST_URL, session=session)
        return session, dv.decode_html(first.content, first.content_type)

    session, html1 = start()
    issues, total = parse_list(html1)
    yield from issues
    pages = -(-(total or 0) // PAGE_SIZE)
    if max_pages is not None:
        pages = min(pages, max_pages)
    for number in range(2, pages + 1):
        for attempt in range(4):
            got = fetcher.fetch(
                "POST", LIST_URL, body=page_body(html1, number), session=session,
                content_type="application/x-www-form-urlencoded",
            )  # fmt: skip
            found, _ = parse_list(dv.decode_html(got.content, got.content_type))
            if found:
                break
            if attempt == 3:
                raise ValueError(f"broeveList page {number}: no issues after 4 sessions")
            session, html1 = start()
        yield from found


def update(
    fetcher: Fetcher, known: list[Issue], *, max_pages: int | None = None
) -> tuple[list[Issue], list[Issue]]:
    """(every issue, the ones not in ``known``): the list read from its newest page until a
    page whose issues are all known. With nothing known, the whole list."""
    before = {i.id_obj for i in known}
    ids = set(before)
    new: list[Issue] = []
    page: list[Issue] = []
    for i in crawl(fetcher, max_pages=max_pages):
        page.append(i)
        if i.id_obj not in ids:
            new.append(i)
            ids.add(i.id_obj)
        if len(page) == PAGE_SIZE:
            if before and all(x.id_obj in before for x in page):
                break
            page = []
    return [*known, *new], new


def recent(fetcher: Fetcher, since: str) -> list[Issue]:
    """The issues dated ``since`` (ISO) or later, newest first: the list's first pages."""
    out: list[Issue] = []
    for i in crawl(fetcher):
        if i.date < since:
            break
        out.append(i)
    return out


def write(issues: list[Issue], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[int] = set()
    with path.open("w", encoding="utf-8") as f:
        for i in sorted(issues, key=lambda i: (i.date, i.number)):
            if i.id_obj in seen:
                continue
            seen.add(i.id_obj)
            f.write(json.dumps(asdict(i), ensure_ascii=False) + "\n")


def load(path: Path) -> list[Issue]:
    return [Issue(**json.loads(x)) for x in path.read_text(encoding="utf-8").splitlines() if x]


__all__ = [
    "LIST_URL",
    "Issue",
    "crawl",
    "load",
    "page_body",
    "parse_list",
    "recent",
    "update",
    "write",
]
