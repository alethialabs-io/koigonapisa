# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Precision round 12 (`scale-precision-12`, docs/SCALE.md): the commonest causes of the
automatic laws' failed amendment steps left after round 11, each with the ДВ wording that
called for it."""

from __future__ import annotations

from tests.test_heldback_round1 import _live, _ok, _run


def test_new_points_without_their_opening_quote() -> None:
    """ДВ бр. 70/2008, § 83, т. 2, б. „и“ on ЗПБ ДР § 1: „създават се т. 35 - 53:“ and the
    points follow with no opening quote, т. 40 with its букви, the quote closed after т. 53.
    Read as instructions, the 19 definitions were lost and the 10 steps on them since."""
    st, steps = _run(
        ["Чл. 1. Текст.", "Допълнителни разпоредби",
         "§ 1. По смисъла на този закон:", "1. „едно“ е първото;", "2. „две“ е второто."],
        ["§ 1. В допълнителната разпоредба се правят следните изменения:",
         "1. В § 1:", "а) в т. 1 думата „първото“ се заменя с „началото“;",
         "б) създават се т. 3 - 5:",
         "3. „три“ е третото;",
         "4. „съоръжение“ е пространство за следния период от време:",
         "а) неограничен - за съоръжения от категория „А“;",
         "б) над 6 месеца - за други;",
         "5. „пет“ е петото.“",
         "в) в т. 2 думата „второто“ се заменя с „следващото“.",
         "§ 2. В § 1, т. 4, буква „б“ думите „6 месеца“ се заменят с „една година“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-1"] == "„едно“ е началото;"
    assert live["dr/par-1/t-2"] == "„две“ е следващото."
    assert live["dr/par-1/t-3"] == "„три“ е третото;"
    assert live["dr/par-1/t-4/b-b"] == "над една година - за други;"
    assert live["dr/par-1/t-5"] == "„пет“ е петото."


def test_new_points_without_quote_stop_at_the_next_instruction() -> None:
    """With no closing quote either, the points end where the numbers stop: the next
    буква of the instruction is not a буква of the new text (its point does not end with a
    colon)."""
    st, steps = _run(
        ["Чл. 1. Текст.", "Допълнителни разпоредби",
         "§ 1. По смисъла на този закон:", "1. „едно“ е първото."],
        ["§ 1. В § 1 от допълнителната разпоредба се правят следните изменения:",
         "а) създава се т. 2:",
         "2. „две“ е второто.",
         "б) в т. 1 думата „първото“ се заменя с „началото“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-1"] == "„едно“ е началото."
    assert live["dr/par-1/t-2"] == "„две“ е второто."


def test_a_context_item_after_new_text_left_open() -> None:
    """ДВ бр. 81/2025, § 64 on ЗОИК ДР: „и) създават се т. 69 – 86: „69. … 82. „Цена на
    суровия нефт тип „Брент“ по смисъла … 86. … контрол.“ / 2. В § 2: / а) в ал. 1 се
    създават т. 8 и 9:“ — the term's nested quote left one open, and „2. В § 2:“ was read
    into the new text (т. 2 of § 1 „already exists“); the § 2 points went to § 1."""
    st, steps = _run(
        ["Чл. 1. Текст.", "Допълнителни разпоредби",
         "§ 1. По смисъла на този закон:", "1. „Едно“ е първото.",
         "§ 2. (1) Този закон въвежда:", "1. Директива 1.", "(2) Мерки по:", "1. Регламент 1."],
        ["§ 1. В допълнителните разпоредби се правят следните изменения и допълнения:",
         "1. В § 1 се създават т. 2 и 3:",
         "„2. „Цена на нефт тип „Брент“ е цената.",
         "3. „Три“ е третото.“",
         "2. В § 2:",
         "а) в ал. 1 се създава т. 2:",
         "„2. Директива 2.“",
         "б) в ал. 2 т. 1 се изменя така:",
         "„1. Регламент 2.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-3"] == "„Три“ е третото."
    assert live["dr/par-2/al-1/t-2"] == "Директива 2."
    assert live["dr/par-2/al-2/t-1"] == "Регламент 2."


def test_a_latin_b_for_the_preposition() -> None:
    """ДВ бр. 54/2025, § 24 on ЗТТСТИ: „B § 1 от допълнителните разпоредби се правят …“ and
    ДВ бр. 100/2019, § 17 on ЗАДС: „B чл. 47, ал. 1 се създава т. 12:“, a Latin „B“."""
    st, steps = _run(
        ["Чл. 1. (1) Видове:", "1. едно.",
         "Допълнителни разпоредби", "§ 1. По смисъла на този закон:", "1. „Едно“ е първото."],
        ["§ 1. B чл. 1, ал. 1 се създава т. 2:", "„2. две.“",
         "§ 2. B § 1 от допълнителните разпоредби се правят следните изменения:",
         "1. Точка 1 се изменя така:", "„1. „Едно“ е началото.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-1/al-1/t-2"] == "две."
    assert live["dr/par-1/t-1"] == "„Едно“ е началото."
