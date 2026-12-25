# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A re-certification that proves the same thing keeps the first `checked` time."""

import json
from pathlib import Path

from murtvi.certify.lean import Emitted, annotate
from murtvi.certify.run import _write_if_changed
from murtvi.config import repo_root
from murtvi.model import Act, Proof


def _finding():
    """A finding with a proof (made up here, so the test does not need a certified export)."""
    for p in sorted((repo_root() / "data" / "export" / "acts").glob("*.json")):
        act = Act.model_validate_json(p.read_text(encoding="utf-8"))
        for f in act.findings:
            f.proof = Proof(
                module="Corpus.X",
                theorem=f"Corpus.X.f_{f.id.replace('-', '_')}",
                statement="statement",
                source="source",
                axioms=["propext"],
                checked="2026-01-01T00:00:00+00:00",
                leanVersion="4.36.0",
            )
            return f
    raise AssertionError("no finding in the export")


def _emitted(f, statement: str) -> Emitted:
    p = f.proof
    proof = {"module": p.module, "theorem": p.theorem, "statement": statement, "source": p.source}
    return Emitted(act_ids={}, proofs={f.id: proof})


def test_same_proof_keeps_its_checked_time() -> None:
    f = _finding()
    first = f.proof.checked
    annotate([f], _emitted(f, f.proof.statement), f.proof.leanVersion,
             "2099-01-01T00:00:00+00:00", {f.proof.theorem: f.proof.axioms})  # fmt: skip
    assert f.proof.checked == first


def test_changed_proof_gets_the_new_time() -> None:
    f = _finding()
    annotate([f], _emitted(f, f.proof.statement + " "), f.proof.leanVersion,
             "2099-01-01T00:00:00+00:00", {f.proof.theorem: f.proof.axioms})  # fmt: skip
    assert f.proof.checked == "2099-01-01T00:00:00+00:00"


def test_timeline_rewritten_only_when_it_changes(tmp_path: Path) -> None:
    p = tmp_path / "t.json"
    doc = {"act": "x", "checked": "2026-01-01T00:00:00+00:00", "units": [1]}
    _write_if_changed(p, doc)
    _write_if_changed(p, {**doc, "checked": "2099-01-01T00:00:00+00:00"})
    assert json.loads(p.read_text())["checked"] == "2026-01-01T00:00:00+00:00"
    _write_if_changed(p, {**doc, "units": [2], "checked": "2099-01-01T00:00:00+00:00"})
    assert json.loads(p.read_text())["units"] == [2]
