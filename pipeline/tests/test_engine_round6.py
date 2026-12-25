# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Engine round 6 (`scale-engine-6`, docs/SCALE.md): families of failed steps across the
automatic and curated acts, each rule with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.legal.paths import path_slug
from tests.test_heldback_round1 import TITLE, _live, _ok, _run


def _ops(zid: list[str]) -> list[tuple[str, list[str]]]:
    head = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки"]
    tops = split_instructions([*head, *zid, "Законът е приет от 99-ото Народно събрание."])
    located, _ = ops_for_act(tops, own=True, target_title=TITLE)
    return [(loc.op.kind, [path_slug(t) for t in loc.op.targets]) for loc in located]


def test_a_section_of_an_amending_laws_own_provisions_is_not_ours() -> None:
    """ДВ бр. 105/2014, § 34 (ЗИД на ЗАДС): „Параграф 46 от преходните и заключителните
    разпоредби на Закона за изменение и допълнение на Закона за акцизите и данъчните складове
    (обн., ДВ, бр. 94 от 2010 г.; …) се отменя.“ — a § of the earlier amending law, no unit of
    the act (it was read as the act's ПЗР § 46, which does not exist); and „В § 47, ал. 1 от
    преходните и заключителните разпоредби към Постановление № 188 на Министерския съвет от
    2011 г. за изменение и допълнение на Правилника …“ (ДВ бр. 74/2017, § 98 on ППЗОВСРБ)."""
    ops = _ops([
        "§ 1. Параграф 46 от преходните и заключителните разпоредби на Закона за изменение и "
        "допълнение на Закона за примерните препратки (обн., ДВ, бр. 94 от 2010 г.; изм., бр. "
        "19 от 2011 г.) се отменя.",
        "§ 2. В § 47, ал. 1 от преходните и заключителните разпоредби към Постановление № 188 "
        "на Министерския съвет от 2011 г. за изменение и допълнение на Правилника за прилагане "
        "на Закона за примерните препратки (ДВ, бр. 47 от 2011 г.) думите „2012 г.“ се заменят "
        "с „2013 г.“.",
        "§ 3. Параграф 3 от преходните и заключителните разпоредби се отменя.",
        # ДВ бр. 90/1993, § 6: the act named is ours, its own ДР
        "§ 4. Параграф 6 от допълнителните разпоредби на Закона за примерните препратки (ДВ, "
        "бр. 12 от 1993 г.) се отменя.",
    ])  # fmt: skip
    assert ops == [("repeal", ["pzr/par-3"]), ("repeal", ["dr/par-6"])]


def test_words_joined_by_a_slash() -> None:
    """ДВ бр. 6/2023, § 5 on ППЗНЗ: „В ал. 3 след думите „на общината“ се поставя наклонена
    черта и се добавя „района“.“ (read as nothing before)."""
    st, steps = _run(
        ["Чл. 1. Кметът на общината утвърждава плана."],
        ["§ 1. В чл. 1 след думите „на общината“ се поставя наклонена черта и се добавя "
         "„района“."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-1"] == "Кметът на общината/района утвърждава плана."


def test_a_laws_initials_with_or_without_ot_and_the_year_written_short() -> None:
    """ДВ бр. 26/2024, § 14 on ППЗНЗ чл. 20, ал. 1: „думите „чл. 26, т. 1, 2 и 5 от ЗНЗ“ се
    заменят с …“ in „по чл. 26, т. 1, 2 и 5 ЗНЗ“; ДВ бр. 29/2020, § 61 on ППЗОП the other way;
    ДВ бр. 106/2023, § 18 on ЗДДФЛ: „… от 25 юни 2014 година относно …“ in „… от 25 юни 2014 г.
    относно …“."""
    st, steps = _run(
        ["Чл. 1. (1) Мерките по чл. 26, т. 1, 2 и 5 ЗНЗ се организират от агенцията.",
         "(2) Възложителят по чл. 232, ал. 1 от ЗОП въвежда данните.",
         "(3) Помощта е по смисъла на Регламент (ЕС) № 702/2014 на Комисията от 25 юни 2014 г. "
         "относно деклариране на някои категории помощи."],
        ["§ 1. В чл. 1 се правят следните изменения:",
         "1. В ал. 1 думите „чл. 26, т. 1, 2 и 5 от ЗНЗ“ се заменят с „чл. 26, т. 1 от ЗНЗ“.",
         "2. В ал. 2 думите „чл. 232, ал. 1 ЗОП“ се заменят с „чл. 232 ЗОП“.",
         "3. В ал. 3 думите „от 25 юни 2014 година относно деклариране“ се заменят с „от 25 "
         "юни 2014 година за обявяване“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-1/al-1"] == "Мерките по чл. 26, т. 1 от ЗНЗ се организират от агенцията."
    assert live["chl-1/al-2"] == "Възложителят по чл. 232 ЗОП въвежда данните."
    assert live["chl-1/al-3"].endswith("от 25 юни 2014 година за обявяване на някои категории "
                                       "помощи.")  # fmt: skip


def test_the_quoted_words_with_their_case_otherwise() -> None:
    """ДВ бр. 26/2024, § 6 on ППЗНЗ чл. 12а, ал. 2: „думите „Закона за управление на средствата
    на Европейските структурни и инвестиционни фондове“ се заменят …“ in „… на европейските
    структурни …“; ДВ бр. 24/2017, § 44 on ППЗДДС чл. 114, ал. 1: „думите „магнитните и
    оптичните носители“ …“ where the words open the алинея."""
    st, steps = _run(
        ["Чл. 1. (1) Средствата по Закона за управление на средствата на европейските "
         "структурни и инвестиционни фондове се отчитат.",
         "(2) Магнитните и оптичните носители се съхраняват."],
        ["§ 1. В чл. 1 се правят следните изменения:",
         "1. В ал. 1 думите „Закона за управление на средствата на Европейските структурни и "
         "инвестиционни фондове“ се заменят със „Закона за средствата“.",
         "2. В ал. 2 думите „магнитните и оптичните носители“ се заменят с „електронните "
         "носители“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-1/al-1"] == "Средствата по Закона за средствата се отчитат."
    assert live["chl-1/al-2"] == "Електронните носители се съхраняват."


def test_case_otherwise_needs_one_occurrence() -> None:
    """The words found twice with another case: which is meant is not said; the step fails.
    One word is never enough: „Комисията“, mid-sentence, is a name of its own (test_amend)."""
    _st, steps = _run(
        ["Чл. 1. Агенцията по заетостта и агенцията по заетостта."],
        ["§ 1. В чл. 1 думите „АГЕНЦИЯТА ПО ЗАЕТОСТТА“ се заменят с „министерството“."],
    )  # fmt: skip
    assert [s.ok for s in steps] == [False]


def test_an_annex_the_text_never_had_replaced_or_repealed() -> None:
    """ДВ бр. 101/2015, § 47 on ЗНЗ: „Приложение № 1 към чл. 74ж, ал. 1 се изменя така: …“,
    an annex ДВ's HTML of the base left to the PDF: its new text is whole, so the annex reads
    it from that day. ДВ бр. 80/2007, § 33 on ЗАП: „Приложение № 1 … се отменя.“ of such an
    annex: gone, as the law says, with nothing to close. An annex the text has is still
    needed for anything else („target … does not exist“)."""
    st, steps = _run(
        ["Чл. 1. Списъкът е в приложение № 1.", "Чл. 2. Таксите са в приложение № 2."],
        ["§ 1. Приложение № 1 към чл. 1 се изменя така:", "„Приложение № 1 към чл. 1",
         "1. Първо;", "2. Второ.“",
         "§ 2. Приложение № 2 към чл. 2 се отменя.",
         "§ 3. В приложение № 1 към чл. 1 в т. 2 думата „Второ“ се заменя с „Трето“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pril-1/t-1"] == "Първо;" and live["pril-1/t-2"] == "Трето."
    assert "pril-2" not in st.nodes
    assert any("not in the text before" in w for s in steps for w in s.warnings)


def test_an_annex_the_text_has_is_not_made_up() -> None:
    """A point of an annex the text never had is still missing: only the whole annex is; „В
    приложението към чл. 6 и 7 Метод 3 се отменя.“ (ДВ бр. 70/2013, § 9 on ЗДНВФК) repeals a
    part of the annex, not the annex: it fails as before."""
    _st, steps = _run(
        ["Чл. 1. Списъкът е в приложение № 1."],
        ["§ 1. В приложение № 1 към чл. 1 т. 2 се изменя така:", "„2. Второ.“",
         "§ 2. В приложението към чл. 1 Метод 3 се отменя."],
    )  # fmt: skip
    assert steps and not any(s.ok for s in steps)


def test_an_annex_renumbered_with_the_units_it_is_attached_to() -> None:
    """ДВ бр. 110/2013, § 27 on ППЗЧРБ: „Досегашното приложение № 7 към чл. 73, ал. 2 става
    приложение № 8 към чл. 73, ал. 2.“; ДВ бр. 67/2021, § 81 on ППЗФИ: „Досегашното приложение
    № 4 към чл. 42, ал. 1, т. 2 става приложение № 4 към чл. 42, ал. 1, т. 3 и се изменя
    така:“ — the article was taken for the unit renumbered („cannot pair 0 old with 0 new
    numbers“)."""
    ops = _ops([
        "§ 1. Досегашното приложение № 7 към чл. 2, ал. 2 става приложение № 8 към чл. 2, ал. 2.",
    ])  # fmt: skip
    assert ops == [("renumber", ["pril-7"])]
    st, steps = _run(
        ["Чл. 1. Образците са в приложенията.",
         "Приложение № 4 към чл. 1, т. 2", "1. Заявление.",
         "Приложение № 7 към чл. 1", "1. Декларация."],
        ["§ 1. Досегашното приложение № 7 към чл. 1 става приложение № 8 към чл. 1.",
         "§ 2. Досегашното приложение № 4 към чл. 1, т. 2 става приложение № 4 към чл. 1, т. 3 "
         "и се изменя така:", "„Приложение № 4 към чл. 1, т. 3", "1. Ново заявление.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pril-8/t-1"] == "Декларация." and "pril-7/t-1" not in live
    assert live["pril-4/t-1"] == "Ново заявление."
