# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A § cited without its zone (the bulk dry run's certify stopped on one: „§ segment
without a valid zone“): placed in the one zone that has it, else left unresolved."""

from __future__ import annotations

import json
from pathlib import Path

from murtvi.export.build import (
    consolidate_sources,
    exported_secs,
    place_zoneless_secs,
    prepare_act,
)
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


def test_a_bare_sec_of_an_act_not_rebuilt_is_placed_from_the_export(
    registry: Registry, tmp_path: Path
) -> None:
    """An export of some acts only (the ДВ watcher's ingest of бр. 115/2026: „по смисъла на
    § 1, т. 12 от Кодекса за застраховането“, ЗЗО чл. 95, ал. 2, т. 6, without КЗ rebuilt):
    the cited act's §§ come from the export already there, as in the full export."""
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Виж § 2 и § 4.",
            "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
            f"§ 1. {IN_FORCE}"]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base), amendments=[])  # fmt: skip
    p = prepare_act(c, registry, "2026-12-15")
    # the same citations, read as of another act of the corpus that this run does not rebuild
    p.refs = [r.model_copy(update={"tgt": r.tgt.model_copy(update={"act": "kz"})})
              for r in p.refs]  # fmt: skip
    (tmp_path / "acts").mkdir()
    sec = {"t": "sec", "n": 2, "s": 0, "sup": 0}
    units = [{"slug": "dr/par-2", "path": [{**sec, "zone": "dr"}]},
             {"slug": "pzr/par-4", "path": [{**sec, "n": 4, "zone": "pzr"}]},
             {"slug": "dr/par-4", "path": [{**sec, "n": 4, "zone": "dr"}]}]  # fmt: skip
    doc = {"summary": {"slug": "kz", "short": "КЗ"}, "units": units}
    (tmp_path / "acts" / "kz.json").write_text(json.dumps(doc), encoding="utf-8")
    assert place_zoneless_secs([p]) == (0, 0)  # without the export: left as they were
    assert place_zoneless_secs([p], exported_secs(tmp_path)) == (1, 1)
    got = {r.tgt.label: (r.tgt.act, r.tgt.path[0].zone) for r in p.refs}
    assert got == {
        "§ 2 от ДР на КЗ": ("kz", "dr"),
        "§ 4 от КЗ (без посочен раздел)": ("unresolved", None),  # the ДР and the ПЗР have it
    }
    assert exported_secs(tmp_path)("nope") is None
