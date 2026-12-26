# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Moving the export's as_of (docs/SCALE.md, „as_of move (runbook)“): a new day must pick up
the ДВ issues published since, and nothing promulgated after it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from murtvi import watch
from murtvi.bulk import census, issues, scan
from murtvi.bulk.__main__ import _index
from murtvi.sources import dv
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

# --------------------------------------------------------------------------- the issue list


def _list_page(rows: list[tuple[int, int, str]], total: int) -> str:
    return (
        f'<span class="mark">Намерени резултати: {total}</span>'
        '<input name="javax.faces.ViewState" id="javax.faces.ViewState" value="vs">'
        + "".join(
            f"oamSubmitForm('broi_form','x',null,[['broi_','{n}'],['idObj','{o}'],"
            f"['date_izd_','{d}'],['razdel_','1']]);"
            for n, o, d in rows
        )
    )


class _ListFetcher:
    """broeveList.faces, newest first, PAGE_SIZE issues a page; counts the pages asked."""

    def __init__(self, rows: list[tuple[int, int, str]]) -> None:
        self.rows = rows
        self.pages: list[int] = []

    def fetch(self, method: str, url: str, *, body: bytes | None = None, **_: Any) -> Any:
        form = dict(x.split("=", 1) for x in body.decode().split("&")) if body else {}
        n = int(form.get("broi_form%3AselectPage", 1))
        self.pages.append(n)
        s = issues.PAGE_SIZE
        html = _list_page(self.rows[(n - 1) * s : n * s], len(self.rows))
        return type("F", (), {"content": html.encode(), "content_type": "text/html; charset=utf-8"})


def _rows(n: int, newest: int = 12800) -> list[tuple[int, int, str]]:
    """``n`` issues, newest first, one a day back from 2026-12-31."""
    import datetime as dt

    d0 = dt.date(2026, 12, 31)
    return [(200 - i, newest - i, (d0 - dt.timedelta(days=i)).isoformat()) for i in range(n)]


def test_a_continued_crawl_reads_the_issues_published_since() -> None:
    """A crawl that continues an earlier one used to keep the earlier issue list as it was,
    so it read no issue published since: the list is read again from its newest page until a
    page holds only known issues."""
    rows = _rows(45)
    known = [issues.Issue(n, int(d[:4]), d, o) for n, o, d in rows[13:]]  # 13 new issues
    fx = _ListFetcher(rows)
    every, new = issues.update(fx, known)  # type: ignore[arg-type]
    assert [i.id_obj for i in new] == [o for _, o, _ in rows[:13]]
    assert {i.id_obj for i in every} == {o for _, o, _ in rows}
    assert fx.pages == [1, 2, 3]  # page 3 (issues 21–30) is all known: stop there
    # nothing known: the whole list
    every, new = issues.update(_ListFetcher(rows), [])  # type: ignore[arg-type]
    assert len(every) == len(new) == 45


def test_the_watcher_window_reads_the_list_back_to_its_first_day() -> None:
    rows = _rows(45)
    fx = _ListFetcher(rows)
    got = issues.recent(fx, "2026-12-18")  # type: ignore[arg-type]
    assert [i.date for i in got][-1] == "2026-12-18" and len(got) == 14
    assert fx.pages == [1, 2]


def test_the_watcher_reads_every_issue_of_its_window_not_only_the_rss() -> None:
    """бр. 113/2026 (16.12.2026, idObj 12779) was off the RSS by 18.12.2026, which showed
    бр. 114 only: the window of the issue list keeps it."""
    rss = [dv.RssItem("Народно събрание", "Закон …", 12764, None, "2026-12-18")]
    listed = [issues.Issue(114, 2026, "2026-12-18", 12764),
              issues.Issue(113, 2026, "2026-12-16", 12779),
              issues.Issue(112, 2026, "2026-12-12", 12700)]  # fmt: skip
    assert watch.to_scan(rss, listed, {12700}) == [(12779, "2026-12-16"), (12764, "2026-12-18")]
    assert watch.to_scan(rss, [], set()) == [(12764, "2026-12-18")]


# --------------------------------------------------------------------------- unpublished text

_EMPTY = '<html><body><span class="tdHead1">Закон за изменение на Закона за X</span>' \
    '<div style="width: 100%"></div></body></html>'  # fmt: skip
_TEXT = (
    '<html><body><span class="tdHead1">Закон за изменение на Закона за X</span>'
    '<div style="width: 100%"><p>ЗАКОН</p><p>за изменение на Закона за X '
    "(обн., ДВ, бр. 1 от 2020 г.)</p><p>§ 1. В чл. 5 думата „и“ се заличава.</p></div>"
    "</body></html>"
)


def _fetcher(tmp_path: Path, pages: list[str]) -> tuple[Fetcher, list[str]]:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        body = pages[min(len(sent), len(pages)) - 1]
        return httpx.Response(
            200, content=body.encode(), headers={"content-type": "text/html; charset=utf-8"}
        )

    c = PoliteClient(transport=httpx.MockTransport(handler), sleep=lambda s: None,
                     respect_robots=False)  # fmt: skip
    return Fetcher(RawStore(tmp_path / "raw"), tmp_path / "manifests", c), sent


def test_a_law_page_read_before_its_text_is_fetched_again(tmp_path: Path) -> None:
    """The ЗИД на ЗСч of бр. 113/2026 had an empty page on 16.12.2026 and its text on 18.12:
    the stored empty page is not the law; the page is fetched again until it has text."""
    assert dv.text_missing(dv.parse_material(_EMPTY))
    assert not dv.text_missing(dv.parse_material(_TEXT))
    fx, sent = _fetcher(tmp_path, [_EMPTY, _TEXT])
    try:
        dv.fetch_law_text(fx, 248403)
        raise AssertionError("an empty page is not the text")
    except dv.TextNotPublishedError:
        pass
    f, mat = dv.fetch_law_text(fx, 248403)  # stored empty: fetched again, now with text
    assert len(sent) == 2 and not f.cached and mat.lines[-1].startswith("§ 1.")
    f, _ = dv.fetch_law_text(fx, 248403)  # the text is pinned now
    assert f.cached and len(sent) == 2


def test_the_crawl_leaves_an_issue_open_while_a_law_has_no_text(
    tmp_path: Path, monkeypatch
) -> None:
    toc = dv.IssueToc([dv.TocMaterial("Народно събрание",
                                      "Закон за изменение на Закона за X", 248403, 1)])  # fmt: skip
    monkeypatch.setattr(dv, "fetch_issue_all", lambda fx, id_obj: ([], toc))
    fx, _sent = _fetcher(tmp_path, [_EMPTY, _TEXT])
    out = tmp_path / "laws.jsonl"
    issue = issues.Issue(113, 2026, "2026-12-16", 12779)
    st = scan.scan(fx, [issue], out, log=lambda *_: None)
    assert st["errors"] == 1 and list(scan.load(out)) == []
    assert "issue-done" not in out.read_text()
    st = scan.scan(fx, [issue], out, log=lambda *_: None)  # two days later: the text is up
    assert st["materials"] == 1 and [r["id_mat"] for r in scan.load(out)] == [248403]
    assert "issue-done" in out.read_text()


def test_the_watcher_alerts_on_a_law_without_its_text(tmp_path: Path, monkeypatch) -> None:
    toc = dv.IssueToc([dv.TocMaterial("Народно събрание", "Закон за изменение на Закона за X",
                                      248403, 1)])  # fmt: skip
    monkeypatch.setattr(dv, "fetch_issue_all", lambda fx, id_obj: ([], toc))
    fx, _ = _fetcher(tmp_path, [_EMPTY])
    zsch = watch.Tracked("zsch", "ЗСч", "Закона за счетоводството")
    rep = watch.scan_issue(fx, 12779, "2026-12-16", [zsch])
    assert not rep.hits and rep.unread and "not yet published" in rep.unread[0]
    assert watch.alerts([rep])
    assert not watch.alerts([watch.IssueReport(12764, "2026-12-18", 37)])


# --------------------------------------------------------------------------- the index on as_of


def _rec(id_mat: int, date: str, number: int, kind: str, *, title: str,
         lines: list[str]) -> dict[str, Any]:  # fmt: skip
    return {
        "id_mat": id_mat, "id_obj": id_mat // 10, "number": number, "year": int(date[:4]),
        "date": date, "issuer": "Народно събрание", "title": title, "kind": kind,
        "mentions": [vars(m) for m in scan.mentions(lines)], "dispositive": [],
    }  # fmt: skip


def test_the_census_on_as_of_leaves_out_later_issues(tmp_path: Path) -> None:
    """An index crawled after the export's day must not count a law promulgated after it,
    nor drop one a later law repeals: the census is of the day the references are judged on."""
    recs = [
        _rec(100, "2015-02-10", 12, "base", title="Закон за Сметната палата",
             lines=["ЗАКОН за Сметната палата"]),
        _rec(200, "2016-03-01", 20, "base", title="Закон за горите", lines=["ЗАКОН за горите"]),
        _rec(300, "2026-12-23", 115, "base", title="Закон за новите неща",
             lines=["§ 9. Законът за горите (обн., ДВ, бр. 20 от 2016 г.) се отменя."]),
    ]  # fmt: skip
    path = tmp_path / "laws.jsonl"
    done = {"kind": "issue-done", "id_obj": 1, "id_mat": -1}
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [*recs, done]))

    def titles(as_of: str | None) -> set[str]:
        got, _, _ = _index(path, as_of)
        keep, _ = census.in_force(census.build(got), html_from="2005-01-01")
        return {a.title for a in keep}

    assert titles(None) == {"Закон за Сметната палата", "Закон за новите неща"}
    assert titles("2026-12-22") == {"Закон за Сметната палата", "Закон за горите"}


def test_a_decree_that_names_a_curated_act_is_no_amendment(tmp_path: Path, monkeypatch) -> None:
    """ДВ бр. 115/2026 (22.12.2026): ПМС № 355 adopts a наредба „… съгласно изискванията на
    Закона за счетоводството“; only a law or a КС act can amend the act."""
    toc = dv.IssueToc([
        dv.TocMaterial("Министерски съвет", "Постановление № 355 от 17 декември 2026 г. за "
                       "приемане на Наредба … съгласно изискванията на Закона за счетоводството",
                       248599, 1),
        dv.TocMaterial("Конституционен съд", "Решение № 21 … на чл. 5 от Закона за "
                       "счетоводството", 248600, 2),
        dv.TocMaterial("Министерство на финансите", "Постановление № 3 за изменение и допълнение "
                       "на Правилника за прилагане на Закона за счетоводството", 248601, 3),
    ])  # fmt: skip
    monkeypatch.setattr(dv, "fetch_issue_all", lambda fx, id_obj: ([], toc))
    fx, sent = _fetcher(tmp_path, [_TEXT])
    zsch = watch.Tracked("zsch", "ЗСч", "Закона за счетоводството")
    rep = watch.scan_issue(fx, 12765, "2026-12-22", [zsch])
    # the КС decision; never the decree, nor the правилник's amendment, whose title names the
    # law only inside the правилник's name (#203: ДВ idMat=248680 amends ППЗДДС, not ЗДДС)
    assert [h.id_mat for h in rep.hits] == [248600] and not sent


def test_a_run_that_names_no_day_keeps_the_published_one(tmp_path: Path, monkeypatch) -> None:
    """The day moves once, on purpose; a later export (the watcher's ingest, heavy, a batch
    without as_of) used to take today's date and move it silently."""
    from murtvi import config

    (tmp_path / "export.json").write_text(json.dumps({"release": "x", "asOf": "2027-01-05"}))
    monkeypatch.setenv("MURTVI_DATA", str(tmp_path))
    assert config.pinned_as_of() == config.default_as_of() == "2027-01-05"
    monkeypatch.setattr(config, "repo_root", lambda: tmp_path / "none")
    (tmp_path / "export.json").unlink()
    assert config.pinned_as_of() is None and len(config.default_as_of()) == 10


def test_an_amendment_published_after_the_day_waits_for_the_move() -> None:
    """ДВ бр. 116/23.12.2026 amends the ППЗДДС (idMat=248680, #182): it is in the recipe
    before the move, marked ``published``, and an export judged on 19.12.2026 (the published
    one) leaves it out, so that export stays as it was, byte for byte."""
    from murtvi.export.build import Recipe, load_recipes, on_day

    r = Recipe("x", {"idMat": 1}, [{"idMat": 2}, {"idMat": 3, "published": "2026-12-23"}])
    assert [a["idMat"] for a in on_day(r, "2026-12-19").amendments] == [2]
    assert [a["idMat"] for a in on_day(r, "2026-12-22").amendments] == [2]
    assert on_day(r, "2026-12-23") is r and on_day(r, "2027-01-05") is r
    pp = load_recipes()["ppzdds"]
    assert any(a.get("idMat") == 248680 for a in pp.amendments)
    assert all(a.get("idMat") != 248680 for a in on_day(pp, "2026-12-19").amendments)
