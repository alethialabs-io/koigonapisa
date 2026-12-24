# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Acts of the Council of Ministers rebuilt from ДВ: a Правилник adopted by a decree,
amended by decrees whose wording differs from the National Assembly's (ППЗОП, ДВ бр.
28/2016 – 62/2024). Each case quotes the ДВ instruction it was found in."""

from __future__ import annotations

from itertools import groupby

from murtvi.amend.engine import ActState, Change, apply_group
from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.export.build import apply_corrections, consolidate_sources
from murtvi.legal.paths import path_slug
from murtvi.model import DvIssue, Segment
from murtvi.parse.amending import _Ctx, classify_text
from murtvi.parse.structure import parse_structure
from murtvi.timeline import Source

TITLE = "Правилник за прилагане на Закона за примерите"
GEN = "Правилника за прилагане на Закона за примерите"

#: ДВ бр. 28/2016, idMat=102518: the decree first, then the act it adopts, then another.
DECREE = [
    "ПОСТАНОВЛЕНИЕ № 73 ОТ 5 АПРИЛ 2016 Г.",
    "за приемане на нормативни актове на Министерския съвет",
    "МИНИСТЕРСКИЯТ СЪВЕТ",
    "ПОСТАНОВИ:",
    "Чл. 1. Приема Правилник за прилагане на Закона за примерите.",
    "Чл. 2. Одобрява Тарифа за таксите.",
    "Заключителни разпоредби",
    "§ 1. Постановлението влиза в сила от 15 април 2016 г.",
    "Министър-председател: Бойко Борисов",
    "ПРАВИЛНИК",
    "за прилагане на Закона за примерите",
    "Глава първа",
    "ОБЩИ ПОЛОЖЕНИЯ",
    "Раздел I",
    "Регистър",
    "Чл. 1. (1) Всяка поръчка получава номер, който се състои от:",
    "1. първа част;",
    "2. втора част.",
    "(2) Номерът е уникален.",
    "Чл. 2. Възложителите изпращат информацията по чл. 36 ЗОП по образци, чрез софтуер.",
    "Чл. 3. Срокът за получаване на заявленията за участие или офертите е 12 часа.",
    "Чл. 4. Документите по чл. 39, ал. 2 и 3, като в случаите по ал. 2 се прилага ал. 1.",
    "Чл. 5. За мониторинга възложителите и компетентните органи изпращат информация "
    "съгласно приложение № 3.",
    "Чл. 6. Услугата „Електронен подател“ при спазване на правилата.",
    "Чл. 7. (1) Описание на мострите, снимки или макети.",
    "(2) Документите и съобщенията се считат за връчени.",
    "Чл. 8. (1) Търгът се провежда чрез открита процедура, договаряне или процедура на "
    "договаряне с покана.",
    "(2) Глоба от 1000 до 5000 лв. се налага, когато се намерят нововъзникнали, новооткрити "
    "обстоятелства.",
    "(3) Информацията се изготвя по образец и се изпраща.",
    "ТАРИФА",
    "за таксите",
    "Чл. 1. Таксата е 10 лв.",
]


def _src(n: int, y: int, date: str, short: str = "ПМС") -> Source:
    return Source(
        id=f"{short}-{y}-{n}",
        title=short,
        short=short,
        dv=DvIssue(year=y, number=n, date=date),
        url=f"https://dv.example/{n}-{y}",
        sha256="0" * 64,
        id_mat=n,
    )


def _base() -> ActState:
    act = next(a for a in parse_structure(DECREE) if a.title == TITLE)
    return ActState.from_parsed(act, "base")


def _apply(st: ActState, zid: list[str], own: bool = True) -> list[str]:
    located, _ = ops_for_act(split_instructions(zid), own=own, target_title=TITLE,
                             target_genitive=GEN)  # fmt: skip
    failed: list[str] = []
    for _, locs in groupby(located, key=lambda x: id(x.top)):
        ops = [(x.op, Change("amended", "pms", (Segment(t="sec", n=1),), "§ 1")) for x in locs]
        failed += [f"{s.op.raw}: {s.reason}" for s in apply_group(st, ops) if not s.ok]
    return failed


def _text(st: ActState, slug: str) -> str:
    return st.nodes[slug].text


def test_base_is_the_adopted_act_dated_by_the_decree() -> None:
    c = consolidate_sources(
        slug="pp", short="ПП", title=TITLE, kind="pravilnik",
        base=(_src(28, 2016, "2016-04-08"), DECREE), amendments=[], genitive=GEN,
    )  # fmt: skip
    assert c.base_act.title == TITLE
    assert "chl-7/al-2" in {u.slug for u in c.base_act.units}
    assert c.history.base_in_force == "2016-04-15"


def test_base_title_written_otherwise_is_still_the_adopted_act() -> None:
    # the census writes the title with other quotes or words than the act's heading: the
    # decree's act of the recipe's kind, never the decree
    c = consolidate_sources(
        slug="pp", short="ПП", title="Правилник за прилагане на Закона за „примерите“",
        kind="pravilnik", base=(_src(28, 2016, "2016-04-08"), DECREE), amendments=[],
        genitive=GEN,
    )  # fmt: skip
    assert c.base_act.title == TITLE


def test_amendment_in_another_decrees_closing_provisions() -> None:
    # ДВ бр. 91/2017, ПМС № 251, § 1: the act named with the decree that adopted it
    st = _base()
    zid = [
        "ПОСТАНОВЛЕНИЕ № 251 ОТ 8 НОЕМВРИ 2017 Г.",
        "за приемане на Наредба за експертите",
        "Член единствен. Приема Наредбата за експертите.",
        "Заключителни разпоредби",
        "§ 1. В Правилника за прилагане на Закона за примерите, приет с Постановление № 73 на "
        "Министерския съвет от 2016 г. (ДВ, бр. 28 от 2016 г.), се правят следните изменения:",
        "1. В чл. 3 думите „12 часа“ се заменят с „24 часа“.",
        "За министър-председател: Валери Симеонов",
    ]
    assert _apply(st, zid, own=False) == []
    assert _text(st, "chl-3").endswith("е 24 часа.")


def test_main_text_of_an_article_and_of_a_paragraph() -> None:
    # ДВ бр. 29/2020, § 12 ("Основният текст се изменя така: „(1) …:“") and бр. 62/2024,
    # § 11 ("В ал. 3: а) основният текст се изменя така: „…“"): the points stay
    st = _base()
    zid = [
        "§ 1. В чл. 1 се правят следните изменения:",
        "1. Основният текст се изменя така:",
        "„(1) Всяка поръчка се публикува и получава номер от три части:“.",
    ]
    assert _apply(st, zid) == []
    assert _text(st, "chl-1/al-1") == "Всяка поръчка се публикува и получава номер от три части:"
    assert _text(st, "chl-1/al-1/t-2") == "втора част."
    st = _base()
    assert _apply(st, ["§ 1. В чл. 1, ал. 1 основният текст се изменя така: „Номерът:“."]) == []
    assert _text(st, "chl-1/al-1") == "Номерът:" and "chl-1/al-1/t-1" in st.nodes


def test_section_named_with_its_chapter() -> None:
    # ДВ бр. 17/2019: "Наименованието на раздел V от глава пета се изменя така:"; ДВ бр.
    # 62/2024, § 25: "В глава пета се създава раздел Xa" (a Latin X and a)
    ops, _ = classify_text(
        "Наименованието на раздел I от глава първа се изменя така:", _Ctx(), payload=["„Ред“"]
    )
    assert [path_slug(t) for t in ops[0].targets] == ["glava-1/razdel-1"]
    ops, _ = classify_text(
        "Наименованието на раздел IV на глава трета „а“ се изменя така:", _Ctx(), payload=["„Р“"]
    )
    assert [path_slug(t) for t in ops[0].targets] == ["glava-3a/razdel-4"]
    st = _base()
    zid = [
        "§ 1. В глава първа се създава раздел Ia с чл. 7а:",
        "„Раздел Ia",
        "Наблюдатели",
        "Чл. 7а. Наблюдателят подписва декларация.“",
    ]
    assert _apply(st, zid) == []
    assert st.nodes["glava-1/razdel-1a"].heading == "Наблюдатели"
    assert _text(st, "chl-7a") == "Наблюдателят подписва декларация."


def test_punctuation_edits_of_the_decrees() -> None:
    st = _base()
    zid = [
        # ДВ бр. 29/2020, § 13: "думите „по образци“ и запетаята след тях се заличават"
        "§ 1. В чл. 2 думите „по образци“ и запетаята след тях се заличават.",
        # § 20: "съюзът „или“ се заменя със запетая, а след думата „офертите“ се добавя …"
        "§ 2. В чл. 3 съюзът „или“ се заменя със запетая, а след думата „офертите“ се "
        "добавя „или проектите“.",
        # ДВ бр. 35/2021, § 33: the second edit leaves the words the first one put in
        "§ 3. В чл. 5 думите „възложителите и компетентните органи“ се заменят с „органите по "
        "приложение № 3“ и думите „приложение № 3“ се заменят с „приложението“.",
        # ДВ бр. 29/2020, § 16
        "§ 4. В чл. 6 след думите „Електронен подател“ се поставя запетая, добавя се "
        "„предоставена от платформата“ и се поставя запетая.",
        # § 34: "след думата „мостри“ запетаята и думата „снимки“ се заличават"
        "§ 5. В чл. 7, ал. 1 след думата „мострите“ запетаята и думата „снимки“ се заличават.",
        # ДВ бр. 35/2021, § 2: "… се заменят с „…“ и след тях се поставя запетая"
        "§ 6. В чл. 7, ал. 2 думите „Документите и съобщенията“ се заменят с „Документи и "
        "съобщения, изпратени чрез платформата“ и след тях се поставя запетая.",
        # ДВ бр. 35/2021, § 12: „ал. 2“ of this article, not of чл. 39
        "§ 7. В чл. 4 думите „ал. 2“ се заменят с „ал. 3“.",
    ]
    assert _apply(st, zid) == []
    assert _text(st, "chl-2") == "Възложителите изпращат информацията по чл. 36 ЗОП чрез софтуер."
    assert "заявленията за участие, офертите или проектите е" in _text(st, "chl-3")
    assert _text(st, "chl-5") == (
        "За мониторинга органите по приложение № 3 изпращат информация съгласно приложението."
    )
    assert _text(st, "chl-6") == (
        "Услугата „Електронен подател“, предоставена от платформата, при спазване на правилата."
    )
    assert _text(st, "chl-7/al-1") == "Описание на мострите или макети."
    assert _text(st, "chl-7/al-2").startswith("Документи и съобщения, изпратени чрез платформата,")
    assert (
        _text(st, "chl-4")
        == "Документите по чл. 39, ал. 2 и 3, като в случаите по ал. 3 се прилага ал. 1."
    )


def test_punctuation_edits_of_the_laws() -> None:
    st = _base()
    zid = [
        # ЗОП, ДВ бр. 86/2018, § 48: one comma, after the first „договаряне“
        "§ 1. В чл. 8, ал. 1 след думата „договаряне“ се поставя запетая, а думите „или "
        "процедура на договаряне с покана“ се заменят с „процедура на договаряне с покана или "
        "събиране на оферти“.",
        # ГПК, ДВ бр. 50/2008: "думата „нововъзникнали“ и запетаята след нея се заличават"
        "§ 2. В чл. 8, ал. 2 думата „нововъзникнали“ и запетаята след нея се заличават.",
        # ЗДвП, ДВ бр. 64/2025, § 85: no comma after the added words
        "§ 3. В чл. 8, ал. 3 след думата „образец“ се поставя запетая, добавя се „утвърден от "
        "директора“, а думата „изпраща“ се заменя с „публикува“.",
    ]
    assert _apply(st, zid) == []
    assert _text(st, "chl-8/al-1") == (
        "Търгът се провежда чрез открита процедура, договаряне, процедура на договаряне с покана "
        "или събиране на оферти."
    )
    assert "когато се намерят новооткрити обстоятелства" in _text(st, "chl-8/al-2")
    assert _text(st, "chl-8/al-3") == (
        "Информацията се изготвя по образец, утвърден от директора и се публикува."
    )
    # ЗОП, ДВ бр. 88/2023, § 87: the second edit names the words the first one put in;
    # it is reported, not chained
    failed = _apply(st, [
        "§ 1. В чл. 8, ал. 2 думите „от 1000 до 5000 лв.“ се заменят с „от 2000 до 10 000 лв.“ "
        "и думите „от 2000 до 10 000 лв.“ се заменят с „от 4000 до 20 000 лв.“."
    ])  # fmt: skip
    assert len(failed) == 1 and "text not found" in failed[0]
    assert _text(st, "chl-8/al-2").startswith("Глоба от 2000 до 10 000 лв.")


def test_heading_gets_a_period_and_words() -> None:
    # ДВ бр. 29/2020, § 10
    st = _base()
    zid = [
        "§ 1. В наименованието на раздел I на глава първа накрая се поставя точка и се добавя "
        "„Профил на купувача“."
    ]
    assert _apply(st, zid) == []
    assert st.nodes["glava-1/razdel-1"].heading == "Регистър. Профил на купувача"


def test_stray_closing_quote_inside_new_paragraphs() -> None:
    # ДВ бр. 29/2020, § 46: „(3) … (4) ….“ (5) … (6) …:" — the quote after ал. 4 is stray
    tops = split_instructions([
        "§ 1. В чл. 1 се правят следните изменения:",
        "1. Алинеи 1 и 2 се изменят така:",
        "„(1) Първа.“",
        "(2) Втора:",
        "1. точка;",
        "2. точка.“",
        "2. В ал. 3 думата „а“ се заличава.",
    ])  # fmt: skip
    first, second = tops[0].children
    assert first.payload == ["„(1) Първа.", "(2) Втора:", "1. точка;", "2. точка.“"]
    assert second.text.startswith("В ал. 3")


def test_annex_replacement_is_never_its_article() -> None:
    # ДВ бр. 17/2019, § 2, т. 100: "Приложение № 1 към чл. 8, ал. 4 се изменя така:"
    ops, _ = classify_text("Приложение № 1 към чл. 8, ал. 4 се изменя така:", _Ctx(),
                           payload=["„Приложение № 1 …“"])  # fmt: skip
    # the annex whole (engine round 3), never the article it is attached to
    assert [(o.kind, o.note, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("replace", "whole annex", ["pril-1"])
    ]


def test_in_force_date_without_a_space() -> None:
    # ДВ бр. 17/2019, ПМС № 30, § 4: "Постановлението влиза в сила от 1март 2019г."
    ops, _ = classify_text("Постановлението влиза в сила от 1март 2019г.", _Ctx(),
                           in_supplementary=True)  # fmt: skip
    assert [(o.kind, o.in_force) for o in ops] == [("set-in-force", "2019-03-01")]


def test_correction_is_read_into_the_corrected_material() -> None:
    # ДВ бр. 20/2019: "думите „т. 27, буква „в“ да се четат „т. 27, буква „г“."
    zid = _src(17, 2019, "2019-02-26")
    lines = ["§ 4. Влиза в сила от 1 март 2019 г. с изключение на т. 27, буква „в“, т. 29."]
    fix = _src(20, 2019, "2019-03-08", "Поправка")
    flines = [
        "Поправка. Министерският съвет прави следната поправка на техническа грешка в "
        "Постановление № 30 на Министерския съвет от 2019 г. (ДВ, бр. 17 от 2019 г.): В § 4 от "
        "преходните и заключителните разпоредби думите „т. 27, буква „в“ да се четат „т. 27, "
        "буква „г“.",
        "1584",
    ]
    out = apply_corrections([(zid, lines), (fix, flines)])
    assert [s.short for s, _ in out] == ["ПМС"]
    assert out[0][1] == [
        "§ 4. Влиза в сила от 1 март 2019 г. с изключение на т. 27, буква „г“, т. 29."
    ]


def test_correction_with_se_pravi_slednata_popravka() -> None:
    # ДВ бр. 16/2012 on the ПИД на ППЗДДС of бр. 15/2012: "… (ДВ, бр. 15 от 2012 г.) се прави
    # следната поправка: В § 20 думите „§ 16, т. 1, …“ да се четат „§ 17, т. 1, …“."
    pid = _src(15, 2012, "2012-02-21")
    lines = ["§ 20. Правилникът влиза в сила от 21 февруари 2012 г., с изключение на § 16, т. 1."]
    fix = _src(16, 2012, "2012-02-24", "Поправка")
    flines = [
        "Поправка. В Правилника за изменение и допълнение на Правилника за прилагане на Закона"
        " за данък върху добавената стойност на Министерството на финансите (ДВ, бр. 15 от 2012"
        " г.) се прави следната поправка: В § 20 думите „§ 16, т. 1“ да се четат „§ 17, т. 1“.",
    ]
    out = apply_corrections([(pid, lines), (fix, flines)])
    assert len(out) == 1 and out[0][1][0].endswith("с изключение на § 17, т. 1.")


def test_correction_of_a_quoted_line_past_a_quoted_letter() -> None:
    # ДВ бр. 114/1999 on the ЗИД на ЗЗО of бр. 113/1999: "В § 5, т. 1, буква „б“, ал. 3 думите
    # „заведение или на учредени“ да се четат „заведение, или учредени“." The words are in
    # the new ал. 3 the § quotes, a line of its own, not in the § line
    zid = _src(113, 1999, "1999-12-28")
    lines = [
        "§ 5. В Закона за лечебните заведения (обн., ДВ, бр. 62 от 1999 г.) се правят следните"
        " изменения и допълнения:",
        "1. В чл. 102:",
        "б) алинеи 2, 3 и 4 се изменят така:",
        "„(3) Лекарите … в помещенията на съответното лечебно заведение или на учредени от тях"
        " юридически лица …",
        "§ 6. В § 1 … заведение или на учредени …",
    ]
    fix = _src(114, 1999, "1999-12-30", "Поправка")
    flines = [
        "Поправка: В Закона за изменение и допълнение на Закона за здравното осигуряване (ДВ, бр."
        " 113 от 1999 г.) се прави следната поправка: В § 5, т. 1, буква „б“, ал. 3 думите"
        " „заведение или на учредени“ да се четат „заведение, или учредени“.",
    ]
    out = apply_corrections([(zid, lines), (fix, flines)])
    assert len(out) == 1
    assert "лечебно заведение, или учредени от тях" in out[0][1][3]
    assert out[0][1][4] == lines[4]


def test_a_correction_of_several_items_of_one_section() -> None:
    # ДВ бр. 66/1999 on § 25 of the ЗИД на ЗВО of бр. 60/1999
    zid = _src(60, 1999, "1999-07-02")
    lines = [
        "§ 25. В чл. 47 се правят следните изменения:",
        "1. В ал. 1, буква „б“:",
        "„3. образователна или научна дейност;“",
        "2. Създава се ал. 4:",
        "„(4) Във всяко научно управление се води регистър.“",
        "§ 26. В чл. 48 думите „образователна или научна“ се заличават.",
    ]
    fix = _src(66, 1999, "1999-07-23", "Поправка")
    flines = [
        "Поправка. В § 25 от Закона за изменение и допълнение на Закона за висшето образование"
        " (ДВ, бр. 60 от 1999 г.) се правят следните поправки:",
        "1. В т. 1, буква „б“ в текста на т. 3 думите „образователна или научна“ да се четат"
        " „образователна и научна“.",
        "2. В т. 2 в текста на ал. 4 думите „научно управление“ да се четат „научно направление“.",
    ]
    out = apply_corrections([(zid, lines), (fix, flines)])
    assert len(out) == 1
    assert out[0][1][2] == "„3. образователна и научна дейност;“"
    assert out[0][1][4] == "„(4) Във всяко научно направление се води регистър.“"
    assert out[0][1][5] == lines[5]
