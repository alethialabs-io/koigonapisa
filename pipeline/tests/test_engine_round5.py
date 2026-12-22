# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Engine round 5 (`scale-engine-5`, docs/SCALE.md): the ЗМДТ's failed steps and the
leftovers of precision round 10, each with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.export.build import consolidate_sources
from tests.test_failed_steps import TITLE, ZID, src

BASE = [
    "ЗАКОН", "за примерните препратки",
    "Чл. 24. (1) Освобождават се от данък:",
    "1. имотите на общините;",
    "2. имотите на държавата;",
    "3. имотите на БАН;",
    "(2) Освобождаването по ал. 1 е при условие.",
    "(3) Алинеи 1 и 2 не се прилагат.",
    "Чл. 25. (1) Наследник се наказва с глоба от 50 до 500 лв.",
    "(2) За джетове се заплаща данък 50 лв.",
    "Чл. 26. (1) Съветът се състои от 16 членове – представители на: Министерския съвет, "
    "Министерството на финансите, и председателя на института.",
    "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г.",
    "Председател на Народното събрание: Й. Соколов",
    "Приложение № 1 Норми за данъчна оценка на недвижимите имоти",
    "I.",
    "Данъчна оценка на сградите",
    "Чл. 1. Оценката се определя по площта.",
    "Чл. 2. (1) Населените места се групират, както следва:",
    "1. I функционален тип:",
    "а) 1 група: Благоевград, Русе;",
    "б) 2 група: Стара Загора, Свищов.",
    "II.",
    "Данъчна оценка на земите",
    "Чл. 3. (1) Коефициентът е 10 на сто.",
]  # fmt: skip


def _zmdt(zid_lines: list[str]):  # type: ignore[no-untyped-def]
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки", *zid_lines,
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    return consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), BASE),
        amendments=[(src("zid-1998-153", 153, "1998-12-30", ZID), zid)],
    )  # fmt: skip


def _live(c):  # type: ignore[no-untyped-def]
    return {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}


def test_an_annex_written_as_a_law_after_the_chairs_line() -> None:
    """ДВ бр. 117/1997, ЗМДТ: „Председател на Народното събрание: …“ / „Приложение № 1 Норми
    за данъчна оценка на недвижимите имоти“ / „I.“ / „Данъчна оценка на сградите“ / „Чл. 1. …“:
    the annex's designator and title on one line, the annex made of раздели and articles,
    as ДВ бр. 153/1998 amends it („в приложение № 2 … в чл. 10, ал. 1 числото „10“ …“)."""
    from murtvi.parse.structure import parse_structure

    act = parse_structure(BASE)[0]
    slugs = [u.slug for u in act.units]
    assert "pril-1" in slugs and "pril-1/razdel-1" in slugs and "pril-1/razdel-2" in slugs
    u = act.unit("pril-1/chl-2/al-1/t-1/b-b")
    assert u.text == "2 група: Стара Загора, Свищов." and u.parent == "pril-1/chl-2/al-1/t-1"
    assert act.unit("pril-1/chl-1").parent == "pril-1/razdel-1"
    assert act.unit("pril-1/chl-3/al-1").text == "Коефициентът е 10 на сто."
    assert act.unit("pril-1").heading == "Норми за данъчна оценка на недвижимите имоти"


def test_points_listed_under_a_letter_and_an_annexs_unit_after_a_comma() -> None:
    """ДВ бр. 153/1998, § 32 on ЗМДТ: „6. В чл. 24 се правят следните изменения и допълнения:
    / а) в ал. 1: / 1. в т. 1 накрая … / 2. … / 3. точка 3 се отменя; / б) алинея 2 се изменя
    така: … / г) досегашната ал. 3 става ал. 4 …“ (the points of буква „а“ were read as the §'s
    own, with no article), and „31. В приложение № 1, чл. 3, ал. 3, т. 2 се правят следните
    изменения: / а) в буква „а“ …“ (the article of the annex was lost)."""
    c = _zmdt([
        "§ 32. В Закона за примерните препратки се правят следните изменения и допълнения:",
        "6. В чл. 24 се правят следните изменения и допълнения:",
        "а) в ал. 1:",
        "1. в т. 1 накрая се добавят думите „за имотите – публична общинска собственост“;",
        "2. в т. 2 след думата „държавата“ се добавя „за имотите – публична държавна собственост“;",
        "3. точка 3 се отменя;",
        "б) алинея 2 се изменя така:",
        "„(2) Освобождаването по ал. 1, т. 1 и 2 е при условие.“",
        "в) досегашната ал. 3 става ал. 4.",
        "7. В приложение № 1, чл. 2, ал. 1, т. 1 се правят следните изменения:",
        "а) в буква „а“ думите „Благоевград, Русе“ се заменят с „Благоевград, Русе, Смолян“;",
        "б) в буква „б“ след думата „Свищов“ се добавя „и Търговище“.",
    ])  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = _live(c)
    assert live["chl-24/al-1/t-1"].text == (
        "имотите на общините за имотите – публична общинска собственост;"
    )
    assert live["chl-24/al-1/t-2"].text.startswith("имотите на държавата за имотите – публична")
    assert live["chl-24/al-1/t-3"].status == "repealed"
    assert live["chl-24/al-2"].text == "Освобождаването по ал. 1, т. 1 и 2 е при условие."
    assert live["chl-24/al-4"].text == "Алинеи 1 и 2 не се прилагат."
    assert live["pril-1/chl-2/al-1/t-1/b-a"].text == "1 група: Благоевград, Русе, Смолян;"
    assert live["pril-1/chl-2/al-1/t-1/b-b"].text == "2 група: Стара Загора, Свищов и Търговище."


def test_a_bare_number_of_old_leva_and_a_dash_typed_as_a_hyphen() -> None:
    """ДВ бр. 153/1998, § 32, т. 13 and 29 on ЗМДТ: „числото „50 000“ се заменя със „100 000““
    in „данък 50 000 лв.“, read in new leva as „данък 50 лв.“ (the denomination of 1999): the
    amounts in new leva too. ДВ бр. 81/2005, § 11 on ЗС чл. 14, ал. 2: „думите „16 членове -
    представители на: …“ се заменят …“ in „16 членове – представители на: …“."""
    c = _zmdt([
        "§ 1. В чл. 25 се правят следните изменения:",
        "1. В ал. 1 числото „50 000“ се заменя с „10 000“.",
        "2. В ал. 2 числото „50 000“ се заменя със „100 000“.",
        "§ 2. В чл. 26, ал. 1 думите „16 членове - представители на: Министерския съвет, "
        "Министерството на финансите,“ се заменят с „представители на: Министерския съвет, "
        "министерствата,“.",
    ])  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    live = _live(c)
    assert live["chl-25/al-1"].text == "Наследник се наказва с глоба от 10 до 500 лв."
    assert live["chl-25/al-2"].text == "За джетове се заплаща данък 100 лв."
    assert live["chl-26/al-1"].text.startswith(
        "Съветът се състои от представители на: Министерския съвет, министерствата, и"
    )


def test_a_chapter_replaced_with_its_heading_on_the_instructions_line() -> None:
    """ДВ бр. 119/2002, § 1 on ЗМДТ: „Глава първа се изменя така: “ Г л а в а п ъ р в а“ / „ОБЩИ
    ПОЛОЖЕНИЯ“ / „Раздел I“ / … / „Чл. 9в. … бюджет.“““: the new глава, its opening quote
    misread and its heading letter-spaced on the instruction's line, was read as no new text."""
    from murtvi.amend.instructions import split_instructions

    tops = split_instructions([
        "§ 1. Глава първа се изменя така: “ Г л а в а п ъ р в а",
        "ОБЩИ ПОЛОЖЕНИЯ",
        "Раздел I",
        "Местни данъци",
        "Чл. 1. В общинския бюджет постъпват местни данъци.",
        "Чл. 2. Данъците се заплащат в брой.“",
        "§ 2. В чл. 14 се създава ал. 4:",
        "„(4) Декларацията ползва съсобствениците.“",
    ])  # fmt: skip
    assert tops[0].text == "Глава първа се изменя така:"
    assert tops[0].payload[0] == "„Глава първа" and tops[0].payload[-1].endswith("в брой.“")
    assert tops[1].text == "В чл. 14 се създава ал. 4:"


def test_units_repealed_beside_a_renumbering() -> None:
    """ДВ бр. 33/2000, § 17, т. 5 on ЗТТИ чл. 19: „Досегашните ал. 4, 5 и 6 се отменят, а
    досегашната ал. 7 става чл. 19а, ал. 3.“ was read as one renumbering of ал. 4 – 7 („cannot
    pair 4 old with 1 new numbers“), so the § 's new ал. 2 – 11 found ал. 4 taken."""
    from murtvi.legal.paths import parse_slug, path_slug
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "Досегашните ал. 4, 5 и 6 се отменят, а досегашната ал. 7 става чл. 19а, ал. 3.",
        _Ctx(path=parse_slug("chl-19")), unit="par-17/t-5",
    )  # fmt: skip
    got = [(o.kind, [path_slug(t) for t in o.targets], [path_slug(t) for t in o.to]) for o in ops]
    assert got == [
        ("repeal", ["chl-19/al-4", "chl-19/al-5", "chl-19/al-6"], []),
        ("renumber", ["chl-19/al-7"], ["chl-19a/al-3"]),
    ]


def test_the_full_stop_becomes_a_comma_without_naykraya() -> None:
    """ДВ бр. 109/2001, § 2 on ЗМДТ: „В чл. 10, ал. 2 точката става запетая и се добавят думите
    „с изключение на застроените земи – …“: the unit's final full stop, as „накрая точката
    става запетая …“ (ДВ бр. 26/2001) reads."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "В чл. 10, ал. 2 точката става запетая и се добавят думите „с изключение на "
        "застроените земи.“",
        _Ctx(),
        unit="par-2",
    )
    assert [(o.kind, o.new) for o in ops] == [("append-words", "с изключение на застроените земи.")]


def test_the_next_point_run_into_the_line_before() -> None:
    """ДВ бр. 117/1997, ЗМДТ чл. 107 (cut from the issue PDF): „2. за издаване на скица … – от
    5000 до 10 000 лв.; 3.за презаверяване на скици …“, then „4. …“: т. 3 on a line of its
    own (ДВ бр. 109/2001, § 38, т. 3 and бр. 119/2002, § 34 amend it)."""
    from murtvi.parse.structure import parse_structure

    act = parse_structure([
        "ЗАКОН", "за примерните препратки",
        "Чл. 107. Таксите са:",
        "1. за скица – от 2 до 5 лв.;",
        "2. за скица с указан начин на застрояване – от 5 до 10 лв.; 3.за презаверяване на "
        "скици – от 0,5 до 2 лв.;",
        "4. за строителна линия – от 1 до 2 лв.",
    ])[0]  # fmt: skip
    assert act.unit("chl-107/t-2").text.endswith("от 5 до 10 лв.;")
    assert act.unit("chl-107/t-3").text == "за презаверяване на скици – от 0,5 до 2 лв.;"


def test_an_article_of_an_annex_cites_the_annexs_own_article(registry) -> None:  # type: ignore[no-untyped-def]
    """ЗМДТ, приложение № 2, чл. 14, ал. 5 (ДВ бр. 105/2005): „… с изключение на населените
    места, посочени в чл. 6, ал. 5.“ — чл. 6, ал. 5 of the annex, which lists them, not of the
    law (two false „dangling“ findings of the first batch)."""
    from murtvi.legal.paths import parse_slug, path_slug
    from murtvi.refs.extract import extract_refs

    have = {"pril-2", "pril-2/chl-6", "pril-2/chl-6/al-5", "pril-2/chl-14", "chl-6"}
    got = extract_refs(
        "Стойността се увеличава с 20 на сто с изключение на населените места, посочени в чл. "
        "6, ал. 5.",
        act="zmdt",
        src=parse_slug("pril-2/chl-14/al-5"),
        registry=registry,
        exists=lambda p: path_slug(p) in have,
    )
    assert [path_slug(r.path) for r in got] == ["pril-2/chl-6/al-5"]


def test_a_unit_of_volume_quoted_together_and_written_apart() -> None:
    """ДВ бр. 119/2002, § 33 on ЗМДТ чл. 101, т. 1: „думите „от 0,1 до 0,2 лв. на 1 куб.м“ се
    заличават“ in „… – от 0,1 до 0,2 лв. на 1 куб. м;“."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 101. Таксите са:", "1. за пясък – от 0,1 до 0,2 лв. на 1 куб. м;",
            "2. за глина – от 0,2 до 0,6 лв. на тон."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 33. В чл. 101 т. 1 думите „от 0,1 до 0,2 лв. на 1 куб.м“ се заличават.",
           "Законът е приет от 39-о Народно събрание на 12 декември 2002 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "2001-12-10"), base),
        amendments=[(src("zid-2002-119", 119, "2002-12-30", ZID), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    assert _live(c)["chl-101/t-1"].text == "за пясък –;"


def test_a_pair_of_words_replaced_after_a_dash_with_no_dumite() -> None:
    """ДВ бр. 42/2001, § 6, т. 1 on ЗС чл. 14, ал. 2: „думите „Министерството на земеделието,
    горите и аграрната реформа“ се заменят с „Министерството на земеделието и горите“,
    „Министерството на транспорта“ – с „Министерството на транспорта и съобщенията“, а думите
    …“: the middle pair was lost, so ДВ бр. 81/2005, § 11, which quotes „Министерството на
    транспорта и съобщенията,“, found no such words (nor бр. 88/2005, § 64 after it)."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 14. (1) Съветът е орган.",
            "(2) Съветът се състои от 16 членове – представители на: Министерския съвет, "
            "Министерството на транспорта, Министерството на търговията и туризма, и "
            "председателя."]  # fmt: skip
    z1 = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
          "§ 6. В чл. 14, ал. 2 думите „Министерския съвет“ се заменят с „Министерския съвет“, "
          "„Министерството на транспорта“ – с „Министерството на транспорта и съобщенията“, а "
          "думите „Министерството на търговията и туризма“ се заменят с „Министерството на "
          "икономиката“.",
          "Законът е приет от 39-о Народно събрание на 12 април 2001 г."]  # fmt: skip
    z2 = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
          "§ 11. В чл. 14, ал. 2 думите „16 членове - представители на: Министерския съвет, "
          "Министерството на транспорта и съобщенията,“ се заменят с „представители на: "
          "Министерския съвет, министерствата,“.",
          "Законът е приет от 40-о Народно събрание на 29 септември 2005 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 57, "1999-06-25"), base),
        amendments=[(src("zid-2001-42", 42, "2001-04-27", ZID), z1),
                    (src("zid-2005-81", 81, "2005-10-11", ZID), z2)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    assert _live(c)["chl-14/al-2"].text == (
        "Съветът се състои от представители на: Министерския съвет, министерствата, "
        "Министерството на икономиката, и председателя."
    )
