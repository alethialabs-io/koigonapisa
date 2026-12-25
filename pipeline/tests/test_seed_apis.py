# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Seeds in the APIS layout (ЗАНН, #6): history line, notes, page furniture, headings."""

from __future__ import annotations

from murtvi.legal.paths import path_slug
from murtvi.parse.seed import (
    REPEALED_MARK,
    parse_history,
    read_note,
    read_seed,
    strip_notes,
    unwrap_apis_pdf_text,
)
from murtvi.parse.structure import parse_structure

# pdftotext output of an APIS printout, shortened from the ЗАНН copy on rta.government.bg
PDF_TEXT = """ЗАКОН за административните нарушения и наказания
Обн., ДВ, бр. 92 от 28.11.1969 г., изм., бр. 54 от 11.07.1978 г., доп., бр. 28 от 9.04.1982
г., в сила от 1.07.1982 г., изм., бр. 12 от
13.02.2009 г., в сила от 1.01.2010 г. (*) - изм., бр. 32 от 28.04.2009 г., бр. 64 от
5.08.2025 г., в сила от 7.09.2025 г.
(*) (Бел. ред. - относно влизането в сила на изменението на Закона за
административните нарушения и наказания с ДВ, бр. 12 от 13.02.2009 г., виж Параграф
единствен от Закона (ДВ, бр.
32 от 2009 г.)

Глава първа
ОБЩИ РАЗПОРЕДБИ
Чл. 1. (Изм. - ДВ, бр. 59 от 1992 г.) Този закон определя общите правила за
административните нарушения.
Раздел II
Административни наказания
стр. 2 от 38
\fЧл. 12. (4) (*) Заменяването на наказанията не се допуска
освен в случаите, предвидени в чл. 15, алинея 2.

(*) Бел. ред. - Относно допустимостта, виж РЕШЕНИЕ C?733/23 и Европейска практика при
неизпълнение на данъчни задължения.
Чл. 13. (Изм. - ДВ, бр. 59 от 1998 г., бр. 39 от 2011 г.) Текст.
Глава трета
ПРОИЗВОДСТВО ПО УСТАНОВЯВАНЕ НА
АДМИНИСТРАТИВНИТЕ НАРУШЕНИЯ
Раздел VII
(Отм. - ДВ, бр. 59 от 1998 г.)
Преглед по реда на надзора
Чл. 65. (Отм. - ДВ, бр. 59 от 1998 г.).
Глава пета
(Нова - ДВ, бр. 79 от 2005 г.)
ОСОБЕНИ РАЗПОРЕДБИ
Чл. 87. Висящите производства се довършват.
ДОПЪЛНИТЕЛНА РАЗПОРЕДБА
(Нова - ДВ, бр. 10 от 2011 г.)
§ 1. (Нов - ДВ, бр. 10 от 2011 г.) По смисъла на този закон.
ИЗМЕНЕНИЕ НА ДРУГИ ЗАКОНИ
§ 8. Думата "конфискация" се заменя.
Изпълнението на настоящия закон се възлага на министъра на правосъдието.
ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ към Закона за деноминация на
лева
§ 7. Законът влиза в сила от 5 юли 1999 г.
"""


def test_apis_history_line() -> None:
    line = (
        "Обн., ДВ, бр. 92 от 28.11.1969 г., доп., бр. 28 от 9.04.1982 г., в сила от 1.07.1982 "
        "г., изм., бр. 12 от 13.02.2009 г., в сила от 1.01.2010 г. - изм., бр. 32 от "
        "28.04.2009 г., бр. 27 от 10.04.2009 г."
    )
    got = [(d.year, d.number, d.date) for d in parse_history(line)]
    assert got == [
        (1969, 92, "1969-11-28"),
        (1982, 28, "1982-04-09"),
        (2009, 12, "2009-02-13"),
        (2009, 32, "2009-04-28"),
        (2009, 27, "2009-04-10"),
    ]  # "в сила от" dates are not issues


def test_apis_note_without_dv_before_later_issues() -> None:
    assert read_note("Изм. - ДВ, бр. 59 от 1998 г., бр. 39 от 2011 г.").issue == (2011, 39)
    n = read_note("Изм. - ДВ, бр. 59 от 1998 г., отм., бр. 109 от 2020 г., в сила от 23.12.2021 г.")
    assert n.repealed and n.issue == (2020, 109) and n.in_force == "2021-12-23"


def test_apis_repealed_unit_loses_the_closing_full_stop() -> None:
    line, notes = strip_notes("Чл. 65. (Отм. - ДВ, бр. 59 от 1998 г.).")
    assert line == "Чл. 65." and notes[0].repealed


def test_unwrap_apis_layout() -> None:
    lines = unwrap_apis_pdf_text(PDF_TEXT).splitlines()
    assert lines[1].startswith("Обн., ДВ, бр. 92") and lines[1].endswith("в сила от 7.09.2025 г.")
    assert "Глава първа" in lines and "ОБЩИ РАЗПОРЕДБИ" in lines
    assert "Раздел II" in lines and "Административни наказания" in lines
    assert "ПРОИЗВОДСТВО ПО УСТАНОВЯВАНЕ НА АДМИНИСТРАТИВНИТЕ НАРУШЕНИЯ" in lines
    assert "Раздел VII (Отм. - ДВ, бр. 59 от 1998 г.)" in lines
    assert "Глава пета (Нова - ДВ, бр. 79 от 2005 г.)" in lines
    assert "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА (Нова - ДВ, бр. 10 от 2011 г.)" in lines
    assert "ИЗМЕНЕНИЕ НА ДРУГИ ЗАКОНИ" in lines
    assert "Изпълнението на настоящия закон се възлага на министъра на правосъдието." in lines
    assert any(
        ln.startswith("ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ към Закона за деноминация")
        for ln in lines
    )
    text = "\n".join(lines)
    # page numbers, editor's notes and their markers are not law
    assert "стр." not in text and "Бел. ред." not in text and "(*)" not in text
    assert "Чл. 12. (4) Заменяването на наказанията не се допуска освен в случаите" in text


def test_read_apis_seed() -> None:
    doc = read_seed(unwrap_apis_pdf_text(PDF_TEXT), type_word="ЗАКОН")
    assert (doc.history[0].year, doc.history[0].number) == (1969, 92)
    assert (doc.last.year, doc.last.number) == (2025, 64)
    assert doc.dropped == 2  # the transitional provisions of the denomination act
    assert f"Чл. 65. {REPEALED_MARK}" in doc.lines
    act = parse_structure(doc.lines)[0]
    slugs = {path_slug(u.path) for u in act.units}
    assert {"glava-1", "glava-3/razdel-7", "glava-5", "chl-1", "chl-13", "chl-87"} <= slugs
    assert {"dr/par-1", "dr/par-8"} <= slugs
    heads = {path_slug(u.path): u.heading for u in act.units if u.heading}
    assert heads["glava-5"] == "ОСОБЕНИ РАЗПОРЕДБИ"
    assert heads["glava-3/razdel-7"] == "Преглед по реда на надзора"


# pdftotext -layout output of the ЗДСл the Министерство на отбраната prints from Word
# (mod.bg, 2021), shortened
WORD_LAYOUT = """ЗАКОН за държавния служител

Двуезична версия на документа: BG-EN




Обн., ДВ, бр. 67 от 27.07.1999 г., в сила от 28.08.1999 г., изм., бр. 1 от 4.01.2000 г., изм. и доп., бр.
109 от 22.12.2020 г., в сила от 22.12.2020 г.



Глава първа

ОБЩИ ПОЛОЖЕНИЯ


Предмет
\fЧл. 1. С този закон се уреждат възникването, съдържанието и прекратяването на служебните
правоотношения между държавата и държавния служител.

Чл. 2. (1) Основната заплата за най-
ниската длъжност се определя ежегодно.
\f
(2) Длъжностите се определят в класификатора.

Анотирана съдебна практика (8)



Глава десета

(Изм. и доп. - ДВ, бр. 95 от 2003 г.)

КОНТРОЛ

(Загл. изм. - ДВ, бр. 24 от 2006 г.)



Раздел VIIa

Оценяване на изпълнението

ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ

към Закона за държавния бюджет на Република България за 2000 г.
"""  # noqa: E501


def test_word_pdf_layout_text_blocks_headings_and_hyphens() -> None:
    from murtvi.parse.seed import word_pdf_layout_text

    lines = word_pdf_layout_text(WORD_LAYOUT).splitlines()
    assert lines[0] == "ЗАКОН за държавния служител"
    assert lines[1].startswith("Обн., ДВ, бр. 67 от 27.07.1999 г.") and "бр. 109 от" in lines[1]
    assert lines[2] == "Глава първа ОБЩИ ПОЛОЖЕНИЯ"
    assert lines[3] == "Предмет"
    assert lines[5] == "Чл. 2. (1) Основната заплата за най-ниската длъжност се определя ежегодно."
    assert lines[6] == "(2) Длъжностите се определят в класификатора."
    assert lines[7] == (
        "Глава десета (Изм. и доп. - ДВ, бр. 95 от 2003 г.) КОНТРОЛ (Загл. изм. - ДВ, бр. 24 "
        "от 2006 г.)"
    )
    assert lines[8] == "Раздел VIIа Оценяване на изпълнението"  # the Cyrillic "а"
    assert lines[9] == (
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ към Закона за държавния бюджет на Република "
        "България за 2000 г."
    )
    assert not any("Анотирана" in x or "Двуезична" in x for x in lines)


def test_a_ruling_named_before_the_words_it_voids() -> None:
    """ЗДСл чл. 61, ал. 2 (the МО's APIS text): "обявена за противоконституционна от КС на
    РБ, бр. 91 от 2010 г. в частта "…"" voids words, not the алинея."""
    n = read_note(
        "(Нова - ДВ, бр. 95 от 2003 г.; обявена за противоконституционна от КС на РБ, бр. 91 "
        'от 2010 г. в частта "за текущата календарна година")'
    )
    assert not n.voided and n.voided_words == "за текущата календарна година"


def test_a_note_that_never_closes_ends_with_the_act_it_names() -> None:
    """ЗДСл чл. 7, ал. 2, т. 8 in the МО's APIS text: the note's own ")" is missing."""
    clean, notes = strip_notes(
        "8. (нова – ДВ, бр. 103 от 2018 г., в сила от 1.01.2019 г.; обявена за "
        "противоконституционна от КС на РБ, бр. 23 от 2019 г., в редакция след промените, "
        'осъществени с § 14, т. 1, 2 и т. 3, буква "а" от Закона за държавния бюджет на '
        "Република България за 2019 г. (обн., ДВ, бр. 103 от 13.12.2018 г., в сила от "
        "1.01.2019 г.) е упражнило правото си на пенсия"
    )
    assert clean == "8. е упражнило правото си на пенсия"
    assert [(n.voided, n.issue) for n in notes] == [(True, (2019, 23))]
