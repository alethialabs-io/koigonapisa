# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Round 8 of precision (`scale-precision-8`): the false or misdated findings of sample 12
(seed 20261231) and its signal pool, each as a general rule."""

from __future__ import annotations

from typing import Any

from murtvi.refs.registry import Registry
from tests.test_sample_round5 import ZID_HEAD, ZID_TAIL, _consolidate

AS_OF = "2026-12-19"


def _findings(c: Any, registry: Registry) -> dict[str, Any]:
    from murtvi.export.build import finish_act, prepare_act

    assert c.failed == []
    act = finish_act(prepare_act(c, registry, AS_OF), AS_OF)
    return {f"{f.src.slug} → {f.tgt.slug}": f for f in act.findings}


# --------------------------------------------- the law that rewrote both kept the citation

BASE_5 = ["ЗАКОН", "за примерните препратки",
          "Чл. 5. (1) Становищата се разработват по предложение на правителството.",
          "(2) Становищата се разработват и по предложение на президента.",
          "(3) Съветът може да разработва становища и по своя инициатива.",
          "Чл. 13. (1) Председателят:",
          "1. разпределя по комисии предложенията за становища по чл. 5, ал. 1 и 2;",
          "2. представлява съвета.",
          "Заключителни разпоредби",
          "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
NEW_AL_2 = [*ZID_HEAD, "§ 1. В чл. 5 се правят следните изменения:",
            "1. Създава се нова ал. 2:", "„(2) Срокът за произнасяне е един месец.“",
            "2. Досегашните ал. 2 и 3 стават съответно ал. 3 и 4.", *ZID_TAIL]  # fmt: skip


def test_a_law_that_rewrote_the_cited_unit_and_amended_the_citing_words(
    registry: Registry,
) -> None:
    """ЗИСС чл. 13, ал. 1, т. 7 „по чл. 5, ал. 1 и 2“: ДВ бр. 20/2003 put a new ал. 2 in чл.
    5; бр. 36/2008, § 4 rewrote that ал. 2 and amended т. 7 in the same law, leaving „ал. 1 и
    2“: the citation is the legislator's for the ал. 2 of 2008 (sample 12, false)."""
    both = [*ZID_HEAD, "§ 1. В чл. 5 ал. 2 се изменя така:",
            "„(2) Срокът за произнасяне е два месеца.“",
            "§ 2. В чл. 13, ал. 1, т. 1 думите „за становища“ се заличават.",
            *ZID_TAIL]  # fmt: skip
    c = _consolidate(BASE_5, (20, "2010-03-07", NEW_AL_2), (36, "2012-04-04", both))
    assert "chl-13/al-1/t-1 → chl-5/al-2" not in _findings(c, registry)


def test_the_citing_words_amended_alone_keep_the_misdirection(registry: Registry) -> None:
    """Control: a law that amends only the citing words chose nothing about ал. 2."""
    alone = [*ZID_HEAD, "§ 2. В чл. 13, ал. 1, т. 1 думите „за становища“ се заличават.",
             *ZID_TAIL]  # fmt: skip
    c = _consolidate(BASE_5, (20, "2010-03-07", NEW_AL_2), (36, "2012-04-04", alone))
    f = _findings(c, registry)["chl-13/al-1/t-1 → chl-5/al-2"]
    assert f.kind == "misdirected"


# ------------------------------------------- a citation moved with its unit keeps its date

BASE_15 = ["ЗАКОН", "за примерните препратки",
           "Чл. 15. (1) Вписване може да се заяви от:",
           "1. търговеца;", "2. друго лице в предвидените по закон случаи;",
           "3. адвокат с изрично пълномощно.",
           "(2) Заявителят посочва адрес.",
           "(3) Когато заявлението не се подава от заявител по ал. 1, т. 1 и 2, пълномощното "
           "се прилага към заявлението.",
           "(4) Вписването се обявява.",
           "Заключителни разпоредби",
           "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
NEW_T_2 = [*ZID_HEAD, "§ 1. В чл. 15, ал. 1 се правят следните изменения:",
           "1. Създава се нова т. 2:", "„2. прокуриста;“",
           "2. Досегашните т. 2 и 3 стават съответно т. 3 и 4.", *ZID_TAIL]  # fmt: skip
NEW_AL_3 = [*ZID_HEAD, "§ 1. В чл. 15 се правят следните изменения:",
            "1. Създава се нова ал. 3:", "„(3) Обявяването се заявява по електронен път.“",
            "2. Досегашните ал. 3 и 4 стават съответно ал. 4 и 5.", *ZID_TAIL]  # fmt: skip


def test_a_citation_moved_with_its_unit_is_broken_since_the_first_break(
    registry: Registry,
) -> None:
    """ЗТРРЮЛНЦ чл. 15, ал. 5 „по ал. 1, т. 1 и 2“ (ал. 4 until ДВ бр. 67/2025 made it ал. 5
    from 1.01.2026): ДВ бр. 34/2011 put a new т. 2 in ал. 1 from 1.01.2012. The citation is
    misdirected since 2012, not since the day its unit was renumbered (census R1 sample)."""
    from pathlib import Path

    from murtvi.certify import lean
    from murtvi.export.build import finish_act, prepare_act

    c = _consolidate(BASE_15, (34, "2011-04-29", NEW_T_2), (67, "2025-08-15", NEW_AL_3))
    act = finish_act(prepare_act(c, registry, AS_OF), AS_OF)
    f = next(
        f for f in act.findings if f.src.slug == "chl-15/al-4" and f.tgt.slug == "chl-15/al-1/t-2"
    )
    assert f.kind == "misdirected"
    assert f.brokenSince is not None and f.brokenSince.date == "2011-04-29"
    assert f.timing is not None
    assert (f.timing.case, f.timing.enacted) == ("ended-after-source", "2009-02-08")
    r = next(r for r in act.references if r.id == f.reference)
    assert (r.live.from_, r.carriedFrom) == ("2025-08-15", "2009-02-08")
    # the kernel's theorem states the same day
    em = lean.emit([act], AS_OF, Path("/nonexistent"))
    assert em.mismatches == []
    assert em.proofs[f.id]["brokenSince"] == "2011-04-29"


# ------------------------------------- a renumbering cascade into a number the § leaves taken

BASE_186 = ["ЗАКОН", "за примерните препратки",
            "Чл. 186. (1) Искове се предявяват.", "(2) Нарушение е всяко действие против:",
            *(f"{n}. Закона номер {n};" for n in range(1, 9)), "9. Директивите.",
            "Заключителни разпоредби",
            "§ 34. Законът влиза в сила от деня на обнародването му, с изключение на чл. 186, "
            "ал. 1 и ал. 2, т. 9, които влизат в сила от 1 януари 2010 г."]  # fmt: skip
Z_2011 = [*ZID_HEAD, "§ 1. В чл. 186, ал. 2:", "а) създава се нова т. 8:",
          "„8. Закона за услугите;“", "б) досегашните т. 8 и 9 стават съответно т. 9 и 10.",
          *ZID_TAIL]  # fmt: skip
Z_2015 = [*ZID_HEAD, "§ 1. В чл. 186, ал. 2 се създава т. 11:", "„11. Регламента.“", *ZID_TAIL]
Z_2021 = [*ZID_HEAD, "§ 1. В чл. 186, ал. 2:", "а) създава се нова т. 9:",
          "„9. Закона за цифровото съдържание;“", "б) досегашната т. 9 става т. 10;",
          "в) досегашната т. 10 става т. 11 и в нея думите „Директивите“ се заменят с "
          "„Директивите на ЕС“.",
          "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 9. Законът влиза в сила от 1 януари 2022 г.",
          "Законът е приет от 51-вото Народно събрание."]  # fmt: skip
Z_2026 = [*ZID_HEAD, "§ 1. В чл. 186 ал. 2 се изменя така:",
          "„(2) Колективните интереси са общият интерес.“", *ZID_TAIL]  # fmt: skip


def test_a_renumbering_cascade_into_a_number_the_paragraph_leaves_taken(
    registry: Registry,
) -> None:
    """ЗЗП чл. 186, ал. 2 (ДВ бр. 23/2021, § 8, т. 13): „създава се нова т. 9; досегашната т.
    9 става т. 10; досегашната т. 10 става т. 11 и в нея: …“, where ДВ бр. 57/2015 had put a
    т. 11 of its own. ДВ has two т. 11 from 2022; the cascade goes on. Before, it stopped:
    the new т. 9 was kept aside as a clash, pending from 2021, and ЗЗП ПЗР § 34 („… ал. 2, т.
    9 …“) was dated broken from 2021 instead of the restatement of ал. 2 (ДВ бр. 13/2026)
    that took the point away (signal pool of sample 12)."""
    from murtvi.export.build import finish_act, prepare_act

    c = _consolidate(BASE_186, (18, "2011-03-01", Z_2011), (57, "2015-07-28", Z_2015),
                     (23, "2021-03-19", Z_2021), (13, "2026-02-03", Z_2026))  # fmt: skip
    assert c.failed == []
    act = finish_act(prepare_act(c, registry, AS_OF), AS_OF)
    units = {u.slug: u for u in act.units}
    t9, t10, t11 = (units[f"chl-186/al-2/t-{n}"] for n in (9, 10, 11))
    assert [v.cause.type for v in t9.versions if v.span.from_ == "2022-01-01"] == ["inserted"]
    assert [v.cause.type for v in t10.versions if v.span.from_ == "2022-01-01"] == ["renumbered"]
    # the т. 11 of 2015 stays; the old т. 10 stands beside it with its words amended
    assert t11.parallel and "Директивите на ЕС" in (t11.parallel[-1].text or "")
    assert t11.parallel[-1].span.to == "2026-02-03"
    f = next(
        f for f in act.findings if f.src.slug.endswith("par-34") and f.tgt.slug.endswith("t-9")
    )
    assert f.brokenSince is not None and f.brokenSince.date == "2026-02-03"


# ---------------------------------------------------------- in force a year after promulgation


def test_a_law_in_force_one_year_after_promulgation() -> None:
    """ЗЕУ § 7 (ДВ бр. 46/2007): „Законът влиза в сила една година след обнародването му …“;
    „една“ was not read, so its § 3, which put a new т. 3 in ЗА (1998) ДР § 1, was dated
    16.06.2007, three days after the issue, instead of 13.06.2008 (sample 12)."""
    from murtvi.legal.paths import format_path
    from murtvi.parse.amending import _Ctx, classify_text
    from murtvi.timeline import in_force_date

    ops, _ = classify_text(
        "Законът влиза в сила една година след обнародването му в „Държавен вестник“, с "
        "изключение на разпоредбите на § 4 и 5, които влизат в сила от деня на обнародването.",
        _Ctx(), unit="x",
    )  # fmt: skip
    got = [(o.in_force_rule, [format_path(t) for t in o.targets]) for o in ops]
    assert got == [("promulgation+1y", []), ("promulgation", ["§ 4", "§ 5"])]
    assert in_force_date("2007-06-12", "promulgation+1y", None)[0] == "2008-06-13"


def test_a_unit_moved_aside_takes_its_number_once_it_is_free(registry: Registry) -> None:
    """The т. 11 of 2015 repealed: the т. 11 the cascade of 2021 moved aside takes the
    number."""
    gone = [*ZID_HEAD, "§ 1. В чл. 186, ал. 2 т. 11 „11. Регламента.“ се отменя.", *ZID_TAIL]
    c = _consolidate(BASE_186, (18, "2011-03-01", Z_2011), (57, "2015-07-28", Z_2015),
                     (23, "2021-03-19", Z_2021), (40, "2023-05-05", gone))  # fmt: skip
    assert c.failed == []
    t11 = c.history.versions["chl-186/al-2/t-11"]
    assert "Директивите на ЕС" in (t11[-1].node.text or "") and t11[-1].status == "live"


def test_a_unit_moved_aside_goes_with_its_article(registry: Registry) -> None:
    """ДВ бр. 13/2026, § 14 on ЗЗП: „раздел IV … с чл. 186, … се отменя“; the т. 11 kept
    aside since 2021 goes with чл. 186, as the other т. 11 does."""
    base = [*BASE_186[:2], "Глава девета", "ЗАЩИТА", "Раздел IV", "Колективна защита",
            *BASE_186[2:]]  # fmt: skip
    gone = [*ZID_HEAD, "§ 1. В глава девета раздел IV „Колективна защита“ с чл. 186 се отменя.",
            *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (18, "2011-03-01", Z_2011), (57, "2015-07-28", Z_2015),
                     (23, "2021-03-19", Z_2021), (13, "2026-02-03", gone))  # fmt: skip
    assert c.failed == []
    par = c.history.parallel["chl-186/al-2/t-11"]
    assert par[-1].stop == "2026-02-03"


# ---------------------------------------------------------- OCR: a 6 read as „б“ or „0б“


def test_ocr_six_read_as_be_in_a_citation() -> None:
    """ЗСН (ДВ бр. 34/2001, a scan): „изискванията на чл. б,ал. 2“ (чл. 61) and „чл. 6, ал. 1
    и 0б“ (чл. 8, ал. 3) are чл. 6, ал. 2 and ал. 6: no unit is numbered „б“ or „0б“ (engine
    round 2's sample, false). Letters stay letters."""
    from murtvi.parse.dvpdf import ocr_glue

    assert ocr_glue("изискванията на чл. б,ал. 2.") == "изискванията на чл. 6, ал. 2."
    assert ocr_glue("изискванията на чл. 6, ал. 1 и 0б.") == "изискванията на чл. 6, ал. 1 и 6."
    # as the cut has it, the 1 read as „|“ and the „и“ glued on both sides
    assert ocr_glue("на изискванията на чл. 6, ал. |и0б.") == "на изискванията на чл. 6, ал. 1 и 6."
    for kept in ("т. б) и в)", "съгласно б. „а“", "по т. 2, б. „б“"):
        assert ocr_glue(kept) == kept


# ------------------------------------------------- an abbreviation before a company's name


def test_an_abbreviation_before_a_quoted_name_is_not_the_act(registry: Registry) -> None:
    """ЗЖТ чл. 3, ал. 1: „… от Националната компания „Железопътна инфраструктура“ (НК „ЖИ“)“
    and „Правилника на НК „ЖИ““: the company, not the Наказателния кодекс (engine round 2's
    sample)."""
    from murtvi.legal.paths import parse_path
    from murtvi.refs.extract import extract_refs

    for text in ("се осъществява от Националната компания „Железопътна инфраструктура“ "
                 "(НК „ЖИ“) или от търговци", "издава Правилника на НК „ЖИ“;",
                 "Концесионерът предоставя информацията по ал. 1 на НК „ЖИ“."):  # fmt: skip
        got = extract_refs(text, act="zzht", src=parse_path("чл. 3"), registry=registry)
        assert [r.act for r in got if r.act == "nk"] == []
    got = extract_refs("по реда на НК се наказва", act="zzht", src=parse_path("чл. 3"),
                       registry=registry)  # fmt: skip
    assert [r.act for r in got] == ["nk"]


# ------------------------------------------- a cascade of раздели spread over several §§

BASE_ZV = ["ЗАКОН", "за примерните препратки", "Глава десета", "УПРАВЛЕНИЕ",
           "Раздел I", "Общи положения", "Чл. 150. Общо.",
           "Раздел II", "Органи", "Чл. 151. Органи.",
           "Раздел III", "Планиране", "Чл. 157. Планове.",
           "Раздел IV", "Мониторинг", "Чл. 169. Мониторинг.",
           "Раздел V", "Кадастър", "Чл. 175. Кадастър.",
           "Раздел VI", "Регистри", "Чл. 182. Регистри.",
           "Раздел VII", "Контрол", "Чл. 187. Контролът се осъществява от министъра.",
           "Заключителни разпоредби",
           "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
Z_ZV = [*ZID_HEAD,
        "§ 75. В глава десета се създават нови раздел III с чл. 156а - 156б и раздел IV с чл. "
        "156в:",
        "„Раздел III", "Цели", "Чл. 156а. Цели.", "Чл. 156б. Мерки.", "Раздел IV", "Програми",
        "Чл. 156в. Програми.“",
        "§ 76. Досегашният раздел III от глава десета става раздел V и наименованието му се "
        "изменя така: „Планове за управление“.",
        "§ 77. В чл. 157 думата „Планове“ се заменя с „Плановете“.",
        "§ 83. В глава десета досегашният раздел IV става раздел VI.",
        "§ 90. В глава десета досегашният раздел V става раздел VII.",
        "§ 97. В глава десета досегашният раздел VI става раздел VIII.",
        "§ 100. В глава десета досегашният раздел VII става раздел IХ и в него в чл. 187 се "
        "правят следните изменения:",
        "1. Думата „министъра“ се заменя с „министъра на околната среда“.",
        *ZID_TAIL]  # fmt: skip


def test_a_cascade_of_sections_spread_over_paragraphs() -> None:
    """ЗВ (ДВ бр. 65/2006): § 75 creates new раздели III – V with чл. 156а – 156р; §§ 76, 83,
    90, 97 and 100, with §§ on articles between them, move the old раздели III – VII on. One
    cascade: before, § 75 found раздел III taken and ЗВ had no чл. 156а – 156р (5 signals into
    ЗВ, engine round 2's sample). „… става раздел ХI и в него в чл. 187 се правят следните
    изменения:“ moves the раздел and amends чл. 187."""
    c = _consolidate(BASE_ZV, (65, "2006-08-11", Z_ZV))
    assert c.failed == []
    final = c.history.final
    heads = {s: n.heading for s, n in final.nodes.items() if s.startswith("glava-10/razdel-")}
    assert heads == {
        "glava-10/razdel-1": "Общи положения", "glava-10/razdel-2": "Органи",
        "glava-10/razdel-3": "Цели", "glava-10/razdel-4": "Програми",
        "glava-10/razdel-5": "Планове за управление", "glava-10/razdel-6": "Мониторинг",
        "glava-10/razdel-7": "Кадастър", "glava-10/razdel-8": "Регистри",
        "glava-10/razdel-9": "Контрол",
    }  # fmt: skip
    assert final.nodes["chl-156a"].parent == "glava-10/razdel-3"
    assert final.nodes["chl-169"].parent == "glava-10/razdel-6"
    assert "министъра на околната среда" in final.nodes["chl-187"].text


def test_units_of_a_naredba_named_by_its_basis(registry: Registry) -> None:
    """ЗТРРЮЛНЦ чл. 13, ал. 10 (ДВ бр. 67/2025): „декларацията по чл. 62а, ал. 2, т. 2 от
    наредбата по чл. 31“: чл. 62а is the наредба's; чл. 31 the law's (sample 13, false)."""
    from murtvi.legal.paths import parse_path, path_slug
    from murtvi.refs.extract import extract_refs

    got = extract_refs("се подписват декларацията по чл. 62а, ал. 2, т. 2 от наредбата по чл. "
                       "31 и", act="ztrryulnts", src=parse_path("чл. 13, ал. 10"),
                       registry=registry)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in got] == [
        ("unresolved", "chl-62a/al-2/t-2"), ("ztrryulnts", "chl-31")
    ]  # fmt: skip
