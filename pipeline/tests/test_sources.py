# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Parsers of official responses, on real fixtures (see fixtures/SOURCES.jsonl)."""

from __future__ import annotations

import hashlib
import json

from murtvi.sources import constcourt, dv, parliament

from .conftest import FIXTURES, fixture_bytes, material


def test_fixture_provenance_matches_bytes():
    for line in (FIXTURES / "SOURCES.jsonl").read_text().splitlines():
        row = json.loads(line)
        digest = hashlib.sha256(fixture_bytes(row["file"])).hexdigest()
        assert digest == row["sha256"]
        if not row["excerpt"]:
            assert digest == row["source_sha256"], row["file"]


# --------------------------------------------------------------------------- parliament


def test_parliament_assemblies():
    items = parliament.parse_assemblies(fixture_bytes("parliament/fn-assembly-bg.json"))
    assert items[0].id == 62 and items[0].name == "ПЕТДЕСЕТ И ВТОРО НАРОДНО СЪБРАНИЕ"


def test_parliament_acts_list_has_no_dv_id():
    acts = parliament.parse_acts(fixture_bytes("parliament/fn-acts-current.json"))
    assert len(acts) == 60
    gpk = next(a for a in acts if a.id == 167503)
    assert gpk.title == "Закон за изменение и допълнение на Гражданския процесуален кодекс"
    assert (gpk.dv_number, gpk.dv_year) == (92, 2026)
    assert "L_Act_dv_ID" not in json.loads(fixture_bytes("parliament/fn-acts-current.json"))[0]


def test_parliament_act_detail_join_key():
    act = parliament.parse_act(fixture_bytes("parliament/act-167564.json"))
    assert act.dv_id == 12719  # = ДВ idObj
    assert (act.dv_number, act.dv_year) == (90, 2026)
    assert act.bill_title and act.bill_title.startswith("Законопроект")
    assert act.final_body and "<!--[if gte mso 9]>" in act.final_body


def test_acts_request_body():
    assert parliament.acts_request_body() == {}
    assert parliament.acts_request_body(51) == {"A_ns_id": {"id": 51}, "search": 1}


# --------------------------------------------------------------------------- ДВ


def test_charset_detection():
    assert dv.detect_charset(b"x", "text/html;charset=UTF-8") == "utf-8"
    assert dv.detect_charset(b'<meta charset="windows-1251">', None) == "windows-1251"
    assert dv.detect_charset("Закон".encode("cp1251"), None) == "windows-1251"
    assert dv.detect_charset("Закон".encode(), None) == "utf-8"
    assert dv.decode_html("Закон".encode("cp1251"), "text/html; charset=utf-8") == "Закон"


def test_issue_toc():
    toc = dv.parse_issue_toc(fixture_bytes("dv/materiali-idObj-12700.html").decode())
    assert toc.result_count == 9 == len(toc.materials)
    gpk = toc.materials[1]
    assert gpk.issuer == "Народно събрание"
    assert gpk.title == "Закон за изменение и допълнение на Гражданския процесуален кодекс"
    assert (gpk.id_mat, gpk.page) == (246208, 2)
    ks = toc.materials[4]
    assert ks.issuer == "Конституционен съд" and ks.title.startswith("Решение № 14 от 29 септември")
    # The TOC's own header is wrong (same for every idObj): issue 92 is not "брой 46".
    assert toc.header_unreliable is not None and "46" in toc.header_unreliable


def test_material_header_and_lines():
    mat = material("dv/material-246208.html")
    assert mat.title == "Закон за изменение и допълнение на Гражданския процесуален кодекс"
    assert (mat.issue_number, mat.issue_date, mat.page) == (92, "2026-10-06", 2)
    assert mat.section == "Официален раздел / НАРОДНО СЪБРАНИЕ"
    assert mat.lines[0] == "УКАЗ № 314"
    assert "ЗАКОН" in mat.lines and "§ 2. В чл. 391 се създава ал. 6:" in mat.lines
    # Latin "o" in "oбн." is normalized to Cyrillic.
    assert any(line.startswith("(обн., ДВ, бр. 59 от 2007 г.;") for line in mat.lines)
    assert all("\xa0" not in ln and "\xad" not in ln for ln in mat.lines)


def test_rss():
    raw = fixture_bytes("dv/rss_newspaper.xml")
    assert dv.parse_rss_channel_title(raw) == "Държавен вестник - Официален раздел"
    items = dv.parse_rss(raw)
    assert items[0].title.startswith("Закон за изменение и допълнение на Закона за данъците")
    assert items[0].id_obj == 12761 and items[0].pub_date == "2026-12-08"


# --------------------------------------------------------------------------- КС


def test_constcourt_index_excerpt():
    entries = constcourt.parse_search_acts(
        fixture_bytes("constcourt/search-acts.excerpt.html").decode()
    )
    assert len(entries) == 16
    first = entries[0]
    assert (first.act_id, first.act_type, first.number, first.date) == (
        10477, "определение по допустимост", None, "2026-12-10",
    )  # fmt: skip
    assert (first.case_number, first.case_year, first.case_id) == (20, 2026, 733)
    assert (first.judge_role, first.judge) == ("докладчик", "Галина Тонева")
    rulings = [e for e in entries if e.dispositive]
    assert len(rulings) == 7
    r21 = next(e for e in entries if e.act_id == 10473)
    assert r21.number == 21 and r21.act_type == "решение"
    assert r21.dispositive is not None and r21.dispositive.startswith(
        "ОБЯВЯВА за противоконституционна разпоредбата на чл. 113а от Закона за здравето"
    )
    file_only = [e for e in entries if e.act_id is None]
    assert len(file_only) == 1 and "/bg/dl-" in file_only[0].url


def test_constcourt_act_page_excerpt():
    act = constcourt.parse_act_page(fixture_bytes("constcourt/act-10473.excerpt.html").decode())
    assert (act.act_type, act.number, act.date) == ("решение", 21, "2026-12-08")
    assert (act.case_number, act.case_year, act.case_id) == (17, 2026, 730)
    assert act.pdf_url and "/bg/dl-" in act.pdf_url
    assert act.dispositive == (
        "ОБЯВЯВА за противоконституционна разпоредбата на чл. 113а от Закона за здравето "
        "(обн. ДВ, бр. 70 от 2004 г., посл. доп. бр. 68 от 2026 г.)."
    )


def test_dv_keeps_a_superscript_on_bare_digits() -> None:
    from lxml import html as lhtml

    from murtvi.sources.dv import material_lines

    body = lhtml.fromstring(
        "<div><p>по чл. 143<sup>11</sup>, ал. 1 и чл. 143я<sup>8</sup></p></div>"
    )
    assert material_lines(body) == ["по чл. 143¹¹, ал. 1 и чл. 143я8"]
