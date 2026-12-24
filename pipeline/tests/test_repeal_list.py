# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A list closed by another act's zones is that act's (precision sample of 17.12.2026)."""

from __future__ import annotations

from murtvi.refs.extract import extract_refs
from murtvi.refs.registry import Registry


def test_a_repeal_list_closed_by_another_acts_zones(registry: Registry) -> None:
    """ЗНЗ ПЗР § 5 (ДВ бр. 112/2001): „Този закон отменя чл. 1 – 24, чл. 48 – 115,
    допълнителните разпоредби и преходните и заключителните разпоредби на Закона за закрила
    при безработица и насърчаване на заетостта (…)“ repeals that law's articles, not the
    citing act's own, though it has articles of those numbers."""
    t = ("Този закон отменя чл. 1 – 24, чл. 48 – 115, допълнителните разпоредби и преходните "
         "и заключителните разпоредби на Закона за закрила при безработица и насърчаване на "
         "заетостта (обн., ДВ, бр. 120 от 1997 г.).")  # fmt: skip
    ms = [m for m in extract_refs(t, act="zop", src=(), registry=registry,
                                  exists=lambda p: True) if m.path]  # fmt: skip
    assert ms and all(m.act != "zop" for m in ms)


def test_an_own_list_followed_by_another_acts_chapter_stays_own(registry: Registry) -> None:
    """Text between the list and the parts that is not numbers keeps the list the act's."""
    t = ("Наказва се нарушение по чл. 30, ал. 2, т. 1 – 4, за влезли в сила актове по реда на "
         "глава седма от Административнопроцесуалния кодекс.")  # fmt: skip
    found = extract_refs(t, act="zop", src=(), registry=registry, exists=lambda p: True)
    ms = [m for m in found if m.path and m.quote.startswith("по чл. 30")]
    assert ms and all(m.act == "zop" for m in ms)
