# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Regulations wave 1b (docs/research-regulations.md): the parse, index and batch fixes that
bring held-back правилници under the 10 % bar, each with the ДВ wording that called for it."""

from __future__ import annotations

from typing import Any

from murtvi.bulk import regs
from murtvi.bulk.dryrun import _reg_forms
from murtvi.export.build import consolidate_sources
from murtvi.parse.amending import _Ctx, classify_text
from tests.test_failed_steps import TITLE, src
from tests.test_regs import _entry, _mrow

NOTE = "(обн., ДВ, бр. 117 от 1997 г.)"


def _ops(text: str) -> list[Any]:
    ops, _ = classify_text(text, _Ctx())
    return ops


def test_everywhere_after_the_note_of_another_act_holds_for_every_pair() -> None:
    """ДВ бр. 9/2024, § 67 on ППЗДП: „В Правилника … (ДВ, бр. 72 от 2018 г.), навсякъде думите
    „А“, „Б“ и „В“ се заменят съответно с …“; the comma after the note hid „навсякъде“ from
    all but the first pair."""
    ops = _ops(
        "В Правилника за прилагане на Закона за държавните помощи, приет с Постановление № 183 "
        "на Министерския съвет от 2018 г. (ДВ, бр. 72 от 2018 г.), навсякъде думите „А1“, „Б1“ "
        "и „В1“ се заменят съответно с „А2“, „Б2“ и „В2“."
    )
    assert [(o.kind, o.old, o.new, o.everywhere) for o in ops] == [
        ("replace-words", "А1", "А2", True),
        ("replace-words", "Б1", "Б2", True),
        ("replace-words", "В1", "В2", True),
    ]
    assert all(o.act and o.act.startswith("Правилника за прилагане") for o in ops)


def test_an_article_and_a_chapter_after_the_note_of_another_act() -> None:
    """ДВ бр. 64/2024, § 43 and бр. 89/2016, § 38 on ППЗЗДет: „… (обн., …), в чл. 26 се правят
    следните изменения …“ and „… (обн., …), глава четвърта „Лицензиране …“ се отменя.“"""
    _, ctx = classify_text(
        f"В Закона за примерните препратки {NOTE}, в чл. 26 се правят следните изменения:", _Ctx()
    )
    assert ctx.act == "Закона за примерните препратки"
    assert [s.t for s in ctx.path] == ["art"] and ctx.path[0].n == 26
    ops = _ops(f"В Закона за примерните препратки {NOTE}, глава четвърта „Лицензиране на "
               "доставчиците на социални услуги за деца“ се отменя.")  # fmt: skip
    assert [(o.kind, [[s.t for s in t] for t in o.targets]) for o in ops] == [
        ("repeal", [["chapter"]])
    ]


def test_annexes_repealed_under_one_number_sign() -> None:
    """ДВ бр. 52/2021, § 24 on ППЗТМТМ: „Приложения № 1 и 2 се отменят.“"""
    (o,) = _ops("Приложения № 1 и 2 се отменят.")
    assert o.kind == "repeal" and [t[0].n for t in o.targets] == [1, 2]
    (o,) = _ops("Приложения № 1, 2 и 3а се отменят.")
    assert [(t[0].n, t[0].s) for t in o.targets] == [(1, 0), (2, 0), (3, 1)]
    # attached to something: not read (as before)
    (o,) = _ops("Приложения № 1 и 2 към чл. 5 се отменят.")
    assert o.kind == "unparsed"


def test_a_full_stop_put_with_slaga() -> None:
    """ДВ бр. 52/2021, § 15 and § 20 on ППЗТМТМ: „…, а след думите „подаването й“ се слага
    точка и текстът до края се заличава.“"""
    ops = _ops("В чл. 31, ал. 2 думите „влизането на гражданина“ се заменят с „началото на "
               "заетостта“, а след думите „подаването й“ се слага точка и текстът до края се "
               "заличава.")  # fmt: skip
    assert [(o.kind, o.old, o.new, o.anchor) for o in ops] == [
        ("replace-words", "влизането на гражданина", "началото на заетостта", None),
        ("delete-words", None, ".", "подаването й"),
    ]


def test_the_main_text_and_the_present_paragraph() -> None:
    """ДВ бр. 2/2021, § 14 („Основният текст става ал. 1.“) and бр. 98/2020, § 2 („сегашната
    ал. 4 става ал. 5 и се изменя така:“) on ППЗЗДет; never inside quoted words."""
    assert [o.kind for o in _ops("Основният текст става ал. 1.")] == [
        o.kind for o in _ops("Досегашният текст става ал. 1.")
    ]
    ops = _ops("Сегашната ал. 4 става ал. 5 и се изменя така:")
    assert [(o.kind, [t[-1].n for t in o.targets]) for o in ops] == [
        ("renumber", [4]),
        ("replace", [5]),
    ]
    (o,) = _ops("В ал. 2 думите „сегашната ал. 4 става“ се заменят с „х“.")
    assert o.kind == "replace-words" and o.old == "сегашната ал. 4 става"


def test_a_decree_amends_the_act_everywhere_and_by_article() -> None:
    """A decree that adopts another act and, in its ЗР, changes ours (ДВ бр. 9/2024, § 67 on
    ППЗДП; бр. 64/2024, § 43 on ППЗЗДет): every pair of words everywhere, and the article."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. Министърът на земеделието, храните и горите издава наредба.",
            "Чл. 2. (1) Министерството на земеделието, храните и горите води регистър.",
            "(2) Срокът е две години.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    title = "Постановление № 5 от 2 февруари 2024 г. за приемане на Наредба за У"
    decree = ["ПОСТАНОВЛЕНИЕ № 5 ОТ 2 ФЕВРУАРИ 2024 Г.", "за приемане на Наредба за У",
              "МИНИСТЕРСКИЯТ СЪВЕТ", "ПОСТАНОВИ:", "Член единствен. Приема Наредба за У.",
              "Заключителни разпоредби",
              f"§ 1. В Закона за примерните препратки {NOTE}, навсякъде думите „Министърът на "
              "земеделието, храните и горите“ и „Министерството на земеделието, храните и "
              "горите“ се заменят съответно с „Министърът на земеделието и храните“ и "
              "„Министерството на земеделието и храните“.",
              f"§ 2. В Закона за примерните препратки {NOTE}, в чл. 2 се правят следните "
              "изменения:", "1. В ал. 2 думата „две“ се заменя с „три“.",
              "Министър-председател: Н. Денков"]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("pms-5-2024", 9, "2024-02-02", title), decree)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert live["chl-1"].text == "Министърът на земеделието и храните издава наредба."
    assert live["chl-2/al-1"].text == "Министерството на земеделието и храните води регистър."
    assert live["chl-2/al-2"].text == "Срокът е три години."


def test_a_misprinted_decree_number_with_the_acts_own_promulgation() -> None:
    """ПМС № 207/2014 (ДВ бр. 60/2014, § 4) amends the ППЗДФИ (ПМС № 197/2006, бр. 65/2006) as
    „приет с Постановление № 198 на Министерския съвет от 2006 г. (обн., ДВ, бр. 65 от 2006
    г.; …)“: its own promulgation names it; another issue does not."""
    e = _entry()  # ПМС № 73/2016, ДВ бр. 28/2016
    name = ("Правилника за прилагане на Закона за X, приет с Постановление № 74 на "
            "Министерския съвет от 2016 г.")  # fmt: skip
    assert not regs.names_entry(name, e)
    assert regs.names_entry(name, e, note="(обн., ДВ, бр. 28 от 2016 г.; изм., бр. 3 от 2017 г.)")
    assert not regs.names_entry(name, e, note="(обн., ДВ, бр. 29 от 2016 г.)")
    other_year = name.replace("от 2016 г.", "от 2006 г.")
    assert not regs.names_entry(other_year, e, note="(обн., ДВ, бр. 28 от 2016 г.)")


def test_an_issue_one_note_misprints() -> None:
    """ПМС № 181/2009 (ДВ бр. 59/2009) writes the ППЗДАНС's note „изм. и доп., бр. 17 от
    2009 г.“ for бр. 7 (data/bulk/regs-note-errors.yaml): that issue of that material's note
    is not the act's; the same issue in any other note still is."""
    e = _entry()
    rows = [_mrow(700, "other", "Постановление № 181 от 20 юли 2009 г. за Y", 59, 2019,
                  "2019-07-28")]  # fmt: skip
    mention = {"name": "Правилника за прилагане на Закона за X", "role": "ref",
               "note": "(обн., ДВ, бр. 28 от 2016 г.; изм. и доп., бр. 17 от 2017 г.)",
               "issues": [[28, 2016], [17, 2017]], "text": ""}  # fmt: skip
    reads: dict[int, dict[str, Any]] = {700: {"mentions": [mention]}}
    assert regs.index_entry(_entry(), rows, reads)["unresolved"] == ["17/2017"]
    x = regs.index_entry(e, rows, reads, misprints={(700, 17, 2017): "бр. 7, not 17"})
    assert x["unresolved"] == [] and x["noteMisprints"] == ["бр. 7, not 17"]
    x = regs.index_entry(_entry(), rows, reads, misprints={(701, 17, 2017): "elsewhere"})
    assert x["unresolved"] == ["17/2017"]


def test_names_an_amending_decree_gives_the_act() -> None:
    """ПМС № 112/2012 (ДВ бр. 47/2012) amends the „Правилника за прилагане на Закона за защита
    от домашно насилие“: a form of the ППЗЗДН („… от домашното насилие“), so its §§ are the
    act's; an omnibus title's other правилник is never one."""
    gen = "Правилника за прилагане на Закона за защита от домашното насилие"
    ams: list[dict[str, Any]] = [
        {"title": "Постановление № 112 от 14 юни 2012 г. за изменение и допълнение на "
                  "Правилника за прилагане на Закона за защита от домашно насилие, приет с "
                  "Постановление № 113 на Министерския съвет от 2010 г."},
        {"title": "Постановление № 1 от 2 януари 2013 г. за изменение и допълнение на "
                  "Правилника за прилагане на Закона за социално подпомагане и на Правилника "
                  "за прилагане на Закона за защита от домашното насилие"},
        {"title": "ПМС", "names": ["Правилника за прилагане на Закона за защита от домашното "
                                   "насилие, приет с Постановление № 113"]},
    ]  # fmt: skip
    assert _reg_forms(gen, ams) == [
        gen,
        "Правилника за прилагане на Закона за защита от домашно насилие",
    ]
    assert regs.ppz_name(ams[0]["title"]) == (
        "Правилника за прилагане на Закона за защита от домашно насилие"
    )


def test_a_heading_replaced_with_its_designator_on_a_line_of_its_own() -> None:
    """ДВ бр. 74/2024, § 6 on ППЗЗДН: „Наименованието на раздел I от глава втора се изменя
    така: / „Раздел I / Взаимодействие за защита …“.“"""
    base = ["ЗАКОН", "за примерните препратки", "Глава първа", "ОБЩИ ПОЛОЖЕНИЯ",
            "Чл. 1. Законът урежда реда.", "Глава втора", "ВЗАИМОДЕЙСТВИЕ", "Раздел I",
            "Общи правила", "Чл. 2. Органите си взаимодействат.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. Наименованието на раздел I от глава втора се изменя така:", "„Раздел I",
           "Взаимодействие за защита на пострадалите“.",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert live["glava-2/razdel-1"].heading == "Взаимодействие за защита на пострадалите"


def test_a_chapter_replaced_with_articles_named_that_never_were() -> None:
    """ДВ бр. 74/2024, § 14 on ППЗЗДН: „Глава трета „Финансиране …“ с чл. 11 – 26 се изменя
    така:“ where the правилник's глава трета ends with чл. 13: the chapter and its articles
    give way to the new text."""
    base = ["ЗАКОН", "за примерните препратки", "Глава първа", "ОБЩИ ПОЛОЖЕНИЯ",
            "Чл. 1. Законът урежда реда.", "Глава втора", "ФИНАНСИРАНЕ",
            "Чл. 2. Финансирането е годишно.", "Чл. 3. Конкурсът се обявява.",
            "Глава трета", "ЗАКЛЮЧИТЕЛНИ", "Чл. 4. Контролът е на министъра.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. Глава втора „Финансиране“ с чл. 2 – 5 се изменя така:", "„Глава втора",
           "Финансиране на програмите", "Чл. 2. Програмите се финансират от бюджета.“",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert live["chl-2"].text == "Програмите се финансират от бюджета."
    assert c.history.versions["chl-3"][-1].stop is not None  # gone with the old chapter
    assert live["chl-4"].text == "Контролът е на министъра."


def test_an_alineya_replaced_by_a_lead_in_keeps_its_points() -> None:
    """ДВ бр. 80/2025, § 14 on ППЗНИ чл. 28: „Алинея 1 се изменя така: „(1) Продажба … при
    наличие на следните условия:““ — the new lead-in ends on a colon; the points stay."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Продажбата се извършва при условия:", "1. искане;", "2. оценка.",
            "(2) Срокът е месец.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. В чл. 1 алинея 1 се изменя така:",
           "„(1) Продажбата и наемът се извършват при наличие на следните условия:“",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1] for s, x in c.history.versions.items()}
    assert live["chl-1/al-1"].node.text == (
        "Продажбата и наемът се извършват при наличие на следните условия:"
    )
    assert live["chl-1/al-1/t-1"].stop is None and live["chl-1/al-1/t-2"].stop is None


def test_points_changed_under_a_new_lead_in_are_its_alineyas() -> None:
    """ДВ бр. 80/2025, § 49 on ППЗНИ чл. 64: „1. Алинея 1 се изменя така: „(1) … е, както
    следва:“ / а) в т. 1 думите „и петдесет“ се заличават; б) в т. 2 … „и ал. 3“ се
    заличават“: the points are ал. 1's, kept under the new lead-in and changed."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Заетостта е:", "1. двеста и петдесет заети;",
            "2. сто заети по чл. 2, ал. 2 и ал. 3;", "(2) Срокът е пет години.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. В чл. 1 се правят следните изменения:", "1. Алинея 1 се изменя така:",
           "„(1) Минималната заетост е, както следва:“",
           "а) в т. 1 думите „и петдесет“ се заличават;",
           "б) в т. 2 думата „сто“ се заменя с „петдесет“, а думите „и ал. 3“ се заличават.",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert live["chl-1/al-1"].text == "Минималната заетост е, както следва:"
    assert live["chl-1/al-1/t-1"].text == "двеста заети;"
    assert live["chl-1/al-1/t-2"].text == "петдесет заети по чл. 2, ал. 2;"
