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


def test_the_points_of_a_sole_dr_section_named_in_a_context() -> None:
    """ДВ бр. 87/2009, § 108 on ЗПУ: „В допълнителната разпоредба се правят следните
    изменения …: 1. Точка 4 се изменя така: … 2. В т. 5 думите …“ — „Точка 4“ was read as
    § 1, т. 4, „В т. 5“ as a т. 5 of nothing."""
    st, steps = _run(
        ["Чл. 1. Текст.", "Допълнителна разпоредба",
         "§ 1. По смисъла на този закон:", "1. „Едно“ е първото.", "2. „Две“ е второто."],
        ["§ 1. В допълнителната разпоредба се правят следните изменения:",
         "1. Точка 1 се изменя така:", "„1. „Едно“ е началото.“",
         "2. В т. 2 думата „второто“ се заменя с „следващото“."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["dr/par-1/t-2"] == "„Две“ е следващото."


def test_new_leva_quoted_against_a_text_of_old_leva() -> None:
    """ДВ бр. 39/2011, § 73 on ЗГР чл. 116: „думите „от 50 до 300 лв.“ се заменят с „от 100
    до 500 лв.““ in „глоба от 50 000 до 300 000 лв.“ (ДВ бр. 67/1999, set in old leva after
    the denomination of 5 July 1999); then бр. 85/2024's „числото „100“ се заменя с „500“, а
    числото „500“ се заменя с „1000““."""
    st, steps = _run(
        ["Чл. 1. (1) Налага се глоба от 50 000 до 300 000 лв.", "(2) Глобата е 20 000 лв."],
        ["§ 1. В чл. 1 се правят следните изменения:",
         "1. В ал. 1 думите „от 50 до 300 лв.“ се заменят с „от 100 до 500 лв.“.",
         "2. В ал. 2 думите „20 лв.“ се заменят с „50 лв.“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-1/al-1"] == "Налага се глоба от 100 до 500 лв."
    assert live["chl-1/al-2"] == "Глобата е 50 лв."


def test_a_superscript_suffix_after_the_article_dot() -> None:
    """ДВ бр. 103/2016, § 10 on ЗЕС: „Създава се чл. 251г1: „Чл. 251г.<sup>1</sup> (1) …“: the
    superscript after the dot is the article's suffix."""
    from murtvi.sources.dv import parse_material

    page = ('<html><body><div style="width: 100%"><p>3. Създава се чл. 251г<sup>1</sup>:</p>'
            '<p>„Чл. 251г.<sup>1</sup> (1) Текст.</p><p>(2) Друг.“</p></div></body></html>')
    lines = parse_material(page).lines
    assert lines[1] == "„Чл. 251г1. (1) Текст."


def test_a_latin_letter_in_a_new_designator() -> None:
    """ДВ бр. 22/2024 on ЗОБВВПИ: „Създава се ал. 1а:“ and the new text „(1a) Разрешение …“
    with a Latin „a“: „new text has no designator“."""
    st, steps = _run(
        ["Чл. 1. (1) Едно.", "(2) Две."],
        ["§ 1. В чл. 1 се създава ал. 1а:", "„(1a) Едно и половина.“"],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-1/al-1a"] == "Едно и половина."


def test_new_points_go_on_after_a_term_left_unopened() -> None:
    """ДВ бр. 100/2010, § 39 on ЗЕДЕУУ ДР § 1: „3. Създават се т. 8 – 11: „8. Данни за
    проверка на подписа“ са … / 9. „Устройство …“ е … / … 11. … сам на себе си.““ — the
    term's opening quote is not there, and т. 9 – 11 were read as instructions."""
    st, steps = _run(
        ["Чл. 1. Текст.", "Допълнителна разпоредба",
         "§ 1. По смисъла на този закон:", "1. „Едно“ е първото."],
        ["§ 1. В § 1 на допълнителната разпоредба се правят следните допълнения:",
         "1. Създават се т. 2 – 3:",
         "„2. Две“ е второто.",
         "3. „Три“ е третото.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-2"] == "Две“ е второто."
    assert live["dr/par-1/t-3"] == "„Три“ е третото."


def test_new_text_opened_with_a_closing_quote() -> None:
    """ДВ бр. 102/2005, § 2, т. 2 on ЗАП чл. 12б, ал. 1: „се създава изречение второ:“ and
    the new text on the next line opened with „“ “: the sentence and its points were lost,
    and the steps on those points since."""
    st, steps = _run(
        ["Чл. 1. (1) Превозът се извършва по наредба.", "(2) Друго."],
        ["§ 1. В чл. 1, ал. 1 се създава изречение второ:",
         "“ Наредбата не се прилага за превоз на:",
         "1. пътници за собствена сметка;",
         "2. товари до 1,5 тона.“",
         "§ 2. В чл. 1, ал. 1, т. 2 числото „1,5“ се заменя с „3,5“."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-1/al-1/t-2"] == "товари до 3,5 тона."


def test_a_point_run_into_its_paragraph_number() -> None:
    """ДВ бр. 24/2018, § 53 on ЗНЗ: „в чл. 18, ал. 3т. 2 и 3 се изменят така:“."""
    st, steps = _run(
        ["Чл. 18. (1) Едно.", "(2) Две.", "(3) Видове:", "1. а;", "2. б;", "3. в."],
        ["§ 1. В чл. 18, ал. 3т. 2 и 3 се изменят така:", "„2. бб;", "3. вв.“"],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-18/al-3/t-3"] == "вв."


def test_an_unnumbered_annex_created() -> None:
    """„Създава се приложение към чл. 13, ал. 3:“ / „„Приложение към чл. 13, ал. 3 /
    ДЕКЛАРАЦИЯ ЗА ПРАВАТА НА ЗАДЪРЖАНО ЛИЦЕ …“ (ДВ бр. 18/2025 on ЗВП (2011), ЗООРПСМ and
    others): the act's one annex, as „Създава се приложение № 2 към …“ makes a numbered one;
    read as the article cited, „new text has no designator“."""
    st, steps = _run(
        ["Чл. 1. (1) Едно.", "(2) Декларацията е по приложението."],
        ["§ 1. Създава се приложение към чл. 1, ал. 2:",
         "„Приложение към чл. 1, ал. 2", "ДЕКЛАРАЦИЯ", "Текст на декларацията.“"],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["pril"] == "към чл. 1, ал. 2"


def test_the_conjunction_before_words_gives_way_to_a_comma() -> None:
    """ДВ бр. 101/2016, § 5 on ЗТТСТИ чл. 52, ал. 1, т. 4: „преди думите „чл. 51б“ съюзът „и“
    се заличава и се поставя запетая“. Main struck out every „и“ of the point („ал. 1 2, чл.
    26в чл. 51б …“): false text."""
    st, steps = _run(
        ["Чл. 1. По чл. 26а, ал. 1 и 2, чл. 26в и чл. 51б относно чл. 43а, ал. 1, 2 и 6."],
        ["§ 1. В чл. 1 преди думите „чл. 51б“ съюзът „и“ се заличава и се поставя запетая."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-1"] == "По чл. 26а, ал. 1 и 2, чл. 26в, чл. 51б относно чл. 43а, ал. 1, 2 и 6."


def test_a_bare_conjunction_there_several_times_is_not_struck_everywhere() -> None:
    _, steps = _run(
        ["Чл. 1. По чл. 26а, ал. 1 и 2 и чл. 51б."],
        ["§ 1. В чл. 1 съюзът „и“ се заличава."],
    )  # fmt: skip
    assert not steps[0].ok


def test_words_after_words_give_way_to_a_comma() -> None:
    """„след думите „Министерството на вътрешните работи“ думите „или е“ се заменят със
    запетая и накрая се добавя „…““ (ЗА ДР § 1, т. 1; ЗППК ДР § 5 „думите „и на“ се заменят
    със запетая“): as for a conjunction."""
    st, steps = _run(
        ["Допълнителна разпоредба", "§ 1. По смисъла на закона:",
         "1. „Разследващ“ е служител на Министерството на вътрешните работи или е следовател."],
        ["§ 1. В § 1, т. 1 от допълнителните разпоредби след думите „Министерството на "
         "вътрешните работи“ думите „или е“ се заменят със запетая и накрая се добавя „или "
         "разследващ митнически инспектор“."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["dr/par-1/t-1"] == ("„Разследващ“ е служител на Министерството на вътрешните "
                                          "работи, следовател или разследващ митнически инспектор.")
