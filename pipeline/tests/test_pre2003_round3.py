# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Pre-2003 reading, round 3: the class E laws whose cut failed or whose amending issues went
unread (docs/research-heldback.md, § 3 b)."""

from __future__ import annotations

from murtvi.bulk import pre2003 as pre
from murtvi.bulk.scan import name_key
from murtvi.parse.dvpdf import column_starts, raw_lines, tsv_text_columns, vocabulary

_TSV_HEAD = "\t".join(["level", "page_num", "par_num", "block_num", "line_num", "word_num",
                       "left", "top", "width", "height", "conf", "text"])  # fmt: skip


def test_articles_an_amending_act_quotes_are_not_its_own() -> None:
    """ДВ бр. 110/1996, § 12 on the Закон за тютюна: the new глава's opening quote is set as
    „“ Г л а в а“ before the letter-spaced heading, so „Чл. 18а.“ stands bare after the §;
    it is the amended law's article, not the ЗИД's first („чл. 18а after чл. 0“)."""
    lines = ["УКАЗ № 1", "§ 1. В чл. 18 думите „тютюн“ се заменят с „суров тютюн“.",
             "§ 2. Създава се нова глава шеста:", "“ Глава шеста",
             "ПРЕМИРАНЕ НА ТЮТЮНОПРОИЗВОДИТЕЛИТЕ",
             "Чл. 18а. (1) За регулиране производството на тютюн се предоставя премия.",
             "Чл. 18б. Премията се изплаща.“",
             "§ 3. Законът влиза в сила от деня на обнародването му.",
             "Председател на Народното събрание: Благовест Сендов"]  # fmt: skip
    assert pre.check(lines, amending=True) == []
    # a law's own articles still run, before its §§
    assert pre.check(["УКАЗ № 1", "Чл. 2. Две.", *lines[1:]], amending=True) == [
        "чл. 2 after чл. 0"
    ]


def test_columns_by_their_gutter() -> None:
    """ДВ бр. 112/2002, p. 2: the left column's centred headings and „ОФИЦИАЛЕН РАЗДЕЛ“ over
    the gutter left no gap between left edges wider than a sixth of the page; the strip no
    line (but that one) crosses is the gutter, and „Чл. 1“–„Чл. 3“ come before „Чл. 4“."""
    left = [(78, 82, 284, "ОФИЦИАЛЕН РАЗДЕЛ"), (137, 137, 207, "УКАЗ № 402"),
            (152, 290, 195, "ЗАКОН"), (78, 302, 268, "за Националната агенция за приходите"),
            (125, 318, 168, "Глава първа"), (78, 359, 284, "Чл. 1. Този закон урежда."),
            (64, 370, 284, "продължение"), (78, 380, 284, "Чл. 2. Агенцията е юридическо"),
            (64, 390, 284, "лице."), (78, 400, 284, "Чл. 3. Агенцията:")]  # fmt: skip
    right = [(330, 102, 532, "7. води регистър;"), (312, 112, 532, "продължение"),
             (374, 303, 417, "Глава втора"), (326, 344, 532, "Чл. 4. (1) Органи на управление"),
             (312, 355, 532, "са съветът и директорът.")]  # fmt: skip
    lines = [(a, t, b, x) for a, t, b, x in left + right]
    lines[0] = (222, 82, 363, "ОФИЦИАЛЕН РАЗДЕЛ")  # centred over the page, narrower than half
    assert [round(s) for s in column_starts(lines, 595)] == [64, 312]
    rows = [_TSV_HEAD, "1\t1\t0\t0\t0\t0\t0\t0\t595\t842\t-1\t###PAGE###"]
    for i, (a, t, b, x) in enumerate(lines):
        rows.append(f"5\t1\t{i}\t0\t0\t0\t{a}\t{t}\t{b - a}\t10\t95\t{x}")
    got = [x for x in tsv_text_columns("\n".join(rows)).splitlines() if x.startswith("Чл.")]
    assert [x[:6] for x in got] == ["Чл. 1.", "Чл. 2.", "Чл. 3.", "Чл. 4."]


def test_one_column_of_short_lines_is_one_column() -> None:
    """A page set in one column: its short lines (a heading, a paragraph's last line) leave
    no column of their own."""
    lines = [(64, 10 * k, 530, "широк ред") for k in range(20)]
    lines += [(64, 300, 120, "край."), (250, 320, 340, "Заглавие"), (64, 340, 140, "край.")]
    assert len(column_starts(lines, 595)) == 1


def test_an_ukaz_whose_decree_is_set_elsewhere() -> None:
    """ДВ бр. 44/1999: „УКАЗ № 135“, then the act's heading; its decree („Да се обнародва …“)
    the text layer sets 50 lines below, past the chair's line."""
    text = "\n".join(["УКАЗ № 134", "П О С Т А Н О В Я В А М :",
                      "Да се обнародва в „Държавен вестник“ Законът за ратифициране на",
                      "Споразумението, приет от ХХХVIII Народно събрание", "Член единствен. Текст.",
                      "Председател на Народното събрание:", "Йордан Соколов", "",
                      "УКАЗ № 135", "", "ЗАКОН", "", "за изменение и допълнение на Закона за Бъл-",
                      "гарския Червен кръст (ДВ, бр. 87 от 1995 г.)", "",
                      "§ 1. В чл. 4, т. 6 след думата „страната“ се добавя „на бежанци“.",
                      "Председател на Народното събрание:", "Йордан Соколов", "", "РЕШЕНИЕ",
                      "Да се обнародва в „Държавен вестник“ Законът за изменение и",
                      "допълнение на Закона за Българския Червен кръст, приет от"])  # fmt: skip
    raw = raw_lines(text)
    bs = pre.blocks(raw)
    assert [(b.index, b.title) for b in bs] == [
        (0, "Законът за ратифициране на Споразумението"),
        (1, "Законът за изменение и допълнение на Закона за Българския Червен кръст"),
    ]
    keys = {name_key("Закон за Българския Червен кръст")}
    c = pre.cut(raw, bs[1], (44, 1999), vocabulary(raw), amending=True)
    assert c.problems == [] and pre.amends(bs[1], c.lines, keys)


def test_an_item_of_a_long_repeal_list() -> None:
    """ДВ бр. 86/1999, the Закон за техническите изисквания към продуктите: „Отменят се: 1.
    Закона за стандартизацията (… a long note …). 2. Член 9 от Закона за здравословни и
    безопасни условия на труд (ДВ, бр. 124 от 1997 г.).“ — the verb 300 characters away."""
    note = "; ".join(f"изм., бр. {k} от 199{k % 10} г." for k in range(10, 40))
    lines = ["§ 7. Отменят се:", f"1. Законът за стандартизацията (ДВ, бр. 1 от 1990 г.; {note}).",
             "2. Член 9 от Закона за здравословни и безопасни условия на труд (ДВ, бр. 124 от "
             "1997 г.).", "§ 8. Законът влиза в сила."]  # fmt: skip
    keys = {name_key("Закон за здравословни и безопасни условия на труд")}
    assert pre.touches(lines, keys)
    # the law named in a § that repeals another's provisions only
    assert not pre.touches(["§ 7. Отменят се:", f"1. Наредба № 3 ({note}).",
                            "§ 8. Контролът по Закона за здравословни и безопасни условия на "
                            "труд се осъществява от инспекцията."], keys)  # fmt: skip


def test_a_name_misprinted_by_a_letter() -> None:
    """ДВ бр. 111/2001, § 55: „В чл. 115 от Закона за морските пространства, вътрешните водни
    пътища и пристанища на Република България (ДВ, бр. 12 от 2000 г.) …“ — „пристанищата“."""
    keys = {name_key("Закон за морските пространства, вътрешните водни пътища и пристанищата "
                     "на Република България")}  # fmt: skip
    b = pre.Block(0, 0, 1, "Законът за бюджета на държавното обществено осигуряване за 2002 г.",
                  True)  # fmt: skip
    lines = ["§ 55. В чл. 115 от Закона за морските пространства, вътрешните водни пътища и "
             "пристанища на Република България (ДВ, бр. 12 от 2000 г.) ал. 3 се "
             "отменя."]  # fmt: skip
    assert pre.amends(b, lines, keys)


def test_rulings_and_corrections_of_an_issue() -> None:
    """ДВ бр. 51/1996: the ruling of the Конституционен съд on the ЗАТУРБ, its operative part;
    ДВ бр. 49/1996 and 92/1995: corrections of a law („„Държавен вестник““ in quotes)."""
    text = "\n".join(["КОНСТИТУЦИОНЕН СЪД", "", "РЕШЕНИЕ № 8", "от 6 юни 1996 г.", "",
                      "по конституционно дело № 7 от 1996 г.", "",
                      "Конституционният съд в състав: председател—Асен Манов.",
                      "Искането е за чл. 34 от Закона за административно-териториалното",
                      "устройство на Република България.",
                      "Р Е Ш И :", "Обявява за противоконституционни разпо-",
                      "редбите на чл. 34, т. 1 и 2 и чл. 35, ал. 1 от Закона",
                      "за административно-териториалното устройс-",
                      "тво на Република България (ДВ, бр. 63 от 1995 г.).",
                      "Председател: Асен Манов", "", "НЕОФИЦИАЛЕН РАЗДЕЛ",
                      "Поправка. В Закона за „Държавен вестник“ (ДВ, бр. 89 от 1995 г.) в чл. 3",
                      "думата „броя“ да се чете „брой“.", "$ '$",
                      "Поправка. Министерският съвет прави поправка в ПМС № 239 от 1999 г.",
                      "10890", "",
                      "Поправка. В Закона за чистотата на атмосферния въздух (ДВ, бр. 45 от",
                      "1996 г.) в",
                      "чл. 24, т. 1 думите „чл. 20“ да се четат „чл. 19“."])  # fmt: skip
    raw = raw_lines(text)
    vocab = vocabulary(raw)
    ks, dv, air = pre.rulings_and_corrections(raw, 3)
    assert (ks.kind, ks.index, ks.title) == (
        "ks",
        3,
        "Решение № 8 от 6 юни 1996 г. по конституционно дело № 7 от 1996 г.",
    )
    c = pre.cut(raw, ks, (51, 1996), vocab, amending=True)
    assert c.lines[0].startswith("РЕШЕНИЕ № 8 от 6 юни 1996 г.") and c.problems == []
    assert not any("Искането" in x for x in c.lines)
    assert pre.amends(ks, c.lines, {name_key("Закон за административно-териториалното "
                                             "устройство на Република България")})  # fmt: skip
    assert pre._entry(c, {})["short"] == "Решение № 8 на КС"
    c = pre.cut(raw, dv, (92, 1995), vocab, amending=True)
    assert dv.title == "Поправка в Закона за „Държавен вестник“ (ДВ, бр. 89 от 1995 г.)"
    assert c.lines == ["Поправка. В Закона за „Държавен вестник“ (ДВ, бр. 89 от 1995 г.) в чл. 3 "
                       "думата „броя“ да се чете „брой“."]  # fmt: skip
    assert c.problems == []
    assert pre.amends(dv, c.lines, {name_key("Закон за „Държавен вестник“")})
    c = pre.cut(raw, air, (49, 1996), vocab, amending=True)
    assert c.lines == ["Поправка. В Закона за чистотата на атмосферния въздух (ДВ, бр. 45 от 1996 "
                       "г.) в чл. 24, т. 1 думите „чл. 20“ да се четат „чл. 19“."]  # fmt: skip
    assert not pre.amends(air, c.lines, {name_key("Закон за „Държавен вестник“")})


def test_designators_as_a_text_layer_spaces_them() -> None:
    """ДВ бр. 64/2000 (ЗПУ): „Ч л . 2 0 . (1)“ and „§ 7 .“; бр. 111/2001: „§ 17.(1)“. As
    they were, „Чл. 20“ ran into чл. 19 and „§ 17“ was no § („чл. 21 after чл. 19“)."""
    assert pre.designators("Ч л . 2 0 . (1) Пощенските оператори са") == (
        "Чл. 20. (1) Пощенските оператори са"
    )
    assert pre.designators("§ 7 . Специалната куриерска служба") == (
        "§ 7. Специалната куриерска служба"
    )
    assert (
        pre.designators("§ 17.(1) Вземанията на държавата") == "§ 17. (1) Вземанията на държавата"
    )
    assert pre.designators("Чл. 5. Текст по чл. 2 0 .") == "Чл. 5. Текст по чл. 2 0 ."


def test_sections_another_act_quotes_between_the_acts_own() -> None:
    """ДВ бр. 67/1999, ЗГР: its § 5 sets out §§ 13 – 22 of the ЗБДС, their „ lost; its own § 6
    follows. A § missing at a zone's end is still found, though the next zone has it."""
    lines = ["УКАЗ № 1", "Чл. 1. Едно.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             *[f"§ {k}. Текст." for k in range(1, 6)],
             *[f"§ {k}. Нов текст на друг закон." for k in range(13, 23)],
             "§ 6. Разпоредбите на чл. 89 – 99 влизат в сила.", "§ 7. Изпълнението се възлага.",
             "Председател на Народното събрание: Й. Соколов"]  # fmt: skip
    assert pre.check(lines, amending=False) == []
    gap = ["УКАЗ № 1", "Чл. 1. Едно.", "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ", "§ 1. Едно.", "§ 3. Три.",
           "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 1. Едно.", "§ 2. Две.",
           "Председател на Народното събрание: Й. Соколов"]  # fmt: skip
    assert pre.check(gap, amending=False) == ["§ 3 after § 1"]
    # ДВ бр. 27/2000 on the ЗЧАВ: § 21 creates the act's § 4б, its § 22 is past the ЗИД's
    # own zone heading
    zid = ["УКАЗ № 1", *[f"§ {k}. В чл. {k} думата „а“ се заменя с „б“." for k in range(1, 21)],
           "§ 21. В допълнителните разпоредби се създава § 4б:", "§ 4б. Нов параграф.",
           "Преходни и заключителни разпоредби", "§ 22. Законът влиза в сила.",
           "Председател на Народното събрание: Й. Соколов"]  # fmt: skip
    assert pre.check(zid, amending=True) == []


def test_a_decree_title_without_the_running_head() -> None:
    """ДВ бр. 69/1999: „Законът за изменение и допълнение на Закона за СТР. 2 ДЪР Ж АВЕН
    ВЕСТНИК местното самоуправление …“ — the page's head between two lines of the decree."""
    raw = raw_lines("\n".join(["УКАЗ № 1", "П О С Т А Н О В Я В А М :",
                               "Да се обнародва в „Държавен вестник“ Законът за изменение и",
                               "допълнение на Закона за", "СТР. 2", "ДЪР Ж АВЕН ВЕСТНИК",
                               "местното самоуправление и местната администрация, приет",
                               "Председател на Народното събрание: Й. Соколов"]))  # fmt: skip
    (b,) = pre.blocks(raw)
    assert b.title == ("Законът за изменение и допълнение на Закона за местното самоуправление "
                       "и местната администрация")  # fmt: skip


def test_an_ocr_issue_is_read_in_column_order_too() -> None:
    """ДВ бр. 10/1990, a scan: tesseract's reading order runs one column's „Чл. 7.“ before
    the other's „Чл. 6.“; the word boxes of the same pass give the column order, the
    second reading tried (:meth:`Reader.best`)."""
    from typing import Any, cast

    ukaz = ["УКАЗ № 130", "Да се обнародва в „Държавен вестник“ Законът за събранията.", ""]
    first = "\n".join([*ukaz, "Чл. 1. Едно.", "Чл. 3. Три.", "Чл. 2. Две.", "Председател на "
                       "Великото народно събрание: Н. Тодоров"])  # fmt: skip
    cols = "\n".join([*ukaz, "Чл. 1. Едно.", "Чл. 2. Две.", "Чл. 3. Три.", "Председател на "
                      "Великото народно събрание: Н. Тодоров"])  # fmt: skip
    rd = pre.Reader(cast(Any, None), [], text_of=lambda p: "", ocr=lambda p: (first, cols))
    ip = pre.IssuePdf(10, 1990, "1990-02-02", 1, ocr=True)
    rd._variants[(10, 1990)] = [rd._variant(first)]
    rd._ocr_columns[(10, 1990)] = cols
    assert rd.variants(ip) == 2
    keys = {name_key("Закон за събранията")}
    assert rd.find(ip, keys, amending=False)[0].problems == ["чл. 3 after чл. 1",
                                                             "чл. 2 after чл. 3"]  # fmt: skip
    (c,) = rd.best(ip, keys, amending=False)
    assert c.problems == [] and c.columns


def test_ocr_digits_a_run_wants() -> None:
    """ДВ бр. 10/1990 by OCR: „Чл. 8. (1)“ between чл. 5 and чл. 7 is чл. 6; „Чл. 12 (1)“ lost
    its dot. A number that is no lookalike, or a run that does not go on, stays."""
    text = pre.ocr_numbers("Чл. 12 (1) Когато времето\nЧл. 13. (1) Председателят")
    assert text.splitlines()[0] == "Чл. 12. (1) Когато времето"
    # ДВ бр. 27/1993: a speck before „Чл. 9.“, „Ч“ read as a quote in „Чл. 14.“
    got = pre.ocr_numbers("- Чл. 9. Изобретението\n“л. 14. (1) Правото на патент").splitlines()
    assert got == ["Чл. 9. Изобретението", "Чл. 14. (1) Правото на патент"]
    lines = ["Чл. 4. Четири.", "Чл. 5. Пет.", "Чл. 8. (1) Шест.", "Чл. 7. Седем.", "§ 1. Едно."]
    assert pre.ocr_sequence(lines)[2] == "Чл. 6. (1) Шест."
    assert pre.ocr_sequence(["Чл. 5. Пет.", "Чл. 9. Шест.", "Чл. 7. Седем."])[1] == "Чл. 9. Шест."
    assert pre.ocr_sequence(["Чл. 5. Пет.", "Чл. 8. Осем.", "Чл. 9. Девет."])[1] == "Чл. 8. Осем."
    # ДВ бр. 56/1993: a speck read as a quote before the article the run wants
    speck = ["Чл. 27. А.", "„Чл. 28. Авторското право.", "Чл. 29. Б.", "„Чл. 5. Цитат.“",
             "Чл. 30. В.", "Чая. 31. Лицата.", "Чл. 32. Г.", "Чл. о3.С прехвърлянето.",
             "Чл. 34.Лицето.", "Чл. 35. Д."]  # fmt: skip
    assert pre.ocr_numbers("\n".join(speck)).splitlines() == [
        "Чл. 27. А.", "Чл. 28. Авторското право.", "Чл. 29. Б.", "„Чл. 5. Цитат.“", "Чл. 30. В.",
        "Чл. 31. Лицата.", "Чл. 32. Г.", "Чл. 33. С прехвърлянето.", "Чл. 34. Лицето.",
        "Чл. 35. Д."]  # fmt: skip
    chair = "Председател на Великото народно събрание: Н. Тодоров"
    decree = "Да се обнародва в „Държавен вестник“ Законът за събранията."
    act = ["УКАЗ № 130", decree, "Чл. 1. Едно.", "Чл. 2. Две.", "Чл. 3. Три.", *lines, chair]
    raw = raw_lines("\n".join(act))
    (b,) = pre.blocks(raw)
    assert pre.cut(raw, b, (10, 1990), vocabulary(raw), amending=False).problems != []
    assert pre.cut(raw, b, (10, 1990), vocabulary(raw), amending=False, ocr=True).problems == []


def test_a_scans_other_acts_beside_its_hand_checked_one() -> None:
    """ДВ бр. 42/2001, a scan: the ЗИД of the ЗЧРБ is checked by hand (data/dvpdf/hand); the
    Закон за занаятите of the same issue is read by OCR beside it, where before the issue
    had the hand-checked act only."""
    from pathlib import Path
    from typing import Any, cast

    filler = " ".join(["Занаятчийската дейност се упражнява от занаятчии."] * 60)
    ocr = "\n".join(["ДЪРЖАВЕН ВЕСТНИК", "БРОЙ 42", "УКАЗ № 105",
                     "Да се обнародва в „Държавен вестник“ Законът за занаятите, приет от",
                     "ХХХVIII Народно събрание", "Чл. 1. Този закон урежда занаятите.",
                     "Чл. 2. " + filler,
                     "Председател на Народното събрание: Й. Соколов"])  # fmt: skip
    hand = [pre.HandText("2001-042-zid-zchrb.txt", "Законът за изменение и допълнение на "
                         "Закона за чужденците в Република България",
                         "УКАЗ № 104\n§ 1. В чл. 2 думата „а“ се заменя с „б“.\n"
                         "Председател на Народното събрание: Й. Соколов")]  # fmt: skip
    rd = pre.Reader(cast(Any, None), [], text_of=lambda p: "", ocr=lambda p: ocr)
    ip = pre.IssuePdf(42, 2001, "2001-04-27", 3771, ocr=True, hand=True)
    base = rd._ocr_base(Path("issue.pdf"), ip)
    assert base is not None
    rd._variants[(42, 2001)] = [pre.hand_variant(hand, base)]
    (c,) = rd.find(ip, {name_key("Закон за занаятите")}, amending=False)
    assert c.title == "Закон за занаятите" and c.problems == [] and not c.hand
    assert pre.Reader(cast(Any, None), [], text_of=lambda p: "")._ocr_base(Path("x"), ip) is None


def test_an_amending_acts_sections_and_a_law_named_with_another_ending() -> None:
    """ДВ бр. 25/2001 by OCR, the ЗИД of the Кодекс на труда: „51. В чл. 1, ал. 3 …“, „8 18.
    Член 59 …“, „5 19. Създава се нов чл. 60:“ are its § 1, § 18, § 19, and „Чл. 60.“ the
    article it quotes; its „5112. Вчл. 10, ал. 4 от Закона за Конституционния съд (ДВ, бр.
    67 от 1991 г.) … се заменя …“ amends the Закон за Конституционен съд."""
    lines = ["51. В чл. 1, ал. 3 се изменя така:", "§ 2. В чл. 2 думата „а“ се заличава.",
             *[f"§ {k}. Текст." for k in range(3, 18)], "8 18. Член 59 се изменя така:",
             "5 19. Създава се нов чл. 60:", "Чл. 60. Всяка от страните.",
             "5 20. Законът влиза в сила."]  # fmt: skip
    fixed = pre.ocr_sections(lines)
    assert [x[:5] for x in (fixed[0], fixed[17], fixed[18], fixed[20])] == [
        "§ 1. ", "§ 18.", "§ 19.", "§ 20."]  # fmt: skip
    assert fixed[19] == "Чл. 60. Всяка от страните."
    assert pre.check(["УКАЗ № 44", *fixed, "Председател на Народното събрание: Й. Соколов"],
                     amending=True) == []  # fmt: skip
    keys = {name_key("Закон за Конституционен съд")}
    zks = ["§ 112. Вчл. 10, ал. 4 от Закона за Конституционния съд (ДВ, бр. 67 от 1991 г.) "
           "накрая точката се заменя със запетая."]  # fmt: skip
    assert pre.touches(zks, keys)
    assert not pre.touches(["§ 3. Съдът по Закона за конституционните съдилища се заменя."],
                           keys)  # fmt: skip


def test_a_stray_quote_ends_at_the_acts_next_article() -> None:
    """ДВ бр. 10/1990 by OCR: „Чл. 5. Събрания, „митинги и манифестации …“ — a „ never closed
    hid чл. 6 („чл. 7 after чл. 5“). Quoted articles of another act stay out."""
    lines = ["УКАЗ № 130", "Чл. 4. Четири.", "Чл. 5. Събрания, „митинги и манифестации се",
             "провеждат свободно.", "Чл. 6. (1) В събрания могат да участват.",
             "Чл. 7. Седем.", "§ 1. В Закона за народната милиция се създава чл. 15:",
             "„Чл. 15. Нов член.", "Чл. 16. Друг.“", "§ 2. Законът влиза в сила.",
             "Председател на Великото народно събрание: Н. Тодоров"]  # fmt: skip
    assert "Чл. 6. (1) В събрания могат да участват." in pre.own_lines(lines)
    assert pre.check(["Чл. 1. Едно.", "Чл. 2. Две.", "Чл. 3. Три.", *lines[1:]],
                     amending=False) == []  # fmt: skip


def test_an_ocr_issue_known_by_its_date() -> None:
    """ДВ бр. 17/1991 by OCR: the masthead's number is lost („Брой“), its date is read."""
    lines = ["РЕПУБЛИКА БЪЛГАРИЯ", "ЗДЪРЖАВЕН ВЕСТНИК“;", "Брой", "Петък, 1 март 1991 г."]
    head = "\n".join(lines)
    assert not pre.names_issue(head, 17)
    assert pre.names_date(head, "1991-03-01")
    assert not pre.names_date(head, "1991-03-08") and not pre.names_date(head, "")


def test_this_law_repeals_a_chapter_of_another() -> None:
    """ДВ бр. 130/1998, the Закон за администрацията, § 9: „Този закон отменя глава девета
    „Област“ от Закона за местното самоуправление и местната администрация (обн., …)“."""
    keys = {name_key("Закон за местното самоуправление и местната администрация")}
    lines = ["§ 9. Този закон отменя глава девета „Област“ от Закона за местното самоуправление "
             "и местната администрация (обн., ДВ, бр. 77 от 1991 г.).",
             "§ 10. Изпълнението на този закон се възлага на министъра."]  # fmt: skip
    assert pre.touches(lines, keys)


def test_a_decree_the_ocr_glued() -> None:
    """ДВ бр. 108/2001 by OCR: „Да се обнародвав „Държавен вестник“ Законът за …“."""
    raw = raw_lines("\n".join(["УКАЗ е 284", "ПОСТАНОВЯВАМ:",
                               "Да се обнародвав „Държавен вестник“ За-",
                               "конът за изменение и допълнение на Закона",
                               "за енергетиката, приет от ХХХIХ Народно събрание",
                               "§ 1. Текст.",
                               "Председател на Народното събрание: О. Герджиков"]))  # fmt: skip
    (b,) = pre.blocks(raw)
    assert b.title == "Законът за изменение и допълнение на Закона за енергетиката"


def test_one_block_cut_two_ways_gets_two_files() -> None:
    """ДВ бр. 34/2001: the same block cut for two laws with two texts; each law's pinned
    sha256 matches its own file."""
    from typing import Any, cast

    rd = pre.Reader(cast(Any, None), [], text_of=lambda p: "")
    ip = pre.IssuePdf(34, 2001, "2001-04-10", 1, id_file_att=7, sha256="x")
    a = pre.Cut(issue=(34, 2001), block=2, title="Закон", lines=["§ 1. Едно."])
    b = pre.Cut(issue=(34, 2001), block=2, title="Закон", lines=["51. Едно."])
    sa, sb, sa2 = rd.keep(ip, a), rd.keep(ip, b), rd.keep(ip, a)
    assert sa["text"] == sa2["text"] == "dvpdf/auto/2001-034-2.txt"
    assert sb["text"] == "dvpdf/auto/2001-034-2-2.txt"
    assert rd.texts[sb["text"]] == "51. Едно.\n" and sa["textSha256"] != sb["textSha256"]


def test_a_laws_title_as_the_issue_pdfs_set_it() -> None:
    """ДВ бр. 83/1999: „ВАЛУТЕН ЗАКОН“; бр. 27/1993 by OCR: „ЗАКОН ЗА ПАТЕНТИТЕ“ on one line —
    the export found no base act in either cut. „ПРИЛОЖИМ ЗАКОН“ inside an act stays a
    heading."""
    from murtvi.parse.structure import parse_structure

    lines = ["УКАЗ № 271", "Да се обнародва …", "ВАЛУТЕН ЗАКОН", "Предмет",
             "Чл. 1. Този закон урежда.", "ПРИЛОЖИМ ЗАКОН", "Чл. 2. Две."]  # fmt: skip
    (vz,) = parse_structure(lines)
    assert (vz.title, vz.kind, len(vz.units)) == ("Валутен закон", "zakon", 2)
    (zp,) = parse_structure(["ЗАКОН ЗА ПАТЕНТИТЕ", "Глава първа", "Чл. 1. (1) Едно."])
    assert (zp.title, zp.amending) == ("Закон за патентите", False)


def test_a_corrections_title_with_its_promulgation_note() -> None:
    """ДВ бр. 34/2001: „Поправка. В Закона за закрила и развитие на културата, приет на 19 май
    1999 г. (обн., ДВ, бр. 50 от 1999 г.; …), в чл. 30, ал. 4 текстът „…“ да се чете „…“.“"""
    raw = raw_lines("Поправка. В Закона за закрила и развитие на културата, приет на 19 май "
                    "1999 г. (обн., ДВ, бр. 50 от 1999 г.), в чл. 30, ал. 4 текстът „а“ да се "
                    "чете „б“.")  # fmt: skip
    (b,) = pre.rulings_and_corrections(raw, 0)
    assert b.title == ("Поправка в Закона за закрила и развитие на културата, приет на 19 май "
                       "1999 г. (обн., ДВ, бр. 50 от 1999 г.)")  # fmt: skip


def test_ocr_glue_of_a_point_and_its_conjunctions() -> None:
    """ДВ бр. 34/2001, ЗСН чл. 77: „по чл. 66, т. 4, 5 ибичл. 67, ал. 1“ is „т. 4, 5 и 6 и чл.
    67“; read as it was, „ал. 3, т. 1 и 2“ went to чл. 77 (sample of round 3, a false
    finding)."""
    from murtvi.parse.dvpdf import ocr_glue

    assert (
        ocr_glue("по чл. 66, т. 4, 5 ибичл. 67, ал. 1") == "по чл. 66, т. 4, 5 и 6 и чл. 67, ал. 1"
    )
    assert ocr_glue("свидетелства и бичове") == "свидетелства и бичове"
