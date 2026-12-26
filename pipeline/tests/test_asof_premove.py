# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The failed steps the as_of rehearsal of 26.12.2026 found in ДВ бр. 115–116/2026 (#182):
each rule with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.legal.paths import format_path
from murtvi.parse.amending import _Ctx, classify_text
from tests.test_heldback_round1 import _live, _ok, _run


def test_an_articles_heading_and_its_alineya_are_two_targets() -> None:
    """ДВ бр. 116/2026, § 9 on ППЗДДС: „В заглавието на чл. 77а и в ал. 1 думите „чл. 96,
    ал. 9“ се заменят с „чл. 96, ал. 2, 3 и 4“.“ — the words in the heading of чл. 77а and
    in чл. 77а, ал. 1 (it was read as one heading edit of чл. 77а and a bare ал. 1)."""
    ops, _ = classify_text(
        "В заглавието на чл. 77а и в ал. 1 думите „чл. 96, ал. 9“ се заменят с „чл. 96, ал. 2, "
        "3 и 4“.",
        _Ctx(),
        unit="x",
    )
    assert [([format_path(t) for t in o.targets], o.heading) for o in ops] == [
        (["чл. 77а"], True),
        (["чл. 77а, ал. 1"], False),
    ]
    st, steps = _run(
        ["Дерегистрация на лице, регистрирано на основание чл. 96, ал. 9 от закона",
         "Чл. 1. (1) Лице, регистрирано на основание чл. 96, ал. 9 от закона, може да се "
         "дерегистрира.",
         "(2) Заявлението съдържа основанието."],
        ["§ 1. В заглавието на чл. 1 и в ал. 1 думите „чл. 96, ал. 9“ се заменят с „чл. 96, "
         "ал. 2, 3 и 4“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-1"] == ("Дерегистрация на лице, регистрирано на основание чл. 96, ал. 2, 3 "
                             "и 4 от закона")  # fmt: skip
    assert live["chl-1/al-1"] == ("Лице, регистрирано на основание чл. 96, ал. 2, 3 и 4 от "
                                  "закона, може да се дерегистрира.")  # fmt: skip


def test_a_preposition_the_text_repeats_after_i() -> None:
    """ДВ бр. 115/2026, § 31, т. 1 on ЗХ чл. 45, ал. 2: „В текста преди т. 1 думите
    „игралните зали и игралните казина“ се заменят с „обектите по ал. 1 …““ in „В игралните
    зали и в игралните казина не се допуска присъствието на лица:“ (ДВ бр. 26/2012)."""
    st, steps = _run(
        ["Чл. 45. (1) Игралните зали и игралните казина могат да бъдат отворени денонощно.",
         "(2) В игралните зали и в игралните казина не се допуска присъствието на лица:",
         "1. ненавършили 18-годишна възраст;",
         "2. униформени."],
        ["§ 1. В чл. 45, ал. 2 се правят следните изменения:",
         "1. В текста преди т. 1 думите „игралните зали и игралните казина“ се заменят с "
         "„обектите по ал. 1“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-45/al-2"] == "В обектите по ал. 1 не се допуска присъствието на лица:"
    assert live["chl-45/al-1"].startswith("Игралните зали и игралните казина")
    assert live["chl-45/al-2/t-1"] == "ненавършили 18-годишна възраст;"


def test_a_repeated_preposition_found_twice_is_not_guessed() -> None:
    """The same reading only when the words are once in the unit."""
    _, steps = _run(
        ["Чл. 1. В залите и в казината, както и в залите и във казината на общината, се пуши."],
        ["§ 1. В чл. 1 думите „залите и казината“ се заменят с „обектите“."],
    )  # fmt: skip
    assert [s.ok for s in steps] == [False]
