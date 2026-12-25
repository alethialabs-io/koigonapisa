# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Regulations wave 2 (docs/research-regulations.md): the rebuild errors the review against ДВ
found in the ППЗСП, and what the held правилници needed, each with the ДВ wording that called
for it."""

from __future__ import annotations

from murtvi.parse.amending import AmendOp, _Ctx, classify_text


def _paths(ops: list[AmendOp]) -> list[list[list[tuple[str, int, str | None]]]]:
    return [[[(x.t, x.n, x.zone) for x in t] for t in o.targets] for o in ops]


def test_a_point_of_the_plural_supplementary_provisions_is_of_paragraph_one() -> None:
    """ДВ бр. 98/2020, ПМС № 306/2020, § 1, т. 10 on the ППЗСП: „В допълнителните разпоредби:
    а) точка 8 се отменя; б) точки 15 – 36 се отменят; … г) в т. 47 ал. 3 се отменя“; the
    points are of § 1, the definitions."""
    _, sub = classify_text("В допълнителните разпоредби:", _Ctx(), unit="10")
    ops, _ = classify_text("точка 8 се отменя;", sub, unit="а")
    assert [o.kind for o in ops] == ["repeal"]
    assert _paths(ops) == [[[("sec", 1, "dr"), ("item", 8, None)]]]
    ops, _ = classify_text("точки 15 – 36 се отменят;", sub, unit="б")
    assert [o.kind for o in ops] == ["repeal"]
    got = [(t[0].t, t[0].n, t[0].zone, t[-1].t, t[-1].n) for t in ops[0].targets]
    assert got == [("sec", 1, "dr", "item", n) for n in range(15, 37)]
    ops, _ = classify_text("в т. 20 думата „ползвателя“ се заменя с „потребителя“;", sub)
    assert _paths(ops) == [[[("sec", 1, "dr"), ("item", 20, None)]]]
    # a § named is that §, as before
    ops, _ = classify_text("в § 1а думите „настанени“ се заличават;", sub)
    assert [(x.t, x.n, x.s, x.zone) for x in ops[0].targets[0]] == [("sec", 1, 1, "dr")]


def test_annexes_repealed_in_a_list_each_attached_to_its_article() -> None:
    """ДВ бр. 44/2023, ПМС № 74/2023, § 14 on the ППЗСП, and ДВ бр. 89/2016, ПМС № 288/2016,
    § 37: annexes repealed in a list, each „№ N към чл. …“, and in a range."""
    ops, _ = classify_text(
        "Приложения № 1 към чл. 26, ал. 1, № 1а към чл. 27, ал. 3, № 1б към чл. 32, ал. 4, № 2 "
        "към чл. 27, ал. 1, № 3 към чл. 28, ал. 1 и № 7 към чл. 32, ал. 4 се отменят.",
        _Ctx(),
        unit="§ 14",
    )
    assert [o.kind for o in ops] == ["repeal"]
    assert [(t[0].t, t[0].n, t[0].s) for t in ops[0].targets] == [
        ("annex", 1, 0), ("annex", 1, 1), ("annex", 1, 2), ("annex", 2, 0), ("annex", 3, 0),
        ("annex", 7, 0),
    ]  # fmt: skip
    ops, _ = classify_text("Приложения № 8 – 12 се отменят.", _Ctx(), unit="§ 37")
    assert [o.kind for o in ops] == ["repeal"]
    assert [(t[0].t, t[0].n) for t in ops[0].targets] == [("annex", n) for n in range(8, 13)]


def test_the_zone_of_an_amending_decree_is_not_the_acts() -> None:
    """ДВ бр. 17/2017, ПМС № 34/2017: „В преходните и заключителните разпоредби на
    Постановление № 288 на Министерския съвет от 2016 г. се правят следните изменения и
    допълнения: … 3. Създава се § 43:“ amends ПМС № 288/2016, not the ППЗСП."""
    _, sub = classify_text(
        "В преходните и заключителните разпоредби на Постановление № 288 на Министерския съвет "
        "от 2016 г. се правят следните изменения и допълнения:",
        _Ctx(),
        unit="Параграф единствен",
    )
    assert sub.act == "Постановление № 288 на Министерския съвет от 2016 г."
    ops, _ = classify_text("Създава се § 43:", sub, unit="3", payload=["„§ 43. До влизането …“"])
    assert ops and all(o.act == sub.act for o in ops)


def test_the_comma_and_words_after_an_anchor_struck() -> None:
    """ДВ бр. 29/2023, ПМС № 46/2023, § 5, т. 6 on the ППЗСПД чл. 17, ал. 11: „запетаята и
    думите „ал. 1 и 2“ след думите „чл. 7“ се заличават“ strikes „, ал. 1 и 2“, not „чл. 7“."""
    from murtvi.amend.engine import ActState
    from murtvi.parse.structure import parse_structure
    from tests.test_decrees import DECREE, TITLE, _apply, _text

    lines = [
        *DECREE[: DECREE.index("ТАРИФА")],
        "Чл. 9. Помощите по чл. 7, ал. 1 и 2 от закона и по ал. 6, т. 1, ал. 7 и 8 се изплащат "
        "извън системата на министерството.",
    ]
    act = next(a for a in parse_structure(lines) if a.title == TITLE)
    st = ActState.from_parsed(act, "base")
    zid = [
        "§ 5. В чл. 9 думите „ал. 6, т. 1, ал. 7 и 8“ се заменят с „ал. 6 – 8“, запетаята и "
        "думите „ал. 1 и 2“ след думите „чл. 7“ се заличават, а думите „извън системата на "
        "министерството“ се заменят с „по ал. 4“."
    ]
    assert _apply(st, zid) == []
    assert _text(st, "chl-9") == "Помощите по чл. 7 от закона и по ал. 6 – 8 се изплащат по ал. 4."
