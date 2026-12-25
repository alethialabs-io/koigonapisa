# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Another act's provisions read as the citing act's own: the patterns of the precision
sample of 2026-12-15 (docs/SCALE.md, seed 20261215), each from the ДВ text it was found in."""

from __future__ import annotations

from murtvi.legal.paths import parse_path, path_slug
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import Registry, RegistryAct, census_names


def got(text, registry, src="чл. 1", act="auto", exists=lambda p: False, **kw):
    rs = extract_refs(text, act=act, src=parse_path(src), registry=registry, exists=exists, **kw)
    return [(r.act, path_slug(r.path)) for r in rs if r.path]


def test_a_list_closed_by_parts_of_another_act(registry):
    # ЗВПКИИП, § 3 ДР (ДВ бр. 62/2015): the list closes with chapters of the Търговския закон
    text = ("не се прилагат чл. 72, 150, чл. 192, ал. 2 и 3, чл. 196, ал. 1, чл. 199, 200, "
            "разпоредбите относно преобразуване съгласно глава шестнадесета, раздел II и "
            "раздел V от Търговския закон.")  # fmt: skip
    rs = got(text, registry, src="§ 3")
    assert rs and {a for a, _ in rs} == {"tz"}
    # ЗУЧК чл. 8м, ал. 4 (ДВ бр. 60/2019): "… и глава шеста на Закона за концесиите"
    text = ("се прилагат правилата на раздел XI от глава трета, с изключение на чл. 116 и "
            "чл. 117, ал. 2 и 3, и глава шеста на Закона за концесиите.")  # fmt: skip
    rs = got(text, registry, src="чл. 8м, ал. 4")
    assert rs == [(UNRESOLVED, "chl-116"), (UNRESOLVED, "chl-117/al-2"),
                  (UNRESOLVED, "chl-117/al-3")]  # fmt: skip
    # a unit of the act itself stays its own
    assert {a for a, _ in got(text, registry, exists=lambda p: True)} == {"auto"}


def test_same_act_after_a_proposal_closes_the_list(registry):
    # ЗЕЕ чл. 30а, ал. 1 (ДВ бр. 105/2016): "от същия закон" is the ЗОП cited before
    text = ("посочените в чл. 20, ал. 1, т. 1, буква „б“ от Закона за обществените поръчки, "
            "публичният възложител по чл. 5, ал. 2, т. 1 – 6, т. 7, предложение първо, т. 10 – "
            "13 и 17 от същия закон закупува")  # fmt: skip
    assert {a for a, _ in got(text, registry, src="чл. 30а, ал. 1")} == {"zop"}


def test_an_eu_annex_capitalised_and_in_roman(registry):
    # ЗВСН чл. 129 (ДВ бр. 45/2012)
    text = ("освен посочените в т. 3 – 10 от Приложение І на Регламент (ЕО) № 110/2008, са "
            "разрешени и технологични практики")  # fmt: skip
    rs = got(text, registry, src="чл. 129")
    assert rs and {a for a, _ in rs} == {UNRESOLVED}


def test_parts_of_an_annex_named_before_them(registry):
    # ЗИДПУ, ПЗР § 4, ал. 4 (ДВ бр. 31/2025)
    text = "задълженията по приложение № 2, раздел IV, буква „а“ по отношение на спешните"
    assert got(text, registry, src="§ 4, ал. 4") == [(UNRESOLVED, "b-a")]


def test_a_convention_and_a_union_code_by_name(registry):
    # ЗЗМФОЩПЗН, § 1, т. 1 ДР (ДВ бр. 34/2005)
    text = "„Облагаем нефт“ е облагаемият нефт по смисъла на чл. 1, ал. 3 от Конвенция FUND’92."
    assert got(text, registry, src="§ 1, т. 1") == [(UNRESOLVED, "chl-1/al-3")]
    # ЗЕКПСОИТДУ, § 2, т. 6, б. „в“ ДР (ДВ бр. 41/2024)
    text = "режим пасивно усъвършенстване по смисъла на член 259 от Митническия кодекс на Съюза"
    assert got(text, registry, src="§ 2, т. 6, б. „в“") == [(UNRESOLVED, "chl-259")]


def test_the_name_of_a_repealed_act_stops_before_the_next_citation(registry):
    # ЗПУО, ПЗР § 8, ал. 4 (ДВ бр. 79/2015): "чл. 38" is not swallowed into the name
    text = ("Заварените основни училища по чл. 26, ал. 1, т. 3 от отменения Закон за народната "
            "просвета могат да се преобразуват в обединени училища по чл. 38, ал. 1, т. 4 от "
            "този закон след анализ")  # fmt: skip
    assert got(text, registry, src="§ 8, ал. 4") == [
        (UNRESOLVED, "chl-26/al-1/t-3"), ("auto", "chl-38/al-1/t-4")]  # fmt: skip


def test_a_law_of_the_census_outside_the_registry():
    reg = Registry([RegistryAct(slug="auto", kind="zakon", title="Закон за А", short="ЗА")],
                   outside=("Изборния кодекс",))  # fmt: skip
    assert got("по чл. 5 и 6 от Изборния кодекс", reg) == [
        (UNRESOLVED, "chl-5"), (UNRESOLVED, "chl-6")]  # fmt: skip


def test_census_names(tmp_path):
    p = tmp_path / "in-force.jsonl"
    p.write_text('{"title": "Закон за концесиите", "names": ["Закона за концесиите"]}\n'
                 '{"title": "Конституция", "names": []}\n', encoding="utf-8")  # fmt: skip
    assert census_names(p) == ("Закон за концесиите", "Закона за концесиите")


def test_points_under_a_lead_in_of_crimes_and_an_amending_section_glued():
    from murtvi.export.build import _CRIMES_LEAD_RE, _GLUED_IN_RE

    # ЗОПДНПИ чл. 22, ал. 1 (ДВ бр. 38/2012): its points list the Наказателния кодекс's articles
    assert _CRIMES_LEAD_RE.search("когато лице е привлечено като обвиняем за престъпление по:")
    assert not _CRIMES_LEAD_RE.search("престъпление по чл. 5, ал. 1:")
    # ЗНСО, ПЗР § 4 (ДВ бр. 61/2015): "ВЗакона за данъците …" amends another act
    assert _GLUED_IN_RE.sub(r"\1 ", "ВЗакона за данъците") == "В Закона за данъците"
    assert _GLUED_IN_RE.sub(r"\1 ", "Въведените") == "Въведените"


def test_a_census_spelling_of_a_registry_act():
    reg = Registry([RegistryAct(slug="npk", kind="kodeks", title="Наказателно-процесуален кодекс",
                                short="НПК"),
                    RegistryAct(slug="auto", kind="zakon", title="Закон за А", short="ЗА")],
                   outside=("Наказателнопроцесуалния кодекс",),
                   outside_of={"Наказателнопроцесуалния кодекс": "npk"})  # fmt: skip
    assert got("по чл. 64 от Наказателнопроцесуалния кодекс", reg) == [("npk", "chl-64")]


def test_points_of_another_act_keep_the_unit_cited_before(registry):
    # ЗЕЕ чл. 30а, ал. 1 (seed 20261216): "т. 10 – 13 и 17" of the ЗОП's чл. 5, ал. 2
    text = ("посочените в чл. 20, ал. 1, т. 1, буква „б“ от Закона за обществените поръчки, "
            "публичният възложител по чл. 5, ал. 2, т. 1 – 6, т. 7, предложение първо, т. 10 – "
            "13 и 17 от същия закон закупува")  # fmt: skip
    rs = got(text, registry, src="чл. 30а, ал. 1")
    assert ("zop", "chl-5/al-2/t-12") in rs and ("zop", "chl-5/al-2/t-17") in rs
    assert all(p.startswith("chl-") for _, p in rs)
    # ЗДСИЦДС чл. 9, ал. 1: "т. 4 и 8 – 10" of the ТЗ's чл. 165
    text = ("Освен данните, предвидени в чл. 165, т. 1, т. 3 – относно размера на капитала, "
            "т. 4 и 8 – 10 от Търговския закон, уставът трябва да съдържа")  # fmt: skip
    rs = got(text, registry, src="чл. 9, ал. 1")
    assert ("tz", "chl-165/t-4") in rs and ("tz", "chl-165/t-10") in rs
    assert all(p.startswith("chl-165") for _, p in rs)


def test_parts_of_another_act_after_the_list_ended(registry):
    # ЗРАСРБ чл. 32, ал. 10 (seed 20261216): the chapter of the АПК closes no list
    text = ("При наличие на някои от основанията по чл. 99 от Административнопроцесуалния "
            "кодекс, свързани с нарушения по чл. 30, ал. 2, т. 1 – 4, за влезли в сила актове "
            "по реда на този закон, производствата могат да бъдат възобновени по реда на глава "
            "седма от Административнопроцесуалния кодекс")  # fmt: skip
    rs = got(text, registry, src="чл. 32, ал. 10")
    assert ("apk", "chl-99") in rs and ("auto", "chl-30/al-2/t-1") in rs


def test_a_lone_letter_after_the_word_letters_is_no_citation(registry):
    # ЗТ чл. 4 (ДВ бр. 19/2009)
    text = "Системата за транслитерацията на българските букви с латински букви е, както следва:"
    assert got(text, registry, src="чл. 4") == []
    assert got("по букви „а“ и „б“", registry, src="чл. 4", exists=lambda p: True) == [
        ("auto", "chl-4/b-a"), ("auto", "chl-4/b-b")]  # fmt: skip


def test_same_act_after_a_decimal_point_and_an_act_named_without_citation(registry):
    # ЗХУ, ПЗР § 7, ал. 4 (ДВ бр. 105/2018)
    text = ("приетите със Закона за бюджета на държавното обществено осигуряване за 2019 г. "
            "трансфери по чл. 4, ал. 1 и разходите по чл. 4, ал. 2, т. 1.1.2 от същия закон "
            "се намаляват")  # fmt: skip
    assert got(text, registry, src="§ 7, ал. 4") == [(UNRESOLVED, "chl-4/al-1")]


def test_partial_facts():
    from murtvi.export.build import _PARTIAL_EN, partial_facts

    assert partial_facts("The facts." + _PARTIAL_EN) and not partial_facts("The facts.")


def test_a_section_of_another_zone_and_an_article_without_alineas(registry):
    # ЗПО, ПЗР § 19, ал. 1 (ДВ бр. 25/2022): § 3 is the ДР's; the §§ run on across zones
    have = {"dr/par-3", "pzr/par-19", "chl-27", "chl-27/t-3"}
    ex = lambda p: path_slug(p) in have  # noqa: E731
    assert got("във връзка с § 3, които влизат в сила", registry, src="§ 19, ал. 1 от ПЗР",
               exists=ex) == [("auto", "dr/par-3")]  # fmt: skip
    # ЗКС чл. 26, ал. 3 (ДВ бр. 108/2006): чл. 27 has points, no алинеи
    assert got("Решенията на комисията по чл. 27, ал. 1, т. 3 се приемат", registry,
               src="чл. 26, ал. 3", exists=ex) == [("auto", "chl-27/t-3")]  # fmt: skip


def test_points_continuing_this_acts_citation_are_not_the_closing_acts(registry):
    # ЗДДФЛ чл. 73, ал. 1, т. 4: "т. 23" continues "чл. 13, ал. 1", whatever act the list of
    # points closes with
    have = {"chl-13/al-1/t-6", "chl-13/al-1/t-22", "chl-13/al-1/t-23", "chl-13/al-1/t-24"}
    ex = lambda p: path_slug(p) in have  # noqa: E731
    text = "по чл. 13, ал. 1, т. 6 и 22, дневните пари по т. 23, когато …, т. 24 в полза на"
    rs = got(text, registry, src="чл. 73, ал. 1, т. 4", exists=ex, sibling=("kso", None))
    assert ("auto", "chl-13/al-1/t-23") in rs and not any(a == "kso" for a, _ in rs)


def test_round_three_patterns(registry):
    # ЗМДВИПОРНСМГ чл. 14 (ДВ бр. 28/2020): "от същата наредба" is not the law cited before
    text = ("изискванията на глава трета, раздел II от Наредбата за условията и реда за "
            "съставяне на списък на медицинските изделия по чл. 30а от Закона за медицинските "
            "изделия, както и чл. 34, ал. 1, т. 2 от същата наредба")  # fmt: skip
    rs = got(text, registry, src="чл. 14")
    assert rs[-1] == (UNRESOLVED, "chl-34/al-1/t-2")
    # ЗББР, ПЗР § 5: "чл. 44, втори параграф, буква „б“" of an EU regulation
    rs = got("съгласно чл. 44, втори параграф, буква „б“, т. ii", registry, src="§ 5")
    assert rs and {a for a, _ in rs} == {UNRESOLVED}
    # ЗВПКИИП чл. 98, ал. 3: "по ал. 1 съгласно този закон" is ал. 1 of чл. 98
    rs = got("органа за преструктуриране по ал. 1 съгласно този закон.", registry,
             src="чл. 98, ал. 3", exists=lambda p: True)  # fmt: skip
    assert rs == [("auto", "chl-98/al-1")]
    # ЗЕСМФИ, ПЗР § 4, ал. 3, т. 2: "е" after quoted letters is the verb
    rs = got("по т. 1, букви „а“ и „б“, е по-малък", registry, src="§ 4, ал. 3, т. 2",
             exists=lambda p: True)  # fmt: skip
    assert rs and not any(p.endswith("b-e") for _, p in rs)


def test_ai_review_round3_citations(registry):
    """AI review round 3 (batches 4–5): three readings of the citing act's own units."""
    # ЗОАРАКСД чл. 11, ал. 4: „съгласно <act>“ after a bare алинея names a procedure
    text = ("Лицензиращият орган осигурява безплатен достъп по електронен път до регистъра по "
            "ал. 2 съгласно Закона за електронното управление.")  # fmt: skip
    assert got(text, registry, src="чл. 11, ал. 4", act="zoaraksd") == [("zoaraksd", "chl-11/al-2")]
    # ЗЗП чл. 46, т. 7: an act named only for a term does not own the exception's units
    text = ("за туристически пакети по смисъла на Закона за туризма, с изключение на чл. 47, "
            "ал. 7, чл. 49, ал. 2, 3 и 7 и чл. 62в – 62д;")  # fmt: skip
    assert "zt2013" not in {a for a, _ in got(text, registry, src="чл. 46, т. 7", act="zzp")}
    # ЗПООПЗПЕС чл. 64, ал. 3, т. 1 (ДВ бр. 106/2018, § 56): the lead-in's „задължение по чл.
    # 23, ал. 1“ anchors the points of the sanction's list
    have = {"chl-23", "chl-23/al-1", "chl-23/al-1/t-2", "chl-23/al-1/t-4",
            "chl-23/al-1/t-4/b-b", "chl-23/al-1/t-4/b-b/b-aa", "chl-23/al-1/t-4/b-b/b-bb",
            "chl-23/al-1/t-5", "chl-64/al-3/t-1", "chl-64/al-3/t-2", "chl-64/al-3/t-4"}  # fmt: skip
    text = ("по т. 2, т. 4, с изключение на буква „б“, подбукви „аа“ и „бб“, и по т. 5 – в "
            "размер 2000 лв.;")  # fmt: skip
    rs = got(text, registry, src="чл. 64, ал. 3, т. 1", act="zpoopzpes",
             exists=lambda p: path_slug(p) in have,
             bases=(parse_path("чл. 23, ал. 1"),))  # fmt: skip
    assert [s for _, s in rs] == ["chl-23/al-1/t-2", "chl-23/al-1/t-4", "chl-23/al-1/t-4/b-b/b-aa",
                                  "chl-23/al-1/t-4/b-b/b-bb", "chl-23/al-1/t-5"]  # fmt: skip


def test_ai_review_round3_zdkisdpki(registry):
    """AI review round 3, ЗДКИСДПКИ causes 1, 2 and 9."""
    # чл. 194а, ал. 1, т. 2: the act's name in the nominative before „с изключение на“
    text = ("договорен фонд, за който се прилага Законът за задълженията и договорите, с "
            "изключение на чл. 359, ал. 2 и 3, чл. 360, чл. 362, чл. 363, букви „в“ и „г“ и чл. "
            "364, доколкото в този закон не е предвидено друго.")  # fmt: skip
    rs = got(text, registry, src="чл. 194а, ал. 1, т. 2", act="zdkisdpki")
    assert {a for a, _ in rs} == {"zzd"} and ("zzd", "chl-364") in rs
    # чл. 24ж, ал. 1: „от същото приложение“ is the annex cited before, not the article
    text = ("по т. 1 от приложението по чл. 24д, ал. 1, като временно спре емитирането или "
            "използва други инструменти по т. 2 – 8 от същото приложение, като прилага чл. 24д, "
            "ал. 2.")  # fmt: skip
    rs = got(text, registry, src="чл. 24ж, ал. 1", act="zdkisdpki")
    assert not any(s.startswith("chl-24zh") for _, s in rs)
    # § 1, т. 47 ДР: „на§ 1,ал. 1“, a space left out
    text = ("„Централен депозитар на ценни книжа“ е понятие по смисъла на§ 1,ал. 1, т. 2 от "
            "допълнителните разпоредби на Закона за пазарите на финансови "
            "инструменти.")  # fmt: skip
    assert got(text, registry, src="§ 1, т. 47", act="zdkisdpki") == [("zpfi", "dr/par-1/al-1/t-2")]


def test_a_letter_after_a_range_of_points_is_a_sibling(registry):
    """ЗДКИСДПКИ чл. 233, ал. 14, т. 4, буква „а“: „изискванията на т. 1 – 3 и буква „б““ are
    the article's т. 1 – 3 and буква „б“ of the same т. 4 (AI review round 3, cause 8)."""
    rs = got("при спазване изискванията на т. 1 – 3 и буква „б“;", registry,
             src="чл. 233, ал. 14, т. 4, буква „а“", act="zdkisdpki")  # fmt: skip
    assert [s for _, s in rs] == ["chl-233/al-14/t-1", "chl-233/al-14/t-2", "chl-233/al-14/t-3",
                                  "chl-233/al-14/t-4/b-b"]  # fmt: skip


def test_a_lead_in_anchor_owns_the_points_named_further_on(registry):
    """ЗНЗ чл. 19, ал. 2: „… могат да ползват правата по чл. 17, ал. 1, както следва: … 2.
    заетите … - по т. 1, 3, 4 и 5“ (AI review round 4, cause 3)."""
    have = {"chl-17", "chl-17/al-1", "chl-17/al-1/t-1", "chl-17/al-1/t-3", "chl-17/al-1/t-4",
            "chl-17/al-1/t-5", "chl-19/al-2/t-1", "chl-19/al-2/t-3", "chl-19/al-2/t-4"}  # fmt: skip
    text = ("заетите и учащите се, които желаят да работят през свободното си от учене време "
            "- по т. 1, 3, 4 и 5;")  # fmt: skip
    rs = got(text, registry, src="чл. 19, ал. 2, т. 2", act="znz",
             exists=lambda p: path_slug(p) in have,
             bases=(parse_path("чл. 17, ал. 1"),))  # fmt: skip
    assert [s for _, s in rs] == ["chl-17/al-1/t-1", "chl-17/al-1/t-3", "chl-17/al-1/t-4",
                                  "chl-17/al-1/t-5"]  # fmt: skip


def test_the_promulgation_a_citation_gives_beats_a_renamed_title(registry):
    """ЗМ (1998), ПЗР § 7, as ДВ бр. 30/2006 renamed it: „В чл. 34 от Административнопроцесуалния
    кодекс (обн., ДВ, бр. 90 от 1979 г.; …) т. 3 се отменя.“ is the ЗАП of 1979, not the АПК
    (AI review round 4, cause 9)."""
    text = ("В чл. 34 от Административнопроцесуалния кодекс (обн., ДВ, бр. 90 от 1979 г.; изм., "
            "бр. 9 от 1983 г.) т. 3 се отменя.")  # fmt: skip
    assert "apk" not in {a for a, _ in got(text, registry, src="§ 7", act="zm1998")}
    # its own promulgation keeps the act
    text = ("Прилага се чл. 34 от Административнопроцесуалния кодекс (обн., ДВ, бр. 30 от "
            "2006 г.).")  # fmt: skip
    assert ("apk", "chl-34") in got(text, registry, src="§ 7", act="zm1998")


def test_an_anchor_in_the_same_article_does_not_own_a_points_sibling(registry):
    """ЗУТ чл. 147, ал. 2: „Разрешението за строеж по ал. 1 се издава … документи: … 10. …
    проектното решение на инженер-конструктор по т. 9 включва …“: т. 9 of ал. 2."""
    have = {"chl-147/al-1", "chl-147/al-1/t-9", "chl-147/al-2/t-9", "chl-147/al-2/t-10"}
    text = ("проектното решение на инженер-конструктор по т. 9 включва становище за липса на "
            "промяна в конструкцията;")  # fmt: skip
    rs = got(text, registry, src="чл. 147, ал. 2, т. 10", act="zut",
             exists=lambda p: path_slug(p) in have,
             bases=(parse_path("чл. 147, ал. 1"),))  # fmt: skip
    assert [s for _, s in rs] == ["chl-147/al-2/t-9"]


def test_a_promulgation_of_another_act_of_the_same_issue(registry):
    """ЗДСл ПЗР § 13: „чл. 114 от Закона за отбраната и въоръжените сили на Република
    България (обн., ДВ, бр. 112 от 1995 г.; …)“, the ЗОВСРБ of 1995; бр. 112/1995 also
    promulgated the ЗВО, which is not the act cited."""
    text = ("В чл. 114 от Закона за отбраната и въоръжените сили на Република България (обн., "
            "ДВ, бр. 112 от 1995 г.; изм., бр. 67 от 1996 г.) след думите „и при други "
            "работодатели“ се добавя „с изключение на държавните служители“.")  # fmt: skip
    assert "zvo" not in {a for a, _ in got(text, registry, src="§ 13", act="zdsl")}


def test_al_1_of_an_article_that_never_had_alineas(registry):
    # ЗИНЗС чл. 280 (срокът по чл. 278, ал. 1) and ЗХ чл. 103, ал. 4 (чл. 104, ал. 1): the
    # article has one text, no алинеи; an article whose ал. 1 was repealed keeps it
    have = {"chl-278", "chl-104", "chl-5", "chl-5/al-2"}
    ex = lambda p: path_slug(p) in have  # noqa: E731
    assert got("в срока по чл. 278, ал. 1", registry, src="чл. 280", exists=ex) == [
        ("auto", "chl-278")]  # fmt: skip
    assert got("вписванията по чл. 5, ал. 1", registry, src="чл. 9", exists=ex) == [
        ("auto", "chl-5/al-1")]  # fmt: skip


def test_articles_after_an_alinea_in_one_list(registry):
    # ЗДОИ чл. 42, ал. 3: „чл. 15г, ал. 2, 15б, 15в и 16“; an алинея never has a letter, so
    # 15б is an article and the list goes on with articles. „чл. 5, ал. 2, 3 и 7“ stays
    have = {"chl-15g", "chl-15g/al-2", "chl-15b", "chl-15v", "chl-16", "chl-5", "chl-5/al-2",
            "chl-5/al-3", "chl-7"}  # fmt: skip
    ex = lambda p: path_slug(p) in have  # noqa: E731
    assert got("Сведенията по чл. 15г, ал. 2, 15б, 15в и 16 се", registry, src="чл. 42, ал. 3",
               exists=ex) == [("auto", "chl-15g/al-2"), ("auto", "chl-15b"), ("auto", "chl-15v"),
                              ("auto", "chl-16")]  # fmt: skip
    assert got("по чл. 5, ал. 2, 3 и 7 се", registry, src="чл. 9", exists=ex) == [
        ("auto", "chl-5/al-2"), ("auto", "chl-5/al-3"), ("auto", "chl-5/al-7")]  # fmt: skip


def test_an_act_after_a_comma_in_a_list_of_acts_is_another_member(registry):
    """ЗЕС чл. 73, ал. 4, т. 1, б. „г“: „при условията на чл. 251б – 251и, Закона за защита на
    личните данни и Регламент (ЕС) 2016/679“: ЗЕС's own articles (AI review round 5, cause 8)."""
    text = ("създаване на възможности за прихващане на електронни съобщения при условията на "
            "чл. 251б – 251и, Закона за защита на личните данни и Регламент (ЕС) "
            "2016/679;")  # fmt: skip
    rs = got(text, registry, src="чл. 73, ал. 4, т. 1, буква „г“", act="zes")
    assert {a for a, _ in rs} == {"zes"}


def test_points_of_a_list_that_names_the_points_of_para_1(registry):
    """ЗНЗ чл. 30а, ал. 2 „Според предназначението си средствата по ал. 1 се разпределят, както
    следва:“, т. 2 „по т. 7 - …; З.по т. 8 и 9 - …“ (т. 3 run on, its „3.“ read as „З.“):
    points of ал. 1 (AI review round 5, cause 5)."""
    have = {"chl-30a/al-1", "chl-30a/al-1/t-7", "chl-30a/al-1/t-8", "chl-30a/al-1/t-9",
            "chl-30a/al-2/t-7", "chl-30a/al-2/t-8"}  # fmt: skip
    text = ("по т. 7 - на обучаващата институция; З.по т. 8 и 9 - на безработни лица, "
            "регистрирани в поделенията на Агенцията по заетостта;")  # fmt: skip
    rs = got(text, registry, src="чл. 30а, ал. 2, т. 2", act="znz",
             exists=lambda p: path_slug(p) in have,
             bases=(parse_path("чл. 30а, ал. 1"),))  # fmt: skip
    assert [s for _, s in rs] == ["chl-30a/al-1/t-7", "chl-30a/al-1/t-8", "chl-30a/al-1/t-9"]


def test_a_list_in_an_eu_acts_numbering_is_that_acts(registry):
    """ЗЗВВХВС чл. 35, ал. 1, т. 34 and чл. 17л, ал. 1: „съгласно чл. 40 (4), чл. 41 (4), чл. 46
    (2), чл. 49 и чл. 50 (2) и (3) от Регламент (ЕО) № 1907/2006 (REACH)“ (sample 11)."""
    text = ("във връзка с оценка на досиета съгласно чл. 40 (4), чл. 41 (4), чл. 46 (2), чл. 49 "
            "и чл. 50 (2) и (3) от Регламент (ЕО) № 1907/2006 (REACH);")  # fmt: skip
    assert {a for a, _ in got(text, registry, src="чл. 35", act="zzvvhvs")} == {UNRESOLVED}
    text = ("заявленията по чл. 43 (1), (3) и (4), чл. 44 (1) и (2) и чл. 46 (1) и (2) от "
            "Регламент (ЕС) № 528/2012.")  # fmt: skip
    assert {a for a, _ in got(text, registry, src="чл. 17л", act="zzvvhvs")} == {UNRESOLVED}
    # the law's own articles before it stay the law's
    text = "по чл. 5 и чл. 7, ал. 2 от този закон и чл. 3 от Регламент (ЕО) № 1907/2006"
    assert ("zzvvhvs", "chl-5") in got(text, registry, src="чл. 35", act="zzvvhvs")


def test_points_of_a_document_set_out_in_an_annex(registry):
    """ЗЕЗ чл. 7, ал. 3: „доколкото в т. 14 - 16 от Общите принципи по приложение № 2 не е
    предвидено друго“: points of that document, not of чл. 7, ал. 3 (sample 11)."""
    text = ("В случаите на средносрочен и дългосрочен риск ал. 1 и 2 се прилагат, доколкото в "
            "т. 14 - 16 от Общите принципи по приложение № 2 не е предвидено друго.")  # fmt: skip
    rs = got(text, registry, src="чл. 7, ал. 3", act="zez")
    assert [a for a, s in rs if s.startswith("chl-7/al-3")] == []
    assert ("zez", "chl-7/al-1") in rs
