# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Readings review round 1 found wrong, each in the ДВ's own words."""

from __future__ import annotations

from typing import Any

import pytest

from murtvi.export import build
from murtvi.export.build import (
    _kept_on_purpose,
    _never_meets,
    apply_reads,
    consolidate_sources,
    finish_act,
    load_seed,
    prepare_act,
    read_through_first_para,
)
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import DvIssue, Reference, Unit
from murtvi.refs.registry import Registry
from murtvi.timeline import Source

TITLE = "Закон за примерните препратки"
ZID_TITLE = "Закон за изменение и допълнение на Закона за примерните препратки"
HEAD = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
        "(обн., ДВ, бр. 12 от 2019 г.)"]  # fmt: skip
ENACT = "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“."
TAIL = "Законът е приет от 51-вото Народно събрание на 5 март 2026 г."


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗПП" if sid == "zpp" else "ЗИД на ЗПП",
                  dv=DvIssue(year=int(date[:4]), number=number, date=date),
                  url=f"https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat={number}",
                  sha256="0" * 64, id_mat=number)  # fmt: skip


def versions(c: Any, slug: str) -> list[tuple[str, str | None, str]]:
    return [(v.start, v.stop, v.node.text) for v in c.history.versions[slug]]


def test_a_clause_on_the_amount_of_a_fine_alone_puts_only_the_amount_in_force_early() -> None:
    # ЗИД на КСО, ДВ бр. 27/2026, § 197: "Законът влиза в сила от 1 януари 2027 г., с
    # изключение на … § 170, т. 1, буква „а“ по отношение на промяната на размера на глобата
    # от лева в евро, буква „б“ по отношение на промяната на размера на глобата от лева в
    # евро, … буква „г“ и т. 2 – 8, …, които влизат в сила от деня на обнародването …".
    # § 170, т. 1, б. „а“ gives КСО чл. 351, ал. 1, т. 1 a new list of articles and a fine in
    # euro: only the fine changes on 21.03.2026, the list on 1.01.2027 (review r1).
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Който наруши:",
            "1. чл. 2, се наказва с глоба в размер от 700 до 10 000 лв.;",
            "2. чл. 3, се наказва с глоба в размер от 1500 до 20 000 лв.;",
            "3. чл. 4, се наказва с глоба в размер от 100 до 500 лв.",
            "(2) Втора.",
            "Чл. 2. Две.", "Чл. 3. Три.", "Чл. 4. Четири.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            ENACT]  # fmt: skip
    zid = [*HEAD,
           "§ 1. В чл. 1 се правят следните изменения:",
           "1. В ал. 1:",
           "а) точка 1 се изменя така:",
           "„1. чл. 2 и чл. 4, се наказва с глоба в размер от 350 до 5000 евро;“",
           "б) в т. 2 думите „1500 до 20 000 лв.“ се заменят с „750 до 10 000 евро“;",
           "в) в т. 3 думите „100 до 500 лв.“ се заменят с „50 до 250 евро“.",
           "2. В ал. 2 думата „Втора“ се заменя с „Друга“.",
           "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
           "§ 2. Законът влиза в сила от 1 януари 2027 г., с изключение на § 1, т. 1, буква "
           "„а“ по отношение на промяната на размера на глобата от лева в евро, буква „б“ по "
           "отношение на промяната на размера на глобата от лева в евро, буква „в“ и т. 2, "
           "които влизат в сила от деня на обнародването му в „Държавен вестник“.",
           TAIL]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base),
                            amendments=[(src("zid", 27, "2026-03-17", ZID_TITLE), zid)],
                            )  # fmt: skip
    assert versions(c, "chl-1/al-1/t-1") == [
        ("2019-02-08", "2026-03-17", "чл. 2, се наказва с глоба в размер от 700 до 10 000 лв.;"),
        ("2026-03-17", "2027-01-01", "чл. 2, се наказва с глоба в размер от 350 до 5000 евро;"),
        ("2027-01-01", None, "чл. 2 и чл. 4, се наказва с глоба в размер от 350 до 5000 евро;"),
    ]
    # the words of the amount alone: the whole op is the early part
    assert versions(c, "chl-1/al-1/t-2")[-1][:2] == ("2026-03-17", None)
    # "буква „в“ и т. 2" after the narrowed units: the list goes on, in § 1
    assert versions(c, "chl-1/al-1/t-3")[-1][:2] == ("2026-03-17", None)
    assert versions(c, "chl-1/al-2")[-1] == ("2026-03-17", None, "Друга.")


def test_a_clause_on_part_of_a_unit_that_cannot_be_isolated_waits_for_the_act() -> None:
    # the safe reading: the rest of the point keeps its old text until the main date
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. Който наруши чл. 2, се наказва.",
            "Чл. 2. Две.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            ENACT]  # fmt: skip
    zid = [*HEAD, "§ 1. Член 1 се изменя така:", "„Чл. 1. Който наруши чл. 3, се наказва.“",
           "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
           "§ 2. Законът влиза в сила от 1 януари 2027 г., с изключение на § 1 по отношение на "
           "промяната на размера на глобата от лева в евро, който влиза в сила от деня на "
           "обнародването му в „Държавен вестник“.", TAIL]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base),
                            amendments=[(src("zid", 27, "2026-03-17", ZID_TITLE), zid)],
                            )  # fmt: skip
    assert [v[:2] for v in versions(c, "chl-1")] == [("2019-02-08", "2027-01-01"),
                                                     ("2027-01-01", None)]  # fmt: skip


def test_a_clause_on_sections_of_a_new_chapter() -> None:
    # ЗИД на ЗКПО, ДВ бр. 110/2026, § 56: "Законът влиза в сила от 1 януари 2027 г., с
    # изключение на … § 34 относно глава тридесет и четвърта „м“ и глава тридесет и четвърта
    # „н“, раздели I и II, които влизат в сила от 1 януари 2026 г."; раздел III (чл. 260я40 –
    # 260я55) comes with the act, into its раздел III (review r1)
    base = ["ЗАКОН", "за примерните препратки", "Глава първа", "ОБЩИ", "Чл. 1. Едно.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            ENACT]  # fmt: skip
    zid = [*HEAD,
           "§ 1. Създава се глава втора с чл. 2 – 4:",
           "„Глава втора", "ДРУГИ", "Раздел I", "Първи", "Чл. 2. Две.",
           "Раздел II", "Втори", "Чл. 3. Три.",
           "Раздел III", "Трети", "Заглавие", "Чл. 4. Четири, по чл. 3.“",
           "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
           "§ 2. Законът влиза в сила от 1 януари 2027 г., с изключение на § 1 относно глава "
           "втора, раздели I и II, които влизат в сила от 1 януари 2026 г.", TAIL]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base),
                            amendments=[(src("zid", 110, "2025-12-08", ZID_TITLE), zid)],
                            )  # fmt: skip
    first = {s: c.history.versions[s][0] for s in ("chl-2", "chl-3", "chl-4", "glava-2/razdel-3")}
    assert first["chl-2"].stop == first["chl-3"].stop == "2026-01-01"  # pending, then live
    assert first["glava-2/razdel-3"].start == "2025-12-08"
    live = {s: next(v for v in c.history.versions[s] if v.status == "live") for s in first}
    assert live["chl-2"].start == live["chl-3"].start == "2026-01-01"
    assert live["chl-4"].start == "2027-01-01"
    assert live["chl-4"].node.parent == "glava-2/razdel-3"


def test_a_garbled_line_is_read_as_the_recipe_records_it() -> None:
    # ДВ бр. 59/2022 (ППЗДДС) prints "§ 42.18 към чл.3 се изменя така:" for "Приложение № 18
    # към чл. 95, ал. 3 …" (the new text opens with it); read as written it replaced чл. 3
    lines = ["§ 41. Приложение № 17 към чл. 95, ал. 2 се изменя така:", "…",
             "§ 42.18 към чл.3 се изменя така:", "„Приложение № 18 към чл. 95, ал. 3"]  # fmt: skip
    spec = {"idMat": 175010, "reads": [{"line": "§ 42.18 към чл.3 се изменя така:",
                                        "as": "§ 42. Приложение № 18 към чл. 95, ал. 3 се "
                                              "изменя така:"}]}  # fmt: skip
    assert apply_reads(lines, spec)[2] == "§ 42. Приложение № 18 към чл. 95, ал. 3 се изменя така:"
    with pytest.raises(ValueError):
        apply_reads(lines[:2], spec)  # a read that no longer matches is an error


def test_a_line_of_a_pdf_cut_is_read_as_the_recipe_records_it() -> None:
    # ДВ бр. 36/2000 (ЗИД на ЗЛЗ, § 1): the cut joins "медико-" / "социални" at a line break
    # into "медикосоциални"; ДВ бр. 24/2019 quotes the words with the hyphen
    class _F:
        sha256 = "ebebcb3c8336b79dd7247579b0782ebf91f3d39f56348bc554b6e646114bb269"

    class _Fetcher:
        def get(self, url: str) -> _F:
            return _F()

    cut = {
        "text": "dvpdf/zid-zlz-2000-36.txt",
        "textSha256": "f98d2a94be4f4f0d8ac9fbdfa3105bf1fcec9c4b4fdc38936daa0f352d036281",
    }
    line = next(x for x in build.load_pdf_lines(cut) if "медикосоциални" in x)
    spec: dict[str, Any] = {
        "short": "ЗИД на ЗЛЗ",
        "pdf": {"idFileAtt": 151066, "sha256": _F.sha256, "year": 2000, "number": 36,
                "date": "2000-05-02", "text": "dvpdf/zid-zlz-2000-36.txt",
                "textSha256": "f98d2a94be4f4f0d8ac9fbdfa3105bf1fcec9c4b4fdc38936daa0f352d036281"},
        "reads": [{"line": line, "as": line.replace("медикосоциални", "медико-социални")}],
    }  # fmt: skip
    _, lines = build._load_pdf(_Fetcher(), spec, "ЗИД на ЗЛЗ", None)  # type: ignore[arg-type]
    assert any("домовете за медико-социални грижи" in x for x in lines)
    assert not any("медикосоциални" in x for x in lines)


def test_ppzdds_art_3_stays_live_after_the_annexes_of_2022() -> None:
    # the recorded reads of ДВ бр. 59/2022 (C-2026-023): § 42 – 44 are annex steps
    recipe = build.load_recipes()["ppzdds"]
    spec = next(a for a in recipe.amendments if a.get("idMat") == 175010)
    got = {r["line"]: r["as"] for r in spec["reads"]}
    assert got["§ 42.18 към чл.3 се изменя така:"].startswith("§ 42. Приложение № 18 ")
    assert got["§ 44.30 към чл.4 се изменя така:"].startswith("§ 44. Приложение № 30 ")


def ref(src_slug: str, tgt_act: str, tgt_slug: str, *, src_act: str = "zpp",
        live: dict[str, str] | None = None) -> Reference:  # fmt: skip
    return Reference.model_validate({
        "id": "r", "kind": "explicit", "quote": "q", "live": live or {"from": "2016-04-15"},
        "src": {"act": src_act, "path": [s.model_dump() for s in parse_slug(src_slug)],
                "label": src_slug, "slug": src_slug},
        "tgt": {"act": tgt_act, "path": [s.model_dump() for s in parse_slug(tgt_slug)],
                "label": tgt_slug, "slug": tgt_slug},
    })  # fmt: skip


def unit(slug: str, vs: list[tuple[str, str | None, str, str, Any]]) -> Unit:
    return Unit.model_validate({
        "slug": slug, "path": [s.model_dump() for s in parse_slug(slug)], "label": slug,
        "versions": [{"span": {"from": a, "to": b}, "status": st,
                      "cause": {"type": ty, **({"dv": dv} if dv else {})}}
                     for a, b, st, ty, dv in vs],
    })  # fmt: skip


def test_a_citation_that_ends_before_its_target_starts_is_no_finding() -> None:
    # КСО чл. 193, ал. 11 („чл. 177 – 178“), repealed from 1.01.2027, holds чл. 177б and 177в,
    # created by ДВ бр. 27/2026 in force from 1.01.2027 (review r1)
    tgt = unit("chl-177b", [("2026-03-17", "2027-01-01", "pending", "inserted", None),
                            ("2027-01-01", None, "live", "inserted", None)])  # fmt: skip
    r = ref("chl-193/al-11", "kso", "chl-177b", live={"from": "2025-07-08", "to": "2027-01-01"})
    assert _never_meets(r, tgt)
    later = ref("chl-193/al-11", "kso", "chl-177b",
                live={"from": "2025-07-08", "to": "2027-02-01"})  # fmt: skip
    assert not _never_meets(later, tgt)


def test_a_transitional_provision_enacted_after_its_target_was_voided() -> None:
    # КСО ПЗР § 4б (Нов – ДВ, бр. 60 от 2011 г.) settles what follows from § 4а, voided by КС
    # Решение № 7/2011 (ДВ, бр. 45 от 2011 г.): "… прекратени на основание § 4а, ал. 9 …"
    voided = {"year": 2011, "number": 45, "date": "2011-06-14"}
    a = unit("pzr/par-4a/al-9", [("2025-07-08", None, "voided", "ks-voided", voided)])
    r = ref("pzr/par-4b/al-1", "kso", "pzr/par-4a/al-9", src_act="kso")
    kw: dict[str, Any] = {"broken": "2025-07-08", "as_of": "2026-12-14", "tgt_unit": a,
                          "tgt_v": a.versions[0], "src_unit": None, "units": [a],
                          "cut": "2011-06-14"}  # fmt: skip
    assert _kept_on_purpose("ks-voided", r, enacted="2011-08-05", **kw)
    assert not _kept_on_purpose("ks-voided", r, enacted="2011-06-01", **kw)
    # outside a transitional zone the rule does not apply
    body = ref("chl-10", "kso", "pzr/par-4a/al-9", src_act="kso")
    assert not _kept_on_purpose("ks-voided", body, enacted="2011-08-05", **kw)


def test_a_point_cited_before_its_article_gained_paragraphs(registry: Registry) -> None:
    # КСО чл. 287, ал. 2: „чл. 325, т. 1“ КТ, whose text ДВ бр. 7/2012 made ал. 1 („Досегашният
    # текст става ал. 1“); ТЗ чл. 674, ал. 2: „чл. 677, т. 8“, only ал. 1 has a т. 8
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. Прекратява се:", "1. по взаимно съгласие;", "2. с предизвестие.",
            "Чл. 2. Прилага се чл. 1, т. 2 и чл. 3, т. 4.",
            "Чл. 3. (1) Първа:", "1. а;", "2. б;", "3. в;", "4. г.", "(2) Втора:", "1. д.",
            "Чл. 4. Прилага се чл. 3, т. 1.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            ENACT]  # fmt: skip
    zid = [*HEAD, "§ 1. В чл. 1 се правят следните изменения:",
           "1. Досегашният текст става ал. 1.", "2. Създава се ал. 2:", "„(2) Нова.“",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2012 г.",
           TAIL]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2009-02-08"), base),
                            amendments=[(src("zid", 7, "2012-01-24", ZID_TITLE), zid)],
                            )  # fmt: skip
    p = prepare_act(c, registry, "2026-12-14")
    read_through_first_para([p])
    got = {path_slug(tuple(r.src.path)): r.tgt.slug for r in p.refs if r.tgt.path}
    assert "chl-1/al-1/t-2" in {r.tgt.slug for r in p.refs}  # text moved to ал. 1
    assert "chl-3/al-1/t-4" in {r.tgt.slug for r in p.refs}  # the one алинея with т. 4
    # т. 1 under two алинеи: which one is not known, the citation and its finding stay
    assert got["chl-4"] == "chl-3/t-1"
    act = finish_act(p, "2026-12-14")
    assert [(f.tgt.slug, f.kind) for f in act.findings] == [("chl-3/t-1", "dangling")]


def test_a_unit_a_ks_ruling_voided_before_the_seed(monkeypatch: pytest.MonkeyPatch,
                                                   registry: Registry) -> None:  # fmt: skip
    # ЗСВ ПЗР § 31 (ДВ бр. 18/2024) cites "чл. 130б, ал. 2, т. 2 и ал. 3, т. 2 от
    # Конституцията": § 17 of the ЗИД of ДВ бр. 106/2023 ("Член 130б се изменя така: …
    # (3) Висшият прокурорски съвет: … 2. прави предложение …"); КС Решение № 13/2024 (ДВ бр.
    # 66/2024) voided it; the seed prints the old чл. 130б (review r1)
    spec = build.load_recipes()["konstitutsiya"].seed
    assert spec is not None
    _, doc = load_seed({**spec, "slug": "konstitutsiya"}, "konstitutsiya")
    zid = ["ЗАКОН", "за изменение и допълнение на Конституцията на Република България",
           "§ 17. Член 130б се изменя така:",
           "„Чл. 130б. (1) Висшият съдебен съвет и Висшият прокурорски съвет осъществяват "
           "правомощията си самостоятелно и чрез Общо събрание.",
           "(2) Висшият съдебен съвет:", "1. назначава … съдиите;",
           "2. прави предложение до президента на републиката …;",
           "(3) Висшият прокурорски съвет:", "1. назначава … прокурорите;",
           "2. прави предложение до президента на републиката за назначаване и освобождаване "
           "на главния прокурор.“"]  # fmt: skip

    def load(_f: Any, s: dict[str, Any], short: str, _slug: Any) -> tuple[Source, list[str]]:
        if s["idMat"] == 202060:
            return src("zid-krb", 106, "2023-12-22", "Закон за изменение и допълнение на "
                       "Конституцията на Република България"), zid  # fmt: skip
        return src("ks", 66, "2024-08-06", "Решение № 13 от 26 юли 2024 г."), []

    monkeypatch.setattr(build, "_load_lines", load)
    got = build.voided_before(None, spec, registry.get("konstitutsiya"), doc)  # type: ignore[arg-type]
    assert {"chl-130b/al-3/t-2", "chl-130b/al-2/t-2"} <= set(got)
    assert "chl-130b/al-1" not in got  # the seed has it
    ruling, _ = got["chl-130b/al-3/t-2"]
    assert ruling.ks and ruling.dv.number == 66


def test_a_line_is_read_as_several() -> None:
    # ДВ бр. 62/2006, § 15, т. 4 (ЗВО): "4. Създава се раздел I „Признаване …“." names the new
    # раздел inline; read as the instruction and the heading it creates
    lines = ["3. Наименованието на глава дванадесета се изменя така: „…“.",
             "4. Създава се раздел I „Признаване в държава членка“.",
             "5. Член 1 се отменя."]  # fmt: skip
    spec = {"idMat": 2290, "reads": [{"line": lines[1], "as": [
        "4. В глава дванадесета се създава раздел I:", "„Раздел I",
        "Признаване в държава членка“."]}]}  # fmt: skip
    out = apply_reads(lines, spec)
    assert out == [lines[0], "4. В глава дванадесета се създава раздел I:", "„Раздел I",
                   "Признаване в държава членка“.", lines[2]]  # fmt: skip
