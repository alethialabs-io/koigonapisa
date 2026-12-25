# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Pre-2003 ДВ issue PDFs (parse.dvpdf): the lines are from ДВ бр. 20/1999 (ЗДвП)."""

from __future__ import annotations

from murtvi.parse.dvpdf import (
    denominate_leva,
    fix_cp1251,
    pdf_material_lines,
    tsv_text,
    tsv_text_columns,
)
from murtvi.parse.structure import parse_structure


def test_fix_cp1251_undoes_latin1_rendering() -> None:
    assert fix_cp1251("ÇÀÊÎÍ") == "ЗАКОН"
    assert fix_cp1251("×ë. 1. “ò. 2” – à") == "Чл. 1. “т. 2” – а"


ISSUE = """УКАЗ № 60
Да се обнародва в “Държавен вестник” Законът за движението по пътищата
ЗАКОН

за движението по пътищата
Г л а в а

п ъ р в а

ОБЩИ ПОЛОЖЕНИЯ
Чл. 1. (1) Този закон урежда правилата за
движение по пътищата, отворени за обществено ползване.
(2) Целта на този закон е да се опазват животът и здравето на участниците в движението по
пътищата.

ВЕСТНИК

Б Р О Й 20

Чл. 2. (1) Водачът на моторно превозно сред-
ство е длъжен по чл. 5, ал.
2. да спре;
2. категория М—мотопеди;
Глава четвърта
ПРАВОСПОСОБНОСТ НА ВОДАЧИТЕ НА
ПЪТНИ ПРЕВОЗНИ СРЕДСТВА
Чл. 3. Когато е очевидно, че това е по-
малко.
ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ
РАЗПОРЕДБИ
§ 12. Законът влиза в сила от 1 септември 1999 г.
Законът е приет от ХХХVIII Народно събрание на 18 февруари 1999 г.
Председател на Народното събрание:
Йордан Соколов
"""


def test_pdf_material_lines_rebuilds_paragraphs() -> None:
    lines = pdf_material_lines(ISSUE, start=r"^УКАЗ № 60$", end=r"^Председател на Народното")
    assert lines[1:5] == ["ЗАКОН", "за движението по пътищата", "Глава първа", "ОБЩИ ПОЛОЖЕНИЯ"]
    assert lines[5] == (
        "Чл. 1. (1) Този закон урежда правилата за движение по пътищата, "
        "отворени за обществено ползване."
    )
    # page furniture dropped, a split word closed up, a wrapped "ал." + "2." kept together
    assert lines[7] == (
        "Чл. 2. (1) Водачът на моторно превозно средство е длъжен по чл. 5, ал. 2. да спре;"
    )
    assert lines[8] == "2. категория М – мотопеди;"
    assert "ПРАВОСПОСОБНОСТ НА ВОДАЧИТЕ НА ПЪТНИ ПРЕВОЗНИ СРЕДСТВА" in lines
    assert "Чл. 3. Когато е очевидно, че това е по-малко." in lines
    assert "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ" in lines
    act = parse_structure(lines)[0]
    assert {"chl-1/al-2", "chl-2/al-1", "chl-3", "pzr/par-12"} <= {u.slug for u in act.units}


def test_tsv_text_keeps_physical_lines_and_hyphens() -> None:
    rows = [
        "level\tpage_num\tpar_num\tblock_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext",
        "1\t3\t0\t0\t0\t0\t0\t0\t595\t842\t-1\t###PAGE###",
        "3\t3\t2\t0\t0\t0\t0\t0\t1\t1\t-1\t###FLOW###",
        "4\t3\t2\t0\t0\t0\t0\t0\t1\t1\t-1\t###LINE###",
        "5\t3\t2\t0\t0\t0\t0\t0\t1\t1\t100\t(3)",
        "5\t3\t2\t0\t0\t1\t0\t0\t1\t1\t100\tïúò-",
        "4\t3\t2\t0\t1\t0\t0\t0\t1\t1\t-1\t###LINE###",
        "5\t3\t2\t0\t1\t0\t0\t0\t1\t1\t100\tíèòå",
    ]
    assert fix_cp1251(tsv_text("\n".join(rows))) == "\n\n(3) път-\nните\n"


ISSUE_2002 = """УКАЗ № 273
ЗАКОН
за изменение и допълнение на Закона за движението по пътищата
§ 1. В чл. 125 т. 6 се изменя така: “6. произшествието е в този слу-
С Т Р . 10
чай, когато по-
малко е по-
мощта им.”
2. Създава се ал. 2: “(2) Глобата е от 50 до 150 лв.”
3. Досегашният § 12 става § 13.
Заключителна разпоредба
§ 2. Законът влиза в сила от деня на обнародването.
Председател на Народното събрание:
Беше оказана помощта.
"""


def test_pdf_material_lines_amending_act() -> None:
    lines = pdf_material_lines(ISSUE_2002, start=r"^УКАЗ № 273$", end=r"^Председател на")
    assert lines[3:8] == [
        "§ 1. В чл. 125 т. 6 се изменя така:",
        # page furniture dropped, "по-малко" keeps its hyphen, "по-мощта" is closed up
        # because the issue spells "помощта" elsewhere
        "„6. произшествието е в този случай, когато по-малко е помощта им.“",
        "2. Създава се ал. 2:",
        "„(2) Глобата е от 50 до 150 лв.“",
        "3. Досегашният § 12 става § 13.",
    ]
    assert lines[8] == "Заключителна разпоредба"  # a lower-case zone heading stays apart


def test_denominate_leva() -> None:
    assert denominate_leva("глоба от 50 000 до 150 000 лв., който") == (
        "глоба от 50 до 150 лв., който"
    )
    assert denominate_leva("глоба от 5000 до 20 000 лв.") == "глоба от 5 до 20 лв."
    assert denominate_leva("глоба до 1 000 000 лв.") == "глоба до 1000 лв."
    assert denominate_leva("такса 2500 лева") == "такса 2,5 лева"
    assert denominate_leva("от 20 до 150 лв.; чл. 1000") == "от 20 до 150 лв.; чл. 1000"


def test_denominate_scaled_leva() -> None:
    # ЗЛЗ чл. 111, ал. 4 (ДВ бр. 62/1999) "не повече от 300 млн. лв.", which the ЗИД of бр.
    # 108/2000 quotes as „300 хил. лв.“
    assert denominate_leva("не повече от 300 млн. лв.") == "не повече от 300 хил. лв."
    assert denominate_leva("до 2 млрд. лв.") == "до 2 млн. лв."
    assert denominate_leva("до 5 хил. лв. и 5000 лв.") == "до 5 лв. и 5 лв."


def test_pdf_material_lines_keeps_hyphen_after_digit() -> None:
    # ДВ бр. 26/2000 (Закон за пътищата), ПЗР § 12: "в 6-" at a line end, "месечен" next
    issue = """УКАЗ № 81
ЗАКОН
за пътищата
§ 12. Министерският съвет приема правил-
ник и наредби за прилагането на закона в 6-
месечен срок от влизането му в сила.
Председател на Народното събрание:
"""
    lines = pdf_material_lines(issue, start=r"^УКАЗ № 81$", end=r"^Председател на")
    assert lines[3] == (
        "§ 12. Министерският съвет приема правилник и наредби за прилагането на закона "
        "в 6-месечен срок от влизането му в сила."
    )


def test_pdf_material_lines_article_headings_on_their_own_lines() -> None:
    # ДВ бр. 48/2000 (ЗЗДет): an article's heading, on one line or two, before "Чл. N."
    issue = """УКАЗ № 159
ЗАКОН
за закрила на детето
Чл. 2. Дете е всяко лице до навършването на 18
години.
Принципи на закрила
Чл. 3. Закрилата се основава на принципи.
Участие на юридически лица
с нестопанска цел
Чл. 9. Юридически лица участват.
Председател на Народното събрание:
"""
    lines = pdf_material_lines(issue, start=r"^УКАЗ № 159$", end=r"^Председател на")
    assert lines[3:9] == [
        "Чл. 2. Дете е всяко лице до навършването на 18 години.",
        "Принципи на закрила",
        "Чл. 3. Закрилата се основава на принципи.",
        "Участие на юридически лица с нестопанска цел",
        "Чл. 9. Юридически лица участват.",
        "Председател на Народното събрание:",
    ]


def test_pdf_material_lines_heading_after_a_sentence_and_a_chapter_word() -> None:
    # ДВ бр. 8/2003 (ЗКФН): at a column break the next article's heading runs on after the
    # last sentence; at a page break "Глава трета, раздел I от …" continues a sentence
    issue = """УКАЗ № 16
ЗАКОН
за Комисията за финансов надзор
Чл. 15. (3) Актовете подлежат на обжалване при съответно прилагане на
Глава трета, раздел I от Закона за администра-
тивното производство.
(5) Обжалването не спира акта. Правомощия на заместник-председателя, ръководещ управление
Чл. 16. (1) Заместник-председателят има право да:
Председател на Народното събрание:
"""
    lines = pdf_material_lines(issue, start=r"^УКАЗ № 16$", end=r"^Председател на")
    assert lines[3:7] == [
        "Чл. 15. (3) Актовете подлежат на обжалване при съответно прилагане на Глава трета, "
        "раздел I от Закона за административното производство.",
        "(5) Обжалването не спира акта.",
        "Правомощия на заместник-председателя, ръководещ управление",
        "Чл. 16. (1) Заместник-председателят има право да:",
    ]


def test_pdf_material_lines_drops_letter_spaced_running_head() -> None:
    # ДВ бр. 12/1996: the running head set letter-spaced, "ДЪР Ж А В ЕН" / "В ЕСТНИК",
    # between the two halves of a hyphenated word
    issue = "\n".join(
        [
            "УКАЗ № 17",
            "ЗАКОН",
            "за държавния финансов контрол",
            "Чл. 1. Ръководителите не могат да се позовават на тайна пред органите на държав-",
            "ДЪР Ж А В ЕН",
            "В ЕСТНИК",
            "ния финансов контрол.",
            "ДЪРЖА В ЕН В ЕСТНИК",
            "Председател на Народното събрание:",
        ]
    )
    lines = pdf_material_lines(issue, start=r"^УКАЗ № 17$", end=r"^Председател на Народното")
    assert lines[3] == (
        "Чл. 1. Ръководителите не могат да се позовават на тайна пред органите на "
        "държавния финансов контрол."
    )


def test_pdf_material_lines_letter_spaced_headings_and_spaced_page_numbers() -> None:
    # ДВ бр. 114/1999 (ЗППЦК): "Д Я Л П Ъ Р В И" and "Г л а в а п е т н а д е с е т а" lose
    # their word breaks; a compound ordinal sets its "и" on a line of its own; a heading in
    # capitals breaks inside a word; the page number spaces its digits ("СТР. 1 2")
    issue = """УКАЗ № 375
ЗАКОН
за публичното предлагане на ценни книжа
Д Я Л П Ъ Р В И
ОБЩИ ПОЛОЖЕНИЯ
Чл. 68. (1) Комисията отнема издаденото разрешение,
СТР. 1 2
ако:
Г л а в а п е т н а д е с е т а
ДРУЖЕСТВА
Чл. 200. Текст.
Г л а в а
д в а д е с е т
и
п ъ р в а
АДМИНИСТРАТИВНОНАКАЗАТЕЛНА ОТ-
ГОВОРНОСТ И ИМУЩЕСТВЕНИ САНКЦИИ
Чл. 221. (1) Който извърши нарушение.
Председател на Народното събрание:
"""
    lines = pdf_material_lines(issue, start=r"^УКАЗ № 375$", end=r"^Председател на")
    assert lines[3:11] == [
        "ДЯЛ ПЪРВИ ОБЩИ ПОЛОЖЕНИЯ",
        "Чл. 68. (1) Комисията отнема издаденото разрешение, ако:",
        "Глава петнадесета",
        "ДРУЖЕСТВА",
        "Чл. 200. Текст.",
        "Глава двадесет и първа",
        "АДМИНИСТРАТИВНОНАКАЗАТЕЛНА ОТГОВОРНОСТ И ИМУЩЕСТВЕНИ САНКЦИИ",
        "Чл. 221. (1) Който извърши нарушение.",
    ]


def test_tsv_text_columns_reads_left_column_first() -> None:
    """Two columns whose flows pdftotext reads right before left: column order puts
    „Чл. 7.“ (left, lower) before „Чл. 8.“ (right, top)."""
    head = "\t".join(["level", "page_num", "par_num", "block_num", "line_num", "word_num",
                      "left", "top", "width", "height", "conf", "text"])  # fmt: skip
    rows = [head, "1\t1\t0\t0\t0\t0\t0\t0\t600\t800\t-1\t###PAGE###"]
    lines = [(320, 50, "Чл. 8."), (320, 60, "текст"), (320, 70, "текст"), (20, 50, "Чл. 6."),
             (20, 400, "Чл. 7."), (20, 410, "текст")]  # fmt: skip
    for i, (x, y, w) in enumerate(lines):
        rows.append(f"5\t1\t{i}\t0\t0\t0\t{x}\t{y}\t200\t10\t95\t{w}")
    got = [x for x in tsv_text_columns("\n".join(rows)).splitlines() if x]
    assert got == ["Чл. 6.", "Чл. 7.", "текст", "Чл. 8.", "текст", "текст"]
