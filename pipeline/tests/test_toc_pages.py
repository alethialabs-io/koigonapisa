# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""An issue's contents on every page, not only the first 30 materials (#121)."""

from __future__ import annotations

import httpx

from murtvi.sources import dv
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

VS = "UgA0rxC2FqHX"


def page(ids: range, total: int) -> bytes:
    rows = "".join(
        f"<tr><td><strong>Народно събрание</strong><br>Закон № {i}<br>"
        f'<a href="showMaterialDV.jsp?idMat={i}">стр. 1</a></td></tr>'
        for i in ids
    )
    return (
        '<html><body><span class="mark">Намерени резултати: '
        f'{total}</span><form id="material_form"><table id="material_form:dataTable1"><tbody>'
        f"{rows}</tbody></table>"
        f'<input type="hidden" name="javax.faces.ViewState" id="javax.faces.ViewState" '
        f'value="{VS}"></form></body></html>'
    ).encode()


def make(tmp_path, calls: list[str]) -> Fetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        html = {"content-type": "text/html;charset=UTF-8"}
        if request.method == "GET":
            return httpx.Response(200, content=page(range(1, 31), 32), headers={
                **html, "set-cookie": "JSESSIONID=abc; Path=/DVWeb"})  # fmt: skip
        # the next page exists only in the session of the GET that served page 1
        assert "JSESSIONID=abc" in request.headers.get("cookie", "")
        assert b"material_form%3AchP" in request.content and VS.encode() in request.content
        assert b"selectPage=2" in request.content and request.url.params["idObj"] == "7"
        return httpx.Response(200, content=page(range(31, 33), 32), headers=html)

    c = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda s: None,
                     respect_robots=False)  # fmt: skip
    return Fetcher(RawStore(tmp_path / "raw"), tmp_path / "manifests", c)


def test_every_page_then_from_the_store(tmp_path) -> None:
    calls: list[str] = []
    pages, toc = dv.fetch_issue_all(make(tmp_path, calls), 7)
    assert [m.id_mat for m in toc.materials] == list(range(1, 33))
    # page 1 from a plain GET, then page 1 again in a session and page 2 posted in it
    assert calls == ["GET", "GET", "POST"] and len(pages) == 2
    calls.clear()
    pages, toc = dv.fetch_issue_all(make(tmp_path, calls), 7)
    assert len(toc.materials) == 32 and calls == [] and all(p.cached for p in pages)


def test_one_page_is_one_request(tmp_path) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return httpx.Response(
            200, content=page(range(1, 4), 3), headers={"content-type": "text/html"}
        )

    c = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda s: None,
                     respect_robots=False)  # fmt: skip
    _, toc = dv.fetch_issue_all(Fetcher(RawStore(tmp_path / "raw"), tmp_path / "m", c), 8)
    assert len(toc.materials) == 3 and calls == ["GET"]


def test_find_issue_in_the_issue_search(tmp_path) -> None:
    # parliament.bg lists no law of бр. 37/2004: the ДВ issue search ("Брой", a year's
    # dates) gives its idObj, in the session of the GET that served the form
    form = (
        '<html><body><form id="broi_form"><input type="hidden" name="javax.faces.ViewState" '
        f'id="javax.faces.ViewState" value="{VS}"></form></body></html>'
    ).encode()
    rows = (
        b"<a onclick=\"return oamSubmitForm('broi_form','broi_form:dataTable1:0:_idJsp101',null,"
        b"[['broi_','37'],['idObj','1542'],['date_izd_','2004-05-04'],['razdel_','1']]);\">"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        html = {"content-type": "text/html;charset=UTF-8"}
        if request.method == "GET":
            return httpx.Response(200, content=form, headers={
                **html, "set-cookie": "JSESSIONID=abc; Path=/DVWeb"})  # fmt: skip
        assert "JSESSIONID=abc" in request.headers.get("cookie", "")
        assert b"broi_form%3A_idJsp67=37" in request.content
        assert b"from_date=1.01.20" in request.content and VS.encode() in request.content
        return httpx.Response(200, content=b"<html>" + rows + b"</html>", headers=html)

    c = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda s: None,
                     respect_robots=False)  # fmt: skip
    f = Fetcher(RawStore(tmp_path / "raw"), tmp_path / "manifests", c)
    assert dv.find_issue(f, 37, 2004) == (1542, "2004-05-04")
    assert dv.find_issue(f, 37, 2005) is None
