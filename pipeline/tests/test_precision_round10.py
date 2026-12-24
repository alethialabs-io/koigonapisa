# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Precision round 10 (`scale-precision-10`, docs/SCALE.md): rebuild misses that left a wrong
text on the site, each with the ДВ wording that called for it."""

from __future__ import annotations


def test_several_chapters_renumbered_at_once() -> None:
    """ДВ бр. 110/1996 on ЗТТИ: „§ 12. Създава се нова глава шеста: “ Г л а в а шеста ПРЕМИРАНЕ
    … Чл. 18а. …“ and „§ 13. Досегашните глави шеста, седма, осма и девета стават съответно
    седма, осма, девета и десета.“: the old chapters move up, the new шеста holds чл. 18а
    (ЗТТСТИ ПЗР § 3 → чл. 18а was dangling)."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, ZID, src

    base = ["ЗАКОН", "за примерните препратки", "Глава пета", "ИЗКУПУВАНЕ",
            "Чл. 18. Изкупува се.", "Глава шеста", "ФОНД „ТЮТЮН“", "Чл. 19. Фондът.",
            "Глава седма", "ОБРАБОТКА", "Чл. 20. Обработва се."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 11. В чл. 18 думата „се“ се заличава.",
           "§ 12. Създава се нова глава шеста: “ Г л а в а", "шеста",
           "ПРЕМИРАНЕ НА ТЮТЮНОПРОИЗВОДИТЕЛИТЕ",
           "Чл. 18а. (1) Предоставя се премия.", "(2) Премията се определя.“",
           "§ 13. Досегашните глави шеста и седма стават съответно седма и осма.",
           "§ 14. Член 19 се изменя така:", "„Чл. 19. Фондът има приходи.“",
           "Законът е приет от 37-о Народно събрание на 18 декември 1996 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 101, "1993-11-30"), base),
        amendments=[(src("zid-1996-110", 110, "1996-12-31", ZID), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = {s: x[-1].node for s, x in c.history.versions.items()}
    assert live["glava-6"].heading == "ПРЕМИРАНЕ НА ТЮТЮНОПРОИЗВОДИТЕЛИТЕ"
    assert live["glava-7"].heading == "ФОНД „ТЮТЮН“" and live["glava-8"].heading == "ОБРАБОТКА"
    assert live["chl-18a/al-1"].text == "Предоставя се премия."
    assert live["chl-18a"].parent == "glava-6" and live["chl-19"].parent == "glava-7"
    assert live["chl-19"].text == "Фондът има приходи."


def test_a_list_of_chapter_ordinals() -> None:
    from murtvi.parse.amending import _headings_renumber

    got = _headings_renumber("Досегашните глави шеста, седма, осма и девета стават "
                             "съответно седма, осма, девета и десета.")  # fmt: skip
    assert got is not None
    assert [p[0].n for p in got[0]] == [6, 7, 8, 9] and [p[0].n for p in got[1]] == [7, 8, 9, 10]
    got = _headings_renumber("Досегашните глави двадесет и трета и двадесет и четвърта стават "
                             "глави двадесет и пета и двадесет и шеста.")  # fmt: skip
    assert got is not None and [p[0].n for p in got[1]] == [25, 26]


def test_a_range_repealed_whose_end_went_before() -> None:
    """ДВ бр. 22/2010, § 39 on ЗКВНВП: „Членове 45а – 45в се отменят.“ where чл. 45в was
    repealed by бр. 55/2007, § 26: чл. 45а and 45б go; the step does not fail on чл. 45в."""
    from tests.test_heldback_round1 import _live, _ok, _run

    st, steps = _run(
        ["Чл. 45. Нула.", "Чл. 45а. Едно.", "Чл. 45б. Две.", "Чл. 45в. Три.", "Чл. 46. Четири."],
        ["§ 1. Член 45в се отменя.", "§ 2. Членове 45а – 45в се отменят."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert "chl-45a" not in live and "chl-45b" not in live and "chl-45v" not in live
    assert live["chl-45"] == "Нула." and live["chl-46"] == "Четири."


def test_new_paras_opened_on_the_instructions_line_and_a_sec_run_into_new_text() -> None:
    """ДВ бр. 26/2003 on ЗПУ: „4. Създават се ал. 5, 6 и 7: „(5) …“ on one line, „(6) …“ and
    „(7) ….““ on the lines below (§ 34, чл. 59); „„7. спазват … хората.“ § 11. В чл. 23 се
    създават ал. 3 и 4: „(3) …“ (§§ 10 – 11): the next § run into the new text's last line.
    Before, ал. 6 and 7 were glued into ал. 5, and § 11 into чл. 20, ал. 1, т. 7."""
    from tests.test_heldback_round1 import _live, _ok, _run

    st, steps = _run(
        ["Чл. 20. (1) Операторите са длъжни да:", "1. работят;",
         "Чл. 23. (1) Едно.", "(2) Две.",
         "Чл. 59. (1) Заявление.", "(2) Към него:", "1. документ;", "(3) Комисия.",
         "(4) Заседания."],
        ["§ 10. В чл. 20, ал. 1 се правят следните изменения и допълнения:",
         "1. Създава се т. 2:",
         "„2. спазват изискванията за опазване на околната среда.“ § 11. В чл. 23 се "
         "създават ал. 3 и 4: „(3) При приемане всеки отговаря.",
         "(4) Операторите отговарят солидарно.“",
         "§ 34. В чл. 59 се правят следните изменения и допълнения:",
         "1. В ал. 1 след думата „Заявление“ се добавя „по образец“.",
         "2. Създават се ал. 5, 6 и 7: „(5) Комисията разглежда заявлението.",
         "(6) Комисията уведомява заявителя.",
         "(7) Правата възникват от вписването.“",
         "§ 35. Създава се чл. 59а:", "„Чл. 59а. Отказ.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-20/al-1/t-2"] == "спазват изискванията за опазване на околната среда."
    assert live["chl-23/al-3"] == "При приемане всеки отговаря."
    assert live["chl-23/al-4"] == "Операторите отговарят солидарно."
    assert live["chl-59/al-5"] == "Комисията разглежда заявлението."
    assert live["chl-59/al-6"] == "Комисията уведомява заявителя."
    assert live["chl-59/al-7"] == "Правата възникват от вписването."


def test_ocr_lists_and_a_sec_sign_read_as_a_digit_in_a_citation() -> None:
    """Base texts of scans whose citations the OCR spoiled (AI review round 9's false list)."""
    from murtvi.parse.dvpdf import ocr_glue

    # ЗУКТС чл. 16, т. 2 (ДВ бр. 21/1990)
    assert ocr_glue("изискванията на членове 3, 4, 11, ал, 2и Зи чл. 14, както") == (
        "изискванията на членове 3, 4, 11, ал. 2 и 3 и чл. 14, както"
    )
    # ЗСН чл. 13, ал. 2 (ДВ бр. 34/2001)
    assert ocr_glue("(2) Решенията по ал. 1, т. 1,2и4 се приемат") == (
        "(2) Решенията по ал. 1, т. 1, 2 и 4 се приемат"
    )
    # ЗКС (1991) чл. 12, ал. 1, т. 7 (ДВ бр. 67/1991)
    assert ocr_glue("по чл. 97, ал. 1, точки Ти 2 иал. 2 от Конституцията;") == (
        "по чл. 97, ал. 1, точки 1 и 2 и ал. 2 от Конституцията;"
    )
    # ЗСН ПЗР § 4, ал. 1; ЗЗ (2001) ПЗР § 3, ал. 2 (ДВ бр. 42/2001)
    assert ocr_glue("по реда на 8 3, ал. 3 язовирите") == "по реда на § 3, ал. 3 язовирите"
    assert ocr_glue(
        "на чл. 3, ал. 2 и 8 4, подават документи и доказателства по 6 4, ал. 2 за"
    ) == ("на чл. 3, ал. 2 и § 4, подават документи и доказателства по § 4, ал. 2 за")
    # ЗАПСМП чл. 57 (ДВ бр. 56/1993) and like scans
    assert ocr_glue("Разпоредбите на т. 1, 2 иЗ от чл. 50 се прилагат") == (
        "Разпоредбите на т. 1, 2 и 3 от чл. 50 се прилагат"
    )
    assert ocr_glue("съгласно чл. 2, ал. 2 иЗи право на") == "съгласно чл. 2, ал. 2 и 3 и право на"
    assert ocr_glue("по чл. 46, ал. 2иЗипо чл. 47") == "по чл. 46, ал. 2 и 3 и по чл. 47"
    # left alone: a lettered article, an amount, a title
    # ЗЗТ ПЗР § 2, ал. 1 and приложение № 1 (ДВ бр. 28/2000): compartments, not points
    for x in ("отдели 83г – т, 4 – 9", "отдели: 736 п – т, 9", "22 п, с, т, 5, 6"):
        assert ocr_glue(x) == x
    for x in ("по чл. 2и Закона", "в размер на 5 000 лв.", "по чл. 12и, ал. 2"):
        assert ocr_glue(x) == x


def test_a_sec_sign_read_as_5_before_a_three_digit_number() -> None:
    """ДВ бр. 25/2001 (ЗИД на КТ, a scan): „… трудов стаж“. 5 113. В Закона за уреждане на
    колективните трудови спорове …“, „594. В чл. 360 …“, „5 93.Вчл. 359 …“: § 113 creates
    ЗУКТС чл. 4а, which the rebuild never had (ЗУКТС чл. 14, ал. 3 → чл. 4а, ал. 7, т. 5)."""
    from murtvi.amend.ocr import repair

    got = repair(["§ 92. В чл. 358 думите се заличават. 5 93.Вчл. 359 думите се заличават.",
                  "594. В чл. 360, ал. 2 се правят следните изменения:",
                  "1. Алинея 2 се отменя.",
                  "„както и на обезщетения по чл. 109“. 5 95. В Закона за уреждане на "
                  "колективните трудови спорове се правят следните изменения:"])  # fmt: skip
    assert [x[:6] for x in got if x.startswith("§")] == ["§ 92. ", "§ 93. ", "§ 94. ", "§ 95. "]
    got = repair(["§ 112. В чл. 10 думите се заличават.",
                  "„както и на обезщетения“. 5 113. В Закона за уреждане на колективните "
                  "трудови спорове се правят следните изменения:"])  # fmt: skip
    assert got[-1].startswith("§ 113. В Закона за уреждане")


def test_a_quote_closed_in_the_middle_of_the_new_points() -> None:
    """ДВ бр. 98/2008, § 10 on ЗС: „Член 9 се изменя така: „Чл. 9. Председателят …: … 6.
    изготвя … за съответната година“; / 7. определя … / 8. назначава … / 9. утвърждава …
    методики.““: the quote after т. 6 is a misprint; т. 7 – 9 are new text, not instructions
    (ЗС чл. 10, ал. 1 → чл. 9, т. 9 was dangling)."""
    from tests.test_heldback_round1 import _live, _ok, _run

    st, steps = _run(
        ["Чл. 9. Председателят:", "1. внася отчет;", "2. представлява института.",
         "Чл. 10. (1) По чл. 9, т. 9."],
        ["§ 10. Член 9 се изменя така:", "„Чл. 9. Председателят на института:",
         "1. организира дейността;", "2. изготвя програма за съответната година“;",
         "3. определя структурата;", "4. утвърждава методики.“",
         "§ 11. В чл. 10, ал. 1 думите „т. 9“ се заменят с „т. 4“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-9/t-2"] == "изготвя програма за съответната година;"
    assert live["chl-9/t-4"] == "утвърждава методики."


def test_an_article_opened_on_the_instructions_line_after_the_issues_price() -> None:
    """ДВ бр. 65/1995, § 5 on ЗМСМА (a scan): „§ 5. Член 9 се изменя така: Цена 10 лв. „Чл. 9.
    (1) …“, its ал. 2 – 4 on the lines below: before, ал. 1 – 3 were one алинея and ЗМСМА чл.
    9, ал. 4 → ал. 3 was dangling."""
    from murtvi.amend.ocr import repair
    from tests.test_heldback_round1 import _live, _ok, _run

    st, steps = _run(
        ["Чл. 9. Единиците образуват съюзи."],
        repair(["§ 5. Член 9 се изменя така: Цена 10 лв. „Чл. 9. (1) Единиците се сдружават.",
                "(2) Общините създават сдружения.", "(3) Сдружението има право да:",
                "1. представлява членовете;", "2. разработва предложения.",
                "(4) Правата по ал. 3 се упражняват при условие.“"]),
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-9/al-1"] == "Единиците се сдружават."
    assert live["chl-9/al-3"] == "Сдружението има право да:"
    assert live["chl-9/al-3/t-2"] == "разработва предложения."
    assert live["chl-9/al-4"] == "Правата по ал. 3 се упражняват при условие."


def test_a_renumbering_that_waits_takes_the_new_unit_with_it() -> None:
    """ДВ бр. 14/2018, § 10 on ЗБЛД (in force 17.02.2018): „1. Създава се нова ал. 4: … 2.
    Досегашните ал. 4, 5, 6 и 7 стават съответно ал. 5, 6, 7 и 8.“, where ал. 6 and 7 are бр.
    101/2016's, in force from 1.01.2019: the renumbering waits for them, and so does the new
    ал. 4; before, ал. 4 went in alone in 2018, the old ones moved twice in 2019, and the
    text of чл. 18 has been wrong since."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, ZID, src

    base = ["ЗАКОН", "за примерните препратки", "Чл. 18. (1) Едно.", "(2) Две.", "(3) Три.",
            "(4) Чужденци.", "(5) Свидетелства.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 1. Законът влиза в сила от 1 април 1999 г."]  # fmt: skip
    early = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
             "§ 2. В чл. 18 се създават ал. 6 и 7:", "„(6) Шеста.", "(7) Седма.“",
             "§ 15. Законът влиза в сила от 1 януари 2019 г.",
             "Законът е приет от 44-то Народно събрание на 1 декември 2016 г."]  # fmt: skip
    late = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
            "§ 10. В чл. 18 се правят следните изменения:",
            "1. Създава се нова ал. 4:", "„(4) Карти.“",
            "2. Досегашните ал. 4, 5, 6 и 7 стават съответно ал. 5, 6, 7 и 8.",
            "§ 11. В чл. 18, ал. 1 думата „Едно“ се заменя с „Първа“.",
            "Законът е приет от 44-то Народно събрание на 1 февруари 2018 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 93, "1998-08-11"), base),
        amendments=[(src("zid-2016-101", 101, "2016-12-20", ZID), early),
                    (src("zid-2018-14", 14, "2018-02-13", ZID), late)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = {s: x[-1].node.text for s, x in c.history.versions.items()
            if x[-1].node.status == "live"}  # fmt: skip
    assert [live[f"chl-18/al-{k}"] for k in range(1, 9)] == [
        "Първа.",
        "Две.",
        "Три.",
        "Карти.",
        "Чужденци.",
        "Свидетелства.",
        "Шеста.",
        "Седма.",
    ]


def test_a_sec_of_the_amending_law_named_by_the_act_it_amends(registry) -> None:  # type: ignore[no-untyped-def]
    """ЗРВКУ чл. 13, ал. 1, т. 2, б. „в“, written by § 132 of the Закон за изменение и
    допълнение на Закона за водите (ДВ бр. 65/2006): „… чл. 192в и § 139 от преходните и
    заключителните разпоредби на Закона за водите“. The ЗВ's own ПЗР never had a § 139;
    the amending law's ПЗР, which runs on past its § 132, has: not a unit of the ЗВ. (Here
    with the ЗДДС, a curated act of the registry.)"""
    from murtvi.export.build import build_references, build_units, consolidate_sources
    from murtvi.refs.extract import UNRESOLVED
    from tests.test_failed_steps import TITLE, src

    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 13. Таксите се определят по чл. 192 от Закона за данък върху добавената "
            "стойност."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за данък върху добавената стойност",
           "§ 1. В чл. 1 думата „а“ се заличава.",
           "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
           "§ 132. В Закона за примерните препратки (обн., ДВ, бр. 12 от 2019 г.) чл. 13 се "
           "изменя така:",
           "„Чл. 13. Таксите се определят по чл. 102 и § 139 от преходните и заключителните "
           "разпоредби на Закона за данък върху добавената стойност, както и по § 5 от "
           "преходните и заключителните разпоредби на Закона за данък върху добавената "
           "стойност.“",
           "Законът е приет от 40-ото Народно събрание на 20 юли 2006 г."]  # fmt: skip
    t = "Закон за изменение и допълнение на Закона за данък върху добавената стойност"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zv-2006-65", 65, "2020-08-11", t), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    refs, _ = build_references(c, build_units(c), registry)
    got = {(r.tgt.act, r.tgt.slug) for r in refs if r.live.to is None}
    zv = registry.resolve("Закона за данък върху добавената стойност")
    assert (zv, "chl-102") in got and (zv, "pzr/par-5") in got
    assert (zv, "pzr/par-139") not in got and (UNRESOLVED, "pzr/par-139") in got


def test_two_sections_of_a_chapter_repealed() -> None:
    """ДВ бр. 39/2005, § 9 on ЗС: „В глава седма раздели II и III се отменят.“ — those раздели
    and their articles; before, the whole глава седма went, with чл. 28, which бр. 81/2005
    and 98/2008 then amend."""
    from tests.test_heldback_round1 import _live, _ok, _run

    st, steps = _run(
        ["Глава седма", "РЕГИСТРИ", "Раздел I", "Общи", "Чл. 28. Регистри.",
         "Раздел II", "Единни", "Чл. 29. Единен.", "Раздел III", "Други", "Чл. 30. Друг.",
         "Глава осма", "НАКАЗАНИЯ", "Чл. 31. Глоба."],
        ["§ 9. В глава седма раздели II и III се отменят."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-28"] == "Регистри." and "glava-7" in live and live["chl-31"] == "Глоба."
    assert "chl-29" not in live and "chl-30" not in live
    assert "glava-7/razdel-2" not in live and "glava-7/razdel-1" in live


def test_two_annexes_replaced_whole_not_the_article_they_are_attached_to() -> None:
    """ДВ бр. 28/2000, § 14 on ЗЗТ (a scan): „Приложения № 1 и 2 към чл. 8, ал. 1 се изменят,
    както следва: „Приложение № 1 към чл. 8, ал. 1 … Приложение № 2 към чл. 8, ал. 1 …““:
    each annex whole, its new text from its own title on. Before, the annexes' text replaced
    чл. 8, ал. 1, and its tables' „т. 5,6“ were read as citations of that алинея."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "Приложения № 1 и 2 към чл. 8, ал. 1 се изменят, както следва:", _Ctx(),
        payload=["„Приложение № 1 към чл. 8, ал. 1", "1. Пирин", "Приложение № 2 към чл. 8, ал. 1",
                 "1. Силкосия“"],
    )  # fmt: skip
    assert [(o.kind, o.note, [t[0].n for t in o.targets], len(o.payload)) for o in ops] == [
        ("replace", "whole annex", [1], 2),
        ("replace", "whole annex", [2], 2),
    ]


def test_a_letter_of_a_zones_index_is_no_citation(registry) -> None:  # type: ignore[no-untyped-def]
    """ЗУЗСО чл. 15, ал. 1: „… се означават с буква „д“ след буквения индекс на
    устройствената зона“ names a letter written into a zone's index, not a буква of a
    provision (engine round 4's sample)."""
    from murtvi.model import Segment
    from murtvi.refs.extract import extract_refs

    text = ("(1) Зоните се означават с буква „д“ след буквения индекс на устройствената зона, "
            "а по буква „б“ се прилага ал. 2.")  # fmt: skip
    src = (Segment(t="art", n=15), Segment(t="para", n=1))
    got = [m.quote for m in extract_refs(text, act="zpp", src=src, registry=registry)]
    assert not any("„д“" in q for q in got) and any("„б“" in q for q in got)
