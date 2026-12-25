# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from murtvi.legal.paths import format_path
from murtvi.parse.structure import parse_structure

from .conftest import acts_of


def test_zid_gpk_structure(zid_gpk):
    a = zid_gpk
    assert a.kind == "zid" and a.amending
    assert a.title == "Закон за изменение и допълнение на Гражданския процесуален кодекс"
    assert a.amends == "Гражданския процесуален кодекс"
    assert a.history_note and a.history_note.startswith("(обн., ДВ, бр. 59 от 2007 г.;")
    assert a.decree[0] == "Указ № 314"
    assert [u.slug for u in a.units] == [
        "par-1", "par-2", "par-3", "par-4", "par-5", "par-5/t-1", "par-5/t-2",
        "pzr/par-6", "pzr/par-7", "pzr/par-7/t-1", "pzr/par-7/t-2", "pzr/par-8",
        "pzr/par-9", "pzr/par-9/t-1", "pzr/par-9/t-2", "pzr/par-9/t-2/b-a", "pzr/par-9/t-2/b-b",
    ]  # fmt: skip
    # Quoted new text is attached to the § that introduces it, never parsed as units.
    p1 = a.unit("par-1")
    assert p1.quoted[0] == "„Глава тридесет и трета „б“"
    assert p1.quoted[-1].endswith("въззивния съд.“")
    assert not any(u.slug.startswith("chl-") for u in a.units)
    assert a.unit("pzr/par-9/t-2/b-b").parent == "pzr/par-9/t-2"
    assert a.closing[0].startswith("Законът е приет от 52-рото Народно събрание")


def test_material_with_two_acts(naredba_iems):
    acts = acts_of("dv/material-246285.html")
    assert [a.kind for a in acts] == ["postanovlenie", "naredba"]
    pms = acts[0]
    assert pms.title.startswith("Постановление № 176 ОТ 2 ОКТОМВРИ 2026 Г. за приемане на Наредба")
    assert [u.slug for u in pms.units] == ["chl-1"]  # "Член единствен."
    n = naredba_iems
    assert n.title == (
        "Наредба за регистрацията на индивидуалните електрически превозни средства в общините"
    )
    assert not n.amending
    assert len(n.annexes) == 7 and n.annexes[0].title == "Приложение № 1 към чл. 5, ал. 1"
    slugs = [u.slug for u in n.units]
    assert slugs[:3] == ["glava-1", "chl-1", "chl-2"]
    assert "glava-2/razdel-3" in slugs and "zr/par-2" in slugs
    arts = [u for u in n.units if len(u.path) == 1 and u.path[0].t == "art"]
    assert [u.path[0].n for u in arts] == list(range(1, 22))
    g1 = n.unit("glava-1")
    assert g1.heading == "ОБЩИ ПОЛОЖЕНИЯ" and g1.label == "глава първа"
    assert n.unit("glava-2/razdel-1").heading == "Първоначална регистрация"
    assert n.unit("chl-5").parent == "glava-2/razdel-1"
    assert n.unit("chl-3/al-1/t-3/b-g").text == (
        "постоянна номинална мощност на електродвигателя (W);"
    )
    # Items whose "1." is not followed by a space in the source.
    assert n.unit("chl-6/t-1").text == "пълнотата на представените документи;"
    assert format_path(n.unit("zr/par-1").path) == "§ 1 от ЗР"


def test_synthetic_base_act_features():
    lines = [
        "ЗАКОН",
        "за примерите",
        "Част първа",
        "ОБЩИ ПРАВИЛА",
        "Дял първи",
        "Начала",
        "Глава първа",
        "ПРЕДМЕТ",
        "Приложно поле",
        "Чл. 1. (1) Този закон урежда примерите.",
        "(2) Законът се прилага и за:",
        "1. първото;",
        "2а. второто, като:",
        "а) едно;",
        "б) друго.",
        "Чл. 1а. Текст,",
        "който продължава на нов ред.",
        "Допълнителни разпоредби",
        "§ 1. По смисъла на този закон:",
        "1. „Пример“ е нещо.",
        "Преходни и заключителни разпоредби",
        "§ 2. Законът влиза в сила от 1 януари 2027 г.",
        "Законът е приет от 52-рото Народно събрание.",
    ]
    (a,) = parse_structure(lines)
    assert a.kind == "zakon" and a.title == "Закон за примерите"
    slugs = [u.slug for u in a.units]
    assert slugs == [
        "chast-1", "chast-1/dyal-1", "glava-1", "chl-1", "chl-1/al-1", "chl-1/al-2",
        "chl-1/al-2/t-1", "chl-1/al-2/t-2a", "chl-1/al-2/t-2a/b-a", "chl-1/al-2/t-2a/b-b",
        "chl-1a", "dr/par-1", "dr/par-1/t-1", "pzr/par-2",
    ]  # fmt: skip
    assert a.unit("chl-1").heading == "Приложно поле"
    assert a.unit("chl-1a").text == "Текст,\nкойто продължава на нов ред."
    assert a.unit("glava-1").parent == "chast-1/dyal-1"
    assert a.unit("dr/par-1/t-1").text == "„Пример“ е нещо."
    assert a.closing == ["Законът е приет от 52-рото Народно събрание."]


def test_quote_opened_mid_line_is_new_text():
    lines = [
        "ЗАКОН",
        "за изменение и допълнение на Закона за примерите",
        "§ 1. В чл. 1 изречение второ се изменя така: „Сметката включва и:",
        "а) сума;",
        "б) друга сума.“",
        "§ 2. Член 2 се отменя.",
        "Заключителна разпоредба",
        "§ 3. Законът влиза в сила от 1 януари 2027 г.",
    ]
    (a,) = parse_structure(lines)
    assert [u.slug for u in a.units] == ["par-1", "par-2", "zr/par-3"]
    assert a.unit("par-1").quoted == ["а) сума;", "б) друга сума.“"]


def test_unbalanced_quote_does_not_swallow_closing_formula():
    lines = [
        "ЗАКОН",
        "за изменение на Закона за примерите",
        "§ 1. В чл. 1 думите „букви „б“ – „д“ се заменят с:",
        "„нов текст",
        "Законът е приет от 52-рото Народно събрание.",
    ]
    (a,) = parse_structure(lines)
    assert a.closing == ["Законът е приет от 52-рото Народно събрание."]


def test_an_article_with_a_superscript_on_bare_digits() -> None:
    """ДВ бр. 37/2024, § 65 on ЗДвП: „Създава се чл. 166¹“ with the text „Чл. 166¹. (1) …“."""
    lines = [
        "ЗАКОН",
        "за примерите",
        "Чл. 166. Текст.",
        "Чл. 166¹. (1) Агенцията предоставя данни.",
        "(2) Данните са безплатни.",
        "Чл. 167а. Текст.",
    ]
    (a,) = parse_structure(lines)
    assert [u.slug for u in a.units] == [
        "chl-166", "chl-166_1", "chl-166_1/al-1", "chl-166_1/al-2", "chl-167a",
    ]  # fmt: skip
    assert format_path(a.unit("chl-166_1/al-2").path) == "чл. 166¹, ал. 2"


def test_zone_headings_split_or_glued_in_dv_html():
    """„ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ“ / „РАЗПОРЕДБИ“ on two lines (ДВ бр. 110/2004, Закон за
    медиацията) and „ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИРАЗПОРЕДБИ“ (ДВ бр. 54/2003, Закон за ордените и
    медалите): a zone heading either way, never a § outside any zone."""
    for heading in (["ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ", "РАЗПОРЕДБИ"],
                    ["ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИРАЗПОРЕДБИ"]):  # fmt: skip
        act = parse_structure(["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", *heading,
                               "§ 1. Законът влиза в сила."])[0]  # fmt: skip
        assert [u.slug for u in act.units] == ["chl-1", "pzr/par-1"]


def test_new_articles_after_a_closing_quote_set_too_early():
    """ДВ бр. 70/2008, § 58 (ЗПБ): „Създават се чл. 63а - 63г:“ with the closing quote after
    чл. 63в and чл. 63г set after it, up to the next §."""
    act = parse_structure(["ЗАКОН", "за изменение и допълнение на Закона за подземните богатства",
                           "§ 58. Създават се чл. 63а - 63г:", "„Чл. 63а. Едно.",
                           "Чл. 63б. Две.", "Чл. 63в. Три.“", "Чл. 63г. (1) Четири.",
                           "(2) Пет.",
                           "§ 59. В чл. 65 думите „и/или“ се заменят с „и“."])[0]  # fmt: skip
    (u,) = [u for u in act.units if u.slug == "par-58"]
    assert u.quoted == ["„Чл. 63а. Едно.", "Чл. 63б. Две.", "Чл. 63в. Три.",
                        "Чл. 63г. (1) Четири.", "(2) Пет."]  # fmt: skip
    assert "par-59" in [x.slug for x in act.units]


def test_new_articles_past_an_early_closing_quote_in_the_instructions() -> None:
    """The same in the amendment steps (amend.instructions): „Създават се чл. 63а – 63г:“
    with the quote closed after чл. 63в (ДВ бр. 70/2008, § 58, ЗПБ)."""
    from murtvi.amend.instructions import split_instructions

    tops = split_instructions(["§ 58. Създават се чл. 63а - 63г:", "„Чл. 63а. Едно.",
                               "Чл. 63б. Две.", "Чл. 63в. Три.“", "Чл. 63г. (1) Четири.",
                               "(2) Пет.“",
                               "§ 59. В чл. 65 думите „и/или“ се заменят с „и“."])  # fmt: skip
    assert tops[0].payload == ["„Чл. 63а. Едно.", "Чл. 63б. Две.", "Чл. 63в. Три.",
                               "Чл. 63г. (1) Четири.", "(2) Пет.“"]  # fmt: skip
    assert len(tops) == 2


def test_a_latin_letter_that_looks_cyrillic_opens_a_letter() -> None:
    """ДВ бр. 16/2013, § 30, т. 3 (ЗЧРБ чл. 25): „a) в ал. 1:“ with a Latin „a“, then „аа)
    точка 7 се отменя;“: ал. 1 stays, т. 7 goes."""
    from murtvi.amend.instructions import split_instructions

    (top,) = split_instructions(["§ 30. В чл. 25:", "a) в ал. 1:", "аа) точка 7 се отменя;",
                                 "бб) в т. 13 думата „х“ се заличава."])  # fmt: skip
    (a,) = top.children
    assert a.text == "в ал. 1:" and len(a.children) == 2
