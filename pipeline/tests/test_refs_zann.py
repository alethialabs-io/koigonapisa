# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Reference readings the ЗАНН (#6) needed: each was a false "dangling" finding."""

from __future__ import annotations

from murtvi.legal.paths import parse_slug, path_slug
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import Registry

#: units of ЗАНН that exist in the reconstruction (enough for these cases)
ZANN = {"chl-47", "chl-47/al-1", "chl-47/al-1/b-a", "chl-47/al-1/b-b", "chl-47/al-2", "chl-31",
        "chl-32", "dr/par-2", "dr/par-3"}  # fmt: skip


def _exists(path: object) -> bool:
    return path_slug(path) in ZANN  # type: ignore[arg-type]


def _refs(text: str, src: str, registry: Registry) -> list[tuple[str, str]]:
    out = extract_refs(text, act="zann", src=parse_slug(src), registry=registry, exists=_exists)
    return [(r.act, path_slug(r.path)) for r in out]


def test_letter_of_an_earlier_paragraph(registry: Registry) -> None:
    # чл. 47, ал. 2: "буква „а“" is ал. 1, б. „а“; ал. 2 has no letters
    got = _refs("Ръководителите по буква „а“ могат да възлагат правата си", "chl-47/al-2", registry)
    assert got == [("zann", "chl-47/al-1/b-a")]


def test_a_redirect_rule_for_other_acts_cites_only_its_new_target(registry: Registry) -> None:
    # § 2 ДР (1969): a rule addressed to other acts. The units it redirects from (чл. 207 of
    # the old НК, чл. 271 of the НК then in force) are what those acts cite, not references
    # of ЗАНН; чл. 31 and 32 of this law, which it redirects to, are (review r1)
    text = (
        "Препращането във всички нормативни актове към чл. 207, ал. 1 и чл. 207, ал. 3 от "
        "отменения Наказателен кодекс, съответно към чл. 271, ал. 1 и чл. 271, ал. 3 от "
        "действуващия Наказателен кодекс, се заменя с препращане към чл. 31, съответно чл. 32 "
        "от този закон."
    )
    assert _refs(text, "dr/par-2", registry) == [("zann", "chl-31"), ("zann", "chl-32")]
    # "препратките към чл. 5 се считат за препратки към чл. 6": the same shape
    got = _refs("Препратките в други закони към чл. 47 се считат за препратки към чл. 31.",
                "dr/par-3", registry)  # fmt: skip
    assert got == [("zann", "chl-31")]


def test_act_named_after_current(registry: Registry) -> None:
    # "отменения" is the old code (not ours), "действуващия" the НК in force
    text = (
        "Наказва се по чл. 207, ал. 1 от отменения Наказателен кодекс, съответно по чл. 271, "
        "ал. 1 от действуващия Наказателен кодекс."
    )
    got = _refs(text, "dr/par-3", registry)
    assert ("nk", "chl-271/al-1") in got
    assert all(a == UNRESOLVED for a, s in got if s.startswith("chl-207"))
    assert not any(a == "zann" and s.startswith("chl-271") for a, s in got)


def test_amending_unit_cites_the_act_it_amends(registry: Registry) -> None:
    # § 3 (1969) amends the НК: its bare citations are of the НК, not of ЗАНН
    text = (
        "Член 271 от Наказателния кодекс се изменя, както следва: „271. Който не изпълни "
        "постановление, се наказва с глоба до 400 лева.“ В чл. 424, ал. 1, думите „и 271, "
        "ал. 1 и 3“ се заличават. Заличава се и буква „б“ на ал. 2."
    )
    got = _refs(text, "dr/par-3", registry)
    assert got and all(a == "nk" for a, _ in got)
    assert ("nk", "chl-424/al-1") in got


def test_bare_citation_in_an_ordinary_unit_stays_ours(registry: Registry) -> None:
    # no amending verb: "по ал. 1" after a foreign citation is still this act's
    text = "Наказанието по чл. 271 от Наказателния кодекс не се налага в случаите по ал. 1."
    got = _refs(text, "chl-47/al-2", registry)
    assert got == [("nk", "chl-271"), ("zann", "chl-47/al-1")]


def test_a_whole_rate_after_a_dash_ends_no_range(registry: Registry) -> None:
    # ЗОВСРБ чл. 226д, ал. 2, т. 1: "по т. 3 – 70 на сто за сметка на бюджета …"
    got = _refs("по т. 3 – 70 на сто за сметка на бюджета", "chl-47/al-1/b-a", registry)
    assert [s for _, s in got] == ["chl-47/al-1/t-3"]
    # ЗДДС чл. 14а, ал. 6: "по ал. 5, т. 1 – 3 на стока" is a range; "на стока" is no rate
    got = _refs("по ал. 1, т. 1 – 3 на стока, се счита", "chl-47/al-2", registry)
    assert [s for _, s in got] == ["chl-47/al-1/t-1", "chl-47/al-1/t-2", "chl-47/al-1/t-3"]
