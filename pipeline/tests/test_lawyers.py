# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Lawyers' verdicts (docs/REVIEW-LAWYERS.md): two independent confirmations and no unsettled
dissent make a kernel-checked finding „Потвърдено от юрист“; a dissent waits for a third lawyer;
unverified lawyers, declared conflicts and stale readings never count."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from murtvi import lawyers
from murtvi.export import build, lawyerreview
from murtvi.export.build import judge_all
from murtvi.lawyers import Verdict, decide
from murtvi.refs.registry import Registry
from tests.test_aireview import fingerprints, load
from tests.test_automatic import automatic

REG = {
    "L-a": {
        "route": "advocate",
        "verified": "2026-12-20",
        "by": "register",
        "name": "Анна Иванова",
    },
    "L-b": {"route": "academic", "verified": "2026-12-20", "by": "maintainer"},
    "L-c": {"route": "magistrate", "verified": "2026-12-20", "by": "maintainer"},
    "L-d": {"route": "notary", "verified": "2026-12-20", "by": "maintainer"},
}


def W(i: int, **kw: Any) -> Verdict:  # noqa: N802
    return Verdict(issue=i, **kw)


def v(issue: int, who: str, verdict: str, **kw: Any) -> Verdict:
    return W(
        i=issue, finding="f1", reviewer=who, verdict=verdict, date=f"2026-12-{issue:02d}", **kw
    )


def test_two_confirmations_confirm() -> None:
    d = decide([v(1, "L-a", "confirm"), v(2, "L-b", "confirm")])
    assert d.status == "confirmed" and d.confirm == ["L-a", "L-b"]


def test_one_confirmation_or_one_lawyer_twice_is_open() -> None:
    assert decide([v(1, "L-a", "confirm")]).status == "open"
    assert decide([v(1, "L-a", "confirm"), v(2, "L-a", "confirm")]).status == "open"


def test_unclear_counts_for_nothing() -> None:
    d = decide([v(1, "L-a", "confirm"), v(2, "L-b", "unclear"), v(3, "L-c", "confirm")])
    assert d.status == "confirmed" and d.unclear == ["L-b"]


def test_a_dissent_waits_for_a_third_lawyer() -> None:
    lines = [v(1, "L-a", "confirm"), v(2, "L-b", "dispute"), v(3, "L-c", "confirm")]
    # a third confirmation that did not adjudicate leaves the dissent unsettled
    assert decide(lines).status == "contested"


def test_the_third_lawyer_settles_for_the_finding() -> None:
    lines = [
        v(1, "L-a", "confirm"),
        v(2, "L-b", "dispute"),
        v(3, "L-c", "confirm", adjudicates=True),
    ]
    d = decide(lines)
    assert d.status == "confirmed" and d.date == "2026-12-03"


def test_the_third_lawyer_settles_for_the_dispute() -> None:
    lines = [
        v(1, "L-a", "confirm"),
        v(2, "L-b", "dispute"),
        v(3, "L-c", "dispute", adjudicates=True),
    ]
    assert decide(lines).status == "disputed"


def test_an_adjudicator_must_be_new_to_the_finding() -> None:
    lines = [
        v(1, "L-a", "confirm"),
        v(2, "L-b", "dispute"),
        v(3, "L-a", "confirm", adjudicates=True),
    ]
    assert decide(lines).status == "contested"


def test_a_dispute_after_the_adjudication_reopens_it() -> None:
    lines = [
        v(1, "L-a", "confirm"),
        v(2, "L-b", "dispute"),
        v(3, "L-c", "confirm", adjudicates=True),
        v(4, "L-d", "dispute"),
    ]
    assert decide(lines).status == "contested"


def test_two_disputes_and_no_confirmation_is_disputed() -> None:
    assert decide([v(1, "L-a", "dispute"), v(2, "L-b", "dispute")]).status == "disputed"
    assert decide([v(1, "L-a", "dispute")]).status == "contested"


def test_a_changed_mind_counts_once_as_the_latest() -> None:
    d = decide([v(1, "L-a", "dispute"), v(2, "L-b", "confirm"), v(3, "L-a", "confirm")])
    assert d.status == "confirmed" and d.dispute == []


def test_current_drops_unverified_conflicted_stale_and_revoked() -> None:
    reg = {**REG, "L-d": {**REG["L-d"], "revoked": "2026-12-21"}}
    lines = [
        v(1, "L-a", "confirm", fingerprint="aaaa"),
        v(2, "L-b", "confirm", fingerprint="bbbb"),  # another reading
        v(3, "L-c", "confirm", conflict=True),
        v(4, "L-x", "confirm"),  # never verified
        v(5, "L-d", "confirm"),
        v(6, "L-c", "confirm", fingerprint=None, kind="repealed", tgt="zpp/chl-9"),
        v(7, "L-b", "confirm", fingerprint=None, kind="dangling", tgt="zpp/chl-9"),
    ]
    got = lawyers.current(lines, reg, fingerprint="aaaa", kind="repealed", tgt="zpp/chl-9")
    assert [x.issue for x in got] == [1, 6]


def test_report_kappa_and_precision() -> None:
    def f(fid: str, kind: str, a: str, b: str, i: int) -> list[Verdict]:
        return [
            W(i=i, finding=fid, reviewer="L-a", verdict=a, kind=kind, tgt="zpp/x"),
            W(i=i + 1, finding=fid, reviewer="L-b", verdict=b, kind=kind, tgt="zpp/x"),
        ]

    lines = [
        *f("f1", "repealed", "confirm", "confirm", 1),
        *f("f2", "repealed", "confirm", "confirm", 3),
        *f("f3", "dangling", "dispute", "dispute", 5),
        *f("f4", "dangling", "confirm", "dispute", 7),
    ]
    lines.append(
        W(
            i=9,
            finding="f4",
            reviewer="L-c",
            verdict="confirm",
            kind="dangling",
            tgt="zpp/x",
            adjudicates=True,
            classification="obsolete-harmless",
        )
    )
    r = lawyers.report(lines, REG)
    assert r["findings"] == {"open": 0, "confirmed": 3, "contested": 0, "disputed": 1}
    assert r["kinds"]["repealed"]["precision"] == 1.0
    assert r["kinds"]["dangling"]["confirm"] == 1 and r["kinds"]["dangling"]["dispute"] == 1
    assert r["agreement"]["pairs"] == 4 and r["agreement"]["raw"] == 0.75
    assert r["classifications"] == {"obsolete-harmless": 1}
    assert r["lawyers"] == {"verified": 4, "answering": 3}


# --------------------------------------------------------------------------- the export


@pytest.fixture
def judged(
    registry: Registry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, tuple[str, str]]:
    monkeypatch.setattr(build, "HOLD_BACK_FAILED", 1.0)
    out = tmp_path / "before"
    p = automatic(registry)
    p.summary.curation = None
    judge_all(
        [p], out=out, as_of="2026-12-15", verdicts={}, lawyer_store=lawyerreview.Store({}, {})
    )
    return fingerprints(out)


def rejudge(registry: Registry, out: Path, lines: list[Verdict]) -> dict[str, Any]:
    p = automatic(registry)
    p.summary.curation = None
    store = lawyerreview.Store(REG, lawyers.by_finding(lines))
    judge_all([p], out=out, as_of="2026-12-15", verdicts={}, lawyer_store=store)
    return load(out)


def test_two_lawyers_make_a_kernel_checked_finding_proven(
    registry: Registry, tmp_path: Path, judged: dict[str, tuple[str, str]]
) -> None:
    fid, fp = judged["chl-6>chl-9"]
    lines = [
        W(i=1, finding=fid, reviewer="L-a", verdict="confirm", fingerprint=fp, date="2026-12-20"),
        W(i=2, finding=fid, reviewer="L-b", verdict="confirm", fingerprint=fp, date="2026-12-21"),
    ]
    a = rejudge(registry, tmp_path / "after", lines)
    f = {x["id"]: x for x in a["findings"]}[fid]
    assert f["tier"] == "proven"
    assert lawyerreview.CONFIRMED_BG in f["explanation"]["bg"]
    assert lawyerreview.UNREVIEWED_BG not in f["explanation"]["bg"]
    assert a["summary"]["health"]["findings"]["proven"] == 1
    assert f["lawyers"] == {
        "status": "confirmed",
        "confirm": 2,
        "dispute": 0,
        "unclear": 0,
        "reviewers": ["L-a", "L-b"],
        "names": ["Анна Иванова"],
        "date": "2026-12-21",
    }


def test_a_stale_or_contested_finding_keeps_its_tier(
    registry: Registry, tmp_path: Path, judged: dict[str, tuple[str, str]]
) -> None:
    fid, fp = judged["chl-6>chl-9"]
    lines = [
        W(i=1, finding=fid, reviewer="L-a", verdict="confirm", fingerprint="0" * 16),
        W(i=2, finding=fid, reviewer="L-b", verdict="confirm", fingerprint=fp),
        W(i=3, finding=fid, reviewer="L-c", verdict="dispute", fingerprint=fp),
    ]
    a = rejudge(registry, tmp_path / "after", lines)
    f = {x["id"]: x for x in a["findings"]}[fid]
    assert f["tier"] != "proven"
    assert f["lawyers"]["status"] == "contested" and f["lawyers"]["reviewers"] == ["L-b", "L-c"]


def test_files_round_trip(tmp_path: Path) -> None:
    (tmp_path / "lawyers.json").write_text(json.dumps({"lawyers": REG}), encoding="utf-8")
    (tmp_path / "lawyer-verdicts.json").write_text(
        json.dumps(
            {
                "verdicts": [
                    {
                        "issue": 1,
                        "finding": "f1",
                        "reviewer": "L-a",
                        "verdict": "confirm",
                        "extra": 1,
                    },
                    {"issue": 2, "finding": "f1", "reviewer": "L-b", "verdict": "maybe"},
                ]
            }
        ),
        encoding="utf-8",
    )
    s = lawyerreview.load(tmp_path)
    assert set(s.registry) == set(REG) and [x.issue for x in s.verdicts["f1"]] == [1]


CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "lawyers" / "cases.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES["decide"], ids=lambda c: c["name"])
def test_shared_cases_decide(case: dict[str, Any]) -> None:
    """The same cases apps/web/tests/lawyer.test.ts runs against the port in lib/lawyer.ts."""
    assert decide([Verdict.from_json(x) for x in case["lines"]]).status == case["status"]


def test_shared_cases_fingerprint() -> None:
    from murtvi.export.aireview import fingerprint

    for c in CASES["fingerprints"]:
        assert fingerprint(c["finding"], c["src"], c["tgt"]) == c["fingerprint"]


def test_liftable() -> None:
    from types import SimpleNamespace

    def f(**kw: Any) -> SimpleNamespace:
        base = {
            "proof": None,
            "kind": "repealed",
            "range": None,
            "explanation": SimpleNamespace(bg="", en=""),
        }
        return SimpleNamespace(**{**base, **kw})

    assert lawyerreview.liftable(f())
    assert not lawyerreview.liftable(f(range="r1"))
    assert not lawyerreview.liftable(f(kind="cycle"))


def test_the_unreviewed_sentence_says_problem_and_the_old_wording_is_still_swapped() -> None:
    assert lawyerreview.UNREVIEWED_BG == build._UNREVIEWED_BG
    assert "проблемът" in lawyerreview.UNREVIEWED_BG and "находка" not in lawyerreview.UNREVIEWED_BG
    before = lawyerreview.UNREVIEWED_BG_BEFORE
    assert before.replace("находката", "проблемът") == lawyerreview.UNREVIEWED_BG
