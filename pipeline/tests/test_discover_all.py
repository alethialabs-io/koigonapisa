# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""discover takes every law of a ДВ issue that amends the act (#120)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from murtvi.sources import discover, dv


def test_every_law_of_the_issue_that_names_the_act(monkeypatch: pytest.MonkeyPatch) -> None:
    # ДВ бр. 60/2012: the ЗИД на ЗДвП (found by locate) and the ЗИД на Закона за горите,
    # whose § 83 amends ЗДвП's ПЗР § 12а
    issue = discover.NoteIssue(60, 2012)
    first = discover.Located(issue, parliament=14004, title="ЗИД на ЗДвП", id_obj=3041,
                             id_mat=67008)  # fmt: skip
    monkeypatch.setattr(discover, "locate", lambda *a, **k: first)
    toc = dv.IssueToc(materials=[
        dv.TocMaterial("Народно събрание", "Закон за изменение и допълнение на Закона за "
                       "движението по пътищата", 67008, 1),
        dv.TocMaterial("Народно събрание", "Закон за изменение и допълнение на Закона за "
                       "горите", 67006, 9),
        dv.TocMaterial("Народно събрание", "Закон за ратифициране на Споразумението", 67007, 20),
        dv.TocMaterial("Министерски съвет", "Постановление № 1", 67009, 30),
    ])  # fmt: skip
    bodies = {
        67006: ["§ 83. В Закона за движението по пътищата (обн., ДВ, бр. 20 от 1999 г.; …) § 12а "
                "… се изменя така:"],
    }  # fmt: skip

    def material(_: Any, id_mat: int) -> tuple[None, Any]:
        return None, SimpleNamespace(issue_number=60, issue_date="2012-08-07",
                                     lines=bodies.get(id_mat, ["друго"]))  # fmt: skip

    monkeypatch.setattr(dv, "fetch_issue_all", lambda *a: (None, toc))
    monkeypatch.setattr(dv, "fetch_material", material)
    got = discover.locate_all(None, issue, {}, genitive="Закона за движението по пътищата")  # type: ignore[arg-type]
    assert [x.id_mat for x in got] == [67008, 67006]


def test_a_code_is_read_like_a_law() -> None:
    # ДВ бр. 30/2006 and бр. 105/2005 amend ЗППЦК by the АПК and the ДОПК, codes
    from murtvi.sources.discover import _is_law_title

    assert _is_law_title("Административнопроцесуален кодекс")
    assert _is_law_title("Данъчно-осигурителен процесуален кодекс")
    assert _is_law_title("Закон за изменение и допълнение на Закона за кредитните институции")
    assert not _is_law_title("Закон за ратифициране на Спогодбата между Република България и …")
    assert not _is_law_title("Постановление № 12 на Министерския съвет")
