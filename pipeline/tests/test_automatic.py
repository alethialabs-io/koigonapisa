# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Automatic acts (docs/SCALE.md): findings capped, acts with too many failed steps held
back, headline totals over the curated acts only."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from murtvi.export import build
from murtvi.export.build import Prepared, consolidate_sources, judge_all, prepare_act
from murtvi.refs.registry import Registry
from tests.test_lettered_ranges import TITLE, ZID, src

BASE = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "Чл. 6. Виж чл. 9.",
        "Чл. 8. Виж чл. 10.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“."]  # fmt: skip
#: one step fails on чл. 8 itself, one on a чл. 7 that does not exist
AMEND = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
         "(обн., ДВ, бр. 12 от 2019 г.)", "§ 1. В чл. 8 изречение второ се заличава.",
         "§ 2. В чл. 7 думата „Виж“ се заменя с „Гледай“.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
         "§ 3. Законът влиза в сила от 1 юли 2023 г.",
         "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip


def automatic(registry: Registry, *, unresolved: list[str] | None = None) -> Prepared:
    zid = (src("zid-zpp-2023-50", 50, "2023-06-20", ZID), AMEND)
    base = (src("zpp", 12, "2019-02-08"), BASE)
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon", base=base,
                            amendments=[zid])  # fmt: skip
    if unresolved is not None:
        c.recipe.complete["unresolved"] = unresolved
    p = prepare_act(c, registry, "2026-12-15")
    p.summary.curation = "automatic"
    return p


def tiers(out: Path) -> dict[str, str]:
    a = json.loads((out / "acts" / "zpp.json").read_text(encoding="utf-8"))
    return {f"{f['src']['slug']}>{f['tgt']['slug']}": f["tier"] for f in a["findings"]}


def test_too_many_failed_steps_hold_an_automatic_act_back(
    registry: Registry, tmp_path: Path
) -> None:
    judge_all([automatic(registry)], out=tmp_path, as_of="2026-12-15")
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["acts"] == []
    assert index["heldBack"] == [{
        "slug": "zpp", "title": TITLE, "short": "ЗПП", "reason": "failed-steps", "steps": 2,
        "failedSteps": 2, "detail": "2 of 2 amendment steps not applied (100.0 %)",
    }]  # fmt: skip


def test_every_automatic_finding_is_a_signal(
    registry: Registry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # the precision sample of 2026-12-15 (docs/SCALE.md) was far below 90 %
    monkeypatch.setattr(build, "HOLD_BACK_FAILED", 1.0)
    judge_all([automatic(registry)], out=tmp_path, as_of="2026-12-15")
    assert set(tiers(tmp_path).values()) == {"signal"}
    a = json.loads((tmp_path / "acts" / "zpp.json").read_text(encoding="utf-8"))
    assert all(f["explanation"]["bg"].endswith("най-много „За проверка“.") for f in a["findings"])
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["totalsAutomatic"]["probable"] == 0


def test_a_failed_step_on_a_unit_lowers_its_findings(
    registry: Registry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(build, "HOLD_BACK_FAILED", 1.0)
    monkeypatch.setattr(build, "AUTOMATIC_PROBABLE", True)
    judge_all([automatic(registry)], out=tmp_path, as_of="2026-12-15")
    # чл. 8 had a step fail; чл. 6 and the чл. 9 it cites did not (чл. 7's names no parent)
    assert tiers(tmp_path) == {"chl-6>chl-9": "probable", "chl-8>chl-10": "signal"}
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["acts"][0]["curation"] == "automatic"
    assert index["totals"]["acts"] == 0  # the headline counts the curated acts only
    assert index["totalsAutomatic"]["acts"] == 1
    assert index["totalsAutomatic"]["probable"] == 1
    assert index["totalsAutomatic"]["signal"] == 1


def test_an_unresolved_history_leaves_nothing_probable(
    registry: Registry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(build, "HOLD_BACK_FAILED", 1.0)
    judge_all([automatic(registry, unresolved=["бр. 7/2021"])], out=tmp_path, as_of="2026-12-15")
    assert set(tiers(tmp_path).values()) == {"signal"}


def test_a_curated_act_is_left_as_it_was(registry: Registry, tmp_path: Path) -> None:
    p = automatic(registry)
    p.summary.curation = None
    judge_all([p], out=tmp_path, as_of="2026-12-15")
    assert set(tiers(tmp_path).values()) == {"probable"}
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert "curation" not in index["acts"][0]
    assert "totalsAutomatic" not in index and "heldBack" not in index


def test_a_sec_outside_any_zone_holds_an_automatic_act_back(
    registry: Registry, tmp_path: Path
) -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "§ 1. Без раздел.",
            "§ 2. Законът влиза в сила."]  # fmt: skip
    c = consolidate_sources(slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
                            base=(src("zpp", 12, "2019-02-08"), base), amendments=[])  # fmt: skip
    p = prepare_act(c, registry, "2026-12-15")
    assert any(u.path and u.path[0].t == "sec" and u.path[0].zone is None for u in p.units)
    p.summary.curation = "automatic"
    judge_all([p], out=tmp_path, as_of="2026-12-15")
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert [h["reason"] for h in index["heldBack"]] == ["build-error"]
