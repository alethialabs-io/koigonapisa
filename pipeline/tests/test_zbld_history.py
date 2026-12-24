# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""ЗБЛД's history-note issues left unresolved (coordinator's report, 18.12.2026): a § whose
mention reads as a citation, and a КС ruling in the older formula."""

from __future__ import annotations

from typing import Any

from murtvi.bulk import census, recipes, scan
from murtvi.parse.ks import ks_ops


def _rec(id_mat: int, date: str, number: int, title: str, lines: list[str]) -> dict[str, Any]:
    return {
        "id_mat": id_mat, "id_obj": id_mat // 10, "number": number, "year": int(date[:4]),
        "date": date, "issuer": "Народно събрание", "title": title, "kind": "zid",
        "mentions": [vars(m) for m in scan.mentions(lines)], "dispositive": [],
    }  # fmt: skip


_NAME = "Закона за българските документи за самоличност"


def test_the_one_act_of_a_history_issue_that_names_the_law() -> None:
    """ДВ бр. 82/2006, the ЗИД of a code: „§ 12. В § 21 от преходните и заключителните
    разпоредби на Закона за българските документи за самоличност (обн., …) думите … се
    заменят …“ — „на“ before the name left it a citation, the issue unresolved. When two acts
    of the issue only cite it, neither is taken."""
    recs = [
        _rec(10, "2005-03-01", 20, f"Закон за изменение на {_NAME}",
             ["ЗАКОН", f"за изменение на {_NAME}", "(обн., ДВ, бр. 93 от 1998 г.)",
              "§ 1. Член 3 се отменя."]),
        _rec(20, "2006-10-10", 82, "Закон за изменение и допълнение на Кодекса",
             ["ЗАКОН", "за изменение и допълнение на Кодекса",
              f"§ 12. В § 21 от преходните и заключителните разпоредби на {_NAME} (обн., ДВ, "
              "бр. 93 от 1998 г.) думите „Дирекцията“ се заменят с „Главната дирекция“."]),
        _rec(30, "2007-01-05", 3, f"Закон за изменение на {_NAME}",
             ["ЗАКОН", f"за изменение на {_NAME}", "(обн., ДВ, бр. 93 от 1998 г.; изм., бр. 20 "
              "от 2005 г., бр. 82 от 2006 г. и бр. 70 от 2006 г.)", "§ 1. Член 4 се отменя."]),
        *(_rec(40 + k, "2006-09-01", 70, f"Закон {k}",
               [f"§ 3. Документите по {_NAME} (обн., ДВ, бр. 93 от 1998 г.) се представят."])
          for k in range(2)),
    ]  # fmt: skip
    # without the census facts, which make this title a former one of the ЗБЛД
    key = "закон за българските документи за самоличност"
    a = next(x for x in census.build(recs, facts={}) if x.key == key)
    assert {(82, 2006), (70, 2006)} <= a.note_issues
    g = recipes.generate(a, {r["id_mat"]: r for r in recs}, [], through="2026-12-15")
    assert [e["idMat"] for e in g.amendments] == [10, 20, 30]
    assert g.unresolved == [(70, 2006)]


def test_a_ruling_in_the_older_formula() -> None:
    """КС Решение № 2/2011 (ДВ бр. 32/2011): „Установява противоконституционност на чл. 75,
    т. 5 и 6 от Закона за българските лични документи (обн., …).“ was not read as voiding."""
    line = ("Установява противоконституционност на чл. 75, т. 5 и 6 от Закона за българските "
            "лични документи (обн., ДВ, бр. 93 от 1998 г.; изм., бр. 23 от 2011 г.).")  # fmt: skip
    a = census.Act(key="закон за българските лични документи", base=(93, 1998))
    a.names.add("Закона за българските лични документи")
    assert recipes.voids([line, "Председател: Евгени Танчев"], a)
    ruling = ["Р Е Ш И :", line, "Решението е подписано с особено мнение от съдиите.",
              "Председател: Евгени Танчев"]  # fmt: skip
    (op,) = ks_ops(ruling, ["Закона за българските лични документи"])
    assert op.kind == "repeal" and op.note == "ks-voided"
    assert [(t[0].n, t[1].n) for t in op.targets] == [(75, 5), (75, 6)]


def test_a_zones_section_named_with_na_is_an_amendment() -> None:
    """The same § read afresh: its role is „amend“ (a crawl after this reads it so)."""
    line = (f"§ 12. В § 21 от преходните и заключителните разпоредби на {_NAME} (обн., ДВ, "
            "бр. 93 от 1998 г.) думите „А“ се заменят с „Б“.")  # fmt: skip
    (m,) = scan.mentions([line])
    assert m.role == "amend"
