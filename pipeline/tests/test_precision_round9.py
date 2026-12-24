# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Round 9 of precision (`scale-precision-9`): round 8's open items, the false findings of
engine round 3's sample and the systematic false patterns of the automatic „За проверка“
findings of `export-2026-12-19-50719329612`, each as a general rule."""

from __future__ import annotations

from typing import Any

import pytest

from murtvi.export.spent import amends_only
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import Registry, RegistryAct
from tests.test_sample_round5 import ZID_HEAD, ZID_TAIL, _consolidate

AS_OF = "2026-12-19"


def _refs(text: str, src: str, registry: Registry, act: str = "zpp", **kw: Any) -> list[Any]:
    return extract_refs(text, act=act, src=parse_slug(src), registry=registry, **kw)


def _cited(refs: list[Any]) -> list[tuple[str, str]]:
    return [(r.act, path_slug(r.path)) for r in refs]


def test_letters_in_brackets_of_a_point_named_after_them(registry: Registry) -> None:
    """ЗЗДН ДР § 1, т. 5: „„Контрол“ по смисъла на букви е) и ж) от т. 4 е налице …“: the
    letters of т. 4, not of the citing т. 5 (round 8's „За проверка“, false)."""
    refs = _refs("„Контрол“ по смисъла на букви е) и ж) от т. 4 е налице, когато:", "dr/par-1/t-5",
                 registry)  # fmt: skip
    assert _cited(refs) == [("zpp", "dr/par-1/t-4/b-e"), ("zpp", "dr/par-1/t-4/b-zh")]
    refs = _refs("лицата по буква „е“ от т. 4 и по ал. 2 от чл. 3", "dr/par-1/t-5", registry)
    assert _cited(refs)[0] == ("zpp", "dr/par-1/t-4/b-e")


def test_points_continue_a_citation_earlier_in_the_sentence(registry: Registry) -> None:
    """ЗВ чл. 201, ал. 11: „… по чл. 200, ал. 1, т. 13а, 18, 22 и 43 в случаите на … контрола
    по чл. 190, ал. 4, и по т. 38 – 42 …“: чл. 200, ал. 1's points (round 8, false)."""
    have = {"chl-200", "chl-200/al-1", "chl-190", "chl-190/al-4", "chl-201", "chl-201/al-11",
            *(f"chl-200/al-1/t-{n}" for n in (*range(1, 44), "13a"))}  # fmt: skip
    text = ("Актовете за нарушенията по чл. 200, ал. 1, т. 13а, 18, 22 и 43 в случаите на "
            "упражняване на контрола по чл. 190, ал. 4, и по т. 38 – 42 се съставят.")  # fmt: skip
    refs = _refs(text, "chl-201/al-11", registry, exists=lambda p: path_slug(p) in have)
    assert [s for _, s in _cited(refs)][-5:] == [f"chl-200/al-1/t-{n}" for n in range(38, 43)]


def test_a_part_of_a_form_set_out_in_an_annex(registry: Registry) -> None:
    """ЗПК приложения № 2 и 3: „В част V, буква „а“, т. 1 кредиторът следва да посочи …“: a
    part of the form, not a unit of the act (round 8, false)."""
    refs = _refs("В част V, буква „а“, т. 1 кредиторът следва да посочи името.", "chl-1", registry)
    assert refs and all(r.act == UNRESOLVED for r in refs)
    refs = _refs(
        "В част VI, буква „в“ кредиторът посочва. За кредитора: Подпис:", "chl-1", registry
    )
    assert refs and all(r.act == UNRESOLVED for r in refs)


@pytest.mark.parametrize(
    "text",
    ["в съответствие с Приложение I, част 21, раздел Б, подчаст 3, т. 21.Б.325 от Регламент (ЕС) "
     "№ 748/2012 на Комисията",
     "„Местни пазари“ са пазари по смисъла на т. 60, раздел 2.4, глава втора от „Насоки на "
     "Европейския съюз за държавната помощ“."],
)  # fmt: skip
def test_a_foreign_numbering(text: str, registry: Registry) -> None:
    """ЗГВ чл. 19, ал. 6 („т. 21.Б.325“ of Регламент (ЕС) № 748/2012; round 8, false) and ЗПЗП
    ДР § 1, т. 54 („т. 60, раздел 2.4“ of EU guidelines): no unit of the citing act."""
    assert [r for r in _refs(text, "chl-19/al-6", registry) if r.act == "zpp"] == []


def test_points_of_an_annex_of_the_act_named_after_them(registry: Registry) -> None:
    """ЗГ ПЗР § 9, ал. 2: „… държавни ловни стопанства по приложение № 2, т. 1 – 25 от Закона
    за лова и опазване на дивеча“: the points of that law's annex (round 8, false ×25)."""
    text = ("правоприемници на архива на съответните държавни ловни стопанства по приложение № 2, "
            "т. 1 – 25 от Закона за лова и опазване на дивеча, както и")  # fmt: skip
    refs = _refs(text, "pzr/par-9/al-2", registry)
    assert len(refs) == 25 and all(r.act == UNRESOLVED for r in refs)


def test_sections_of_a_repealed_act_kept_in_force(registry: Registry) -> None:
    """ЗЛС чл. 165: „… и Закона за брака, с изключение на § 5-9 от особените разпоредби от
    същия закон, които остават в сила“: the §§ of the Закона за брака, not ЗЛС's ПР (engine
    round 3's sample, false)."""
    text = ("Този закон отменя: Закона за лицата и Закона за брака, с изключение на § 5-9 от "
            "особените разпоредби от същия закон, които остават в сила.")  # fmt: skip
    refs = [r for r in _refs(text, "chl-165", registry) if r.path]
    assert len(refs) == 5 and all(r.act == UNRESOLVED for r in refs)


def test_a_point_of_a_decision(registry: Registry) -> None:
    """ЗПГРРЛ ДЗР § 1, т. 2: „Точка 5 от Решението на Парламентарната комисия за разглеждане
    … (ДВ, бр. 44 от 1990 г.)“: a point of that decision (engine round 3's sample, false)."""
    text = ("Точка 5 от Решението на Парламентарната комисия за разглеждане и решаване на някои "
            "неотложни въпроси (ДВ, бр. 44 от 1990 г.).")  # fmt: skip
    (r,) = _refs(text, "dzr/par-1/t-2", registry)
    assert r.act == UNRESOLVED


@pytest.mark.parametrize(
    "text",
    ["Министърът е компетентен орган по смисъла на чл. 81, (1) от Регламент (ЕС) № 528/2012.",
     "становище по чл. 56, (2) и (3) от Регламент (ЕС) № 528/2012;",
     "документите по чл. 2 от Делегиран Регламент (ЕС) № 492/2014;",
     "на основание чл. 15, ал. 1, буква „в“ от съответните регламенти по ал. 1.",
     "изискванията на чл. 28а, 28б и 28в от наредбата – с глоба от 1000 до 5000 лв.",
     "посочени в чл. 10б, ал. 1, т. 1 и чл. 10в, ал. 1, т. 1 от наредбата по ал. 1, когато",
     "приложение № 5 към чл. 14б, ал. 4 от наредбата, издадена на основание чл. 5, т. 4"],
)  # fmt: skip
def test_articles_of_other_acts_named_after_them(text: str, registry: Registry) -> None:
    """ЗЗВВХВС чл. 14, чл. 15, ал. 4, т. 1 (an EU article's paragraph after a comma), чл. 17ж
    („Делегиран Регламент“), ЗПРПМ чл. 72к, ал. 5 („от съответните регламенти“), ЗЧАВ чл. 34е,
    т. 6, чл. 9а, ал. 2, чл. 10а, ал. 3 („от наредбата“ in a law): never the citing law's
    articles (the export's „За проверка“, false)."""
    first = _refs(text, "chl-14", registry)[0]
    assert first.act == UNRESOLVED and first.path and first.path[0].t == "art"


def test_a_longer_title_than_the_registrys(registry: Registry) -> None:
    """ЗЗМФОЩПЗН ДР § 1, т. 6: „по смисъла на чл. 1, ал. 4 от Закона за статистиката на
    вътресъюзната търговия със стоки“ is not the Закона за статистиката."""
    zs = RegistryAct(slug="zs", kind="zakon", title="Закон за статистиката", short="ЗС",
                     forms=("Закона за статистиката",))  # fmt: skip
    reg = Registry([*registry.acts, zs])
    text = (
        "по смисъла на чл. 1, ал. 4 от Закона за статистиката на вътресъюзната търговия със стоки."
    )
    (r,) = _refs(text, "dr/par-1/t-6", reg)
    assert r.act == UNRESOLVED
    (r,) = _refs("по чл. 9, т. 9 от Закона за статистиката.", "chl-10", reg)
    assert r.act == "zs"


def test_a_designator_run_into_its_preposition(registry: Registry) -> None:
    """ЗАПСМП чл. 102, ал. 1 (a scan): „извън тези, посоченивчл. 100, ал. 2 и 3 и чл. 101“ is
    чл. 100, ал. 2 and 3, not the citing article's алинеи."""
    refs = _refs("извън тези, посоченивчл. 100, ал. 2 и 3 и чл. 101, се закрилят", "chl-102/al-1",
                 registry)  # fmt: skip
    assert [s for _, s in _cited(refs)] == ["chl-100/al-2", "chl-100/al-3", "chl-101"]


@pytest.mark.parametrize(
    "lead",
    ["В82 от преходните и заключителните разпоредби на Закона за юридическите лица с нестопанска "
     "цел (ДВ, бр. 81 от 2000 г.) се правят следните изменения и допълнения:",
     "В чл. 9, ал. 2 от Валутния закон (ДВ, бр. 83 от 1999 г.) думите „и служебна тайна“ се "
     "заменят с „тайна“.",
     "В Закона за подпомагане на земеделските производители (о0н., ДВ, бр. 58 от 1998 г.; изм.,"
     " бр. 24 от 2000 г.) се правят следните допълнения:"],
)  # fmt: skip
def test_spent_amending_paragraphs_of_scans_and_named_codes(lead: str) -> None:
    """ЗИСС ПЗР § 6 („В82“ for „В § 2“; engine round 3's sample: „Досегашният текст става ал.
    1.“ read as a citation of ЗЮЛНЦ), ЗЗКИ ПЗР § 15 (the Валутния закон), ЗРА ПЗР § 10 and ЗСН
    ПЗР § 7 („о0н.“): §§ that only amend another act, spent."""
    assert amends_only(lead)


def test_a_text_on_the_repeal_of_the_units_it_cites(registry: Registry) -> None:
    """ЗЛС чл. 159, ал. 1: „Отмяната на членове 45 и 46, както и изменението на чл. 47 важат и
    за браковете …“: the repeal is what the text speaks of (named-repealed)."""
    from murtvi.export.build import finish_act, prepare_act

    def run(words: str) -> Any:
        base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Едно.", "Чл. 2. Две.",
                f"Чл. 3. {words} важи и за заварените случаи.", "Заключителни разпоредби",
                "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
        rep = [*ZID_HEAD, "§ 1. Член 2 се отменя.", *ZID_TAIL]
        return finish_act(prepare_act(_consolidate(base, (95, "2015-12-04", rep)), registry,
                                      AS_OF), AS_OF)  # fmt: skip

    act = run("Отмяната на чл. 2")
    assert act.findings == []
    assert [d.rule for d in act.deliberate or []] == ["named-repealed"]
    assert [f.kind for f in run("Разпоредбата на чл. 2").findings] == ["repealed"]


def test_a_first_alineya_read_as_g() -> None:
    """ЗАПСМП (ДВ бр. 56/1993, a scan): „Чл. 41. (Г) Авторското право …“ is its ал. 1; the
    findings „по ал. 1“ of чл. 41, 78 and 91 were dangling."""
    act = parse_structure(["ЗАКОН", "за примерните препратки", "Чл. 41. (Г) Едно.",
                           "(2) Две по ал. 1."])[0]  # fmt: skip
    assert [u.slug for u in act.units] == ["chl-41", "chl-41/al-1", "chl-41/al-2"]


def test_a_citation_waits_for_the_unit_it_puts_in_force_later(registry: Registry) -> None:
    """ЗДД ПЗР § 6: „Разпоредбата на чл. 38, ал. 2 влиза в сила шест месеца след
    обнародването на закона …“, чл. 38, ал. 2 repealed by ДВ бр. 43/2016: broken since the
    repeal, not „born broken“ in 2002 (round 8: the finding holds, its timing was wrong)."""
    from murtvi.export.build import finish_act, prepare_act

    base = ["ЗАКОН", "за примерните препратки", "Чл. 38. (1) Едно.", "(2) Две.",
            "Преходни и заключителни разпоредби",
            "§ 6. Разпоредбата на чл. 38, ал. 2 влиза в сила шест месеца след обнародването на "
            "закона в „Държавен вестник“."]  # fmt: skip
    rep = [*ZID_HEAD, "§ 1. В чл. 38 ал. 2 се отменя.", *ZID_TAIL]
    act = finish_act(prepare_act(_consolidate(base, (43, "2016-06-07", rep)), registry, AS_OF),
                     AS_OF)  # fmt: skip
    (f,) = act.findings
    assert f.kind == "repealed" and f.brokenSince is not None
    assert f.brokenSince.date >= "2016-06-07"
    assert f.timing is not None and f.timing.case != "born-broken"
    (r,) = [r for r in act.references if r.id == f.reference]
    assert r.waitsFrom == "2009-08-09"


@pytest.mark.parametrize(
    ("text", "act", "cited"),
    [("по реда на чл. 149 149а и149б от Закона за публичното предлагане на ценни книжа.",
      "zppck", ["chl-149", "chl-149a", "chl-149b"]),
     ("информация по чл. 72, ал. 1, т. 1 4 и 5 от Данъчно-осигурителния процесуален кодекс.",
      "dopk", ["chl-72/al-1/t-1", "chl-72/al-1/t-4", "chl-72/al-1/t-5"])],
)  # fmt: skip
def test_a_list_with_a_comma_left_out(
    text: str, act: str, cited: list[str], registry: Registry
) -> None:
    """ЗПСК чл. 32, ал. 1, т. 5 and ДР § 11в: the list's comma left out, or its „и“ run into
    the number; the act that closes the list is each member's (before: ЗПСК's own чл. 149,
    чл. 72, ал. 1, т. 1)."""
    refs = _refs(text, "chl-32/al-1/t-5", registry, act="zpsk")
    assert {r.act for r in refs} == {act} and [s for _, s in _cited(refs)] == cited


def test_an_article_range_with_its_dash_lost(registry: Registry) -> None:
    """ЗПК чл. 4, ал. 3 (ДВ бр. 18/2010): „чл. 1, 2, чл. 3, ал. 2, чл. 9, 13, 2024, 37 - 44 …“
    is чл. 20 – 24; no article is numbered 2024 (the export's „За проверка“, false)."""
    have = {f"chl-{n}" for n in range(1, 60)}
    text = "с изключение на разпоредбите на чл. 1, 2, чл. 3, ал. 2, чл. 9, 13, 2024, 37 - 44, 46"
    refs = _refs(text, "chl-4/al-3", registry, exists=lambda p: path_slug(p) in have)
    got = [s for _, s in _cited(refs)]
    assert "chl-2024" not in got and [f"chl-{n}" for n in range(20, 25)] == got[5:10]


@pytest.mark.parametrize(
    ("words", "has_19a"),
    [("Глава седма „Фонд“ с чл. 19 и 19а се отменя.", True),
     ("Глава седма „Фонд „Тютюн“ с чл. 19 и 19а се отменя.", False)],
)  # fmt: skip
def test_a_chapter_repealed_with_its_articles_is_the_one_that_holds_them(
    words: str, has_19a: bool
) -> None:
    """ЗТТСТИ, ДВ бр. 50/2012, § 10: „Глава седма „Фонд „Тютюн“ с чл. 19 и 19а се отменя.“,
    where the rebuild numbers that chapter шеста: the chapter that holds чл. 19 and 19а goes,
    not the глава седма that holds чл. 20 and 21 (AI review round 9: 7 false findings)."""
    base = ["ЗАКОН", "за примерните препратки", "Глава шеста", "ФОНД", "Чл. 19. Едно.",
            *(["Чл. 19а. Две."] if has_19a else []), "Глава седма", "ОБРАБОТКА", "Чл. 20. Три.",
            "Чл. 21. Четири.", "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    rep = [*ZID_HEAD, f"§ 1. {words}", *ZID_TAIL]
    c = _consolidate(base, (50, "2012-07-03", rep))
    assert c.failed == []
    last = {k: v[-1].status for k, v in c.history.versions.items()}
    assert (last["chl-19"], last["glava-6"]) == ("repealed",) * 2
    assert not has_19a or last["chl-19a"] == "repealed"
    assert (last["chl-20"], last["chl-21"], last["glava-7"]) == ("live",) * 3


def test_a_ruling_voids_only_the_units_of_a_paragraph_it_names() -> None:
    """КС Решение № 5/2003 (ДВ бр. 39/2003): „§ 2 от Закона за изменение и допълнение на
    Закона за приватизация … (ДВ, бр. 20 от 2003 г.) в частта, с която са създадени чл. 35г и
    чл. 35е“: § 2 created чл. 35б – 35е; only 35г and 35е are void (ЗПСК чл. 32, ал. 1, т. 6 →
    чл. 35б, AI review round 9, false)."""
    from dataclasses import replace as dc_replace

    from murtvi.export.build import consolidate_sources
    from tests.test_sample_round5 import _src

    title = "Закон за примерните препратки"
    zid = "Закон за изменение и допълнение на Закона за примерните препратки"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 35а. Едно.", "Заключителна разпоредба",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    created = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
               "§ 2. Създават се чл. 35б – 35е:", "„Чл. 35б. Б.", "Чл. 35в. В.", "Чл. 35г. Г.",
               "Чл. 35д. Д.", "Чл. 35е. Е.“",
               "Законът е приет от 39-о Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 5", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен § 2 от Закона за изменение и допълнение на "
              "Закона за примерните препратки (ДВ, бр. 20 от 2003 г.) в частта, с която са "
              "създадени чл. 35г и чл. 35е от Закона за примерните препратки.",
              "Председател: Румен Янков"]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 15, "2002-02-21", title), base),
        amendments=[(_src("zid20", 20, "2003-02-28", zid), created),
                    (dc_replace(_src("ks39", 39, "2003-04-25", "Решение № 5 от 2003 г."),
                                ks=True), ruling)],
    )  # fmt: skip
    v = c.history.versions
    last = {k: v[k][-1].status for k in ("chl-35b", "chl-35v", "chl-35g", "chl-35d", "chl-35e")}
    assert last == {"chl-35b": "live", "chl-35v": "live", "chl-35g": "voided",
                    "chl-35d": "live", "chl-35e": "voided"}  # fmt: skip


def test_new_letters_in_one_pair_of_quotes_go_on_the_point_that_has_them() -> None:
    """ЗВ, ДВ бр. 65/2006, § 70: „1. В ал. 2: … б) в т. 2: … в) създават се букви “с - я”:“ — a
    range in one pair of quotes, named under ал. 2, whose т. 2 ends with буква „р“ (AI review
    round 9: чл. 146г, ал. 2, чл. 155, ал. 1, т. 12, чл. 155а, ал. 1, т. 5 dangling)."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 151. (1) Едно.", "(2) Министърът:",
            "1. първо;", "2. второ:", *(f"{c}) буква {c};" for c in "абвгдежзиклмнопр"),
            "Заключителни разпоредби",
            "§ 1. Законът влиза в сила от деня на обнародването му."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 70. В чл. 151 се правят следните изменения и допълнения:", "1. В ал. 2:",
           "а) в т. 2:", "аа) буква „р“ се изменя така:", "„р) утвърждава ресурси;“",
           "б) създават се букви „с - я“:", "„с) съгласува;", "т) определя районите;",
           "у) определя зони:", "аа) на съоръжения;", "бб) в границите;", "ф) определя;",
           "х) определя;", "ц) определя;", "ч) утвърждава;", "ш) създава;", "щ) координира;",
           "ю) води регистъра;", "я) определя ограниченията.“", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (65, "2006-08-11", zid))
    assert c.failed == []
    v = c.history.versions
    assert {"chl-151/al-2/t-2/b-s", "chl-151/al-2/t-2/b-u/b-aa", "chl-151/al-2/t-2/b-ya"} <= set(v)
    assert not any(k.startswith("chl-151/al-2/b-") for k in v)


def test_an_abbreviation_then_words_is_no_longer_title(registry: Registry) -> None:
    """ППЗОП чл. 47, ал. 6: „В процедурите по чл. 18, ал. 1, т. 2 – 7 от ЗОП на етапа на
    предварителен подбор се представят документите по чл. 39, ал. 2.“: the ЗОП, and чл. 39,
    ал. 2 is the правилник's (the first batch of this round read the words after „ЗОП“ as a
    title and „ал. 2“ alone: a new false „Вероятно“)."""
    text = ("В процедурите по чл. 18, ал. 1, т. 2 – 7 от ЗОП на етапа на предварителен подбор се "
            "представят документите по чл. 39, ал. 2.")  # fmt: skip
    refs = _refs(text, "chl-47/al-6", registry, act="ppzop")
    assert [s for _, s in _cited(refs)][-1] == "chl-39/al-2"
    assert {a for a, _ in _cited(refs)[:-1]} == {"zop"}


def test_a_citation_waits_for_a_unit_amended_while_it_waits() -> None:
    """ЗППИ ПЗР § 4 „… от издаване на наредбата по чл. 19, ал. 3 …“ (ДВ бр. 30/2026; § 8: чл.
    12 – 23 in force 9 months on), чл. 19, ал. 3 amended by ДВ бр. 55/2026 while it waited:
    still `deferred-together`, through its article (sample of this round, false „pending“)."""
    from murtvi.export.build import _deferred_together
    from murtvi.model import Unit

    def unit(slug: str, *vs: tuple[str, str | None, str, int]) -> Unit:
        return Unit.model_validate({
            "slug": slug, "path": [], "label": slug,
            "versions": [{"span": {"from": a, **({"to": b} if b else {})}, "status": st,
                          "cause": {"type": "enacted", "dv": {"year": 2026, "number": n,
                                                              "date": "2026-03-27"}}}
                         for a, b, st, n in vs],
        })  # fmt: skip

    src = unit("pzr/par-4", ("2026-03-31", None, "live", 30))
    tgt = unit("chl-19/al-3", ("2026-06-16", "2026-12-28", "pending", 55))
    art = unit("chl-19", ("2026-03-27", "2026-12-28", "pending", 30))
    r = type("R", (), {"live": type("L", (), {"from_": "2026-03-31"})()})()
    assert not _deferred_together(r, src, tgt)  # type: ignore[arg-type]
    assert _deferred_together(r, src, tgt, art)  # type: ignore[arg-type]
