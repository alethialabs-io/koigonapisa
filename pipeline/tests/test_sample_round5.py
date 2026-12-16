# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""False findings of precision sample round 5 (docs/SCALE.md, seed 20261220)."""

from __future__ import annotations

from typing import Any

from murtvi.legal.paths import format_path, path_slug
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
