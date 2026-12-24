# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Short names of automatic acts as official texts write them, not made-up initials."""

from __future__ import annotations

from murtvi.bulk.census import InForce
from murtvi.bulk.shorts import choose, fits, mine, pairs


def law(i: str, title: str, short: str) -> InForce:
    return InForce(id=i, title=title, short=short, kind="zakon", base={}, names=[],
                   first_seen="2005-01-01", last_seen="2026-01-01", amended=True,
                   evidence="", status="in-force")  # fmt: skip


def test_a_short_form_spells_the_titles_words() -> None:
    assert fits("ЗСч", "Закон за счетоводството")
    assert fits("ЗМИП", "Закон за мерките срещу изпирането на пари")
    assert fits("ДОПК", "Данъчно-осигурителен процесуален кодекс")
    assert not fits("ГПК", "Закон за счетоводството")
    assert not fits("Закона", "Закон за държавния служител")


def test_pairs_read_brackets_and_hereinafter() -> None:
    lines = ["по Закона за мерките срещу изпирането на пари (ЗМИП) лицата",
             "по Закона за счетоводството, наричан по-нататък „ЗСч“, се"]  # fmt: skip
    assert list(pairs(lines)) == [
        ("Закона за мерките срещу изпирането на пари", "ЗМИП"),
        ("Закона за счетоводството", "ЗСч"),
    ]


def test_the_form_most_materials_give_else_initials() -> None:
    acts = [law("a", "Закон за счетоводството", "ЗС"), law("b", "Закон за занаятите", "ЗЗ")]
    found = mine([("1", ["Закона за счетоводството (ЗСч)"]),
                  ("2", ["съгласно Закона за счетоводството (ЗСч)."]),
                  ("2", ["Закона за занаятите (ЗЗан)"]),
                  ("3", ["Закона за счетоводството (ЗСчет)"])], acts)  # fmt: skip
    got = choose(acts, found)
    assert got["a"] == {"short": "ЗСч", "from": "ДВ", "materials": 2, "examples": ["1", "2"]}
    assert got["b"] == {"short": "ЗЗан", "from": "ДВ", "materials": 1, "examples": ["2"]}
    assert choose([law("c", "Закон за X", "ЗX")], found)["c"] == {"short": "ЗX", "from": "initials"}
