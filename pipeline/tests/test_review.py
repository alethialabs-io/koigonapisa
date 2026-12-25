# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from typing import Any

import pytest

from murtvi.review import (
    Answer,
    cohen_kappa,
    final_verdicts,
    items_for_precision,
    sample,
    score,
    wilson,
)


def test_wilson_matches_known_values() -> None:
    lo, hi = wilson(98, 100)
    assert lo == pytest.approx(0.9300, abs=1e-4) and hi == pytest.approx(0.9945, abs=1e-4)
    assert wilson(0, 0) == (0.0, 1.0)
    assert wilson(10, 10)[1] == pytest.approx(1.0)


def test_kappa() -> None:
    assert cohen_kappa([("confirm", "confirm"), ("dispute", "dispute")]) == 1.0
    # observed 0.5, expected 0.5 → 0
    assert cohen_kappa([("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")]) == 0.0
    assert cohen_kappa([]) is None
    assert cohen_kappa([("a", "a"), ("a", "a")]) is None  # chance agreement is 1


def test_items_for_precision() -> None:
    n = items_for_precision(0.95)
    lo, hi = wilson(round(0.95 * n), n)
    assert (hi - lo) / 2 <= 0.05 and n < 100


def _ref(rid: str, act: str, src: str, live: dict[str, Any]) -> dict[str, Any]:
    return {"id": rid, "kind": "explicit", "tgt": {"act": act}, "src": {"slug": src}, "live": live}


def _act(slug: str, kinds: dict[str, int], clean: int) -> dict[str, Any]:
    always = {"from": "2000-01-01"}
    findings, refs = [], []
    for kind, k in kinds.items():
        for i in range(k):
            rid = f"{slug}-{kind}-{i}"
            refs.append(_ref(rid, slug, f"chl-{i}", always))
            findings.append(
                {
                    "id": rid,
                    "reference": rid,
                    "kind": kind,
                    "asOf": "2026-12-13",
                    "src": {"slug": f"chl-{i}"},
                }
            )
    refs += [_ref(f"{slug}-ok-{i}", slug, f"chl-{1000 + i}", always) for i in range(clean)]
    refs.append(_ref(f"{slug}-out", "elsewhere", "chl-1", always))
    refs.append(_ref(f"{slug}-gone", slug, "chl-2", {"from": "2000-01-01", "to": "2010-01-01"}))
    return {"summary": {"slug": slug}, "findings": findings, "references": refs}


def test_sample_is_stratified_and_reproducible() -> None:
    acts = [_act("x", {"dangling": 5, "repealed": 300, "misdirected": 40}, clean=500)]
    a = sample(acts, size=200, in_order=50, seed=7)
    assert a == sample(acts, size=200, in_order=50, seed=7)
    assert a != sample(acts, size=200, in_order=50, seed=8)
    kinds = [i.kind for i in a]
    assert kinds.count("dangling") == 5  # a small kind in full
    assert kinds.count("in-order") == 50
    assert kinds.count("misdirected") == 40
    assert kinds.count("repealed") == 200 - 50 - 5 - 40
    # an act with no findings is judged on the same day as the rest
    quiet = _act("q", {}, clean=5)
    both = sample([_act("x", {"dangling": 1}, clean=0), quiet], size=10, in_order=5, seed=1)
    assert {i.as_of for i in both} == {"2026-12-13"}
    # budget no kind can use goes to more in-order references
    b = sample([_act("y", {"dangling": 3}, clean=500)], size=100, in_order=10, seed=1)
    assert len(b) == 100 and [i.kind for i in b].count("in-order") == 97
    ids = {i.id for i in a}
    assert "r:x-out" not in ids and "r:x-gone" not in ids  # out of corpus, not live today


def test_adjudication_and_score() -> None:
    from murtvi.review import Item

    items = [Item(f"f:{i}", "x", "dangling", f"x/chl-{i}", "2026-12-13") for i in range(4)]
    items.append(Item("r:ok", "x", "in-order", "x/chl-9", "2026-12-13"))
    ans = [
        Answer("f:0", "A", "confirm"), Answer("f:0", "B", "confirm", "second"),
        Answer("f:1", "A", "confirm"), Answer("f:1", "B", "dispute", "second"),
        Answer("f:1", "C", "dispute", "adjudicator"),
        Answer("f:2", "A", "unclear"), Answer("f:2", "B", "confirm", "second"),
        Answer("f:3", "A", "confirm", conflict=True), Answer("f:3", "B", "confirm", "second"),
        Answer("r:ok", "A", "dispute"), Answer("r:ok", "B", "dispute", "second"),
    ]  # fmt: skip
    final = final_verdicts(ans)
    assert final == {
        "f:0": "confirm",
        "f:1": "dispute",
        "f:2": "unclear",
        "f:3": "unclear",
        "r:ok": "dispute",
    }
    s = score(items, ans)
    d = s["kinds"]["dangling"]
    assert (d["confirm"], d["dispute"], d["unclear"]) == (1, 1, 2)
    assert d["precision"] == 0.5 and d["proven"] is False
    assert s["missed"]["dispute"] == 1 and s["missed"]["of"] == 1
    assert s["agreement"]["pairs"] == 4  # f:3's conflicted answer is left out
