# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""False findings of precision sample round 5 (docs/SCALE.md, seed 20261220)."""

from __future__ import annotations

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
