# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Certify and export split across runners: the cut covers every module and act once, and
a sharded certification writes the same export as one run."""

from __future__ import annotations

import json
import os
import pickle
import re
import shutil
from pathlib import Path

import pytest

from murtvi.certify import run
from murtvi.certify import shard as cs
from murtvi.config import repo_root
from murtvi.export import shard as es
from murtvi.export.build import Prepared, consolidate_sources, judge_all, prepare_act
from murtvi.refs.registry import Registry, load_registry
from tests.test_certify import fictional_export
from tests.test_lettered_ranges import TITLE, ZID, src


def test_every_module_is_in_one_shard_of_its_layer(tmp_path: Path) -> None:
    exp = fictional_export(tmp_path / "export")
    _, _, em = run.emit(exp, tmp_path / "kernel")
    doc = cs.make_plan(em, shards1=3, shards3=4)
    stems = {p.stem for p in em.files}
    l1, l2, l3 = (doc["layers"][k] for k in ("1", "2", "3"))
    assert l2 == [["Facts"]]
    assert all(x[0] == "Acts" for x in l1)
    seen = [m for x in l1 for m in x if m != "Acts"] + ["Acts", "Facts"]
    seen += [m for x in l3 for m in x]
    assert sorted(seen) == sorted(stems)
    for x in l3:
        for m in x:
            assert "import Corpus.Facts" in em.files[next(p for p in em.files if p.stem == m)]
    # an act's buckets and their verdict lists stay together
    zpp = [i for i, x in enumerate(l1) if any(m.startswith("ZppB") for m in x)]
    assert len(zpp) == 1


def test_act_of_takes_the_longest_act_name() -> None:
    assert cs.act_of("ZddsB12s0R", ["Zdds", "Ppzdds"]) == "Zdds"
    assert cs.act_of("PpzddsTl3", ["Zdds", "Ppzdds"]) == "Ppzdds"
    assert cs.act_of("ZddsRefs0", ["Zd", "Zdds"]) == "Zdds"
    assert cs.act_of("RefsAbsent", ["Refs"]) == ""


def test_export_cut_keeps_a_rule_with_its_law() -> None:
    reg = load_registry()
    laws = {a.basis: a.slug for a in reg.acts if a.basis}
    law, rule = next(iter(laws.items()))
    slugs = [law, "gpk", "npk", rule, "zdds"] if law not in ("gpk", "npk", "zdds") else [law, rule]
    parts = es.cut(slugs, reg, {s: 1 for s in slugs}, 3)
    assert sorted(s for p in parts for s in p) == sorted(slugs)
    home = next(p for p in parts if law in p)
    assert rule in home and home.index(law) < home.index(rule)


@pytest.mark.skipif(
    shutil.which("lake") is None and not (Path.home() / ".elan/bin/lake").exists(),
    reason="Lean toolchain not installed",
)
@pytest.mark.skipif(
    not (os.environ.get("CI") or os.environ.get("MURTVI_LEAN")),
    reason="builds Lean: on CI, or locally with MURTVI_LEAN=1 (no Lean builds on dev machines)",
)
def test_sharded_certify_writes_what_one_run_writes(tmp_path: Path) -> None:
    one = fictional_export(tmp_path / "one")
    many = fictional_export(tmp_path / "many")
    src = repo_root() / "kernel"
    k1, k2 = tmp_path / "k1", tmp_path / "k2"
    for k in (k1, k2):
        shutil.copytree(src, k, ignore=shutil.ignore_patterns("Corpus"), symlinks=True)
    run.certify(one, k1, build=True, write=True)
    work = tmp_path / "work"
    cs.plan(export=many, kernel=k2, work=work, shards1=2, shards3=2, github_output=None)
    layers = json.loads((work / "plan.json").read_text(encoding="utf-8"))["layers"]
    for layer in (1, 2, 3):
        for i in range(len(layers[str(layer)])):
            cs.build(work=work, kernel=k2, layer=layer, shard=i, products=work / "out",
                     out=work / "out")  # fmt: skip
    with (work / "emitted.pkl").open("rb") as f:
        assert pickle.load(f).proofs
    cs.join(work=work, results=work / "out", export=many, write=True)
    for p in sorted(one.rglob("*.json")):
        q = many / p.relative_to(one)
        a, b = p.read_text(encoding="utf-8"), q.read_text(encoding="utf-8")
        if p.parent.name in ("timelines", "acts"):
            a = re.sub(r'"checked": "[^"]+"', "", a)
            b = re.sub(r'"checked": "[^"]+"', "", b)
        assert a == b, p.name


def test_a_prepared_act_survives_the_trip_between_runners(
    registry: Registry, tmp_path: Path
) -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "Чл. 6. Виж чл. 5 и чл. 9.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)", "§ 1. Член 5 се отменя.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip

    def prepared() -> Prepared:
        c = consolidate_sources(
            slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
            base=(src("zpp", 12, "2019-02-08"), base),
            amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
        )  # fmt: skip
        return prepare_act(c, registry, "2026-12-15")

    tripped = pickle.loads(pickle.dumps(prepared()))
    one = judge_all([prepared()], out=tmp_path / "one", as_of="2026-12-15")
    two = judge_all([tripped], out=tmp_path / "two", as_of="2026-12-15")
    assert one.acts[0].model_dump() == two.acts[0].model_dump()
    assert one.acts[0].findings


def test_judging_in_shards_writes_what_one_judge_writes(registry: Registry, tmp_path: Path) -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "Чл. 6. Виж чл. 5 и чл. 9.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 1. Законът влиза в сила."]  # fmt: skip

    def two() -> list[Prepared]:
        return [
            prepare_act(
                consolidate_sources(
                    slug=s,
                    short=s.upper(),
                    title=TITLE,
                    kind="zakon",
                    base=(src(s, 12, "2019-02-08"), base),
                    amendments=[],
                ),
                registry,
                "2026-12-15",
            )
            for s in ("zpp", "zqq")
        ]

    judge_all(two(), out=tmp_path / "one", as_of="2026-12-15")
    for only in ({"zpp"}, {"zqq"}):
        judge_all(two(), out=tmp_path / "many", as_of="2026-12-15", only=only, write_index=False)
    judge_all(two(), out=tmp_path / "many", as_of="2026-12-15", only=set())
    for p in sorted((tmp_path / "one").rglob("*.json")):
        a = p.read_text(encoding="utf-8")
        b = (tmp_path / "many" / p.relative_to(tmp_path / "one")).read_text(encoding="utf-8")
        assert re.sub(r'"generatedAt": "[^"]+"', "", a) == re.sub(r'"generatedAt": "[^"]+"', "", b)


def test_a_wrapped_axiom_report_is_read() -> None:
    out = (
        "'Corpus.A.f_a' depends on axioms: [propext, Quot.sound]\n"
        "'Corpus.Zmdvipornsmg.f_zmdvipornsmg_pzr_par_25_al_1__r4_blame' depends on axioms: "
        "[propext,\n"
        " Classical.choice,\n Quot.sound]\n"
        "'Corpus.B.t0' does not depend on any axioms\n"
    )
    assert run.parse_axioms(out) == {
        "Corpus.A.f_a": ["propext", "Quot.sound"],
        "Corpus.Zmdvipornsmg.f_zmdvipornsmg_pzr_par_25_al_1__r4_blame": [
            "propext", "Classical.choice", "Quot.sound"],
        "Corpus.B.t0": [],
    }  # fmt: skip
