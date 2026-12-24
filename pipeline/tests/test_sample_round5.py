# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""False findings of precision sample round 5 (docs/SCALE.md, seed 20261220)."""

from __future__ import annotations

from typing import Any

import pytest

from murtvi.legal.paths import format_path, parse_slug, path_slug
from murtvi.parse.amending import _Ctx, classify_text
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import extract_refs
from murtvi.refs.registry import Registry


def test_a_renumbering_without_the_dot_of_al() -> None:
    """ДВ бр. 71/2019, § 1 (ЗВР чл. 24): „Досегашната ал. 6 става ал 7.“"""
    (o,) = classify_text("Досегашната ал. 6 става ал 7.", _Ctx(), unit="x")[0]
    assert (o.kind, [format_path(t) for t in o.to]) == ("renumber", ["ал. 7"])


def test_an_alineya_number_with_a_space() -> None:
    """ЗПУО чл. 283: „(4 ) Средствата за …“ is ал. 4."""
    act = parse_structure(["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Едно.",
                           "(4 ) Четири."])[0]  # fmt: skip
    assert [u.slug for u in act.units] == ["chl-1", "chl-1/al-1", "chl-1/al-4"]


def test_a_note_between_a_citation_and_its_act(registry: Registry) -> None:
    """ЗВНАУА чл. 3, т. 2: „по чл. 76г, ал. 1 (отм. – ДВ, бр. 95 от 2015 г.) от Закона за
    акцизите и данъчните складове“ cites that law, not ЗВНАУА."""
    (m,) = extract_refs("на лицата по чл. 76г, ал. 1 (отм. – ДВ, бр. 95 от 2015 г.) от Закона "
                        "за акцизите и данъчните складове;", act="zvnaua", src=(),
                        registry=registry)  # fmt: skip
    assert m.act != "zvnaua" and path_slug(m.path) == "chl-76g/al-1"


def test_a_crime_from_the_acts_own_list(registry: Registry) -> None:
    """ЗЕЗР чл. 16, ал. 1, т. 8: „престъпление от списъка по чл. 10, ал. 2“ is ЗЕЗР's own
    list, not the Наказателния кодекс."""
    (m,) = extract_refs("за престъпление от списъка по чл. 10, ал. 2;", act="zezr", src=(),
                        registry=registry)  # fmt: skip
    assert m.act == "zezr"


def _act(base: list[str]) -> Any:
    from murtvi.export.build import consolidate_sources
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    title = "Закон за примерните препратки"
    s = Source(id="zpp", title=title, short="ЗПП",
               dv=DvIssue(year=2009, number=12, date="2009-02-08"),
               url="https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=12",
               sha256="0" * 64, id_mat=12)  # fmt: skip
    return consolidate_sources(slug="zpp", short="ЗПП", title=title, kind="zakon",
                               base=(s, base), amendments=[])  # fmt: skip


def test_a_point_of_the_definitions_cited_without_their_alineya(registry: Registry) -> None:
    """ЗПО ДР § 1, т. 13: „§ 1, т. 6 от допълнителните разпоредби на Закона за кредитните
    институции“; ЗКИ's § 1 has always had алинеи, its ал. 1 the definitions (ал. 2 has
    points too)."""
    from murtvi.export.build import finish_act, prepare_act, read_through_first_para

    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. Прилага се § 1, т. 2 от допълнителните разпоредби.",
            "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ",
            "§ 1. (1) По смисъла на този закон:", "1. „Едно“ е първото.",
            "2. „Две“ е второто.", "(2) Не се прилагат:", "1. едно;", "2. две.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    p = prepare_act(_act(base), registry, "2026-12-14")
    read_through_first_para([p])
    assert "dr/par-1/al-1/t-2" in {r.tgt.slug for r in p.refs}
    assert finish_act(p, "2026-12-14").findings == []


def test_a_point_of_a_lead_in_whose_list_the_text_lacks(registry: Registry) -> None:
    """ЗППК чл. 51 (ДВ бр. 27/2016, § 21): „… предшестващи датата на издаване на
    свидетелството:“ and the points in a picture, no text; ал. 2 cites „ал. 1, т. 2 и 3“.
    Such a finding rests on partial facts."""
    from murtvi.export.build import _PARTIAL_EN, finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Признават се следните доказателства:",
            "(2) Доказателствата по ал. 1, т. 2 се признават.",
            "Чл. 2. (1) Едно:", "1. а.", "(2) Прилага се ал. 1, т. 3.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    act = finish_act(prepare_act(_act(base), registry, "2026-12-14"), "2026-12-14")
    got = {f.tgt.slug: _PARTIAL_EN in f.explanation.en for f in act.findings}
    # чл. 2, ал. 1 has a point: its т. 3 is missing on full facts
    assert got == {"chl-1/al-1/t-2": True, "chl-2/al-1/t-3": False}


ZID_TITLE = "Закон за изменение и допълнение на Закона за примерните препратки"


def test_new_words_that_open_a_list_with_its_points() -> None:
    """ДВ бр. 30/2018, § 31, т. 2 on ЗРАСРБ чл. 30: „В ал. 2 накрая думите „заинтересована
    страна“ се заменят със „заинтересовано лице, като обхваща:“ and т. 1 – 4 inside the same
    quote; ал. 11 later cites „ал. 2, т. 2, 3 и 4“."""
    from murtvi.export.build import consolidate_sources
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(sid: str, n: int, date: str, title: str) -> Source:
        return Source(id=sid, title=title, short="ЗПП",
                      dv=DvIssue(year=int(date[:4]), number=n, date=date),
                      url=f"https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat={n}",
                      sha256="0" * 64, id_mat=n)  # fmt: skip

    title = "Закон за примерните препратки"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 30. (1) Едно.",
            "(2) Сигнал може да подаде всяка заинтересована страна.", "(3) Три.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2009 г.)",
           "§ 1. В чл. 30 се правят следните изменения и допълнения:",
           "1. В ал. 2 накрая думите „заинтересована страна“ се заменят със „заинтересовано"
           " лице, като обхваща:",
           "1. нарушения при провежданите процедури;", "2. конфликт на интереси;",
           "3. наличие на плагиатство;", "4. недостоверност на представените научни данни.“",
           "2. Алинея 3 се изменя така:", "„(3) Сигналът по ал. 2, т. 4 трябва.“",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
           "§ 2. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
           "Законът е приет от 44-тото Народно събрание."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(src("zpp", 12, "2009-02-08", title), base),
        amendments=[(src("zid", 30, "2018-04-03", ZID_TITLE), zid)],
    )  # fmt: skip
    assert c.failed == []
    now = {s: v[-1].node.text for s, v in c.history.versions.items() if s.startswith("chl-30/al-2")}
    assert now == {
        "chl-30/al-2": "Сигнал може да подаде всяка заинтересовано лице, като обхваща:",
        "chl-30/al-2/t-1": "нарушения при провежданите процедури;",
        "chl-30/al-2/t-2": "конфликт на интереси;",
        "chl-30/al-2/t-3": "наличие на плагиатство;",
        "chl-30/al-2/t-4": "недостоверност на представените научни данни.",
    }


def _src(sid: str, n: int, date: str, title: str) -> Any:
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    return Source(id=sid, title=title, short="ЗПП",
                  dv=DvIssue(year=int(date[:4]), number=n, date=date),
                  url=f"https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat={n}",
                  sha256="0" * 64, id_mat=n)  # fmt: skip


def _consolidate(base: list[str], *zids: tuple[int, str, list[str]]) -> Any:
    from murtvi.export.build import consolidate_sources

    title = "Закон за примерните препратки"
    return consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 12, "2009-02-08", title), base),
        amendments=[(_src(f"zid{n}", n, d, ZID_TITLE), z) for n, d, z in zids],
    )  # fmt: skip


ZID_HEAD = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
            "(обн., ДВ, бр. 12 от 2009 г.)"]  # fmt: skip
ZID_TAIL = ["ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 9. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
            "Законът е приет от 51-вото Народно събрание."]  # fmt: skip


@pytest.mark.parametrize(
    "lead",
    ["§ 1. В допълнителната разпоредба се правят следните изменения и допълнения:",
     "§ 1. В допълнителната разпоредба:"],
)  # fmt: skip
def test_a_zone_heading_made_plural(lead: str) -> None:
    """ДВ бр. 88/2026, § 2 on ЗРЖМ: „Наименованието се изменя така: „Допълнителни
    разпоредби“.“ of a „Допълнителна разпоредба“; a zone is no unit."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Допълнителна разпоредба",
            "§ 1. По смисъла на този закон „едно“ е едно.", "Заключителни разпоредби",
            "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, lead, "1. Наименованието се изменя така: „Допълнителни разпоредби“.",
           "2. Създава се § 1а:", "„§ 1а. Нов.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (88, "2026-10-20", zid))
    assert c.failed == []
    assert "dr/par-1a" in c.history.versions


def test_a_lead_for_word_changes_throughout_the_act() -> None:
    """ДВ бр. 8/2011, § 7, т. 30 on ЗВД: „В останалите текстове на закона:“ and points with
    no unit named, „Абревиатурата „РВМС“ се заменя с „ОДБХ“;“: throughout the act."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Контролът се упражнява от РВМС.",
            "Чл. 2. (1) Директорът на РВМС решава.", "(2) Генералният директор утвърждава.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В закона се правят следните изменения:",
           "1. В чл. 2, ал. 2 думата „Генералният“ се заменя с „Изпълнителният“.",
           "2. В останалите текстове на закона:", "а) абревиатурата „РВМС“ се заменя с „ОДБХ“;",
           "б) думите „генералния“ и „генералният“ се заменят съответно с „изпълнителния“ и"
           " „изпълнителният“.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (8, "2011-01-25", zid))
    assert c.failed == []
    now = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert now["chl-1"] == "Контролът се упражнява от ОДБХ."
    assert now["chl-2/al-1"] == "Директорът на ОДБХ решава."
    assert now["chl-2/al-2"] == "Изпълнителният директор утвърждава."


def test_an_amending_law_titled_by_another_form_of_the_acts_name() -> None:
    """The census sorts an automatic act's forms: ЗПП (2005)'s first is „Закона за правна
    помощ“, and its own ЗИД of ДВ бр. 28/2013 („… на Закона за правната помощ“) gave it no
    step (nor 3 more; 9 of ЗВД, 5 of ЗДКИСДПКИ)."""
    from murtvi.export.build import amends_by_title

    names = ["Закона за правна помощ", "Закона за правната помощ"]
    assert amends_by_title("Закон за изменение и допълнение на Закона за правната помощ", names)
    assert amends_by_title("Закон за изменение и допълнение на Наказателно-процесуалния кодекс",
                           ["Наказателнопроцесуалния кодекс"])  # fmt: skip
    assert not amends_by_title(
        "Закон за изменение и допълнение на Закона за данъците върху доходите на физическите"
        " лица", ["Закона за данъците"])  # fmt: skip
    base = ["ЗАКОН", "за правната помощ", "Чл. 1. Изречение първо. Изречение второ в същия срок.",
            "Заключителни разпоредби", "§ 1. Законът влиза в сила от 1 януари 2006 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за правната помощ (обн., ДВ, бр. 79 от"
           " 2005 г.)", "§ 1. В чл. 1, изречение второ думите „същия срок“ се заменят със „срок"
           " три години“.", *ZID_TAIL[1:]]  # fmt: skip
    from murtvi.export.build import consolidate_sources

    title = "Закон за правната помощ"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon", genitive=names[0], ks_names=names,
        base=(_src("zpp", 79, "2005-09-30", title), base),
        amendments=[(_src("zid", 28, "2013-03-22",
                          "Закон за изменение и допълнение на Закона за правната помощ"), zid)],
    )  # fmt: skip
    assert [v.node.text for v in c.history.versions["chl-1"]][-1].endswith("срок три години.")


def test_a_first_point_run_in_with_its_number_apart_from_the_dot() -> None:
    """ДВ бр. 31/2006, § 93 on ЗВД: „В Закона за ветеринарномедицинската дейност (ДВ, бр. 87
    от 2005 г.) се правят следните изменения и допълнения: 1 . В чл. 257, ал. 1 се създава т.
    5:“ on one line, the new point on the next."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Видове:", "1. едно;", "2. две.",
            "(2) Втора.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    other = ["ЗАКОН", "за друго", "Чл. 1. Друго.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             "§ 9. В Закона за примерните препратки (ДВ, бр. 12 от 2009 г.) се правят следните"
             " изменения и допълнения: 1 . В чл. 1, ал. 1 се създава т. 3:", "„3. три.“",
             "2 . В чл. 1 ал. 2 се отменя.",
             "§ 10. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
             "Законът е приет от 40-тото Народно събрание."]  # fmt: skip
    from murtvi.export.build import consolidate_sources

    title = "Закон за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 12, "2009-02-08", title), base),
        amendments=[(_src("zd", 31, "2010-04-14", "Закон за друго"), other)],
    )  # fmt: skip
    assert c.failed == []
    assert c.history.versions["chl-1/al-1/t-3"][-1].node.text == "три."
    assert c.history.versions["chl-1/al-2"][-1].status == "repealed"


def test_a_name_whose_quotes_close_with_one_mark_opens_no_block() -> None:
    """ЗЗБ чл. 71 (ДВ бр. 102/2006): „(1) Главна дирекция „Национална служба „Гражданска
    защита“ осъществява:“ left a quote open and swallowed the rest of the law (42 units under
    a § outside any zone, 54 steps not applied)."""
    lines = ["ЗАКОН", "за примерните препратки",
             "Чл. 71. (1) Главна дирекция „Национална служба „Гражданска защита“ осъществява:",
             "1. едно;", "2. две.", "Чл. 72. Друго.", "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА",
             "§ 1. По смисъла на този закон:", "1. „Едно“ е едно.",
             "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    act = parse_structure(lines)[0]
    assert [u.slug for u in act.units] == [
        "chl-71", "chl-71/al-1", "chl-71/al-1/t-1", "chl-71/al-1/t-2", "chl-72",
        "dr/par-1", "dr/par-1/t-1", "pzr/par-2",
    ]  # fmt: skip
    # new text opened mid-line still is: "… се изменя така: „Сметката включва:"
    zid = ["ЗАКОН", "за изменение на Закона за примерните препратки",
           "§ 1. В чл. 5 ал. 1 се изменя така: „(1) Сметката включва:", "1. едно;",
           "2. две.“", "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    (u,) = [u for u in parse_structure(zid)[0].units if u.slug == "par-1"]
    assert u.quoted == ["1. едно;", "2. две.“"]


def test_a_roman_sub_point_of_an_eu_act(registry: Registry) -> None:
    """ЗЛПХМ чл. 217, т. 6: „по смисъла на чл. 4, буква б), подточка i) от Делегиран
    регламент (ЕС) 2016/161“ cites the regulation, not ЗЛПХМ."""
    refs = extract_refs("за кода на продукта по смисъла на чл. 4, буква б), подточка i) от "
                        "Делегиран регламент (ЕС) 2016/161 за лекарствените продукти;",
                        act="zlphm", src=(), registry=registry)  # fmt: skip
    assert refs and all(m.act != "zlphm" for m in refs)


@pytest.mark.parametrize(
    ("text", "want"),
    [
        # ДВ бр. 87/2005, § 17 on ЗОАРАКСД: the annex named after the act
        ("В Закона за ограничаване на административното регулиране и административния контрол"
         " върху стопанската дейност (обн., ДВ, бр. 55 от 2003 г.; изм., бр. 31 от 2005 г.), в"
         " приложението към чл. 9, ал. 1, т. 2, в т. 25 след думата „производство“ се добавя"
         " „и търговия“.", ("insert-words", ["pril/t-25"])),
        ("В Закона за ограничаване на административното регулиране и административния контрол"
         " върху стопанската дейност (обн., ДВ, бр. 55 от 2003 г.) в приложението към чл. 9, ал."
         " 1, т. 2 се създава т. 40:", ("insert", ["pril/t-40"])),
        # ДВ бр. 107/2003, § 29: a point of the annex, the annex after it
        ("Точка 28 от приложението към чл. 9, ал. 1, т. 2 се изменя така:",
         ("replace", ["pril/t-28"])),
    ],
)  # fmt: skip
def test_an_annex_attached_to_a_point_after_the_acts_name(
    text: str, want: tuple[str, list[str]]
) -> None:
    from murtvi.parse.amending import _Ctx, classify_text

    (o,) = classify_text(text, _Ctx(), unit="§ 1", payload=["„40. Нова дейност.“"])[0]
    assert (o.kind, [path_slug(t) for t in o.targets]) == want


def test_a_ruling_that_voids_a_whole_amending_law_revives_the_old_words() -> None:
    """КС, ДВ бр. 43/2010: „Обявява за противоконституционен Закона за изменение на Закона за
    Националния архивен фонд (обн., ДВ, бр. 103 от 2009 г., в сила от 29.ХІІ.2009 г.).“ ДВ
    бр. 59/2010 then amends the words the voided law had changed (ЗНАФ, 14 of 17 steps not
    applied)."""
    from dataclasses import replace as dc_replace

    from murtvi.export.build import consolidate_sources

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Директорите на архивите решават.",
            "Чл. 2. Друго.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    voided = ["ЗАКОН", "за изменение на Закона за примерните препратки",
              "§ 1. В чл. 1 думите „Директорите на архивите“ се заменят с „Агенцията“.",
              "§ 2. Създава се чл. 3:", "„Чл. 3. Нов.“", "§ 3. Член 2 се отменя.",
              "Законът е приет от 41-ото Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 2", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен Закона за изменение на Закона за примерните"
              " препратки (обн., ДВ, бр. 103 от 2009 г., в сила от 29.ХІІ.2009 г.).",
              "Председател: Евгени Танчев"]  # fmt: skip
    later = ["ЗАКОН", "за изменение на Закона за примерните препратки",
             "§ 1. В чл. 1 думите „Директорите на архивите“ се заменят с „Председателят на"
             " агенцията“.", "Законът е приет от 41-ото Народно събрание."]  # fmt: skip
    title = "Закон за примерните препратки"
    zid = "Закон за изменение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 12, "2009-02-08", title), base),
        amendments=[(_src("zid103", 103, "2009-12-29", zid), voided),
                    (dc_replace(_src("ks43", 43, "2010-06-08", "Решение № 2 от 2010 г."),
                                ks=True), ruling),
                    (_src("zid59", 59, "2010-07-30", zid), later)],
    )  # fmt: skip
    assert c.failed == []
    v = c.history.versions
    assert [x.node.text for x in v["chl-1"]] == [
        "Директорите на архивите решават.", "Агенцията решават.",
        "Директорите на архивите решават.", "Председателят на агенцията решават.",
    ]  # fmt: skip
    assert v["chl-3"][-1].status == "voided"
    assert v["chl-2"][-1].status == "live"


def test_a_dyal_repealed_created_anew_and_headings_renumbered() -> None:
    """ДВ бр. 109/2013 on ЗДКИСДПКИ: „§ 55. В част трета дял първи с чл. 171 – 193 се
    отменя.“, „§ 56. В част трета се създава нов дял първи с нови чл. 171 – 193:“, „§ 58.
    Досегашният дял втори на част трета става дял трети.“, „§ 60. Досегашната глава
    деветнадесета става глава двадесет и трета.“"""
    base = ["ЗАКОН", "за примерните препратки", "ЧАСТ ПЪРВА", "ОБЩИ", "Глава първа", "Общи",
            "Чл. 1. Едно.", "ЧАСТ ВТОРА", "ДРУГИ", "Дял първи", "Стари фондове",
            "Глава втора", "Фондове", "Чл. 2. Две.", "Чл. 3. Три.", "Дял втори", "Дружества",
            "Глава трета", "Дружества", "Чл. 4. Четири.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В част втора дял първи с чл. 2 и 3 се отменя.",
           "§ 2. В част втора се създава нов дял първи с нови чл. 2 и 3:", "„Дял първи",
           "Нови фондове", "Глава втора", "Нови", "Чл. 2. Нова две.", "Чл. 3. Нова три.“",
           "§ 3. Досегашният дял втори на част втора става дял трети.",
           "§ 4. Досегашната глава трета става глава четвърта.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (109, "2013-12-20", zid))
    assert c.failed == []
    nodes = c.history.final.nodes
    assert nodes["chast-2/dyal-1"].heading == "Нови фондове"
    assert (nodes["chast-2/dyal-3"].heading, nodes["glava-4"].parent) == (
        "Дружества", "chast-2/dyal-3")  # fmt: skip
    assert (nodes["chl-4"].parent, nodes["chl-2"].text) == ("glava-4", "Нова две.")
    assert "glava-3" not in nodes and "chast-2/dyal-2" not in nodes


def test_an_acts_name_straight_after_the_citation(registry: Registry) -> None:
    """ЗТМТМ чл. 59, ал. 2: „наредбата по чл. 28, ал. 8 Закона за насърчаване на заетостта“,
    no „от“: the citation is that law's (rounds 3, 4 and 6b)."""
    refs = extract_refs("съгласно наредбата по чл. 28, ал. 8 Закона за насърчаване на "
                        "заетостта.", act="ztmtm", src=(), registry=registry)  # fmt: skip
    assert refs and all(m.act != "ztmtm" for m in refs)


def test_a_crime_of_the_acts_own_general_article(registry: Registry) -> None:
    """ЗПФКПП чл. 4: „престъпленията по чл. 3, ал. 3“; crimes are defined in НК's special
    part, from чл. 95, so a lower article is the citing act's own."""
    (m,) = extract_refs("при извършване на престъпленията по чл. 3, ал. 3;", act="zpfkpp",
                        src=(), registry=registry)  # fmt: skip
    assert m.act == "zpfkpp"
    (n,) = extract_refs("за престъпление по чл. 321, ал. 2;", act="zpfkpp", src=(),
                        registry=registry)  # fmt: skip
    assert n.act != "zpfkpp"


def test_a_note_of_the_combined_nomenclature(registry: Registry) -> None:
    """ЗЗНН ДР § 1, т. 29: „т. 2, буква „е“ от допълнителните забележки на глава 27 от
    Комбинираната номенклатура“ is not ЗЗНН's § 1, т. 2."""
    refs = extract_refs("по смисъла на т. 2, буква „е“ от допълнителните забележки на глава 27 "
                        "от Комбинираната номенклатура;", act="zznn",
                        src=parse_slug("dr/par-1/t-29"), registry=registry)  # fmt: skip
    assert refs and all(m.act != "zznn" for m in refs)


def test_a_stacked_suffix_printed_with_a_dot() -> None:
    """ДВ бр. 103/2016 on ЗЕС: „Създава се чл. 251г.1:“ + „„Чл. 251г.1. (1) …“: чл. 251г1."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 251г. Едно.", "Чл. 252. Две.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. Създава се чл. 251г.1:", "„Чл. 251г.1. (1) Първа.", "(2) Втора.“",
           *ZID_TAIL]  # fmt: skip
    later = [*ZID_HEAD, "§ 1. В чл. 251г.1, ал. 2 думата „Втора“ се заменя с „Друга“.",
             *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (103, "2016-12-27", zid), (28, "2020-03-24", later))
    assert c.failed == []
    assert c.history.versions["chl-251g1/al-2"][-1].node.text == "Друга."


def test_new_alinei_without_their_opening_quote() -> None:
    """ДВ бр. 79/2024, § 65, т. 4 on ЗНФО чл. 65: „Създават се ал. 8 – 11:“ and „(8) …“ with
    no opening quote; the new алинеи run to the next instruction."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 65. (1) Едно.", "(7) Седем.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 65 се правят следните изменения:",
           "1. В ал. 1 думата „Едно“ се заменя с „Първа“.", "2. Създават се ал. 8 – 10:",
           "(8) Осма:", "1. а;", "2. б.", "(9) Девета.", "(10) Десета.",
           "3. Алинея 7 се отменя.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (79, "2024-09-17", zid))
    assert c.failed == []
    v = c.history.versions
    assert [v[k][-1].node.text for k in ("chl-65/al-8/t-2", "chl-65/al-10")] == ["б.", "Десета."]
    assert v["chl-65/al-7"][-1].status == "repealed"


def test_a_range_written_across_a_gap_is_deliberate(registry: Registry) -> None:
    """ЗРБ чл. 10, ал. 5: „т. 1 – 8“ written in ДВ бр. 8/2016 across a т. 2 repealed in
    2006: no finding on т. 2, a deliberate reference („range-gap“)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Видове:", "1. едно;", "2. две;",
            "3. три;", "4. четири.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    rep = [*ZID_HEAD, "§ 1. В чл. 1, ал. 1 т. 2 се отменя.", *ZID_TAIL]
    rng = [*ZID_HEAD, "§ 1. В чл. 1 се създава ал. 2:", "„(2) Лицата по ал. 1, т. 1 – 4 плащат.“",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (30, "2006-04-07", rep), (8, "2016-01-26", rng))
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    assert [f.tgt.slug for f in act.findings] == []
    assert [(d.tgt.slug, d.rule) for d in act.deliberate or []] == [("chl-1/al-1/t-2", "range-gap")]


def test_a_later_everywhere_change_reads_an_earlier_first_only_change_as_everywhere() -> None:
    """ЗГ чл. 56, ал. 1: ДВ бр. 13/2017 changes „т. 4, 5 и 6“ (twice in the text before т. 1,
    no „навсякъде“: the first changed), then ДВ бр. 83/2018 „навсякъде“ the words holding the
    new „т. 4 – 7“ (rounds 3, 4 and 6b)."""
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 56. (1) Лицата по т. 4, 5 и 6 плащат, а за лицата по т. 4, 5 и 6 се прилага:",
            "1. едно.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    one = [*ZID_HEAD, "§ 1. В чл. 56, ал. 1 в текста преди т. 1 думите „т. 4, 5 и 6“ се заменят"
           " с „т. 4 – 7“.", *ZID_TAIL]  # fmt: skip
    every = [*ZID_HEAD, "§ 1. В чл. 56, ал. 1 в текста преди т. 1 навсякъде думите „по т. 4 –"
             " 7“ се заменят с „по т. 5 – 7“.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (13, "2017-02-07", one), (83, "2018-10-05", every))
    assert c.failed == []
    assert c.history.versions["chl-56/al-1"][-1].node.text == (
        "Лицата по т. 5 – 7 плащат, а за лицата по т. 5 – 7 се прилага:"
    )


def test_a_short_exception_between_the_citation_and_its_act(registry: Registry) -> None:
    """ЗФ чл. 53а, ал. 8: „съгласно чл. 5, точка 16, буква „б“, с изключение на пасивно
    усъвършенстване, съгласно Регламент (ЕС) № 952/2013 …“ is the regulation's."""
    refs = extract_refs("под един от митническите режими съгласно чл. 5, точка 16, буква „б“, с "
                        "изключение на пасивно усъвършенстване, съгласно Регламент (ЕС) № "
                        "952/2013 на Европейския парламент;", act="zf", src=(),
                        registry=registry)  # fmt: skip
    assert refs and all(m.act != "zf" for m in refs)


def test_a_citation_with_the_dot_of_al_left_out(registry: Registry) -> None:
    """ЗЕС чл. 93, ал. 1: „по чл. 90, ал 2, т. 4“ is чл. 90, ал. 2, т. 4; the quote keeps the
    act's own words."""
    src = parse_slug("chl-93/al-1")
    (m,) = extract_refs("на лицата по чл. 90, ал 2, т. 4;", act="zes", src=src, registry=registry)
    assert (path_slug(m.path), m.quote) == ("chl-90/al-2/t-4", "по чл. 90, ал 2, т. 4")


def test_lettered_articles_after_an_alineya_in_a_list() -> None:
    """ЗЕ чл. 207б, ал. 1: „чл. 38г, ал. 1, 38д, 38е и 38ж“ are чл. 38д – 38ж, not алинеи."""
    from murtvi.legal.paths import parse_citation

    cm = parse_citation("чл. 38г, ал. 1, 38д, 38е и 38ж", 0)
    assert cm is not None
    assert [path_slug(p) for t in cm.targets for p in t.expand()] == [
        "chl-38g/al-1", "chl-38d", "chl-38e", "chl-38zh"]  # fmt: skip


def test_the_same_words_put_back_at_the_cited_number_are_no_misdirection(
    registry: Registry,
) -> None:
    """ЗЗНН чл. 20, ал. 2 „по чл. 18, ал. 3“: the ал. 3 that ДВ бр. 11/2024, § 2 puts back
    is word for word the one the citation was written for (sample 6b, false)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 18. (1) Едно.", "(2) Две.",
            "Чл. 20. Прилага се чл. 18, ал. 2.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    one = [*ZID_HEAD, "§ 1. В чл. 18 се създава ал. 3:", "„(3) Особено правило.“",
           "§ 2. В чл. 20 думите „ал. 2“ се заменят с „ал. 3“.", *ZID_TAIL]  # fmt: skip
    two = [*ZID_HEAD, "§ 1. В чл. 18 досегашната ал. 3 става ал. 4.", *ZID_TAIL]
    three = [*ZID_HEAD, "§ 1. В чл. 18 се създава ал. 3:", "„(3) Особено правило.“",
             "§ 2. В чл. 18 ал. 4 се отменя.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (54, "2023-06-23", one), (86, "2023-10-13", two),
                     (11, "2024-02-02", three))  # fmt: skip
    assert c.failed == []
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    assert [f.kind for f in act.findings if f.src.slug == "chl-20"] == []


def test_the_annexes_replaced_are_not_the_point_they_are_attached_to() -> None:
    """ДВ бр. 17/2026, § 41 on ЗК (2018): „Приложенията към чл. 4, т. 2 се изменят така:“
    replaced чл. 4, т. 2 with the annexes' text; annexes are not modelled: unparsed."""
    from murtvi.parse.amending import _Ctx, classify_text

    (o,) = classify_text("Приложенията към чл. 4, т. 2 се изменят така:", _Ctx(), unit="§ 41",
                         payload=["„Приложение I", "Текст.“"])[0]  # fmt: skip
    assert (o.kind, o.targets, o.note) == ("unparsed", [], "annex")


def test_an_exception_inside_the_point_just_cited(registry: Registry) -> None:
    """ЗПООПЗПЕС чл. 64, ал. 3, т. 1: „по чл. 18, ал. 4, т. 4, с изключение на буква „б“,
    подбукви „аа“ и „бб““: the буква of чл. 18, ал. 4, т. 4, not of the citing point."""
    src = parse_slug("chl-64/al-3/t-1")
    refs = extract_refs("продукти по чл. 18, ал. 4, т. 4, с изключение на буква „б“, подбукви "
                        "„аа“ и „бб“;", act="zpoopzpes", src=src, registry=registry)  # fmt: skip
    assert [path_slug(m.path) for m in refs] == [
        "chl-18/al-4/t-4", "chl-18/al-4/t-4/b-b/b-aa", "chl-18/al-4/t-4/b-b/b-bb"]  # fmt: skip


def test_a_new_dyal_before_the_old_one_moves_in_a_later_paragraph() -> None:
    """ДВ бр. 109/2013 on ЗДКИСДПКИ: „§ 57. В част трета се създава нов дял втори с нови чл.
    194 – 262:“, „§ 58. Досегашният дял втори на част трета става дял трети.“: the new дял
    waits for the old one to move, as whole articles do across §§."""
    base = ["ЗАКОН", "за примерните препратки", "ЧАСТ ВТОРА", "ДРУГИ", "Дял първи", "Фондове",
            "Чл. 2. Две.", "Дял втори", "Дружества", "Чл. 4. Четири.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В част втора се създава нов дял втори с нов чл. 3:", "„Дял втори",
           "Нови", "Чл. 3. Три.“", "§ 2. Досегашният дял втори на част втора става дял трети.",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (109, "2013-12-20", zid))
    assert c.failed == []
    nodes = c.history.final.nodes
    assert (nodes["chast-2/dyal-2"].heading, nodes["chast-2/dyal-3"].heading) == (
        "Нови", "Дружества")  # fmt: skip
    assert (nodes["chl-3"].parent, nodes["chl-4"].parent) == ("chast-2/dyal-2", "chast-2/dyal-3")


def test_an_articles_letter_set_apart() -> None:
    """ДВ бр. 97/2012, § 16 on ЗА: „Създават се чл. 19б, 19в и 19 г:“ + „Чл. 19 г. (1) …“
    (nine false findings into чл. 19г)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 19а. Едно.", "Чл. 20. Две.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. Създават се чл. 19б, 19в и 19 г:", "„Чл. 19б. Б.", "Чл. 19в. В.",
           "Чл. 19 г. (1) Г.", "(2) Д.“", "§ 2. В чл. 19г ал. 2 се отменя.",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (97, "2012-12-07", zid))
    assert c.failed == []
    v = c.history.versions
    assert (v["chl-19g/al-1"][-1].node.text, v["chl-19g/al-2"][-1].status) == ("Г.", "repealed")


def test_a_pending_unit_cited_by_the_law_that_defers_it(registry: Registry) -> None:
    """ЗППИ ПЗР § 8: „чл. 12 – 23 … влизат в сила 9 месеца след обнародването“, cited from
    articles in force now: no finding, a deliberate reference („deferred-together“)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Прилага се чл. 2.", "Чл. 2. Две.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с"
            " изключение на чл. 2, който влиза в сила от 1 януари 2030 г."]  # fmt: skip
    act = finish_act(prepare_act(_consolidate(base), registry, "2026-12-14"), "2026-12-14")
    assert act.findings == []
    assert [(d.tgt.slug, d.rule) for d in act.deliberate or []] == [
        ("chl-2", "deferred-together")]  # fmt: skip


def test_razdeli_renumbered_in_a_glava_with_a_new_title() -> None:
    """ДВ бр. 57/2015 on ЗЗП: „§ 7. В глава девета се създава нов раздел II с чл. 181а –
    181ц:“, „§ 8. В глава девета досегашният раздел II става раздел III и наименованието му
    се изменя така: „Раздел III Помирителни комисии …““, „§ 23. … досегашният раздел III
    става раздел IV.“: one cascade (чл. 181м, 181н never created: 4 false)."""
    base = ["ЗАКОН", "за примерните препратки", "Глава девета", "Спорове", "Раздел I", "Общи",
            "Чл. 180. Едно.", "Раздел II", "Комисии", "Чл. 182. Две.", "Раздел III",
            "Колективни", "Чл. 186. Три.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 7. В глава девета се създава нов раздел II с чл. 181а и 181б:",
           "„Раздел II", "Алтернативно решаване", "Чл. 181а. А.", "Чл. 181б. Б.“",
           "§ 8. В глава девета досегашният раздел II става раздел III и наименованието му се"
           " изменя така: „Раздел III Помирителни комисии за решаване на спорове“.",
           "§ 9. В глава девета досегашният раздел III става раздел IV.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (57, "2015-07-28", zid))
    assert c.failed == []
    n = c.history.final.nodes
    assert [n[f"glava-9/razdel-{k}"].heading for k in (2, 3, 4)] == [
        "Алтернативно решаване",
        "Помирителни комисии за решаване на спорове",
        "Колективни",
    ]
    assert (n["chl-181b"].parent, n["chl-182"].parent, n["chl-186"].parent) == (
        "glava-9/razdel-2", "glava-9/razdel-3", "glava-9/razdel-4")  # fmt: skip


def test_a_second_sentence_in_the_letters_of_a_point() -> None:
    """ДВ бр. 17/2020, § 124 on ЗТ (2013): „В т. 68а, изречение второ навсякъде думите „чл.
    80, т. 1“ се заменят с „т. 90“.“, where т. 68а's words are in its букви (11 false)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Допълнителна разпоредба",
            "§ 1. По смисъла на този закон:", "68а. „Свързана услуга“ е:", "а) едно;",
            "б) друго. В случаите по смисъла на чл. 80, т. 1, букви „а“ няма услуга.",
            "Заключителни разпоредби",
            "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В § 1 от допълнителната разпоредба в т. 68а, изречение второ"
           " навсякъде думите „чл. 80, т. 1“ се заменят с „т. 90“.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (17, "2020-02-25", zid))
    assert c.failed == []
    assert "по смисъла на т. 90, букви" in c.history.versions["dr/par-1/t-68a/b-b"][-1].node.text


def test_three_razdeli_created_at_once() -> None:
    """ДВ бр. 95/2009, § 43 on ЗАДС: „В глава четвърта след чл. 73 се създават раздели VIа,
    VIб и VIв:“ (чл. 73а – 73н were never created: 4 false)."""
    base = ["ЗАКОН", "за примерните препратки", "Глава четвърта", "Акцизи", "Раздел VI",
            "Склад", "Чл. 73. Едно.", "Раздел VII", "Друго", "Чл. 74. Две.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 43. В глава четвърта след чл. 73 се създават раздели VIа, VIб и VIв:",
           "„Раздел VIа", "Първи", "Чл. 73а. А.", "Раздел VIб", "Втори", "Чл. 73б. Б.",
           "Раздел VIв", "Трети", "Чл. 73в. В.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (95, "2009-12-01", zid))
    assert c.failed == []
    n = c.history.final.nodes
    assert (n["chl-73a"].parent, n["chl-73v"].parent) == ("glava-4/razdel-6a", "glava-4/razdel-6v")


@pytest.mark.parametrize(
    "text",
    [
        "по чл. 2 от посочената директива;",
        "по смисъла на чл. 8 от Хагския акт от 1960 г.;",
        "по буква „й“ от същия параграф;",
    ],  # ЗДКИСДПКИ чл. 161а
)
def test_acts_named_by_a_description_are_not_the_citing_act(text: str, registry: Registry) -> None:
    """AI review round 1: „от посочената директива“ (Директива 2009/72), „от Хагския акт от
    1960 г.“ read as the citing act's own."""
    refs = extract_refs(text, act="zpp", src=parse_slug("chl-1"), registry=registry)
    assert refs and all(m.act != "zpp" for m in refs)


def test_a_share_after_a_list_of_points_is_no_point() -> None:
    """AI review round 1: „по т. 1, 2 и 3, 50 на сто“: the 50 is a share, not т. 50."""
    from murtvi.legal.paths import parse_citation

    cm = parse_citation("т. 1, 2 и 3, 50 на сто от дохода", 0)
    assert cm is not None
    assert [path_slug(p) for t in cm.targets for p in t.expand()] == ["t-1", "t-2", "t-3"]


@pytest.mark.parametrize(
    ("text", "kind"),
    [("В чл. 5 думите „стара“ с заменят с „нова“.", "replace-words"),  # ДВ бр. 62/2019, ЗКН
     ("Член 5 се изменя така.", "replace")],  # ДВ бр. 102/2012, § 82, ЗЛПХМ
)  # fmt: skip
def test_misprinted_instructions(text: str, kind: str) -> None:
    from murtvi.parse.amending import _Ctx, classify_text

    (o,) = classify_text(text, _Ctx(), unit="§ 1", payload=["„Чл. 5. Нов текст.“"])[0]
    assert o.kind == kind


def test_old_articles_repealed_by_their_old_numbers_before_new_ones_take_them() -> None:
    """ДВ бр. 95/2009 on ЗАДС: § 43 creates раздели VIа – VIв with new чл. 74 – 76, § 44
    repeals „досегашните чл. 74, 75 и 76“: the old ones, not the new (3 false)."""
    base = ["ЗАКОН", "за примерните препратки", "Глава четвърта", "Акцизи", "Раздел VI",
            "Склад", "Чл. 73. Едно.", "Чл. 74. Старо 74.", "Чл. 75. Старо 75.", "Раздел VII",
            "Друго", "Чл. 77. Две.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 43. В глава четвърта след чл. 73 се създават раздели VIа и VIб:",
           "„Раздел VIа", "Първи", "Чл. 74. Ново 74.", "Раздел VIб", "Втори",
           "Чл. 75. Ново 75.“", "§ 44. В раздел VI досегашните чл. 74 и 75 се отменят.",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (95, "2009-12-01", zid))
    assert c.failed == []
    v = c.history.versions
    assert [(x.status, x.node.text) for x in v["chl-74"]][-1] == ("live", "Ново 74.")


def test_a_missing_sentence_deleted_fails_without_crashing() -> None:
    """ДВ бр. 17/2020, § 124 on ЗТ (2013): „В т. 19 изречение второ се заличава.“ where the
    point has букви and no second sentence: a failed step, not an AssertionError (ЗТ (2013)
    and ЗВД were not built in the first round-2 batch)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Допълнителна разпоредба",
            "§ 1. По смисъла на този закон:", "19. „Услуга“ е:", "а) едно;", "б) друго.",
            "Заключителни разпоредби",
            "§ 2. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В § 1 от допълнителната разпоредба в т. 19 изречение второ се"
           " заличава.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (17, "2020-02-25", zid))
    assert len(c.failed) == 1


def test_a_point_of_an_annex_attached_to_a_point_named_after_a_comma() -> None:
    """ДВ бр. 82/2012, § 143 on ЗОАРАКСД: „в приложението към чл. 9, ал. 1, т. 2, т. 26 се
    отменя“ repealed the whole annex (its later points then „did not exist“: 11 of 24 failed
    steps)."""
    from murtvi.parse.amending import _Ctx, classify_text

    text = ("В Закона за ограничаване на административното регулиране и административния контрол"
            " върху стопанската дейност (обн., ДВ, бр. 55 от 2003 г.) в приложението към чл. 9,"
            " ал. 1, т. 2, т. 26 се отменя.")  # fmt: skip
    (o,) = classify_text(text, _Ctx(), unit="§ 143")[0]
    assert (o.kind, [path_slug(t) for t in o.targets]) == ("repeal", ["pril/t-26"])


@pytest.mark.parametrize(
    ("tail", "want"),
    [("в приложението към чл. 9, ал. 1, т. 2 се отменя т. 30.", ["pril/t-30"]),  # бр. 82/2012
     ("в приложението т. 39 „Далекосъобщителни дейности“ се заличава.", ["pril/t-39"])],  # 41/2007
)  # fmt: skip
def test_points_of_an_annex_repealed_in_other_words(tail: str, want: list[str]) -> None:
    """ЗОАРАКСД: „… се отменя т. 30.“ repealed the whole annex; „т. 39 „…“ се заличава“ was
    not read."""
    from murtvi.parse.amending import _Ctx, classify_text

    text = ("В Закона за ограничаване на административното регулиране и административния контрол"
            f" върху стопанската дейност (обн., ДВ, бр. 55 от 2003 г.) {tail}")  # fmt: skip
    (o,) = classify_text(text, _Ctx(), unit="§ 1")[0]
    assert (o.kind, [path_slug(t) for t in o.targets]) == ("repeal", want)


@pytest.mark.parametrize(
    ("tail", "want"),
    [("в т. 16 на приложението към чл. 9, ал. 1, т. 2 думата „диспансери“ се заменя с"
      " „центрове“.", ("replace-words", ["pril/t-16"])),  # ДВ бр. 59/2010, § 64
     ("т. 40 от приложението към чл. 9, ал. 1, т. 2 се отменя.",
      ("repeal", ["pril/t-40"])),  # ДВ бр. 92/2011, § 39
     ("в т. 41 от приложението към чл. 9, ал. 1, т. 2 думите „за деца“ се заличават.",
      ("delete-words", ["pril/t-41"]))],  # ДВ бр. 24/2019, § 27
)  # fmt: skip
def test_a_point_of_an_annex_named_before_the_annex(tail: str, want: tuple[str, list[str]]) -> None:
    """ЗОАРАКСД: „в т. 16 на приложението към чл. 9, ал. 1, т. 2 …“ was read as чл. 9, ал. 1,
    т. 2."""
    from murtvi.parse.amending import _Ctx, classify_text

    text = ("В Закона за ограничаване на административното регулиране и административния контрол"
            f" върху стопанската дейност (обн., ДВ, бр. 55 от 2003 г.) {tail}")  # fmt: skip
    (o,) = classify_text(text, _Ctx(), unit="§ 1")[0]
    assert (o.kind, [path_slug(t) for t in o.targets]) == want


@pytest.mark.parametrize(
    "text",
    ["В чл. 178, ал. 1 и ал. 2 думите „а“ се заменят с „б“.", "В чл. 178 ал. 1 и 2 се отменят."],
)
def test_a_conjunction_after_a_number_is_no_letter(text: str) -> None:
    """„ал. 1 и 2“ stays two алинеи (the first round-2 batch read „ал. 1и“, ЗДДС чл. 178)."""
    from murtvi.parse.amending import _Ctx, classify_text

    (o,) = classify_text(text, _Ctx(), unit="§ 1")[0]
    assert [path_slug(t) for t in o.targets] == ["chl-178/al-1", "chl-178/al-2"]


@pytest.mark.parametrize(
    ("text", "act"),
    [("се прилагат разпоредбите на глава ХV „Дружество“ от Закона за задълженията и"
      " договорите, с изключение на чл. 359, ал. 2 и чл. 360;", "zzd"),  # ЗДКИСДПКИ
     ("се прилагат определенията по чл. 3 от Регламент (ЕС) 2017/625, с изключение на т. 16,"
      " 17 и 18;", "unresolved")],  # ЗВД ДР § 1а
)  # fmt: skip
def test_an_exception_belongs_to_the_act_just_named(
    text: str, act: str, registry: Registry
) -> None:
    """AI sample of seed 20261223: „…, с изключение на чл. 359, ал. 2“ after the ЗЗД, „…, с
    изключение на т. 16“ after a regulation were read as the citing act's (7 false)."""
    refs = extract_refs(text, act="zdkisdpki", src=parse_slug("chl-171/al-5"), registry=registry)
    assert refs[-1].act == act


def test_a_range_member_renumbered_within_the_range(registry: Registry) -> None:
    """ЗКПО чл. 43, ал. 7 („ал. 1 – 6“) after a new алинея inside the range (AI review round
    2): a member whose text stays inside the range is no misdirection; the old ал. 6, now ал.
    7, left it."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) А.", "(2) Б.", "(3) В.", "(4) Г.",
            "(5) Д.", "(6) Е.", "Чл. 2. Прилагат се чл. 1, ал. 1 – 6.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 1 се правят следните изменения:",
           "1. Създава се нова ал. 3:", "„(3) Нова.“",
           "2. Досегашните ал. 3, 4, 5 и 6 стават съответно ал. 4, 5, 6 и 7.",
           *ZID_TAIL]  # fmt: skip
    act = finish_act(prepare_act(_consolidate(base, (98, "2018-11-27", zid)), registry,
                                 "2026-12-14"), "2026-12-14")  # fmt: skip
    mis = sorted(f.tgt.slug for f in act.findings if f.kind == "misdirected")
    kept = sorted(d.tgt.slug for d in act.deliberate or [] if d.rule == "moved-within-range")
    assert mis == ["chl-1/al-6"]
    assert kept == ["chl-1/al-3", "chl-1/al-4", "chl-1/al-5"]


def test_a_citation_with_its_own_repeal_note_is_deliberate(registry: Registry) -> None:
    """ЗВНАУА чл. 3: „по чл. 2 (отм. – ДВ, бр. 95 от 2015 г.)“: the text says the cited unit
    is repealed; no finding (AI review round 2)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Лицата по чл. 2 (отм. – ДВ, бр. 95 от"
            " 2015 г.) плащат.", "Чл. 2. Две.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    rep = [*ZID_HEAD, "§ 1. Член 2 се отменя.", *ZID_TAIL]
    act = finish_act(prepare_act(_consolidate(base, (95, "2015-12-04", rep)), registry,
                                 "2026-12-14"), "2026-12-14")  # fmt: skip
    assert act.findings == []
    assert [d.rule for d in act.deliberate or []] == ["named-repealed"]


def test_replaced_words_whose_preposition_the_text_puts_elsewhere() -> None:
    """ДВ бр. 6/2010, § 6, т. 3 on ППЗДДС чл. 12, ал. 8: „думите „по чл. 25, ал. 8“ се заменят
    с „по чл. 25, ал. 9““ where the text reads „по реда на чл. 25, ал. 8“ (AI review round 2)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 12. Издава се по реда на чл. 25, ал. 8.",
            "Чл. 25. Друго.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 12 думите „по чл. 25, ал. 8“ се заменят с „по чл. 25, ал. 9“.",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (6, "2010-01-22", zid))
    assert c.failed == []
    assert c.history.versions["chl-12"][-1].node.text == "Издава се по реда на чл. 25, ал. 9."


def test_a_ruling_that_voids_one_wording_does_not_void_the_unit() -> None:
    """КС Решение № 3/2019 (ДВ бр. 23/2019) on ЗДСл: „чл. 84а, ал. 1, т. 1 … в редакция след
    промените, осъществени с § 14 …“: the earlier wording stays (3 false, AI review round 2)."""
    from murtvi.parse.ks import ks_ops

    lines = ["РЕШИ:", "Обявява за противоконституционни чл. 84а, ал. 1, т. 1 от Закона за"
             " държавния служител в редакция след промените, осъществени с § 14 от Закона за"
             " изменение и допълнение на Закона за държавния служител (ДВ, бр. 58 от 2018 г.).",
             "Председател: Борис Велчев"]  # fmt: skip
    ops = ks_ops(lines, ["Закона за държавния служител"])
    assert [o.kind for o in ops] == ["unparsed"] and ops[0].note == "voids a wording"


def test_a_repeal_that_strikes_the_references_too(registry: Registry) -> None:
    """ДВ бр. 8/2003, § 8 on ЗППЦК: „Член 18 се отменя, както и срещаните в закона
    позовавания на него“: a remaining citation of чл. 18 is no finding."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Прилага се чл. 18.", "Чл. 18. Б.",
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    rep = [*ZID_HEAD, "§ 8. Член 18 се отменя, както и срещаните в закона позовавания на него.",
           *ZID_TAIL]  # fmt: skip
    act = finish_act(prepare_act(_consolidate(base, (8, "2003-01-24", rep)), registry,
                                 "2026-12-14"), "2026-12-14")  # fmt: skip
    assert act.findings == []
    assert [d.rule for d in act.deliberate or []] == ["repealed-together"]


def test_a_later_law_moves_the_day_the_base_puts_units_in_force() -> None:
    """ДВ бр. 85/2020, § 11 on the Закон за киберсигурност: „В параграф 14 от преходните и
    заключителните разпоредби думите „1 януари 2022 г.“ се заменят с „31 декември 2023 г.““
    (AI review round 2: the start date 01.01.2022 was wrong)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Чл. 2. Две.",
            "Преходни и заключителни разпоредби",
            "§ 14. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с"
            " изключение на чл. 2, който влиза в сила от 1 януари 2022 г."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 11. В параграф 14 от преходните и заключителните разпоредби думите"
           " „1 януари 2022 г.“ се заменят с „31 декември 2023 г.“.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (85, "2020-10-02", zid))
    assert [(v.status, v.start) for v in c.history.versions["chl-2"]][-1] == ("live", "2023-12-31")


def test_the_anchor_of_a_repeal_is_the_material_that_made_it(registry: Registry) -> None:
    """ДВ бр. 25/2022: the Закон за покритите облигации (§ 13 amends ЗПФИ) and the ЗИД на
    ЗПФИ; the ЗИД's repeals were anchored to the first material of the issue (AI review
    round 2)."""
    from dataclasses import replace as dc_replace

    from murtvi.export.build import consolidate_sources, finish_act, prepare_act

    title = "Закон за примерните препратки"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Прилага се чл. 2.", "Чл. 2. Две.",
            "Чл. 3. Три.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    other = ["ЗАКОН", "за други облигации", "Чл. 1. Нещо.", "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             "§ 13. В Закона за примерните препратки (ДВ, бр. 12 от 2009 г.) в чл. 3 думата"
             " „Три“ се заменя с „Трети“.",
             "§ 14. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
             "Законът е приет от 47-ото Народно събрание."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. Член 2 се отменя.", *ZID_TAIL]
    a = _src("zpo", 25, "2022-03-29", "Закон за други облигации")
    b = dc_replace(_src("zid", 25, "2022-03-29", ZID_TITLE), id="zid25b",
                   url="https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=171270",
                   id_mat=171270)  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=title, kind="zakon",
                            base=(_src("zpp", 12, "2009-02-08", title), base),
                            amendments=[(a, other), (b, zid)])  # fmt: skip
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    (f,) = [f for f in act.findings if f.tgt.slug == "chl-2"]
    assert any("idMat=171270" in an.url for an in f.anchors or [])


def test_a_formula_and_double_letters_stay_in_the_article_put_in_force_later() -> None:
    """ДВ бр. 110/2026, § 34 on ЗКПО: the new chapter's чл. 260я40 – 260я55 are in force from
    1 януари 2027 г.; the lines after a formula („където:“) and „аа)“ stayed with the earlier
    part, under the last article left there (AI review round 2: чл. 260я39, ал. 3)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Чл. 2. Две."]
    zid = [*ZID_HEAD, "§ 1. Създават се чл. 3 – 5:",
           "„Чл. 3. Три.", "Чл. 4. (1) Данъкът е:", "Д = П х 0,15,", "където:",
           "Д е данъкът;", "П е печалбата.", "(2) За целите на този член се прилага чл. 3.",
           "Чл. 5. Изборът е:", "1. за кредита:", "а) който е предоставен, като:",
           "аа) се увеличава печалбата, и", "бб) се прилага докрай;", "2. да приложи чл. 3.“",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
           "§ 9. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с"
           " изключение на § 1 относно чл. 4 и 5, който влиза в сила от 1 януари 2027 г.",
           "Законът е приет от 51-вото Народно събрание."]  # fmt: skip
    c = _consolidate(base, (110, "2026-12-08", zid))
    nodes = c.history.versions
    for k in ("chl-4/al-2", "chl-5/t-2"):
        assert [v.start for v in nodes[k] if v.status == "live"] == ["2027-01-01"]
    assert "chl-3/al-2" not in nodes and "chl-3/t-2" not in nodes


def test_a_renumbered_article_whose_paragraph_gets_the_points() -> None:
    """ДВ бр. 109/2013, § 61 on ЗДКИСДПКИ: „Досегашният чл. 195 става чл. 264 и в него в ал. 1
    се правят следните допълнения: 1. В т. 4 … 2. Създава се т. 9: …“ (AI review round 3)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.",
            "Чл. 2. (1) Наказва се, който:", "1. продава дялове;", "2. купува дялове.",
            "(2) Друго."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. Досегашният чл. 2 става чл. 5 и в него в ал. 1 се правят следните"
           " допълнения:", "1. В т. 1 след думата „дялове“ се добавя „или акции“.",
           "2. Създава се т. 3:", "„3. заменя дялове.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (109, "2013-12-20", zid))
    v = c.history.versions
    assert v["chl-5/al-1/t-1"][-1].node.text == "продава дялове или акции;"
    assert v["chl-5/al-1/t-3"][-1].node.text == "заменя дялове."


def test_a_unit_postponed_to_the_day_of_its_repeal_was_pending_until_then() -> None:
    """ЗОП чл. 39 and 41: ДВ бр. 63/2017, § 68 moved their start to 18 октомври 2018 г., the
    day ДВ бр. 86/2018 repealed them. Never in force, pending from the promulgation."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Чл. 2. Две.",
            "Преходни и заключителни разпоредби",
            "§ 14. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с"
            " изключение на чл. 2, който влиза в сила от 1 юли 2017 г."]  # fmt: skip
    z1 = [*ZID_HEAD, "§ 11. В параграф 14 от преходните и заключителните разпоредби думите"
          " „1 юли 2017 г.“ се заменят с „18 октомври 2018 г.“.", *ZID_TAIL]  # fmt: skip
    z2 = [*ZID_HEAD, "§ 1. Член 2 се отменя.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
          "§ 9. Законът влиза в сила от 18 октомври 2018 г.",
          "Законът е приет от 51-вото Народно събрание."]  # fmt: skip
    c = _consolidate(base, (63, "2017-06-04", z1), (86, "2018-10-16", z2))
    v = c.history.versions["chl-2"]
    assert [(x.start, x.status) for x in v] == [("2009-02-08", "pending"),
                                                ("2018-10-18", "repealed")]  # fmt: skip
    assert v[0].node.text == "Две."


def test_a_point_whose_paragraph_number_went_to_another_text(registry: Registry) -> None:
    """ЗФ чл. 34в, ал. 3 → чл. 34б, ал. 8, т. 3: ДВ бр. 21/2024 created ал. 6 and 7, and ал. 8
    became ал. 10; the number ал. 8 went to the former ал. 6, not to a new text (sample 7)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Едно.", "(2) Две.", "(3) Три.",
            "(4) Четири.", "(5) Пет.", "(6) Шест.", "(7) Седем.", "(8) Мерките са:",
            "1. първа;", "2. втора;", "3. трета.", "Чл. 2. Прилага се мярката по чл. 1, ал. 8,"
            " т. 3."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 1 се създават нови ал. 6 и 7:", "„(6) Нова шеста.",
           "(7) Нова седма.“", "§ 2. В чл. 1 досегашните ал. 6, 7 и 8 стават съответно ал. 8, 9"
           " и 10.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (21, "2024-03-12", zid))
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    (f,) = [f for f in act.findings if f.tgt.slug == "chl-1/al-8/t-3"]
    assert f.kind == "absent"
    assert "дава нов текст" not in f.explanation.bg
    assert "даден на друг, преномериран текст" in f.explanation.bg


def test_a_number_replaced_inside_a_list_after_one_keyword() -> None:
    """ДВ бр. 102/2018 on ЗЛПХМ чл. 259: „думите „ал. 19“ се заменят с „ал. 21““ where the text
    reads „по ал. 10, 13 и 19“ (AI review round 4, cause 8)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.",
            "Чл. 2. Наказва се, който наруши изискванията по ал. 10, 13 и 19 на "
            "чл. 1."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 2 думите „ал. 19“ се заменят с „ал. 21“.", *ZID_TAIL]
    c = _consolidate(base, (102, "2018-12-11", zid))
    v = c.history.versions["chl-2"][-1]
    assert v.node.text == "Наказва се, който наруши изискванията по ал. 10, 13 и 21 на чл. 1."


def test_words_in_curly_quotes_are_struck() -> None:
    """ДВ бр. 55/2007, § 37 on ЗКВНВП чл. 63, ал. 1: „думите “…” се заличават“ (AI review
    round 4, cause 7)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.",
            "Чл. 2. (1) Контролът се осъществява от министъра и на органите по чл. 5."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 2, ал. 1 думите “и на органите по чл. 5” се заличават.",
           *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (55, "2007-07-06", zid))
    assert (
        c.history.versions["chl-2/al-1"][-1].node.text == "Контролът се осъществява от министъра."
    )


def test_a_letter_does_not_take_the_act_of_the_letter_before(registry: Registry) -> None:
    """ЗАП чл. 2, ал. 5, т. 6а: „а) на чл. 26, ал. 2, т. 1, буква „а“ от Закона за пътищата;
    б) на чл. 139, ал. 1, т. 2 за масата …“ (ЗДвП, not ЗП; AI review round 4, cause 6)."""
    from murtvi.export.build import consolidate_sources, prepare_act

    title = "Закон за примерните препратки"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Агенцията:",
            "1. осъществява контрол по спазване на изискванията:",
            "а) на чл. 26, ал. 2, т. 1, буква „а“ от Закона за пътищата;",
            "б) на чл. 139, ал. 1, т. 2 за масата на пътните превозни средства."]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=title, kind="zakon",
                            base=(_src("zpp", 12, "2009-02-08", title), base),
                            amendments=[])  # fmt: skip
    p = prepare_act(c, registry, "2026-12-14")
    got = {(r.tgt.act, r.tgt.slug) for r in p.refs if r.src.slug == "chl-1/t-1/b-b"}
    assert got and all(a != "zp" for a, _ in got)


def test_a_new_paragraph_without_its_opening_quote_and_a_spaced_letter() -> None:
    """ДВ бр. 101/2015 on ЗНЗ: „4. Алинея 5 се изменя така:“ + „(5) Лицата … 8.“ (no opening
    quote, § 11) and „в ) точка 17 се отменя;“ (§ 17; AI review round 4, cause 2)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Едно.", "(5) Старо.",
            "Чл. 2. (1) Средствата са за:", "1. първо;", "2. второ;", "3. трето."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 1 се правят следните изменения:", "1. Алинея 5 се изменя така:",
           "(5) Лицата имат право на нова регистрация.“", "§ 2. В чл. 2, ал. 1:",
           "а) в т. 1 думата „първо“ се заменя с „първа“;", "б ) точка 2 се отменя;",
           "в) точка 3 се изменя така:", "„3. трета.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (101, "2015-12-22", zid))
    v = c.history.versions
    assert v["chl-1/al-5"][-1].node.text == "Лицата имат право на нова регистрация."
    assert v["chl-2/al-1/t-2"][-1].status == "repealed"
    assert v["chl-2/al-1/t-1"][-1].node.text == "първа;"


def test_sections_whose_sign_the_ocr_read_as_a_digit() -> None:
    """ДВ бр. 1/2002 (ЗЗЛД) and бр. 41/2001 (ЗРА), cut from the issue PDFs: „61. По смисъла на
    този закон:“ is § 1 ДР, „52.“ § 2, and „… от лодка. 5 2. Лицата …“ a § run on; a point
    52 after a point 51 stays a point (AI review round 5, causes 1 and 2)."""
    from murtvi.parse.dvpdf import sections_read_as_digits

    got = sections_read_as_digits([
        "Чл. 43. Текст.", "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА", "61. По смисъла на този закон:",
        "1. „Обработване“ е всяка операция.", "2. „Чепаре“ е ръчен уред. 5 2. Лицата отглеждат.",
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "53. (1) В едномесечен срок.",
    ])  # fmt: skip
    assert got[2:] == ["§ 1. По смисъла на този закон:", "1. „Обработване“ е всяка операция.",
                       "2. „Чепаре“ е ръчен уред.", "§ 2. Лицата отглеждат.",
                       "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
                       "§ 3. (1) В едномесечен срок."]  # fmt: skip
    points = ["ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ", "§ 1. По смисъла:", "51. точка.", "52. точка."]
    assert sections_read_as_digits(points) == points


def test_new_paragraphs_opened_on_the_instructions_own_line() -> None:
    """ДВ бр. 37/2003, § 13 on ЗЧРБ чл. 44: „В чл. 44 се създават ал. 7, 8 и 9: „(7) Към …“ on
    one line, „(8) …“ and „(9) ….“ below (AI review round 5, cause 3)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Едно.", "(6) Шест."]
    zid = [*ZID_HEAD, "§ 13. В чл. 1 се създават ал. 7, 8 и 9: „(7) Към Дирекцията „Полиция“ се"
           " създават домове за", "(8) Настаняването се извършва по заповед.",
           "(9) Редът се урежда с наредба.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (37, "2003-04-18", zid))
    v = c.history.versions
    assert v["chl-1/al-7"][-1].node.text.startswith("Към Дирекцията „Полиция“")
    assert v["chl-1/al-9"][-1].node.text == "Редът се урежда с наредба."


def test_citations_struck_from_a_list_another_law_added_to() -> None:
    """ДВ бр. 60/2015, § 45 on ЗГ ПЗР § 42, т. 2: „думите „чл. 115, ал. 1, т. 2, чл. 116, ал. 2 и
    чл. 249, ал. 5, т. 3“ се заличават“, where a law before put „чл. 183, ал. 2, т. 3“ among
    them (AI review round 5, cause 4)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.",
            "Чл. 2. Влизат в сила чл. 14, ал. 1, т. 2, чл. 115, ал. 1, т. 2, чл. 116, ал. 2, чл."
            " 183, ал. 2, т. 3 и чл. 249, ал. 5, т. 3, които влизат в сила от 1 януари "
            "2016 г."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 2 думите „чл. 115, ал. 1, т. 2, чл. 116, ал. 2 и чл. 249, ал."
           " 5, т. 3“ се заличават.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (60, "2015-08-07", zid))
    assert c.history.versions["chl-2"][-1].node.text == (
        "Влизат в сила чл. 14, ал. 1, т. 2 и чл. 183, ал. 2, т. 3, които влизат в сила от 1 "
        "януари 2016 г."
    )


def test_a_range_written_across_an_end_already_repealed(registry: Registry) -> None:
    """ЗРА чл. 89: „по чл. 56 - 78“ written by ДВ бр. 94/2005, § 110, the law whose § 99
    repealed чл. 78; the new чл. 78 of бр. 55/2018 does not make it misdirected (AI review
    round 5, cause 6)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Нарушение едно.",
            "Чл. 2. Нарушение две.", "Чл. 3. Нарушение три.",
            "Чл. 4. Повторно нарушение."]  # fmt: skip
    z1 = [*ZID_HEAD, "§ 1. Член 3 се отменя.", "§ 2. Член 4 се изменя така:",
          "„Чл. 4. Когато нарушението по чл. 1 - 3 е повторно, глобата е двойна.“",
          *ZID_TAIL]  # fmt: skip
    z2 = [*ZID_HEAD, "§ 1. Създава се чл. 3:", "„Чл. 3. Министърът издава наредба.“", *ZID_TAIL]
    c = _consolidate(base, (94, "2005-11-25", z1), (55, "2018-07-03", z2))
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    assert not [f for f in act.findings if f.tgt.slug == "chl-3"]
    assert [(d.tgt.slug, d.rule) for d in act.deliberate or [] if d.tgt.slug == "chl-3"] == [
        ("chl-3", "range-gap")
    ]


def test_a_point_number_with_its_dash_lost_is_a_signal(registry: Registry) -> None:
    """ЗЕ чл. 152, ал. 1: „данните по чл. 18, ал. 1, т. 13, 5, 6, 8 и 9 от Закона за …“, as ДВ
    бр. 107/2003 prints „т. 1 – 3“; чл. 18, ал. 1 never had a т. 13 (AI review round 5)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Вписват се:", *[f"{k}. данни {k};"
            for k in range(1, 10)], "Чл. 2. Съдът вписва данните по чл. 1, ал. 1, т. 13, 5, 6,"
            " 8 и 9.", "Чл. 3. Съдът вписва и данните по чл. 1, ал. 1, т. 12."]  # fmt: skip
    c = _consolidate(base)
    act = finish_act(prepare_act(c, registry, "2026-12-14"), "2026-12-14")
    tiers = {(f.src.slug, f.tgt.slug): f.tier for f in act.findings}
    assert tiers[("chl-2", "chl-1/al-1/t-13")] == "signal"
    assert tiers[("chl-3", "chl-1/al-1/t-12")] == "probable"  # no list going on above it


def test_points_printed_without_their_dot() -> None:
    """ДВ бр. 70/2008 on ЗПБ чл. 22б, ал. 1: „… както следва:“ / „1 незамърсени почви …;“ / „2
    неопасни неинертни отпадъци;“ / „3. опасни отпадъци.“ (AI review round 4, cause 5)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно."]
    zid = [*ZID_HEAD, "§ 1. Създава се чл. 2:", "„Чл. 2. (1) Отпадъците се класифицират, както"
           " следва:", "1 незамърсени почви;", "2 неопасни неинертни отпадъци;",
           "3. опасни отпадъци.", "(2) Срокът е 1 година.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (70, "2008-08-08", zid))
    v = c.history.versions
    assert v["chl-2/al-1/t-1"][-1].node.text == "незамърсени почви;"
    assert v["chl-2/al-1/t-2"][-1].node.text == "неопасни неинертни отпадъци;"
    assert v["chl-2/al-2"][-1].node.text == "Срокът е 1 година."


def test_everywhere_replaces_a_designator_inside_citations_too() -> None:
    """ДВ бр. 21/2024, § 19 on ЗФ чл. 34в: „навсякъде думите „ал. 8“ се заменят с „ал. 10““,
    also in „по чл. 34б, ал. 8, т. 3“ (sample 9, a false finding)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Едно.",
            "Чл. 2. (1) Мерките по чл. 1, ал. 5, т. 1 и ал. 8 се прилагат с разпореждане.",
            "(2) Разходите по ал. 1 са за сметка на собственика.",
            "(3) Унищожаването на фураж по чл. 1, ал. 8, т. 3 се извършва по реда на "
            "чл. 1."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 1. В чл. 2 навсякъде думите „ал. 8“ се заменят с „ал. 10“.", *ZID_TAIL]
    c = _consolidate(base, (21, "2024-03-12", zid))
    assert "чл. 1, ал. 10, т. 3" in c.history.versions["chl-2/al-3"][-1].node.text


def test_a_section_named_as_context_is_not_repealed_with_the_articles() -> None:
    """ДВ бр. 95/2009, § 44 on ЗАДС: „В глава четвърта, раздел VI досегашните чл. 74, 75 и 76 се
    отменят.“ leaves чл. 73 of that раздел (sample 9, a false finding)."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "В глава четвърта, раздел VI досегашните чл. 74, 75 и 76 се отменят.", _Ctx()
    )
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("repeal", ["chl-74", "chl-75", "chl-76"])
    ]
    ops, _ = classify_text("В глава четвърта, раздел VI се отменя.", _Ctx())
    assert [path_slug(t) for o in ops for t in o.targets] == ["glava-4/razdel-6"]


def test_ocr_glue_in_a_pdf_cut() -> None:
    """ДВ бр. 41/2001 (ЗРА ПЗР § 5, § 11) and бр. 1/2002 (ЗЗЛД ПЗР § 3), cut from the issue
    PDFs: „ал. |ичл. 21“, „ал. Зичл. 22“, „Вчл. 60“, „ал. Ге длъжен“, „ал. 1и 2“."""
    from murtvi.parse.dvpdf import ocr_glue

    assert ocr_glue("наредбите по чл. 18, ал. |ичл. 21, ал. 5;") == (
        "наредбите по чл. 18, ал. 1 и чл. 21, ал. 5;"
    )
    assert ocr_glue("тарифите по чл. 18, ал. Зичл. 22, ал. 3.") == (
        "тарифите по чл. 18, ал. 3 и чл. 22, ал. 3."
    )
    assert ocr_glue("§ 11. Вчл. 60 от Закона за стоковите борси") == (
        "§ 11. В чл. 60 от Закона за стоковите борси"
    )
    assert ocr_glue("по чл. 3, ал. Ге длъжен") == "по чл. 3, ал. 1 е длъжен"
    assert ocr_glue("посочени в ал. |и 2.") == "посочени в ал. 1 и 2."
    assert ocr_glue("Възложител. Вторник; Г. Иванов") == "Възложител. Вторник; Г. Иванов"
