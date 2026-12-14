# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Certify: the Python mirror predicts verdicts; the Lean kernel must confirm them."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from murtvi.certify import semantics as sem
from murtvi.certify.run import CertifyError, certify
from murtvi.config import repo_root

ART = lambda n, s=0: {"t": "art", "n": n, "s": s}  # noqa: E731
PARA = lambda n: {"t": "para", "n": n, "s": 0}  # noqa: E731


def ref(act: str, path: list[dict[str, Any]], label: str) -> dict[str, Any]:
    return {"act": act, "path": path, "label": label, "slug": label}


def version(frm: str, to: str | None, status: str, lineage: int) -> dict[str, Any]:
    v: dict[str, Any] = {"span": {"from": frm}, "status": status, "cause": {"type": "seed"},
                         "lineage": lineage}  # fmt: skip
    if to:
        v["span"]["to"] = to
    return v


def unit(path: list[dict[str, Any]], slug: str, versions: list[dict[str, Any]]) -> dict[str, Any]:
    return {"slug": slug, "path": path, "label": slug, "versions": versions}


def finding(fid: str, r: dict[str, Any], kind: str) -> dict[str, Any]:
    return {"id": fid, "act": r["src"]["act"], "reference": r["id"], "src": r["src"],
            "tgt": r["tgt"], "kind": kind, "tier": "probable", "asOf": "2026-12-10",
            "anchors": [], "explanation": {"bg": "-", "en": "-"}}  # fmt: skip


def summary(slug: str, short: str) -> dict[str, Any]:
    return {"slug": slug, "kind": "zakon", "title": slug, "short": short,
            "promulgated": {"year": 2001, "number": 1, "date": "2001-01-01"},
            "lastAmended": {"year": 2023, "number": 50, "date": "2023-06-28"},
            "consolidation": "complete",
            "health": {"score": 90, "references": 3,
                       "findings": {"proven": 0, "probable": 3, "signal": 0}}}  # fmt: skip


def fictional_export(tmp: Path) -> Path:
    zpp_ref = {"id": "r-basis", "src": ref("ppzpp", [ART(1)], "чл. 1 ППЗПП"),
               "tgt": ref("zpp", [ART(7)], "чл. 7 ЗПП"), "kind": "delegation",
               "quote": "чл. 7", "live": {"from": "2002-01-01"}, "intended": 70}  # fmt: skip
    renum = {"id": "r-renum", "src": ref("zpp", [ART(20)], "чл. 20 ЗПП"),
             "tgt": ref("zpp", [ART(9), PARA(3)], "чл. 9, ал. 3 ЗПП"), "kind": "explicit",
             "quote": "чл. 9, ал. 3", "live": {"from": "2010-01-01"}, "intended": 93}  # fmt: skip
    phantom = {"id": "r-phantom", "src": ref("zpp", [ART(5)], "чл. 5 ЗПП"),
               "tgt": ref("zpp", [ART(40)], "чл. 40 ЗПП"), "kind": "explicit",
               "quote": "чл. 40", "live": {"from": "2001-01-01"}}  # fmt: skip
    zpp = {"summary": summary("zpp", "ЗПП"), "timeline": [],
           "units": [unit([ART(7)], "chl-7", [version("2001-01-01", "2020-03-01", "live", 70),
                                              version("2020-03-01", None, "repealed", 70)]),
                     unit([ART(9), PARA(3)], "chl-9/al-3",
                          [version("2001-01-01", "2023-07-01", "live", 93),
                           version("2023-07-01", None, "live", 94)]),
                     unit([ART(9), PARA(4)], "chl-9/al-4",
                          [version("2023-07-01", None, "live", 93)])],
           "references": [renum, phantom],
           "findings": [finding("zpp-renum", renum, "misdirected"),
                        finding("zpp-phantom", phantom, "dangling")]}  # fmt: skip
    pp = {"summary": summary("ppzpp", "ППЗПП"), "timeline": [],
          "units": [unit([ART(1)], "chl-1", [version("2002-01-01", None, "live", 900)])],
          "references": [zpp_ref],
          "findings": [finding("ppzpp-basis", zpp_ref, "orphan-delegation")]}  # fmt: skip
    index = {"generatedAt": "2026-12-10T00:00:00Z", "asOf": "2026-12-10", "demo": True,
             "acts": [zpp["summary"], pp["summary"]],
             "totals": {"acts": 2, "references": 3, "proven": 0, "probable": 3,
                        "signal": 0}}  # fmt: skip
    (tmp / "acts").mkdir(parents=True)
    (tmp / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    for a in (zpp, pp):
        p = tmp / "acts" / f"{a['summary']['slug']}.json"  # type: ignore[index]
        p.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
    return tmp


def test_day_matches_lean_epoch() -> None:
    assert sem.day("1879-01-01") == 0
    assert sem.day("2026-12-10") - sem.day("1970-01-01") == 20797  # same as Date.lean


def test_mirror_predicts_and_mismatch_is_rejected(tmp_path: Path) -> None:
    exp = fictional_export(tmp_path / "export")
    em = certify(exp, tmp_path / "kernel", build=False)
    assert set(em.proofs) == {"zpp-renum", "zpp-phantom", "ppzpp-basis"}
    assert (
        "firstBreak corpus r_zpp_renum = some (ymd 2023 7 1)" in em.proofs["zpp-renum"]["statement"]
    )
    assert "orphanDelegation" in em.proofs["ppzpp-basis"]["source"]
    # Claiming a kind the data does not imply must fail loudly.
    act = json.loads((exp / "acts" / "zpp.json").read_text(encoding="utf-8"))
    act["findings"][1]["kind"] = "repealed"
    (exp / "acts" / "zpp.json").write_text(json.dumps(act, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(CertifyError, match="data implies dangling"):
        certify(exp, tmp_path / "kernel", build=False)


@pytest.mark.skipif(
    shutil.which("lake") is None and not (Path.home() / ".elan/bin/lake").exists(),
    reason="Lean toolchain not installed",
)
@pytest.mark.skipif(
    not (os.environ.get("CI") or os.environ.get("MURTVI_LEAN")),
    reason="builds Lean: on CI, or locally with MURTVI_LEAN=1 (no Lean builds on dev machines)",
)
def test_kernel_confirms_every_finding(tmp_path: Path) -> None:
    exp = fictional_export(tmp_path / "export")
    kernel = tmp_path / "kernel"
    src = repo_root() / "kernel"
    shutil.copytree(src, kernel, ignore=shutil.ignore_patterns("Corpus"), symlinks=True)
    em = certify(exp, kernel, build=True, write=True)
    assert len(em.proofs) == 3
    out = json.loads((exp / "acts" / "zpp.json").read_text(encoding="utf-8"))
    proof = out["findings"][0]["proof"]
    assert proof["theorem"] == "Corpus.Zpp.f_zpp_renum"
    assert set(proof["axioms"]) <= {"propext", "Classical.choice", "Quot.sound"}
    assert out["findings"][0]["brokenSince"]["date"] == "2023-07-01"


def test_a_seeded_act_is_unknown_before_its_seed() -> None:
    # НК starts from the Ministry of Justice's text in force on 2026-06-20: a citation of
    # it from 2016 is unchecked before that day, so it breaks no earlier than the seed
    from murtvi.certify import semantics as sem

    seed, repeal = sem.day("2026-06-20"), sem.day("2026-09-01")
    unit = ("nk", (("art", 159, 0, 0, ""),))
    rec = sem.Rec(unit, sem.Span(seed, repeal), "live", 1)
    gone = sem.Rec(unit, sem.Span(repeal, None), "repealed", 1)
    acts = (sem.ActRec("nk", sem.Span(sem.day("1968-05-01"), None), "inForce"),)
    corpus = sem.Corpus(acts, (rec, gone), frozenset({"nk"}))
    live = sem.Span(sem.day("2016-04-15"), None)
    ref = sem.Ref("r", ("zop", ()), unit, "explicit", sem.checkable(corpus, "nk", live), 1)
    assert sem.check(corpus, ref, sem.day("2020-01-01")) == "inactive"
    assert sem.first_break(corpus, ref) == repeal
    # not seeded: the act's own history is all there, "absent" before the unit is a defect
    plain = sem.Corpus(acts, (rec, gone))
    raw = sem.Ref("r", ("zop", ()), unit, "explicit", sem.checkable(plain, "nk", live), 1)
    assert sem.first_break(plain, raw) == sem.day("2016-04-15")
    # a citation that ended before the seed checks nothing
    old = sem.checkable(corpus, "nk", sem.Span(sem.day("2016-04-15"), sem.day("2020-01-01")))
    assert old.start == old.stop


def test_the_repeal_of_a_unit_that_took_the_cited_number_is_a_misdirection() -> None:
    # ЗСВ ПЗР § 8 "по чл. 164, ал. 2, 3 и 4" (2007): ДВ бр. 1/2011 § 44 inserts a new ал. 3
    # and makes the old ал. 3 and 4 into ал. 4 and 5; бр. 32/2022 § 26 repeals the new ал. 3
    from murtvi.certify import semantics as sem

    al3 = ("zsv", (("art", 164, 0, 0, ""), ("para", 3, 0, 0, "")))
    al4 = ("zsv", (("art", 164, 0, 0, ""), ("para", 4, 0, 0, "")))
    y2011, y2022 = sem.day("2011-01-04"), sem.day("2022-07-28")
    recs = (
        sem.Rec(al3, sem.Span(sem.day("2007-08-11"), y2011), "live", 1),
        sem.Rec(al3, sem.Span(y2011, y2022), "live", 2),  # the new ал. 3
        sem.Rec(al3, sem.Span(y2022, None), "repealed", 2),
        sem.Rec(al4, sem.Span(y2011, None), "live", 1),  # the old ал. 3, moved
    )
    acts = (sem.ActRec("zsv", sem.Span(sem.day("2007-08-11"), None), "inForce"),)
    c = sem.Corpus(acts, recs)
    ref = sem.Ref("r", ("zsv", ()), al3, "explicit", sem.Span(sem.day("2007-08-11"), None), 1)
    assert sem.check(c, ref, sem.day("2026-12-13")) == ("defect", "misdirected")
    assert sem.first_break(c, ref) == y2011
    # without an intended lineage, the repeal of whatever holds the number still counts
    plain = sem.Ref("r", ("zsv", ()), al3, "explicit", sem.Span(sem.day("2007-08-11"), None), None)
    assert sem.check(c, plain, sem.day("2026-12-13")) == ("defect", "repealed")
