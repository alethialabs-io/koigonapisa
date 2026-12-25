# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""murtvi.bulk: the law index, the census and the recipe generator, on hand-written lines
shaped like ДВ's (no network)."""

from __future__ import annotations

from typing import Any

from murtvi.bulk import census, issues, recipes, scan

ZID_LINES = [
    "УКАЗ № 233",
    "Да се обнародва в „Държавен вестник“ Законът за изменение и допълнение на Закона за "
    "кредитните институции, приет от 52-рото Народно събрание на 9 юли 2026 г.",
    "ЗАКОН",
    "за изменение и допълнение на Закона за кредитните институции",
    "(обн., ДВ, бр. 59 от 2006 г.; изм., бр. 105 от 2006 г., бр. 52, 59 и 109 от 2007 г.)",
    "§ 1. В чл. 1 се правят следните изменения:",
    "§ 30. В Данъчно-осигурителния процесуален кодекс (обн., ДВ, бр. 105 от 2005 г.; изм., "
    "бр. 30 от 2006 г.) в чл. 75 думите „банка“ се заменят с „кредитна институция“.",
    "§ 31. В чл. 12, ал. 2 от Закона за счетоводството (обн., ДВ, бр. 95 от 2015 г.; изм., "
    "бр. 13 от 2016 г.) думите „и“ се заличават.",
    "§ 32. Законът за банковата несъстоятелност (обн., ДВ, бр. 92 от 2002 г.; изм., бр. 67 "
    "от 2003 г.) се отменя.",
    "§ 33. Отменят се:",
    "1. Законът за кооперативните банки (обн., ДВ, бр. 1 от 2002 г.);",
    "2. Търговският закон за банките (обн., ДВ, бр. 2 от 2002 г.).",
    "§ 34. В Закона за изменение и допълнение на Търговския закон (ДВ, бр. 88 от 2018 г.) в "
    "§ 5 думите „1 януари 2019 г.“ се заменят с „1 юли 2019 г.“.",
    "§ 35. Средствата по чл. 5 от Закона за Сметната палата (обн., ДВ, бр. 12 от 2015 г.) се "
    "осигуряват от бюджета.",
    "§ 36. Отменя се чл. 7 от Закона за хазарта (обн., ДВ, бр. 26 от 2012 г.).",
]


def roles(lines: list[str]) -> list[tuple[str, str, str]]:
    return [(m.role, m.key, m.via or "") for m in scan.mentions(lines)]


def test_mentions_roles() -> None:
    got = roles(ZID_LINES)
    assert got == [
        ("heading", "закон за кредитните институции", ""),
        ("amend", "данъчно-осигурител процесуал кодекс", ""),
        ("amend", "закон за счетоводството", ""),
        ("repeal", "закон за банковата несъстоятелност", ""),
        ("repeal", "закон за кооперативните банки", ""),
        ("repeal", "търговски закон за банките", ""),
        ("zid", "търговски закон", "Закона за изменение и допълнение на Търговския закон"),
        ("ref", "закон за сметната палата", ""),
        # an article repealed, not the act: „чл. 7 от Закона за хазарта“
        ("ref", "закон за хазарта", ""),
    ]


def test_name_key_is_case_free() -> None:
    assert scan.name_key("Данъчно-осигурителния процесуален кодекс") == scan.name_key(
        "Данъчно-осигурителен процесуален кодекс"
    )
    assert scan.name_key("Търговския закон") == scan.name_key("Търговски закон")
    assert scan.name_key("Търговският закон") == scan.name_key("Търговски закон")
    assert scan.name_key("Семейния кодекс") == scan.name_key("Семеен кодекс")
    assert scan.name_key("Изборния кодекс") == scan.name_key("Изборен кодекс")
    assert scan.name_key("Кодекса на труда") == "кодекс на труда"
    assert scan.name_key("Законът за X „Y“") == "закон за x y"


def test_note() -> None:
    n = scan.Note("(обн., ДВ, бр. 26 и 27 от 1986 г.; изм., бр. 6 от 1988 г., бр. 21 и 30 от "
                  "1990 г.; отм., бр. 16 от 2026 г.)")  # fmt: skip
    assert n.base == (26, 1986)
    assert n.repealed == (16, 2026)
    assert n.issues()[:4] == [(26, 1986), (27, 1986), (6, 1988), (21, 1990)]
    assert scan.Note("(ДВ, бр. 12 от 2020 г.)").base is None
    assert scan.Note("(обн., ДВ, бр. 63; изм., бр. 120 от 2002 г.)").base == (63, 2002)


def test_title_kind() -> None:
    ns = "Народно събрание"
    assert scan.title_kind(ns, "Закон за изменение и допълнение на Закона за X") == "zid"
    assert scan.title_kind(ns, "Закон за ратифициране на Споразумението …") is None
    assert (
        scan.title_kind(ns, "Закон за държавния бюджет на Република България за 2026 г.")
        == "budget"
    )
    assert scan.title_kind(ns, "Изборен кодекс") == "base"
    assert scan.title_kind(ns, "Закон за отмяна на Закона за X") == "repealer"
    assert scan.title_kind(ns, "Решение за избиране на …") is None
    assert scan.title_kind("Конституционен съд", "Решение № 3 от 2025 г. по к. д. № 5") == "ks"
    assert scan.title_kind("Министерски съвет", "Постановление № 1") is None


def test_issue_list_rows() -> None:
    html = (
        '<span class="mark">Намерени резултати: 4175</span>'
        "oamSubmitForm('broi_form','x',null,[['broi_','110'],['idObj','12761'],"
        "['date_izd_','2026-12-08'],['razdel_','1']]);"
    )
    got, total = issues.parse_list(html)
    assert total == 4175
    assert got == [issues.Issue(110, 2026, "2026-12-08", 12761, "1")]


def _rec(id_mat: int, date: str, number: int, kind: str, *, title: str,
         lines: list[str]) -> dict[str, Any]:  # fmt: skip
    return {
        "id_mat": id_mat, "id_obj": id_mat // 10, "number": number, "year": int(date[:4]),
        "date": date, "issuer": "Народно събрание", "title": title, "kind": kind,
        "mentions": [vars(m) for m in scan.mentions(lines)], "dispositive": [],
    }  # fmt: skip


def test_census_and_generator() -> None:
    recs = [
        _rec(100, "2015-02-10", 12, "base", title="Закон за Сметната палата",
             lines=["ЗАКОН за Сметната палата"]),
        _rec(200, "2016-03-01", 20, "zid", title="Закон за изменение на Закона за Сметната палата",
             lines=["ЗАКОН", "за изменение на Закона за Сметната палата",
                    "(обн., ДВ, бр. 12 от 2015 г.)", "§ 1. В чл. 5 думата „и“ се заличава."]),
        _rec(300, "2020-05-05", 40, "base", title="Закон за горите",
             lines=["§ 9. В Закона за Сметната палата (обн., ДВ, бр. 12 от 2015 г.; изм., "
                    "бр. 20 от 2016 г. и бр. 30 от 2019 г.) чл. 6 се отменя.",
                    "§ 10. Законът за дивеча (обн., ДВ, бр. 1 от 1990 г.) се отменя."]),
        _rec(400, "2021-01-01", 2, "budget", lines=[],
             title="Закон за държавния бюджет на Република България за 2021 г."),
    ]  # fmt: skip
    acts = census.build(recs)
    keep, left = census.in_force(acts, html_from="2005-01-01")
    titles = {a.title for a in keep}
    assert titles == {"Закон за Сметната палата", "Закон за горите"}
    reasons = {x["title"]: x["reason"] for x in left}
    assert reasons["Законът за дивеча"].startswith("repealed")
    assert reasons["Закон за държавния бюджет на Република България за 2021 г."].startswith(
        "budget"
    )
    sp = next(a for a in acts if a.key == "закон за сметната палата")
    g = recipes.generate(sp, {r["id_mat"]: r for r in recs}, [], through="2026-12-15")
    assert g.base == {"idMat": 100, "idObj": 10, "parliament": None}
    assert [e["idMat"] for e in g.amendments] == [200, 300]
    # бр. 30/2019 is in the note but no material of the index explains it
    assert g.unresolved == [(30, 2019)]
    r = g.recipe()
    assert set(r["amendments"][0]) == {"idMat", "idObj", "parliament", "short", "act"}


def test_heading_over_lines() -> None:
    lines = [
        "ЗАКОН",
        "за изменение на Закона за административното регулиране на икономическите дейности,",
        "свързани с нефт и продукти от нефтен произход",
        "(обн., ДВ, бр. 62 от 2018 г.; изм., бр. 13 от 2019 г.)",
        "§ 1. В чл. 25а думите „съхраняване и“ се заменят.",
    ]
    (m,) = scan.mentions(lines)
    assert m.role == "heading"
    assert m.name == (
        "Закона за административното регулиране на икономическите дейности, свързани с нефт и "
        "продукти от нефтен произход"
    )


def test_reading_quirks_of_dv() -> None:
    cases = {
        "§ 5. Този закон отменя Закона за хазарта (обн., ДВ, бр. 51 от 1999 г.).": "repeal",
        "§ 345. В Наказателно-процесуалня кодекс (обн., ДВ, бр. 86 от 2005 г.) се правят": "amend",
        "§ 4. ВЗакона за данъците върху доходите (обн., ДВ, бр. 95 от 2006 г.) в чл. 2": "amend",
        "§ 10.В Закона за съдебната власт (обн., ДВ, бр. 64 от 2007 г.) се правят": "amend",
        "§ 3. В Търговския закон (обн., ДВ., бр. 48 от 1991 г.) се правят": "amend",
    }
    for line, role in cases.items():
        (m,) = scan.mentions([line])
        assert m.role == role, line
        assert scan.Note(m.note).base is not None, line


def test_correction_and_zid_titles() -> None:
    assert scan.title_kind(
        "Народно събрание", "Поправка в Закона за X (ДВ, бр. 15 от 2018 г.)"
    ) == ("correction")
    assert (
        scan.correction_target(
            "Поправка на допусната при обнародването техническа грешка в Закона за изменение и "
            "допълнение на Закона за отбраната (ДВ, бр. 100 от 2025 г.)"
        )
        == "Закона за отбраната"
    )
    assert scan.zid_target("Закон за изменение на Закона за МВР") == "Закона за МВР"


def test_repeal_list_in_accusative() -> None:
    # ЗПКОНПИ (ДВ бр. 7/2018), § 3; ЗОВСРБ (ДВ бр. 35/2009), § 2: „Този закон отменя:“ and its
    # items name the acts in the accusative, „Закона за …“
    lines = [
        "§ 3. Този закон отменя:",
        "1. Закона за отнемане в полза на държавата на незаконно придобито имущество (обн., "
        "ДВ, бр. 38 от 2012 г.; изм., бр. 58 и 91 от 2017 г.);",
        "2. Закона за управление при кризи (обн., ДВ, бр. 19 от 2005 г.; изм., бр. 102 от "
        "2008 г.).",
        "§ 4. Средствата по Закона за хазарта (обн., ДВ, бр. 26 от 2012 г.) се осигуряват.",
        "§ 5. Този закон отменя: 1. Закона за водите (обн., ДВ, бр. 67 от 1999 г.).",
    ]
    assert roles(lines) == [
        ("repeal", "закон за отнемане в полза на държавата на незаконно придобито имущество", ""),
        ("repeal", "закон за управление при кризи", ""),
        ("ref", "закон за хазарта", ""),
        ("repeal", "закон за водите", ""),
    ]


def test_an_amending_law_without_its_za_is_still_amending() -> None:
    """ДВ бр. 24/2015 (idMat 93234) titles a ЗИД „Закон изменение и допълнение на Закона за
    отбраната и въоръжените сили на Република България“: not a law in force of its own."""
    target = "Закона за отбраната и въоръжените сили на Република България"
    t = f"Закон изменение и допълнение на {target}"
    assert scan.title_kind("Народно събрание", t) == "zid"
    assert scan.zid_target(t) == target
