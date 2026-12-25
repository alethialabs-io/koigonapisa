# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The census facts (data/bulk/census-facts.yaml): a renamed law is one act under its title
today, its former titles kept with the ДВ act that renamed each; misprinted promulgations,
repeals the index cannot see, an act that is not a law; and partial acts, built for laws
promulgated before 1989 and judged by nothing."""

from __future__ import annotations

import re
from typing import Any

from murtvi.bulk import census, dryrun, recipes, scan
from murtvi.certify import semantics as sem


def _rec(id_mat: int, date: str, number: int, kind: str, *, title: str,
         lines: list[str]) -> dict[str, Any]:  # fmt: skip
    return {
        "id_mat": id_mat, "id_obj": id_mat // 10, "number": number, "year": int(date[:4]),
        "date": date, "issuer": "Народно събрание", "title": title, "kind": kind,
        "mentions": [vars(m) for m in scan.mentions(lines)], "dispositive": [],
        "sha256": f"{id_mat:064x}",
    }  # fmt: skip


OLD, NEW = "Закона за търговския регистър", "Закона за търговския регистър и на ЮЛНЦ"
RENAMED_BY = {
    "number": 74, "year": 2016, "date": "2016-09-20", "idMat": 107550,
    "act": "Закон за изменение и допълнение на Закона за юридическите лица с нестопанска цел",
    "provision": "§ 27, т. 1",
    "text": "Наименованието на закона се изменя така: „Закон за търговския регистър и на ЮЛНЦ“.",
}  # fmt: skip
FACTS: dict[str, Any] = {
    "renames": [{
        "promulgated": {"number": 34, "year": 2006},
        "title": "Закон за търговския регистър и на ЮЛНЦ",
        "former": [{"title": "Закон за търговския регистър", "renamedBy": RENAMED_BY}],
    }],
}  # fmt: skip


def _renamed() -> list[dict[str, Any]]:
    return [
        _rec(10, "2006-04-25", 34, "base", title="Закон за търговския регистър",
             lines=["ЗАКОН за търговския регистър"]),
        _rec(20, "2012-03-27", 25, "zid", title=f"Закон за изменение на {OLD}",
             lines=["ЗАКОН", f"за изменение на {OLD}", "(обн., ДВ, бр. 34 от 2006 г.)",
                    "§ 1. В чл. 5 думата „и“ се заличава."]),
        _rec(30, "2016-09-20", 74, "base", title="Закон за юридическите лица",
             lines=[f"§ 27. В {OLD} (обн., ДВ, бр. 34 от 2006 г.; изм., бр. 25 от 2012 г.) се "
                    "правят следните изменения:",
                    "1. Наименованието на закона се изменя така: „Закон за търговския регистър "
                    "и на ЮЛНЦ“."]),
        _rec(40, "2019-05-10", 38, "zid", title=f"Закон за изменение на {NEW}",
             lines=["ЗАКОН", f"за изменение на {NEW}",
                    "(обн., ДВ, бр. 34 от 2006 г.; изм., бр. 25 от 2012 г. и бр. 74 от 2016 г.)",
                    "§ 1. Член 7 се отменя."]),
        _rec(50, "2024-04-19", 35, "zid", title=f"Закон за изменение на {NEW}",
             lines=["ЗАКОН", f"за изменение на {NEW}",
                    "(обн., ДВ, бр. 34 от 2006 г.; изм., бр. 25 от 2012 г., бр. 74 от 2016 г. "
                    "и бр. 38 от 2019 г.)", "§ 1. Член 8 се отменя."]),
    ]  # fmt: skip


def test_a_renamed_law_is_one_act_under_its_title_today() -> None:
    """ЗТР was published under its former title, and the census held a second, unbuilt law of
    the later one (no base material: ДВ promulgated the law under the former)."""
    recs = _renamed()
    before, _ = census.in_force(census.build(recs, facts={}), html_from="2005-01-01")
    assert len(before) == 3  # ЗТР, ЗТР и на ЮЛНЦ, and the law of бр. 74/2016
    acts = census.build(recs, facts=FACTS)
    keep, left = census.in_force(acts, html_from="2005-01-01")
    law = next(a for a in keep if a.base["number"] == 34)
    assert len(keep) == 2
    assert law.title == "Закон за търговския регистър и на ЮЛНЦ"
    assert law.id == "2006-34:закон за търговския регистър и на юлнц"
    assert law.base["idMat"] == 10  # the material ДВ promulgated under the former title
    assert law.former == [{"title": "Закон за търговския регистър", "renamedBy": RENAMED_BY}]
    assert OLD in law.names and "renamed from „Закон за търговския регистър“ by ДВ бр. " \
        "74/2016 (idMat 107550), § 27, т. 1" in law.evidence  # fmt: skip
    # the act of the former title is the law itself (it holds the base): nothing left out
    assert [x for x in left if x["id"].startswith("2006-34")] == []
    a = next(x for x in acts if x.id == law.id)
    g = recipes.generate(a, {r["id_mat"]: r for r in recs}, [], through="2026-12-15")
    assert g.base == {"idMat": 10, "idObj": 1, "parliament": None}
    assert [e["idMat"] for e in g.amendments] == [20, 30, 40, 50]


def test_the_promulgated_material_stays_with_the_act_of_its_later_title() -> None:
    """ДВ бр. 27/2005 promulgated the „Закон за защита срещу домашното насилие“; the act of
    its later title, seen more often, absorbed it as another spelling and lost its base
    material, so the law was never built (ЗЗДН, ЗЗДискр, ЗПИПАОИ, ЗПИИАКОРНФС)."""
    old, new = "Закона за защита срещу домашното насилие", "Закона за защита от домашното насилие"
    recs = [
        _rec(15109, "2005-03-29", 27, "base", title="Закон за военноинвалидите",
             lines=["ЗАКОН за военноинвалидите"]),
        _rec(15125, "2005-03-29", 27, "base", title="Закон за защита срещу домашното насилие",
             lines=["ЗАКОН за защита срещу домашното насилие"]),
        *(_rec(20 + k, f"201{k}-01-10", 5 + k, "zid", title=f"Закон за изменение на {old}",
               lines=["ЗАКОН", f"за изменение на {old}", "(обн., ДВ, бр. 27 от 2005 г.)",
                      "§ 1. Член 3 се отменя."]) for k in range(1)),
        *(_rec(30 + k, f"202{k}-01-10", 5 + k, "zid", title=f"Закон за изменение на {new}",
               lines=["ЗАКОН", f"за изменение на {new}", "(обн., ДВ, бр. 27 от 2005 г.)",
                      "§ 1. Член 4 се отменя."]) for k in range(3)),
        *(_rec(40 + k, f"200{6 + k}-01-10", 9 + k, "zid", title="Закон за изменение на ЗВ",
               lines=["ЗАКОН", "за изменение на Закона за военноинвалидите",
                      "(обн., ДВ, бр. 27 от 2005 г.)", "§ 1. Член 4 се отменя."])
          for k in range(3)),
    ]  # fmt: skip
    keep, _ = census.in_force(census.build(recs, facts={}), html_from="2005-01-01")
    zzdn = next(a for a in keep if "домашното" in a.title)
    assert zzdn.base["idMat"] == 15125


def test_a_former_title_without_the_base_is_left_out_with_its_renaming_act() -> None:
    recs = [r for r in _renamed() if r["id_mat"] != 10]  # promulgated before the index
    keep, left = census.in_force(census.build(recs, facts=FACTS), html_from="2005-01-01")
    assert [a.id for a in keep if a.base["number"] == 34] == [
        "2006-34:закон за търговския регистър и на юлнц"
    ]
    reason = next(x["reason"] for x in left if x["id"] == "2006-34:закон за търговския регистър")
    assert reason == (
        "renamed: a former title of 2006-34:закон за търговския регистър и на юлнц, "
        "renamed by ДВ бр. 74/2016 (idMat 107550), § 27, т. 1"
    )


def test_misprint_repeal_promulgation_and_not_a_law() -> None:
    recs = [
        _rec(10, "2012-03-27", 25, "base", title="Закон за горите",
             lines=["§ 9. В чл. 5 от Закона за собствеността и ползуването на земеделските "
                    "земи (обн., ДВ, бр. 17 от 1991 г.; изм., бр. 60 от 1991 г.) думата „и“ се "
                    "заличава.",
                    "§ 10. В чл. 6 от Закона за собствеността и ползването на земеделските земи "
                    "(обн., ДВ, бр. 34 от 1991 г.; изм., бр. 60 от 1991 г.) думата „и“ се "
                    "заличава.",
                    "§ 11. В чл. 2 от Закона за защита на потребителите и правилата за търговия "
                    "(обн., ДВ, бр. 30 от 1999 г.) думата „и“ се заличава.",
                    "§ 12. В чл. 14д се правят по чл. 55 от Закона за МВР и по Указ № 904 за "
                    "борба с хулиганството (обн., ДВ, бр. 102 от 1963 г.; изм., бр. 36 от "
                    "1979 г.) изменения.",
                    "§ 13. В чл. 3 от Закона за информация относно кредити (ДВ, бр. 95 от "
                    "1997 г.) думата „и“ се заличава."]),
    ]  # fmt: skip
    facts = {
        "misprints": [{"title": "Закон за собствеността и ползването на земеделските земи",
                       "printed": {"number": 34, "year": 1991},
                       "promulgated": {"number": 17, "year": 1991}}],
        "repealed": [{"title": "Закон за защита на потребителите и правилата за търговия",
                      "repealedBy": {"number": 99, "year": 2005, "date": "2005-12-09",
                                     "idMat": 1115, "provision": "§ 14"}}],
        "notLaws": [{"title": "Закон за МВР и по Указ № 904 за борба с хулиганството",
                     "promulgated": {"number": 102, "year": 1963}, "what": "Указ № 904"}],
        "promulgations": [{"title": "Закон за информация относно кредити",
                           "promulgated": {"number": 95, "year": 1997}}],
    }  # fmt: skip
    keep, left = census.in_force(census.build(recs, facts=facts), html_from="2005-01-01")
    ids = {a.id for a in keep}
    assert "1991-34:закон за собствеността и ползването на земеделските земи" not in ids
    assert "1997-95:закон за информация относно кредити" in ids
    reasons = {x["id"]: x["reason"] for x in left}
    assert reasons["1991-34:закон за собствеността и ползването на земеделските земи"] == (
        "misprint: a note's promulgation of "
        "1991-17:закон за собствеността и ползуването на земеделските земи"
    )
    assert (
        reasons["1999-30:закон за защита на потребителите и правилата за търговия"]
        == "repealed: 2005-12-09 ДВ бр. 99/2005 (idMat 1115), § 14 (census facts)"
    )
    assert (
        reasons["1963-102:закон за мвр и по указ № 904 за борба с хулиганството"]
        == "not a law: Указ № 904"
    )


def test_a_note_printed_with_another_laws_history_lists_none_of_its_issues() -> None:
    """ДОПК (ДВ бр. 105/2005), ПЗР § 13 prints the ЗДДС's history after the ЗМДТ's name: with
    the fact's `noteOf`, the act of the misprinted promulgation is merged into the ЗМДТ, but
    the ЗДДС's issues are not the ЗМДТ's amendments."""
    zmdt = "Закона за местните данъци и такси"
    recs = [
        _rec(10, "2004-01-23", 6, "zid", title=f"Закон за изменение на {zmdt}",
             lines=["ЗАКОН", f"за изменение на {zmdt}",
                    "(обн., ДВ, бр. 117 от 1997 г.; изм., бр. 71, 83, 105 и 153 от 1998 г., "
                    "бр. 103 от 1999 г.)",
                    "§ 1. В чл. 5 думата „и“ се заличава."]),
        _rec(20, "2005-12-29", 105, "base", title="Данъчно-осигурителен процесуален кодекс",
             lines=[f"§ 13. В {zmdt} (обн., ДВ, бр. 153 от 1998 г.; попр., бр. 1 от 1999 г.; "
                    "изм., бр. 44, 62, 64, 103 и 111 от 1999 г., бр. 63 и 78 от 2000 г.) се "
                    "правят следните изменения:",
                    "1. В чл. 4 думата „и“ се заличава."]),
    ]  # fmt: skip
    fact = {"title": "Закон за местните данъци и такси",
            "printed": {"number": 153, "year": 1998},
            "promulgated": {"number": 117, "year": 1997}}  # fmt: skip
    for extra, issues in (
        ({}, {(1, 1999), (44, 1999), (62, 1999), (111, 1999), (78, 2000)}),
        ({"noteOf": "Закон за данък върху добавената стойност"}, set()),
    ):
        acts = census.build(recs, facts={"misprints": [{**fact, **extra}]})
        a = next(x for x in acts if x.id == "1997-117:закон за местните данъци и такси")
        assert {(71, 1998), (153, 1998), (103, 1999)} <= a.note_issues
        assert issues <= a.note_issues
        if not issues:
            assert not a.note_issues & {(1, 1999), (44, 1999), (62, 1999), (78, 2000)}
        left = next(x for x in acts if x.id == "1998-153:закон за местните данъци и такси")
        assert left.misprint_of == a.id


def test_the_committed_facts_carry_their_evidence() -> None:
    facts = census.load_facts()
    renames = facts["renames"]
    assert len(renames) == 20
    for f in renames:
        for x in f["former"]:
            by = x["renamedBy"]
            assert {"number", "year", "date", "act", "provision", "text"} <= set(by)
            assert re.search(r"(?i)(?:наименованието|заглавието) на закона", by["text"]), by
            assert by["year"] >= 2003 or by.get("idMat") is None
            assert x["title"] != f["title"]
    titles = [f["title"] for f in renames]
    assert len(set(titles)) == len(titles)
    assert facts["repealed"][0]["repealedBy"]["idMat"] == 1115


def _in_force(year: int, id_mat: int | None, amended: bool = True) -> census.InForce:
    return census.InForce(
        id=f"{year}-1:закон за x", title="Закон за x", short="ЗX", kind="zakon",
        base={"year": year, "number": 1, "idMat": id_mat, "idObj": None, "date": None,
              "html": False},
        names=[], first_seen="2005", last_seen="2026", amended=amended, evidence="",
        status="in-force",
    )  # fmt: skip


def test_a_law_before_1989_is_a_partial_act() -> None:
    chosen, passed = dryrun.pick_all(
        [_in_force(1949, None), _in_force(1995, None), _in_force(2010, 5)],
        curated_keys=set(), exclude=set(),
    )  # fmt: skip
    assert [a.base["year"] for a in chosen] == [2010, 1949]
    assert [p["id"] for p in passed] == ["1995-1:закон за x"]
    assert dryrun.is_partial(chosen[1]) and not dryrun.is_partial(chosen[0])
    g = recipes.Generated(act="x", base=None, amendments=[
        {"idMat": 700, "idObj": 70, "number": 30, "year": 2006, "date": "2006-04-11"},
        {"idMat": 600, "idObj": 60, "number": 105, "year": 2005, "date": "2005-12-29"},
    ])  # fmt: skip
    base = dryrun.unknown_base(g, {600: {"sha256": "ab" * 32}})
    assert base == {"unknown": {
        "from": {"year": 2005, "number": 105, "date": "2005-12-29", "idObj": 60},
        "url": "https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=600",
        "sha256": "ab" * 32, "inForce": "2005-12-29"}}  # fmt: skip


def test_nothing_that_cites_a_partial_act_is_checked() -> None:
    c = sem.Corpus(
        acts=(sem.ActRec("zn", sem.Span(0, None), "inForce"),),
        records=(sem.Rec(("zn", (("chl", "5"),)), sem.Span(10, None), "live", 1),),  # type: ignore[arg-type]
        partial=frozenset({"zn"}),
    )
    live = sem.Span(100, None)
    assert sem.checkable(c, "zn", live, ("zn", (("chl", "5"),))) == sem.Span(100, 100)  # type: ignore[arg-type]
    assert sem.checkable(c, "zn", live, ("zn", (("chl", "6"),))) == sem.Span(100, 100)  # type: ignore[arg-type]
    full = sem.Corpus(acts=c.acts, records=c.records)
    assert sem.checkable(full, "zn", live, ("zn", (("chl", "5"),))) == live  # type: ignore[arg-type]


def test_a_law_last_amended_before_the_index_is_in_force() -> None:
    """ЗЛС (ДВ бр. 182/1949), last amended by бр. 120/2002, is named in the index only by a
    КС decision; a law repealed before it („отм., Изв., бр. 89 от 1958 г.“) stays out, and so
    does a citation that names no history."""
    recs = [
        _rec(10, "2014-07-25", 61, "base", title="Закон за горите",
             lines=["§ 1. По чл. 5 от Закона за лицата и семейството (обн., ДВ, бр. 182 от "
                    "1949 г.; посл. изм. и доп., ДВ, бр. 120 от 2002 г.) се прилага.",
                    "§ 2. По чл. 5 от Закона за стопанисване и ползуване на горите (обн., ДВ, бр. "
                    "71 от 1948 г.; изм., бр. 270 от 1950 г.; отм., Изв., бр. 89 от 1958 г.) се "
                    "прилага.",
                    "§ 3. По чл. 6 от Закона за пчеларството (обн., ДВ, бр. 33 от 1993 г.) се "
                    "прилага."]),
    ]  # fmt: skip
    keep, left = census.in_force(census.build(recs, facts={}), html_from="2003-01-28")
    assert {a.id for a in keep} == {
        "1949-182:закон за лицата и семейството",
        "2014-61:закон за горите",
    }
    reasons = {x["id"]: x["reason"] for x in left}
    assert reasons["1948-71:закон за стопанисване и ползуване на горите"].startswith("repealed")
    assert reasons["1993-33:закон за пчеларството"].startswith("only cited")


def test_the_committed_seeds_read_and_match_their_pins() -> None:
    """ЗН and ЗОДОВ from mjs.bg, ЗГВ from caa.bg (data/bulk/seeds.yaml): each text is what
    its sha256 says, and its history line ends at the issue the entry names."""
    import yaml

    from murtvi.config import repo_root
    from murtvi.parse.seed import read_seed, sha256_text

    data = repo_root() / "data"
    seeds = yaml.safe_load((data / "bulk" / "seeds.yaml").read_text("utf-8"))
    assert set(seeds) == {
        "1949-22:закон за наследството",
        "1988-60:закон за отговорността на държавата и общините за вреди",
        "1972-94:закон за гражданското въздухоплаване",
        "1949-182:закон за лицата и семейството",
    }
    for spec in seeds.values():
        text = (data / spec["text"]).read_text("utf-8")
        assert sha256_text(text) == spec["textSha256"]
        doc = read_seed(text, type_word="ЗАКОН", layout=spec.get("layout"))
        assert (doc.last.year, doc.last.number) == (spec["through"]["year"],
                                                    spec["through"]["number"])  # fmt: skip
        assert doc.lines and spec["publisher"] and spec["sha256"]
    chosen, _ = dryrun.pick_all([_in_force(1949, None, amended=False)], curated_keys=set(),
                                exclude=set(), seeds={"1949-1:закон за x": {}})  # fmt: skip
    assert [a.id for a in chosen] == ["1949-1:закон за x"]


def test_a_word_pdf_with_indented_paragraphs() -> None:
    from murtvi.parse.seed import indented_pdf_layout_text

    layout = "\n".join([
        "ЗАКОН за гражданското въздухоплаване",
        "Обн. - ДВ, бр. 94 от 01.12.1972 г.; изм. и доп., бр. 30 от 13.04.1990 г.",
        "                    Глава трета.",
        "  ПЕРСОНАЛ И ЕКИПАЖ (Загл. изм. - ДВ, бр. 85 от 1998 г., В",
        "                СИЛА ОТ 01.01.1999 Г.)",
        "     Чл. 2а. (Нов - ДВ, бр. 85 от 1998 г.) (1) (Изм. - ДВ, бр. 37 от",
        "",
        "2006 г.) Организацията и контролът",
        "се осъществяват.",
        "[Бел.ред. - бележка]",
        "     (2) Министърът.",
    ])  # fmt: skip
    assert indented_pdf_layout_text(layout).splitlines() == [
        "ЗАКОН за гражданското въздухоплаване",
        "Обн. - ДВ, бр. 94 от 01.12.1972 г.; изм. и доп., бр. 30 от 13.04.1990 г.",
        "Глава трета. ПЕРСОНАЛ И ЕКИПАЖ (Загл. изм. - ДВ, бр. 85 от 1998 г., В СИЛА ОТ "
        "01.01.1999 Г.)",
        "Чл. 2а. (Нов - ДВ, бр. 85 от 1998 г.) (1) (Изм. - ДВ, бр. 37 от 2006 г.) Организацията "
        "и контролът се осъществяват.",
        "(2) Министърът.",
    ]


def test_former_slugs_redirect_to_the_act_now() -> None:
    """ЗТР was published as `ztr`; renamed, it is `ztrryulnts`, and the index maps the one to
    the other unless the old slug is live or claimed twice."""
    from murtvi.export.build import former_slugs
    from murtvi.refs.registry import Registry, RegistryAct

    assert dryrun.plain_slug("ЗТР") == "ztr"
    assert dryrun._former_entry(
        {"title": "Закон за търговския регистър", "renamedBy": RENAMED_BY}
    ) == {"title": "Закон за търговския регистър",
          "note": "renamed by ДВ бр. 74/2016, idMat=107550, § 27, т. 1", "slug": "ztr"}  # fmt: skip
    reg = Registry([
        RegistryAct(slug="ztrryulnts", kind="zakon", title="T", short="ЗТРРЮЛНЦ",
                    former_slugs=("ztr",)),
        RegistryAct(slug="za", kind="zakon", title="A", short="ЗА", former_slugs=("zmta",)),
        RegistryAct(slug="zb", kind="zakon", title="B", short="ЗБ", former_slugs=("zmta", "za")),
    ])  # fmt: skip
    assert former_slugs(reg, {"ztrryulnts", "za", "zb"}) == {"ztr": "ztrryulnts"}


def test_a_point_cited_without_an_ambiguous_alineya_is_a_signal() -> None:
    """ЗГВ чл. 148, ал. 1: „по чл. 143, т. 17 – 19“; чл. 143, ал. 1 and ал. 3 both have
    т. 17, so which is meant is not settled: never „Вероятно“ (sample of run 50336235107)."""
    from types import SimpleNamespace

    from murtvi.export import build
    from murtvi.legal.paths import parse_slug, path_slug

    def ref(slug: str) -> Any:
        path = parse_slug(slug)
        return SimpleNamespace(tgt=SimpleNamespace(path=list(path), slug=path_slug(path)))

    units: dict[str, Any] = {s: object() for s in (
        "chl-143", "chl-143/al-1", "chl-143/al-1/t-17", "chl-143/al-3", "chl-143/al-3/t-17",
        "chl-144", "chl-144/al-1", "chl-144/al-1/t-2",
    )}  # fmt: skip
    assert build._ambiguous_para(ref("chl-143/t-17"), units)  # type: ignore[arg-type]
    assert not build._ambiguous_para(ref("chl-144/t-2"), units)  # type: ignore[arg-type]
    assert not build._ambiguous_para(ref("chl-143/al-1/t-17"), units)  # type: ignore[arg-type]
    assert build.tier(None, ["ambiguous-para"]) == "signal"  # type: ignore[arg-type]
    assert build.tier(None, ["verbatim"]) == "probable"  # type: ignore[arg-type]
