# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""A § cited without its zone (the bulk dry run's certify stopped on one: „§ segment
without a valid zone“): placed in the one zone that has it, else left unresolved."""

from __future__ import annotations

from murtvi.export.build import consolidate_sources, place_zoneless_secs, prepare_act
from murtvi.refs.registry import Registry
from tests.test_lettered_ranges import TITLE, src

IN_FORCE = "Законът влиза в сила от деня на обнародването му в „Държавен вестник“."


def test_a_bare_sec_is_the_one_zones_or_unresolved(registry: Registry) -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.",
            "Чл. 6. Виж § 2 и § 9, както и § 3.",
            "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ", "§ 1. Едно.", "§ 2. Две.", "§ 3. Три.",
            "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
            f"§ 3. {IN_FORCE}"]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base), amendments=[])  # fmt: skip
    p = prepare_act(c, registry, "2026-12-15")
    assert all(r.tgt.path[0].zone is None for r in p.refs)
    assert place_zoneless_secs([p]) == (1, 2)
    got = {r.tgt.label: (r.tgt.act, r.tgt.path[0].zone) for r in p.refs}
    assert got == {
        "§ 2 от ДР на ЗПП": ("zpp", "dr"),  # only the ДР has a § 2
        "§ 9 от ЗПП (без посочен раздел)": ("unresolved", None),  # no zone has it
        "§ 3 от ЗПП (без посочен раздел)": ("unresolved", None),  # the ДР and the ЗР do
    }


def test_an_act_with_one_zone_holds_every_bare_sec(registry: Registry) -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Виж § 7.",
            "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
            f"§ 1. {IN_FORCE}"]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base), amendments=[])  # fmt: skip
    p = prepare_act(c, registry, "2026-12-15")
    assert place_zoneless_secs([p]) == (1, 0)
    assert [(r.tgt.act, r.tgt.path[0].zone) for r in p.refs] == [("zpp", "pzr")]
