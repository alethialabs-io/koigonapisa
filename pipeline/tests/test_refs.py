# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import pytest

from murtvi.legal.paths import format_path, parse_path, parse_slug, path_slug
from murtvi.model import Interval, dump
from murtvi.refs.extract import UNRESOLVED, extract_refs, to_references
from murtvi.refs.registry import load_registry

from .test_model_schema import validator_for

SLICE = {
    "konstitutsiya", "zna", "zzd", "tz", "gpk", "nk", "npk", "kt", "apk", "dopk", "zdds",
    "zkpo", "zdfl", "zop", "zut", "kso", "zsv", "sk", "ppzdds", "ppzop",
}  # fmt: skip


def test_registry_covers_the_slice(registry):
    # the benchmark slice plus the first end-to-end consolidation target (M3), ЗДвП, ЗАНН,
    # and the acts the corpus cites most (ЗП)
    assert {a.slug for a in registry.acts} == SLICE | {
        "zzlpspoin", "zdvp", "zann", "zp", "zmvr", "zdsl", "zovsrb", "kz", "zzdet",
        "zkfn", "zpfi", "zikrsmp", "zki", "zmip", "zsch", "zbn", "zppck", "zlz", "zvo", "zzo",
        "zoos",
        "zeu",
        "zpf",
        "zz",
        "zpups",
        "zdans",
        "zpuo",
        "zet",
        "zvpkiip",
    }  # fmt: skip
    assert registry.resolve("Гражданския процесуален кодекс") == "gpk"
    assert registry.resolve("ЗЗД") == "zzd"
    assert registry.resolve("Конституцията") == "konstitutsiya"
    verified = {a.slug for a in registry.acts if a.promulgated and a.promulgated.verified}
    assert verified == {
        "apk",
        "gpk",
        "kso",
        "kt",
        "nk",
        "npk",
        "ppzdds",
        "ppzop",
        "sk",
        "zann",
        "zdds",
        "zdfl",
        "zdvp",
        "zkpo",
        "zop",
        "zp",
        "zmvr",
        "zdsl",
        "zovsrb",
        "kz",
        "zzdet",
        "zkfn",
        "zpfi",
        "zikrsmp",
        "zki",
        "zmip",
        "zsch",
        "zbn",
        "zppck",
        "zlz",
        "zvo",
        "zzo",
        "zoos",
        "zeu",
        "zpf",
        "zz",
        "zpups",
        "zdans",
        "zpuo",
        "zet",
        "zvpkiip",
        "zna",
        "zsv",
        "tz",
        "zut",
        "zzd",
        "zzlpspoin",
    }
    assert registry.get("gpk").promulgated.number == 59  # type: ignore[union-attr]


def test_registry_rejects_ambiguous_names(tmp_path):
    p = tmp_path / "acts.yaml"
    p.write_text(
        "acts:\n"
        "  - {slug: a, kind: zakon, title: Закон А, short: ЗА}\n"
        "  - {slug: b, kind: zakon, title: Закон Б, short: ЗА}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="ambiguous"):
        load_registry(p)


def refs(text, registry, src=(), act="self"):
    return extract_refs(text, act=act, src=src, registry=registry)


def test_explicit_with_registry_act(registry):
    text = "съгласно чл. 45, ал. 2 от Закона за задълженията и договорите и чл. 5 от ГПК"
    r1, r2 = refs(text, registry)
    assert (r1.kind, r1.act, format_path(r1.path)) == ("explicit", "zzd", "чл. 45, ал. 2")
    assert r1.quote == "съгласно чл. 45, ал. 2 от Закона за задълженията и договорите"
    assert text[r1.start : r1.end] == r1.quote
    assert (r2.act, format_path(r2.path), r2.quote) == ("gpk", "чл. 5", "чл. 5 от ГПК")


def test_constitution_and_enumeration(registry):
    (r,) = refs("На основание чл. 98, т. 4 от Конституцията на Република България", registry)
    assert (r.act, format_path(r.path)) == ("konstitutsiya", "чл. 98, т. 4")
    assert r.quote.startswith("На основание чл. 98")
    rs = refs("по чл. 388т, ал. 3 и чл. 388х, ал. 2 от Гражданския процесуален кодекс", registry)
    assert [(r.act, format_path(r.path)) for r in rs] == [
        ("gpk", "чл. 388т, ал. 3"),
        ("gpk", "чл. 388х, ал. 2"),
    ]


def test_relative_citations_complete_from_source(registry):
    from murtvi.legal.paths import parse_path

    src = parse_path("чл. 5, ал. 3")
    rs = refs("документът по ал. 2, т. 1 и по т. 4, както и по чл. 7", registry, src=src)
    assert [format_path(r.path) for r in rs] == [
        "чл. 5, ал. 2, т. 1", "чл. 5, ал. 3, т. 4", "чл. 7",
    ]  # fmt: skip
    assert {r.act for r in rs} == {"self"}


def test_self_and_definition(registry):
    text = "по смисъла на § 1, т. 5 от допълнителните разпоредби на този закон"
    (r,) = refs(text, registry, act="gpk")
    assert (r.kind, r.act, format_path(r.path)) == ("definition", "gpk", "§ 1, т. 5 от ДР")
    assert r.quote == text
    (s,) = refs("Правилата на настоящия кодекс се прилагат", registry, act="gpk")
    assert (s.kind, s.act, s.path, s.quote) == ("self", "gpk", (), "настоящия кодекс")
    (p,) = refs("по чл. 12 от този правилник", registry, act="ppzop")
    assert (p.kind, p.act, format_path(p.path)) == ("self", "ppzop", "чл. 12")


def test_whole_act_mention_and_unknown_act(registry):
    rs = refs("подлежи на обжалване по реда на Административнопроцесуалния кодекс", registry)
    assert [(r.act, r.path, r.quote) for r in rs] == [
        ("apk", (), "Административнопроцесуалния кодекс"),
    ]
    (z,) = refs("по чл. 80а, ал. 5 от ЗДвП", registry)
    assert (z.act, z.act_text, format_path(z.path)) == ("zdvp", "ЗДвП", "чл. 80а, ал. 5")
    (u,) = refs("по чл. 12, ал. 5 от ЗМДТ", registry)
    assert (u.act, u.act_text, format_path(u.path)) == (UNRESOLVED, "ЗМДТ", "чл. 12, ал. 5")
    (e,) = refs("по чл. 5 от Регламент (ЕС) 2016/679 на Европейския парламент", registry)
    assert e.act_text == "Регламент (ЕС) 2016/679 на Европейския парламент"


def test_real_fixture_text(naredba_iems, zid_gpk, registry):
    """References in the real Наредба (ДВ бр. 92/2026) and the ЗИД на ГПК."""
    by_unit = {
        u.slug: extract_refs(u.text, act="naredba-iems", src=u.path, registry=registry)
        for u in naredba_iems.units
    }
    total = sum(len(v) for v in by_unit.values())
    assert total >= 100
    # "Тази наредба се приема на основание чл. 80а, ал. 9 от ЗДвП."
    self_ref, zr1 = by_unit["zr/par-1"]
    assert (self_ref.kind, self_ref.quote) == ("self", "Тази наредба")
    assert (zr1.act, zr1.act_text, format_path(zr1.path)) == ("zdvp", "ЗДвП", "чл. 80а, ал. 9")
    defs = [r for r in by_unit["chl-1"] if r.kind == "definition"]
    assert defs and defs[0].act_text == "Закона за движението по пътищата"
    assert format_path(defs[0].path) == "§ 6, т. 18б от ДР"
    rel = [format_path(r.path) for r in by_unit["chl-5/al-6"]]
    assert rel == ["чл. 5, ал. 2, т. 1"]
    apk = [r for v in by_unit.values() for r in v if r.act == "apk"]
    assert apk, "the Наредба cites АПК for appeals"
    p9 = zid_gpk.unit("pzr/par-9/t-2/b-a").quoted[0]
    assert "Алинея 1" in p9  # quoted new text is kept for the amend stage, not for refs


def test_references_export_validates(naredba_iems, registry):
    v = validator_for("Reference")
    live = Interval(**{"from": "2026-10-09"})
    n = 0
    for u in naredba_iems.units:
        ms = extract_refs(u.text, act="naredba-iems", src=u.path, registry=registry)
        for r in to_references(ms, act="naredba-iems", src=u.path, live=live, registry=registry):
            v.validate(dump(r))
            assert u.text[r.start : r.end] == r.quote  # type: ignore[index]
            n += 1
    assert n >= 100


def test_crimes_cited_without_an_act_are_crimes_of_the_criminal_code(registry):
    # НПК чл. 35, ал. 3: crimes are defined only in НК
    text = ("Окръжният съд разглежда делата за престъпления от общ характер по чл. 201 – 205, "
            "чл. 212, ал. 1 – 4, чл. 212а, 226 и чл. 285 – 289.")  # fmt: skip
    refs = extract_refs(text, act="npk", src=parse_slug("chl-35/al-3"), registry=registry)
    assert refs and {r.act for r in refs} == {"nk"}
    assert "chl-212a" in {path_slug(r.path) for r in refs}


def test_crime_by_an_article_of_this_act_stays_in_it(registry):
    text = "за престъпление по чл. 5 от този закон, а за нарушение по ал. 1 – глоба"
    refs = extract_refs(text, act="zsv", src=parse_slug("chl-35/al-3"), registry=registry)
    assert [(r.act, path_slug(r.path)) for r in refs] == [("zsv", "chl-5"), ("zsv", "chl-35/al-1")]


def test_crime_with_no_criminal_code_registered_is_out_of_scope(registry, monkeypatch):
    monkeypatch.setattr(registry, "resolve", lambda name: None)
    refs = extract_refs("за престъпление по чл. 115", act="zsv", src=parse_slug("chl-1"),
                        registry=registry)  # fmt: skip
    assert [r.act for r in refs] == [UNRESOLVED]


def test_a_bare_and_after_a_quoted_letter_is_a_conjunction(registry):
    # ЗДДС § 1, т. 83, б. „а“ от ДР: "… с изключение на тези по буква „з“, и" (б. „б“ follows)
    text = "недвижими имоти по т. 82, с изключение на тези по буква „з“, и"
    refs = extract_refs(text, act="zdds", src=parse_slug("dr/par-1/t-83/b-a"), registry=registry)
    assert [path_slug(r.path) for r in refs] == ["dr/par-1/t-82", "dr/par-1/t-83/b-z"]


def test_articles_of_this_treaty_or_of_a_numbered_directive_are_not_ours(registry):
    # ЗДДС § 1, т. 2 от ДР: "в чл. 299 от този договор"; § 1а, т. 5: "член 143, букви б) и
    # в) от Директива 2006/112/ЕО"
    for src, text in [
        ("dr/par-1/t-2", "посочена за всяка държава членка в чл. 299 от този договор, като:"),
        (
            "dr/par-1a/t-5",
            "приложното поле на член 143, букви б) и в) от Директива 2006/112/ЕО по отношение на",
        ),
    ]:
        refs = extract_refs(text, act="zdds", src=parse_slug(src), registry=registry)
        assert refs and {r.act for r in refs} == {UNRESOLVED}, text


def test_a_long_list_of_crimes_is_read_at_once(registry):
    # НПК чл. 194, ал. 6: the crime context over a long list must not backtrack (an export
    # of all acts hung on it, heavy.yml run 48842564701)
    import time

    text = ("За престъпления по чл. 201, чл. 202, ал. 1 и 2, чл. 203, ал. 1, чл. 219, ал. 3 и 4, "
            "чл. 220, 224, 225б, 225в, 254а, чл. 254б, ал. 2, чл. 282, 282а, 283, 283а, 283б, "
            "чл. 294, ал. 4 и чл. 301 – 307 разследването се извършва от следовател.")  # fmt: skip
    t = time.monotonic()
    refs = extract_refs(text, act="npk", src=parse_slug("chl-194/al-6"), registry=registry)
    assert time.monotonic() - t < 1.0
    assert refs and {r.act for r in refs} == {"nk"}


def test_a_crime_named_through_a_paragraph_of_this_act_stays_in_it(registry):
    # ЗАНН чл. 83б, ал. 1, т. 1: "престъплението по чл. 83а, ал. 1 или 2" is the crime ЗАНН
    # чл. 83а, ал. 1 and 2 name ("от престъпление по чл. 114а – 114с, …"); НПК чл. 177, ал. 2:
    # "тежко умишлено престъпление по чл. 172, ал. 2"; a bare article stays a crime of НК
    def names(p):
        return path_slug(p) in {"chl-83a/al-1", "chl-83a/al-2", "chl-172/al-2"}

    text = (
        "наказателно производство за престъплението по чл. 83а, ал. 1 или 2 не може да се образува"
    )
    refs = extract_refs(text, act="zann", src=parse_slug("chl-83b/al-1/t-1"), registry=registry,
                        names_crimes=names)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in refs] == [
        ("zann", "chl-83a/al-1"),
        ("zann", "chl-83a/al-2"),
    ]
    text = "данни за друго тежко умишлено престъпление по чл. 172, ал. 2."
    refs = extract_refs(text, act="npk", src=parse_slug("chl-177/al-2"), registry=registry,
                        names_crimes=names)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in refs] == [("npk", "chl-172/al-2")]


def test_older_drafting_lists_go_back_to_articles(registry):
    def got(text, src="chl-1"):
        refs = extract_refs(text, act="nk", src=parse_slug(src), registry=registry)
        return [path_slug(r.path) for r in refs]

    # a bare number with an алинея of its own, higher than the article (НК чл. 19)
    assert got("В случаите на чл. 17, ал. 3 и 18, ал. 3, ако") == ["chl-17/al-3", "chl-18/al-3"]
    # after a high article, a higher bare number (НК чл. 396, т. 2; чл. 160, ал. 1)
    assert got("по чл. 372, ал. 1, 373 във връзка") == ["chl-372/al-1", "chl-373"]
    assert got("по чл. 116, ал. 1, точка 2, 123, 126, чл. 131") == [
        "chl-116/al-1/t-2", "chl-123", "chl-126", "chl-131"]  # fmt: skip
    assert got("по чл. 246, ал. 3, 248а, 249") == ["chl-246/al-3", "chl-248a", "chl-249"]
    # after "предложение първо" (НК чл. 396, т. 1)
    assert got("по чл. 387, ал. 3, предложение първо, 388, ал. 1 и 391 – лишаване") == [
        "chl-387/al-3", "chl-388/al-1", "chl-391"]  # fmt: skip
    # lower, or a low article: still алинеи (ЗДДС § 15б; "чл. 5, ал. 2 и 3, т. 1")
    assert got("по чл. 118, ал. 7, 8, ал. 9, т. 1 и ал. 10 привеждат") == [
        "chl-118/al-7", "chl-118/al-8", "chl-118/al-9/t-1", "chl-118/al-10"]  # fmt: skip
    assert got("по чл. 5, ал. 2 и 3, т. 1") == ["chl-5/al-2", "chl-5/al-3/t-1"]


def test_units_named_relative_to_another(registry):
    units = {"chl-380", "chl-380/al-1", "chl-381", "chl-342/al-3/b-a", "chl-342/al-4/b-b"}

    def got(text, src):
        refs = extract_refs(text, act="nk", src=parse_slug(src), registry=registry,
                            exists=lambda p: path_slug(p) in units)  # fmt: skip
        return [path_slug(r.path) for r in refs]

    assert got("по букви „а“ и „б“ на алинеи 3 и 4 съдът", "chl-342/al-5") == [
        "chl-342/al-3/b-a", "chl-342/al-4/b-a", "chl-342/al-3/b-b", "chl-342/al-4/b-b"]  # fmt: skip
    assert got("Наказанието по буква „б“ на предходната алинея", "chl-343/al-4") == [
        "chl-343/al-3/b-b"
    ]
    assert got("ако деянието по ал. 1 на предходния член е извършвано", "chl-381") == [
        "chl-380/al-1"
    ]
    # "Спорове за компетентност по т. 3 на ал. 1 от предходния член" (Конституция чл. 150)
    assert got("Спорове за компетентност по т. 3 на ал. 1 от предходния член се", "chl-381") == [
        "chl-380/al-1/t-3"
    ]


def test_a_unit_named_before_its_article(registry):
    # ЗЗД (1950): "след вземанията по т. 6 на чл. 136" (чл. 137), "съгласно ал. 3 на чл. 244"
    # (чл. 253); the points of чл. 136 are in its (unnumbered) first алинея
    units = {"chl-136", "chl-136/al-1", "chl-136/al-1/t-6", "chl-136/al-2", "chl-244/al-3"}

    def got(text, src):
        refs = extract_refs(text, act="zzd", src=parse_slug(src), registry=registry,
                            exists=lambda p: path_slug(p) in units)  # fmt: skip
        return [(r.act, path_slug(r.path)) for r in refs]

    assert got("се изплаща след вземанията по т. 6 на чл. 136.", "chl-137/al-1") == [
        ("zzd", "chl-136/al-1/t-6")
    ]
    assert got("отговаря съгласно ал. 3 на чл. 244.", "chl-253/al-1") == [("zzd", "chl-244/al-3")]
    # an article followed by its own алинея, or by another act, is not this form
    assert got("по т. 6 на чл. 136, ал. 1", "chl-137/al-2")[-1] == ("zzd", "chl-136/al-1")


def test_units_of_another_act_named_in_the_sentence(registry):
    def got(text, src):
        refs = extract_refs(text, act="nk", src=parse_slug(src), registry=registry,
                            exists=lambda p: False)  # fmt: skip
        return [(r.act, path_slug(r.path)) for r in refs if r.path]

    # "от Наказателния закон от 1951 г." (НК чл. 421)
    assert got("(чл. 28, точки 1 и 4 от Наказателния закон от 1951 г.) се", "chl-421") == [
        (UNRESOLVED, "chl-28/t-1"), (UNRESOLVED, "chl-28/t-4")]  # fmt: skip
    # the Указ the sentence names, for a unit this act never had (НК чл. 423)
    text = ("Мерките по Указа за засилване на борбата против лицата се изпълняват по "
            "установения от него ред, като срокът на мерките по чл. 1, ал. 1, буква „б“ се "
            "намалява.")  # fmt: skip
    assert got(text, "chl-423") == [(UNRESOLVED, "chl-1/al-1/b-b")]


def test_points_continue_the_act_of_the_previous_point(registry):
    # ППЗОП чл. 65, ал. 1: "1. чл. 79, ал. 1, т. 3 и 4, … и чл. 182, ал. 1, т. 1 от ЗОП …;
    # 2. чл. 79, ал. 1, т. 7 и 8 и чл. 164, ал. 1, т. 9 и 10."
    text = "чл. 79, ал. 1, т. 7 и 8 и чл. 164, ал. 1, т. 9 и 10."
    src = parse_slug("chl-65/al-1/t-2")
    refs = extract_refs(text, act="ppzop", src=src, registry=registry, exists=lambda p: False,
                        sibling=("zop", None))  # fmt: skip
    assert {r.act for r in refs} == {"zop"}
    # a unit this act has stays its own
    refs = extract_refs(text, act="ppzop", src=src, registry=registry, exists=lambda p: True,
                        sibling=("zop", None))  # fmt: skip
    assert {r.act for r in refs} == {"ppzop"}


def test_points_under_the_alineya_the_sentence_named(registry):
    # ЗСВ чл. 175б, ал. 2, т. 2: "… промяна в имуществото по ал. 1, …, като по т. 3 – 6 се
    # посочват наличностите" — ал. 2 has т. 1 – 4, ал. 1 has т. 1 – 13
    units = {f"chl-175b/al-2/t-{n}" for n in range(1, 5)} | {
        f"chl-175b/al-1/t-{n}" for n in range(1, 14)
    } | {"chl-175b/al-1", "chl-175b/al-2"}  # fmt: skip
    text = "промяна в имуществото по ал. 1, настъпила през годината, като по т. 3 – 6 се посочват"
    refs = extract_refs(text, act="zsv", src=parse_slug("chl-175b/al-2/t-2"), registry=registry,
                        exists=lambda p: path_slug(p) in units)  # fmt: skip
    assert [path_slug(r.path) for r in refs] == [
        "chl-175b/al-1", *(f"chl-175b/al-1/t-{n}" for n in range(3, 7))]  # fmt: skip


def test_the_old_order_in_a_transitional_provision(registry):
    # ГПК ПЗР § 2, ал. 5: "… над размера по чл. 218а, ал. 1, буква „а“, подадени до
    # влизането в сила на този кодекс, се разглеждат … по досегашния ред …"
    text = ("Касационните жалби с цена на иска над размера по чл. 218а, ал. 1, буква „а“, "
            "подадени до влизането в сила на този кодекс, се разглеждат по досегашния "
            "ред.")  # fmt: skip
    refs = extract_refs(text, act="gpk", src=parse_slug("pzr/par-2/al-5"), registry=registry,
                        exists=lambda p: False)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in refs if r.path] == [
        (UNRESOLVED, "chl-218a/al-1/b-a")]  # fmt: skip


def test_an_alineya_after_a_proposal_or_in_connection_is_of_the_last_article(registry):
    # НПК чл. 35, ал. 2; чл. 194, ал. 6
    def got(text):
        refs = extract_refs(text, act="npk", src=parse_slug("chl-35/al-2"), registry=registry)
        return [(r.act, path_slug(r.path)) for r in refs]

    assert got("за престъпления по чл. 162, ал. 3, предложение първо и ал. 4, чл. 195, ал. 1, "
               "т. 9 от Наказателния кодекс") == [("nk", "chl-162/al-3"), ("nk", "chl-162/al-4"),
                                          ("nk", "chl-195/al-1/t-9")]  # fmt: skip
    assert got("по чл. 294, ал. 4 във връзка с ал. 2, чл. 301 от Наказателния кодекс")[1:] == [
        ("nk", "chl-294/al-2"), ("nk", "chl-301")]  # fmt: skip


def test_an_elided_alineya_of_the_only_alineya_with_points(registry):
    # НПК чл. 24, ал. 4 "по чл. 25, т. 5": чл. 25 has ал. 1 with т. 1 – 6 and ал. 2
    units = {"chl-25", "chl-25/al-1", "chl-25/al-1/t-5", "chl-25/al-2"}
    refs = extract_refs("в случаите по чл. 25, т. 5", act="npk", src=parse_slug("chl-24/al-4"),
                        registry=registry, exists=lambda p: path_slug(p) in units)  # fmt: skip
    assert [path_slug(r.path) for r in refs] == ["chl-25/al-1/t-5"]


def test_an_earlier_act_with_the_same_title(registry):
    # КТ чл. 352, ал. 1, т. 8: "по реда на чл. 33, ал. 2 – 4 от Кодекса на труда от 1951 г."
    refs = extract_refs(
        "по реда на чл. 33, ал. 2 – 4 от Кодекса на труда от 1951 г.",
        act="kt", src=parse_slug("chl-352/al-1/t-8"), registry=registry, exists=lambda p: True,
    )  # fmt: skip
    assert {r.act for r in refs} == {UNRESOLVED}
    # the year of the registry's own act keeps it
    refs = extract_refs("по чл. 33 от Кодекса на труда от 1986 г.", act="zop",
                        src=parse_slug("chl-1"), registry=registry)  # fmt: skip
    assert [r.act for r in refs] == ["kt"]


def test_points_named_before_their_paragraph_sign(registry):
    # КТ, ЗР § 17: "Точки 1 – 4 на § 9 влизат в сила от деня на обнародването"
    src = parse_slug("zr/par-17")
    refs = extract_refs("Точки 1 – 4 на § 9 влизат в сила от деня", act="kt", src=src,
                        registry=registry, exists=lambda p: True)  # fmt: skip
    assert [path_slug(r.path) for r in refs] == [f"zr/par-9/t-{k}" for k in range(1, 5)]


def test_zkpo_points_of_the_definitions_and_the_eu_guidelines(registry):
    from murtvi.legal.paths import parse_path

    src = parse_path("чл. 260ш, ал. 3")
    (r,) = refs("НДД е данъкът по т. 144 от допълнителните разпоредби.", registry, src=src)
    assert format_path(r.path) == "§ 1, т. 144 от ДР"
    (r,) = refs("инвестиционен фонд съгласно т. 146 от § 1 от допълнителните разпоредби",
                registry, src=parse_path("чл. 260я14, ал. 1"))  # fmt: skip
    assert format_path(r.path) == "§ 1, т. 146 от ДР"
    # points of an EU text, not of the act (ЗКПО чл. 189, т. 1, б. „б“)
    rs = refs("ефектите, описани в т. 111 – 118 от Насоките за регионална държавна помощ",
              registry, src=parse_path("чл. 189, т. 1"))  # fmt: skip
    assert all(r.act != "self" for r in rs)
    rs = refs("както е определен в т. 19 (3) от Насоките за регионална държавна помощ",
              registry, src=parse_path("чл. 189, т. 4"))  # fmt: skip
    assert all(r.act != "self" for r in rs)


def test_an_article_of_a_decree(registry):
    # ТЗ, § 6 от ПЗР: an article of Указ № 56, not of the act
    rs = refs("отменя глави първа и втора и чл. 65, ал. 4 от Указ № 56 за стопанската дейност "
              "(обн., ДВ, бр. 4 от 1989 г.)", registry, src=parse_path("§ 6 от ПЗР"))  # fmt: skip
    assert all(r.act != "self" for r in rs)


def test_a_point_of_the_citing_definitions_list(registry):
    # ЗКПО ДР § 1, т. 134б: "за целите на чл. 260х1 и т. 134а"; чл. 260х1 has no т. 134а
    from murtvi.legal.paths import parse_path, path_slug

    have = {"chl-260h1", "dr/par-1", "dr/par-1/t-134a", "dr/par-1/t-134b"}
    rs = extract_refs("„Приложима данъчна ставка“ за целите на чл. 260х1 и т. 134а е ставката",
                      act="self", src=parse_path("§ 1, т. 134б от ДР"), registry=registry,
                      exists=lambda p: path_slug(p) in have)  # fmt: skip
    assert "dr/par-1/t-134a" in [path_slug(r.path) for r in rs]
    assert "chl-260h1/t-134a" not in [path_slug(r.path) for r in rs]


def test_points_of_an_annex_are_not_units_of_the_act(registry):
    """ЗДДФЛ, § 1, т. 14 ДР: "посочена в т. 1, буква „а“ и т. 3, буква „а“ от раздел I на
    приложение № 1 от Кодекса за застраховането"; чл. 40, ал. 4: "дейностите, посочени в
    раздел I, т. 1 и 2 на приложението". Neither cites the act's own points."""
    for text in (
        "застраховка, посочена в т. 1, буква „а“ и т. 3, буква „а“ от раздел I на приложение"
        " № 1 от Кодекса за застраховането;",
        "с изключение на дейностите, посочени в раздел I, т. 1 и 2 на приложението, данъкът",
    ):
        rs = refs(text, registry, src=parse_slug("chl-40/al-4"), act="zdfl")
        assert rs and all(r.act == UNRESOLVED for r in rs), [(r.act, r.quote) for r in rs]


def test_split_transitional_zones(registry):
    # ЗУТ: ПР § 1 – 25 and ЗР § 26 – 31 are one sequence; ЗР § 31 cites ПР § 16 and § 17
    have = {"pr/par-16", "pr/par-16/al-3", "pr/par-17", "zr/par-31"}
    rs = extract_refs("Законът влиза в сила от 31 март 2001 г., с изключение на § 16, ал. 3 и "
                      "§ 17, които влизат в сила от деня на обнародването",
                      act="self", src=parse_path("§ 31 от ЗР"), registry=registry,
                      exists=lambda p: path_slug(p) in have)  # fmt: skip
    assert {path_slug(r.path) for r in rs if r.act == "self"} >= {"pr/par-16/al-3", "pr/par-17"}
    # ЗУТ чл. 232б: the ПЗР of an amending act; ЗУТ has no ПЗР
    rs = extract_refs("За неизпълнение на задължението по § 123, ал. 1 от преходните и "
                      "заключителните разпоредби на кмета се налага глоба",
                      act="self", src=parse_path("чл. 232б, ал. 1"), registry=registry,
                      exists=lambda p: path_slug(p) in have)  # fmt: skip
    assert rs and all(r.act != "self" for r in rs)


def test_points_listed_before_the_article_they_belong_to(registry):
    # ТЗ чл. 119, ал. 2: "точки 1, 2, 3, 4 (…) и точка 6 на чл. 115" are points of чл. 115
    rs = refs("В регистъра се вписват данните по точки 1, 2, 3, 4 (само размерът на капитала) и "
              "точка 6 на чл. 115, които се обявяват.", registry,
              src=parse_path("чл. 119, ал. 2"))  # fmt: skip
    got = {path_slug(r.path) for r in rs if r.act == "self"}
    assert "chl-115/t-3" in got and "chl-115/t-6" in got
    assert not any(s.startswith("chl-119") for s in got)


def test_kso_rate_and_foreign_annex(registry):
    # КСО чл. 6, ал. 1, т. 2, б. „а“: "15,8 на сто" is a rate, not the end of a range
    rs = refs("за лицата по чл. 69а – 15,8 на сто;", registry, src=parse_path("чл. 6, ал. 1, т. 2"))
    assert {path_slug(r.path) for r in rs} == {"chl-69a"}
    # КСО чл. 343в, ал. 1, т. 3: parts of an annex of another code
    rs = refs("застраховател, който има право да извършва дейност по т. 1, раздел I, буква „б“ – "
              "„анюитети“, от приложение № 1 към Кодекса за застраховането.", registry,
              src=parse_path("чл. 343в, ал. 1, т. 3"))  # fmt: skip
    assert rs and all(r.act != "self" for r in rs)


def test_conjunction_glued_to_a_point(registry):
    have = {"chl-4/al-1/t-5", "chl-4/al-1/t-10", "chl-9/al-3/t-5"}
    rs = extract_refs("за лицата по чл. 4, ал. 1, т. 5 и 10и ал. 3, т. 5; когато",
                      act="self", src=parse_path("чл. 9, ал. 1, т. 2"), registry=registry,
                      exists=lambda p: path_slug(p) in have)  # fmt: skip
    got = {path_slug(r.path) for r in rs}
    assert "chl-4/al-1/t-10" in got and "chl-4/al-1/t-10i" not in got


def test_the_law_of_an_implementing_regulation(registry):
    # ППЗДДС чл. 67, ал. 1: "В случаите на чл. 79, ал. 8 от закона …" is ЗДДС, its basis
    rs = extract_refs("В случаите на чл. 79, ал. 8 от закона регистрираното лице има право",
                      act="ppzdds", src=parse_path("чл. 67, ал. 1"), registry=registry)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zdds", "chl-79/al-8")]


def test_and_or_in_a_citation_list(registry):
    # ППЗДДС чл. 113, ал. 19: "по чл. 154, 156 и/или 157а от закона" are all ЗДДС's
    text = "по чл. 154, 156 и/или 157а от закона, отразява данните"
    rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 113, ал. 19"), registry=registry)
    assert {(r.act, path_slug(r.path)) for r in rs} == {
        ("zdds", "chl-154"),
        ("zdds", "chl-156"),
        ("zdds", "chl-157a"),
    }
    assert all(text[r.start : r.end] == r.quote for r in rs)


def test_implementing_regulation_cites_its_law_and_the_repealed_regulation(registry):
    have = {"chl-79", "chl-79/al-2", "chl-91", "chl-92"}
    ex = lambda p: path_slug(p) in have  # noqa: E731
    # ППЗДДС чл. 79, ал. 2, т. 1: the правилник has no чл. 141; ЗДДС does
    rs = extract_refs("доставка на стоки като посредник в тристранна операция по чл. 141;",
                      act="ppzdds", src=parse_path("чл. 79, ал. 2, т. 1"), registry=registry,
                      exists=ex)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zdds", "chl-141")]
    # ППЗДДС ПЗР § 4, ал. 3: the articles of the repealed правилник, not this one's
    rs = extract_refs("регламентирани в чл. 91 и 92 и в приложение № 10 от отменения Правилник за "
                      "прилагане на Закона за данък върху добавената стойност.",
                      act="ppzdds", src=parse_path("§ 4, ал. 3 от ПЗР"), registry=registry,
                      exists=ex)  # fmt: skip
    assert all(r.act != "ppzdds" for r in rs)


def test_the_law_named_a_few_words_on(registry):
    text = "Количествените прагове по чл. 58, ал. 7 за непенливо вино и бира от закона са:"
    rs = extract_refs(text,
                      act="ppzdds", src=parse_path("чл. 51а, ал. 8"), registry=registry,
                      exists=lambda p: False)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zdds", "chl-58/al-7")]


def test_ppzdds_law_before_an_act_named_further_on(registry):
    # ППЗДДС чл. 49а, ал. 2, т. 2: чл. 167а is ЗДДС's; чл. 87, ал. 11 is ДОПК's
    rs = extract_refs("по чл. 167а, т. 4 – по реда на чл. 87, ал. 11 от Данъчно-осигурителния "
                      "процесуален кодекс.", act="ppzdds", src=parse_path("чл. 49а, ал. 2, т. 2"),
                      registry=registry, exists=lambda p: False)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [
        ("zdds", "chl-167a/t-4"),
        ("dopk", "chl-87/al-11"),
    ]
    # чл. 74, ал. 2, т. 1: "ал. 10" in a list of the law's units is of чл. 96, cited before
    rs = extract_refs("по чл. 96, ал. 1, включително и с оборот, формиран по реда на ал. 10, "
                      "чл. 100, ал. 1 и чл. 132а от закона", act="ppzdds",
                      src=parse_path("чл. 74, ал. 2, т. 1"), registry=registry,
                      exists=lambda p: False)  # fmt: skip
    assert ("zdds", "chl-96/al-10") in [(r.act, path_slug(r.path)) for r in rs]


def test_an_aside_inside_a_list_keeps_the_act_that_closes_it(registry):
    # ППЗДДС чл. 81, ал. 1, т. 3 (ДВ бр. 101/2006, § 21): "от закона" closes the whole list,
    # the aside after чл. 6, ал. 3 included; the правилник's own чл. 6, ал. 3 existed then
    text = (
        "когато лицето е доставчик на стоки и услуги по чл. 6, ал. 3 (включително за "
        "безвъзмездни вътреобщностни доставки), чл. 7, ал. 4 и чл. 9, ал. 3 от закона;"
    )
    rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 81, ал. 1, т. 3"),
                      registry=registry, exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [
        ("zdds", "chl-6/al-3"),
        ("zdds", "chl-7/al-4"),
        ("zdds", "chl-9/al-3"),
    ]
    # an aside with no list after it leaves the citation the citing act's
    rs = extract_refs("по чл. 6, ал. 3 (включително за безвъзмездни доставки) се прилага чл. 9 "
                      "от закона", act="ppzdds", src=parse_path("чл. 81, ал. 1, т. 3"),
                      registry=registry, exists=lambda p: True)  # fmt: skip
    assert (rs[0].act, path_slug(rs[0].path)) == ("ppzdds", "chl-6/al-3")


def test_regulation_alineya_its_own_article_never_had_is_the_laws(registry):
    # the правилник's чл. 96 has ал. 1–3, its чл. 99 ал. 1–6, never an ал. 7 or 10
    own = {"chl-96", "chl-96/al-1", "chl-99", "chl-99/al-1", "chl-74", "chl-73"}
    ex = lambda p: path_slug(p) in own  # noqa: E731
    law = {"chl-99/al-7", "chl-96/al-10"}
    has = lambda p: path_slug(p) in law  # noqa: E731
    # ППЗДДС чл. 73, ал. 2 (ДВ бр. 25/2020)
    text = ("Всички данъчно задължени лица и данъчно незадължени юридически лица, различни от "
            "лицата по чл. 99, ал. 7, които извършват вътреобщностно придобиване на стоки, са "
            "длъжни:")  # fmt: skip

    def got(b):
        rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 73, ал. 2"),
                          registry=registry, exists=ex, basis_has=b)  # fmt: skip
        return [(r.act, path_slug(r.path)) for r in rs]

    assert got(has) == [("zdds", "chl-99/al-7")]
    # neither act has it on the day: the правилник's own, a finding
    assert got(lambda p: False) == [("ppzdds", "chl-99/al-7")]
    # ППЗДДС чл. 74, ал. 2, т. 1 (ДВ бр. 25/2020): "чл. 96, ал. 1" reads as the правилник's
    # own, which has it; its "ал. 10" only the law's чл. 96 has
    text = ("справка за облагаемия оборот по месеци, за последните 12 месеца преди текущия - за "
            "регистрация по чл. 96, ал. 1, включително и с оборот, формиран по реда на ал. 10, "
            "чл. 100, ал. 1 и чл. 132а от закона, а когато оборотът е достигнат за период не "
            "по-дълъг от два последователни месеца, включително текущия, в справката се включва "
            "и облагаемият оборот за текущия месец до датата, на която е достигнат оборотът по "
            "чл. 96, ал. 1 от закона;")  # fmt: skip
    rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 74, ал. 2, т. 1"),
                      registry=registry, exists=ex, basis_has=has)  # fmt: skip
    assert ("zdds", "chl-96/al-10") in [(r.act, path_slug(r.path)) for r in rs]
    assert not any(path_slug(r.path) == "al-10" for r in rs)
    rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 74, ал. 2, т. 1"),
                      registry=registry, exists=ex, basis_has=lambda p: False)  # fmt: skip
    assert ("zdds", "chl-96/al-10") not in [(r.act, path_slug(r.path)) for r in rs]


def test_regulation_point_under_an_alineya_it_never_had(registry):
    own = {"chl-99", "chl-99/al-1"}
    rs = extract_refs("лицата по чл. 99, ал. 7, т. 2", act="ppzdds", src=parse_path("чл. 5"),
                      registry=registry, exists=lambda p: path_slug(p) in own,
                      basis_has=lambda p: path_slug(p) == "chl-99/al-7/t-2")  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zdds", "chl-99/al-7/t-2")]


def test_regulation_point_its_own_alineya_never_had(registry):
    # ППЗФИ чл. 19а, ал. 1, т. 4 (ДВ бр. 67/2021): its own чл. 19, ал. 1 has no points; the
    # register of ЗФИ чл. 19, ал. 1 has т. 3 and 4 (as ППЗДДС: the act ppzdds, law zdds)
    own = {"chl-19", "chl-19/al-1", "chl-19/al-2"}
    text = (
        "двама представители на професионални организации и юридически лица, вписани в "
        "регистъра по чл. 19, ал. 1, т. 3 и 4 и определени чрез жребий от регистъра."
    )

    def got(b):  # type: ignore[no-untyped-def]
        rs = extract_refs(text, act="ppzdds", src=parse_path("чл. 19а, ал. 1, т. 4"),
                          registry=registry, exists=lambda p: path_slug(p) in own,
                          basis_has=b)  # fmt: skip
        return [(r.act, path_slug(r.path)) for r in rs]

    law = {"chl-19/al-1/t-3", "chl-19/al-1/t-4"}
    assert got(lambda p: path_slug(p) in law) == [
        ("zdds", "chl-19/al-1/t-3"),
        ("zdds", "chl-19/al-1/t-4"),
    ]
    # the law lacks them too: the правилник's own (a finding, as before)
    assert got(lambda p: False) == [("ppzdds", "chl-19/al-1/t-3"), ("ppzdds", "chl-19/al-1/t-4")]
    # its own point that exists stays its own
    own |= {"chl-19/al-1/t-3", "chl-19/al-1/t-4"}
    assert got(lambda p: path_slug(p) in law) == [
        ("ppzdds", "chl-19/al-1/t-3"),
        ("ppzdds", "chl-19/al-1/t-4"),
    ]


def test_zpfi_in_force_points_about_another_acts_articles_and_a_comma_typo(registry):
    # ЗПФИ ПЗР § 42, т. 4: § 17 amends ЗДКИСДПКИ; the articles its points are "about" are that
    # act's, which ЗПФИ never had
    own = {"pzr/par-17", "pzr/par-17/t-37", "pzr/par-17/t-39", "chl-9", "chl-9/al-2",
           "chl-6", "chl-6/al-2", "chl-6/al-2/t-3"}  # fmt: skip
    ex = lambda p: path_slug(p) in own  # noqa: E731
    text = ("параграф 17, т. 37 относно чл. 264а и т. 39 относно чл. 273б, които влизат в сила "
            "от 1 януари 2020 г.")  # fmt: skip
    rs = extract_refs(text, act="zpfi", src=parse_path("§ 42, т. 4"), registry=registry,
                      exists=ex)  # fmt: skip
    assert not any(r.act == "zpfi" and path_slug(r.path).startswith("chl-") for r in rs)
    # ЗПФИ чл. 9, ал. 2 (ДВ бр. 99/2025): "по чл. 6, ал, 2, т. 3" is чл. 6, ал. 2, т. 3
    text = "които имат право да извършват инвестиционни дейности по чл. 6, ал, 2, т. 3, могат"
    rs = extract_refs(text, act="zpfi", src=parse_path("чл. 9, ал. 2"), registry=registry,
                      exists=ex)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zpfi", "chl-6/al-2/t-3")]
    assert rs[0].quote == "по чл. 6, ал, 2, т. 3"


def test_same_act_closing_a_list_of_articles_and_chapters(registry):
    # ЗКИ чл. 152в, ал. 1 (ДВ бр. 85/2023): "чл. 50" is the PEPP Regulation's article; the list
    # goes on with "глава VII" and closes with "от същия регламент"
    text = ("в нарушение на чл. 6 и 7 от Регламент (ЕС) 2019/1238, или не изпълни изискванията "
            "или задълженията, определени в глави IV и V, чл. 50 и глава VII от същия регламент, "
            "или не изпълни изискванията на глава двадесет и осем „а“ на Кодекса за социално "
            "осигуряване, на нарушителя се налага:")  # fmt: skip
    rs = extract_refs(text, act="zki", src=parse_path("чл. 152в, ал. 1"), registry=registry,
                      exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs if r.path] == [
        (UNRESOLVED, "chl-6"), (UNRESOLVED, "chl-7"), (UNRESOLVED, "chl-50")
    ]  # fmt: skip
    assert rs[2].act_text == "Регламент (ЕС) 2019/1238"
    # the same with an act of the registry cited before, and with a раздел and an annex
    text = "по чл. 5 от Търговския закон и по чл. 7, раздел II и приложение № 2 от същия закон"
    rs = extract_refs(text, act="zki", src=parse_path("чл. 1"), registry=registry,
                      exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs if r.path] == [("tz", "chl-5"), ("tz", "chl-7")]
    # without "същия" the list stays the act's own
    rs = extract_refs("по чл. 50 и глава VII", act="zki", src=parse_path("чл. 1"),
                      registry=registry, exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("zki", "chl-50")]
    rs = extract_refs("по чл. 50 и глава VII от този закон", act="zki", src=parse_path("чл. 1"),
                      registry=registry, exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs if r.path] == [("zki", "chl-50")]


def test_a_bare_paragraph_sign_of_another_act_cited_before(registry):
    # ЗБН, ПЗР § 6, ал. 1: § 46 of another act's ПЗР, then "§ 46, ал. 7" without the act
    text = ("В случаите на § 46 от преходните и заключителните разпоредби на Закона за "
            "изменение и допълнение на Закона за банките (обн., ДВ, бр. 54 от 1999 г.) "
            "постановлението се издава от фонда, освен ако купувачът е платил цената по реда "
            "на § 46, ал. 7.")  # fmt: skip
    own = {"pzr/par-6", "pzr/par-6/al-1", "pzr/par-6/al-2"}

    def got(have):
        refs = extract_refs(text, act="zbn", src=parse_slug("pzr/par-6/al-1"),
                            registry=registry, exists=lambda p: path_slug(p) in have)  # fmt: skip
        return [(r.act, path_slug(r.path)) for r in refs if r.path]

    assert got(own) == [(UNRESOLVED, "pzr/par-46"), (UNRESOLVED, "par-46/al-7")]
    # a § this act has stays its own
    assert got(own | {"pzr/par-46", "pzr/par-46/al-7"})[1] == ("zbn", "pzr/par-46/al-7")


def test_zppck_citations(registry):
    # ЗППЦК, ДР § 1, т. 27: an EU delegated regulation; чл. 115в, ал. 8 and чл. 127а, ал. 1:
    # a part of an EU regulation's annex
    for text in (
        "по чл. 11 от Делегиран регламент (ЕС) 2017/565 на Комисията",
        "по т. 2, буква „а“ от раздел „Б“ на приложението към Регламент (ЕС) № 909/2014",
        "в раздел „А“, точка 3 от Приложението към Регламент (ЕС) № 909/2014",
    ):
        (r,) = refs(text, registry, act="zppck")
        assert r.act == UNRESOLVED, text
    # чл. 221, ал. 1, т. 2: "100т" after "чл. 100п, ал. 2 и 3" is the next lettered article
    got = refs("чл. 100п, ал. 2 и 3, 100т, ал. 1 – 5, 100ф", registry, act="zppck")
    assert [path_slug(r.path) for r in got][-1] == "chl-100f"
    assert "chl-100t/al-1" in {path_slug(r.path) for r in got}
    # чл. 100к, ал. 2, т. 1, б. „а“, подб. „бб“: "съгласно буква „в“ и е разкрил": "е" is a verb
    got = refs("съгласно буква „в“ и е разкрил публично този избор", registry, act="zppck")
    assert [path_slug(r.path) for r in got] == ["b-v"]


def test_a_bare_sec_this_act_has_is_not_the_act_the_sec_before_amends(registry):
    # ЗПКОНПИ (ДВ бр. 7/2018), ПЗР § 67, ал. 1, after § 66 amends ЗППЦК: "наредбите по § 2,
    # ал. 6" are of its own ДР § 2, ал. 6
    units = {"dr/par-2", "dr/par-2/al-6"}
    got = extract_refs("приемат наредбите по § 2, ал. 6 в тримесечен срок", act="self",
                       src=(), registry=registry, exists=lambda p: path_slug(p) in units,
                       sibling=("zppck", None))  # fmt: skip
    assert [r.act for r in got] == ["self"]


def test_zlz_cites_the_labour_code_misprinted(registry):
    # ДВ бр. 72/2015, § 46 (ЗЛЗ чл. 81а): "съгласно чл. 137 от Кодека на труда" — „Кодека“ so
    # printed; the article is КТ's, not a чл. 137 of ЗЛЗ
    (r,) = refs(
        "намалено работно време съгласно чл. 137 от Кодека на труда, могат да полагат труд",
        registry, act="zlz",
    )  # fmt: skip
    assert (r.act, format_path(r.path)) == ("kt", "чл. 137")


def test_a_law_known_by_its_title_only_is_cited_with_the_article(registry):
    # ДВ бр. 51/2026: "Закон за противодействие на корупцията сред лица, заемащи публични
    # длъжности", an automatic act whose census has no inflected name; КТ and 14 other acts
    # cite "по чл. 35 от Закона за противодействие на корупцията сред лица, заемащи публични
    # длъжности", which stayed unresolved at the comma
    from murtvi.refs.registry import Registry, RegistryAct

    act = RegistryAct(
        slug="zpkslzpd", kind="zakon", short="ЗПКСЛЗПД", curation="automatic",
        title="Закон за противодействие на корупцията сред лица, заемащи публични длъжности",
    )  # fmt: skip
    reg = Registry([*registry.acts, act], outside=registry.outside, outside_of=registry.outside_of)
    (r,) = refs(
        "по чл. 35 от Закона за противодействие на корупцията сред лица, заемащи публични "
        "длъжности, се прилага",
        reg, act="kt",
    )  # fmt: skip
    assert (r.act, format_path(r.path)) == ("zpkslzpd", "чл. 35")
    # the title of a registry act that has its forms keeps them
    assert reg.resolve("Закона за задълженията и договорите") == "zzd"


def test_the_regulation_named_before_is_not_the_citing_act(registry):
    # ЗЗО ДР § 1б, т. 2, б. „а“: "… член 2 от Регламент (ЕО) № 883/2004 и които са осигурени лица
    # по смисъла на член 1, буква „в“ от посочения регламент"
    (r,) = refs("които са осигурени лица по смисъла на член 1, буква „в“ от посочения регламент, и",
                registry, act="zzo")  # fmt: skip
    assert r.act != "zzo"


def test_a_point_of_paragraph_1_on_the_supplementary_provisions(registry):
    # ЗООС ПЗР § 19: "съгласно т. 43в, буква „б“ от § 1 на допълнителните разпоредби"
    (r, *_) = refs(
        "съгласно т. 43в, буква „б“ от § 1 на допълнителните разпоредби операторът",
        registry, act="zoos",
    )  # fmt: skip
    assert format_path(r.path) == "§ 1, т. 43в, б. „б“ от ДР"
