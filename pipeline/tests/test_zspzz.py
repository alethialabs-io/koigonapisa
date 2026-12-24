# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""ЗСПЗЗ (`scale-zspzz`): the wordings of its 1995 – 1999 amending laws the engine did not
read, each with the ДВ issue that has it."""

from __future__ import annotations

from tests.test_engine_round3 import _apply, _state

BASE = [
    "Чл. 3. (1) Първо. (2) Второ.",
    "(3) Чужди държави и юридически лица с чуждестранно участие не могат. Второ. Последно.",
    "Чл. 12. (1) Едно. Две. Три. Четири. Пет.",
    "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
    "§ 16. Изречение първо.",
]


def _texts(zid: list[str]) -> tuple[list[bool], dict[str, str]]:
    st = _state(BASE)
    steps = _apply(st, zid)
    return [s.ok for s in steps], {n.slug: n.text for n in st.ordered() if n.status == "live"}


def test_a_sentence_added_is_a_sentence_created() -> None:
    """ДВ бр. 45/1995, § 27: „В §16 от преходните и заключителните разпоредби се добавя
    изречение второ: „…““; бр. 98/1997, § 15: „накрая се добавя изречение шесто:“."""
    ok, t = _texts(["§ 1. В §16 от преходните и заключителните разпоредби се добавя изречение "
                    "второ:", "„Изречение второ.“",
                    "§ 2. В чл. 12, ал. 1 накрая се добавя изречение шесто:",
                    "„Шест.“"])  # fmt: skip
    assert ok == [True, True]
    assert t["pzr/par-16"] == "Изречение първо. Изречение второ."
    assert t["chl-12/al-1"] == "Едно. Две. Три. Четири. Пет. Шест."


def test_new_sentences_at_the_end() -> None:
    """ДВ бр. 98/1997, § 13, т. … „Накрая се създават нови изречения: „…““: after the last."""
    ok, t = _texts(["§ 1. В чл. 12, ал. 1 накрая се създават нови изречения:", "„Шест. Седем.“"])
    assert ok == [True]
    assert t["chl-12/al-1"] == "Едно. Две. Три. Четири. Пет. Шест. Седем."


def test_the_last_sentence_deleted() -> None:
    """ДВ бр. 98/1997, § 12, т. 1: „В ал. 2 последното изречение се заличава.“"""
    ok, t = _texts(["§ 1. В чл. 3, ал. 3 последното изречение се заличава."])
    assert ok == [True]
    lead = "Чужди държави и юридически лица с чуждестранно участие"
    assert t["chl-3/al-3"] == f"{lead} не могат. Второ."


def test_a_conjunction_added_after_words() -> None:
    """ДВ бр. 98/1997, § 2: „след думите „Чужди държави“ се добавя съюзът „и“, а думите „и
    юридически лица с чуждестранно участие“ се заличават“."""
    ok, t = _texts(["§ 1. В чл. 3, ал. 3 след думите „Чужди държави“ се добавя съюзът „и“, а "
                    "думите „и юридически лица с чуждестранно участие“ се заличават."])  # fmt: skip
    assert ok == [True, True]
    assert t["chl-3/al-3"].startswith("Чужди държави и не могат.")


def test_a_new_chapter_heading_after_its_articles_named() -> None:
    """ДВ бр. 99/2002, § 23: „След чл. 37а се създава глава пета „а“ с чл. 37б – 37д: “ Г л а
    в а“ / „пета“ / „„а ““, its heading and articles on the lines below."""
    from murtvi.amend.instructions import _new_head_on_line

    out = _new_head_on_line([
        "§ 23. След чл. 37а се създава глава пета „а“ с чл. 37б – 37д: “ Г л а в а", "пета",
        "„а “", "ПОЛЗВАНЕ НА ЗЕМЕДЕЛСКИТЕ ЗЕМИ", "Чл. 37б. Всеки собственик подава декларация.",
    ])  # fmt: skip
    assert out[:3] == ["§ 23. След чл. 37а се създава глава пета „а“ с чл. 37б – 37д:",
                       "„Глава пета „а“", "ПОЛЗВАНЕ НА ЗЕМЕДЕЛСКИТЕ ЗЕМИ"]  # fmt: skip


def _targets(zid: list[str]) -> list[tuple[str, list[str]]]:
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.legal.paths import path_slug

    tops = split_instructions(["ЗАКОН", "за изменение на Закона за примерите", *zid,
                               "Законът е приет от 36-о Народно събрание."])  # fmt: skip
    located, _ = ops_for_act(tops, own=True, target_title="Закон за примерите")
    return [(x.op.kind, [path_slug(t) for t in x.op.targets]) for x in located]


def test_the_unit_of_the_unit_named_after_it() -> None:
    """ДВ бр. 105/1992, § 1: „В ал. 1 на § 4а думите „…“ се заменят с „…““ is § 4а, ал. 1;
    words in quotes stay as they are."""
    assert _targets(["§ 1. В преходните и заключителните разпоредби се правят следните "
                     "изменения:", "1. В ал. 1 на § 4а думите „до 31 декември 1992 г.“ се "
                     "заменят с „до 30 септември 1993 г.“."]) == [
        ("replace-words", ["pzr/par-4a/al-1"])]  # fmt: skip
    assert _targets(["§ 1. В т. 1 на ал. 1 на чл. 6 накрая се добавя „х“."]) == [
        ("append-words", ["chl-6/al-1/t-1"])]  # fmt: skip
    assert _targets(["§ 1. В чл. 3 думите „ал. 1 на чл. 4“ се заменят с „б“."]) == [
        ("replace-words", ["chl-3"])]  # fmt: skip


def test_a_par_renumbered_without_its_former_word() -> None:
    """ДВ бр. 28/1992, § 37: „Параграф 8 от преходните и заключителните разпоредби става §
    16.“; бр. 48/1993, § 6: „Параграф 18 става § 19.“"""
    assert _targets(["§ 37. Параграф 8 от преходните и заключителните разпоредби става § 16.",
                     "§ 38. Параграф 18 става § 19."]) == [
        ("renumber", ["pzr/par-8"]), ("renumber", ["par-18"])]  # fmt: skip


def test_a_range_of_pars_in_the_zone_named_above() -> None:
    """ДВ бр. 98/1997, § 29, т. 1: „Параграфи 4 – 4ж се изменят така:“ under „В преходните и
    заключителните разпоредби се правят …“: every § from 4 to 4ж."""
    from murtvi.amend.instructions import ops_for_act, split_instructions

    tops = split_instructions([
        "ЗАКОН", "за изменение на Закона за примерите",
        "§ 1. В преходните и заключителните разпоредби се правят следните изменения:",
        "1. Параграфи 4 – 4в се изменят така:", "„§ 4. А.", "§ 4а. Б.", "§ 4б. В.", "§ 4в. Г.“",
        "Законът е приет от 38-о Народно събрание.",
    ])  # fmt: skip
    located, _ = ops_for_act(tops, own=True, target_title="Закон за примерите")
    assert [len(x.op.ranges) for x in located] == [1]


def test_a_new_zone_named_as_a_section() -> None:
    """ДВ бр. 79/1996, § 20: „Създава се раздел „Допълнителни разпоредби“:“ and the zone's
    heading and §§ 1, 2 and 2а below."""
    assert _targets(["§ 20. Създава се раздел „Допълнителни разпоредби“:",
                     "„Допълнителни разпоредби", "§ 1. А.", "§ 2. Б.", "§ 2а. В.“"]) == [
        ("insert", ["par-1", "par-2", "par-2a"])]  # fmt: skip
    ok, t = _texts(["§ 20. Създава се раздел „Допълнителни разпоредби“:",
                    "„Допълнителни разпоредби", "§ 1. А.", "§ 2. Б.“"])  # fmt: skip
    assert ok == [True]
    assert (t["dr/par-1"], t["dr/par-2"]) == ("А.", "Б.")


def test_new_words_opened_with_a_closing_quote() -> None:
    """ДВ бр. 45/1995, § 18: „… думите „е необходимо …“ се заменят с думите “ със заповед на
    министъра …“.“"""
    ok, t = _texts(["§ 1. В чл. 12, ал. 1 думите „Две.“ се заменят с думите “ Двадесет.“."])
    assert ok == [True]
    assert t["chl-12/al-1"] == "Едно. Двадесет. Три. Четири. Пет."


def test_points_of_new_text_with_the_verbs_of_an_instruction() -> None:
    """ДВ бр. 61/2015, § 10 (ЗСПЗЗ чл. 37м, ал. 4): „(4) Когато … се установи, че:“ / „1. в
    животновъдния обект … договорите се изменят, като …;“ is the new text, not an
    instruction."""
    assert _targets([
        "§ 10. Създава се нов чл. 37м:",
        "„Чл. 37м. (1) Кметът, съответно директорът на областна дирекция „Земеделие“, проверява.",
        "(4) Когато при извършването на проверките се установи, че:",
        "1. в животновъдния обект броят е по-малък, договорите се изменят, като площта се "
        "определя наново;",
        "2. в животновъдния обект няма животни, договорите се прекратяват.",
        "(5) Договорите не се смятат за правно основание.“",
    ]) == [("insert", ["chl-37m"])]  # fmt: skip


def test_new_pars_while_later_pars_move_the_old_ones() -> None:
    """ДВ бр. 28/1992: § 36 creates new ПЗР §§ 8 – 15, and §§ 37 – 39 move the old §§ 8, 9
    and 10 to 16, 17 and 18: one cascade of whole §§ over §§ of one act."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, ZID, src

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Текст.",
            "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 3. Три.", "§ 8. Стар осми.",
            "§ 9. Стар девети."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. В преходните и заключителните разпоредби се създават нови параграфи 8 и 9 със "
           "следното съдържание:", "„§ 8. Нов осми.", "§ 9. Нов девети.“",
           "§ 2. Параграф 8 от преходните и заключителните разпоредби става § 16.",
           "§ 3. Параграф 9 от преходните и заключителните разпоредби става § 17.",
           "Законът е приет от 36-о Народно събрание на 20 март 1992 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 17, "1991-03-01"), base),
        amendments=[(src("zid-1992-28", 28, "1992-04-03", ZID), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = {s: x[-1].node.text for s, x in c.history.versions.items()}
    assert (live["pzr/par-8"], live["pzr/par-16"]) == ("Нов осми.", "Стар осми.")
    assert (live["pzr/par-9"], live["pzr/par-17"]) == ("Нов девети.", "Стар девети.")


def test_a_new_dr_par_beside_the_renamed_zones_own_is_no_cascade() -> None:
    """ДВ бр. 33/2000 on ЗТТИ: „§ 40. Създава се нов § 1 като „Допълнителна разпоредба“:“,
    „§ 41. Досегашните „Допълнителни и заключителни разпоредби“ стават „Преходни и
    заключителни разпоредби“ …: 1. Досегашният § 1 става § 2. 2. Досегашният § 2 се
    отменя.“, after § 39 moved an article: the §§ do not meet, and the § 40 joins no cascade."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, ZID, src

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Текст.",
            "ДОПЪЛНИТЕЛНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 1. Първи.", "§ 2. Втори."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 39. Досегашният чл. 1 става чл. 2.",
           "§ 40. Създава се нов § 1 като „Допълнителна разпоредба“:",
           "„ДОПЪЛНИТЕЛНА РАЗПОРЕДБА", "§ 1. По смисъла на закона нещо.“",
           "§ 41. Досегашните „Допълнителни и заключителни разпоредби“ стават „Преходни и "
           "заключителни разпоредби“ и в тях се правят следните изменения:",
           "1. Досегашният § 1 става § 2.", "2. Досегашният § 2 се отменя.",
           "Законът е приет от 38-о Народно събрание на 23 март 2000 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 17, "1991-03-01"), base),
        amendments=[(src("zid-2000-33", 33, "2000-04-14", ZID), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = {s: x[-1].node.text for s, x in c.history.versions.items()}
    assert live["dr/par-1"] == "По смисъла на закона нещо."
    assert live["pzr/par-2"] == "Първи." and live["chl-2"] == "Текст."


def test_a_sentence_created_at_the_end_with_no_ordinal() -> None:
    """ДВ бр. 106/2023, § 9 (ЗКПО чл. 209, ал. 2): „В ал. 2 накрая се създава изречение:
    „Обстоятелствата … се установяват служебно …““ on the instruction's own line."""
    ok, t = _texts(["§ 1. В чл. 12, ал. 1 накрая се създава изречение: „Шест.“"])
    assert ok == [True]
    assert t["chl-12/al-1"] == "Едно. Две. Три. Четири. Пет. Шест."
