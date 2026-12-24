# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A citation into another act's unit that was later renumbered is misdirected (#143), as
within one act: ЗКИ чл. 62, ал. 12, т. 4, б. „г“ cites ЗБН ДР § 1, т. 6, which бр. 22/2015
made т. 7."""

from __future__ import annotations

import json
from pathlib import Path

from murtvi.export.build import consolidate_sources, intend_cross_act, judge_all, prepare_act
from murtvi.refs.registry import Registry
from tests.test_lettered_ranges import TITLE, src

ZBN = "Закон за банковата несъстоятелност"
IN_FORCE = "Законът влиза в сила от деня на обнародването му в „Държавен вестник“."
BASE = ["ЗАКОН", "за банковата несъстоятелност", "Чл. 1. Предмет.",
        "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ", "§ 1. По смисъла на този закон:",
        *(f"{n}. Точка {n}." for n in range(1, 7)),
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", f"§ 2. {IN_FORCE}"]  # fmt: skip


def _zid(new_six: bool) -> list[str]:
    return ["ЗАКОН", "за изменение и допълнение на Закона за банковата несъстоятелност",
            "(обн., ДВ, бр. 92 от 2002 г.)",
            "§ 1. В § 1 от допълнителните разпоредби се правят следните изменения:",
            "1. Досегашната т. 6 става т. 7.",
            *(["2. Създава се нова т. 6:", "„6. Нова точка шест.“"] if new_six else []),
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", f"§ 2. {IN_FORCE}"]  # fmt: skip


CITING = ["ЗАКОН", "за примерните препратки",
          "Чл. 1. Произходът е по смисъла на § 1, т. 6 от допълнителните разпоредби на "
          "Закона за банковата несъстоятелност.",
          "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", f"§ 1. {IN_FORCE}"]  # fmt: skip


def _findings(registry: Registry, tmp_path: Path, *, new_six: bool) -> list[dict[str, str]]:
    zid = src(
        "zid-zbn-2015-22",
        22,
        "2015-03-24",
        "Закон за изменение и допълнение на Закона за банковата несъстоятелност",
    )
    zbn = consolidate_sources(slug="zbn", short="ЗБН", title=ZBN, kind="zakon",
                              base=(src("zbn", 92, "2002-09-27", ZBN), BASE),
                              amendments=[(zid, _zid(new_six))])  # fmt: skip
    zpp = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                              base=(src("zpp", 12, "2006-02-08"), CITING),
                              amendments=[])  # fmt: skip
    ps = [prepare_act(c, registry, "2026-12-15") for c in (zbn, zpp)]
    (r,) = [r for r in ps[1].refs if r.tgt.act == "zbn"]
    assert r.tgt.slug == "dr/par-1/t-6" and r.intended is None
    assert ps[1].since[r.id] == "2006-02-08"
    judge_all(ps, out=tmp_path, as_of="2026-12-15")
    a = json.loads((tmp_path / "acts" / "zpp.json").read_text(encoding="utf-8"))
    return [{"kind": f["kind"], "tgt": f["tgt"]["slug"], "bg": f["explanation"]["bg"]}
            for f in a["findings"]]  # fmt: skip


def test_a_renumbered_unit_of_another_act_is_misdirected(
    registry: Registry, tmp_path: Path
) -> None:
    (f,) = _findings(registry, tmp_path, new_six=True)
    assert f["kind"] == "misdirected" and f["tgt"] == "dr/par-1/t-6"
    assert "т. 7" in f["bg"]


def test_a_unit_moved_away_leaves_its_number_absent(registry: Registry, tmp_path: Path) -> None:
    (f,) = _findings(registry, tmp_path, new_six=False)
    assert f["kind"] == "absent" and "т. 7" in f["bg"]


def test_without_renumbering_nothing_is_intended(registry: Registry) -> None:
    zbn = consolidate_sources(slug="zbn", short="ЗБН", title=ZBN, kind="zakon",
                              base=(src("zbn", 92, "2002-09-27", ZBN), BASE),
                              amendments=[])  # fmt: skip
    zpp = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                              base=(src("zpp", 12, "2006-02-08"), CITING),
                              amendments=[])  # fmt: skip
    ps = [prepare_act(c, registry, "2026-12-15") for c in (zbn, zpp)]
    assert intend_cross_act(ps) == 0
