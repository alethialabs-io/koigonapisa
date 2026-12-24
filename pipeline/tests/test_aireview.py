# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""AI review verdicts in the export (docs/REVIEW-AI.md): „holds“ lifts an automatic finding to
„Вероятно“ (never „Потвърдено от юрист“), „false“ takes a finding out of the counts into
``rejected``, „unsettled“ and stale verdicts change nothing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from murtvi.certify.run import certify
from murtvi.export import aireview, build
from murtvi.export.build import judge_all
from murtvi.refs.registry import Registry
from tests.test_automatic import automatic


def load(out: Path) -> dict[str, Any]:
    return json.loads((out / "acts" / "zpp.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def fingerprints(out: Path) -> dict[str, tuple[str, str]]:
    """``src>tgt`` -> (finding id, fingerprint), computed from the export as the dossiers are."""
    a = load(out)
    units = {u["slug"]: u for u in a["units"]}
    return {
        f"{f['src']['slug']}>{f['tgt']['slug']}": (
            f["id"],
            aireview.finding_fingerprint(f, lambda act: units if act == "zpp" else None),
        )
        for f in a["findings"]
    }


def verdict(fid: str, fp: str, v: str, **extra: Any) -> dict[str, Any]:
    return {"id": fid, "fingerprint": fp, "verdict": v, "reason": "Чл. 9 няма в ДВ.",
            "evidence": [], "reviewer": "claude", "date": "2026-12-16", **extra}  # fmt: skip


@pytest.fixture
def judged(
    registry: Registry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, dict[str, tuple[str, str]]]:
    monkeypatch.setattr(build, "HOLD_BACK_FAILED", 1.0)
    out = tmp_path / "before"
    judge_all([automatic(registry)], out=out, as_of="2026-12-15", verdicts={})
    return out, fingerprints(out)


def rejudge(
    registry: Registry, out: Path, lines: list[dict[str, Any]], *, curated: bool = False
) -> dict[str, Any]:
    p = automatic(registry)
    if curated:
        p.summary.curation = None
    verdicts: aireview.Verdicts = {}
    for v in lines:
        verdicts.setdefault("zpp", {}).setdefault(v["id"], []).append(v)
    judge_all([p], out=out, as_of="2026-12-15", verdicts=verdicts)
    return load(out)


def test_holds_lifts_an_automatic_finding_to_probable(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    _, fps = judged
    fid, fp = fps["chl-6>chl-9"]
    a = rejudge(registry, tmp_path / "after", [verdict(fid, fp, "holds")])
    by = {f["id"]: f for f in a["findings"]}
    assert by[fid]["tier"] == "probable"
    assert by[fid]["review"] == {"by": "ai", "date": "2026-12-16", "verdict": "holds",
                                 "reason": "Чл. 9 няма в ДВ."}  # fmt: skip
    assert aireview.AI_HOLDS_BG in by[fid]["explanation"]["bg"]
    assert "най-много „За проверка“" not in by[fid]["explanation"]["bg"]
    other = fps["chl-8>chl-10"][0]
    assert by[other]["tier"] == "signal" and "review" not in by[other]
    assert a["summary"]["health"]["findings"] == {"proven": 0, "probable": 1, "signal": 1}
    index = json.loads((tmp_path / "after" / "index.json").read_text(encoding="utf-8"))
    assert index["totalsAutomatic"]["probable"] == 1
    assert index["totalsAutomatic"]["proven"] == 0


def test_a_renumbered_finding_keeps_its_verdict(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    """ЗВД ПЗР § 27, т. 4: its findings' ids end in the reference's ordinal, which moved
    („--r60“ → „--r126“) when the laws cut from pre-2003 PDFs were built; a verdict on the
    old id with the finding's fingerprint still holds. One on a live id is that finding's."""
    _, fps = judged
    fid, fp = fps["chl-6>chl-9"]
    other = fps["chl-8>chl-10"][0]
    a = rejudge(registry, tmp_path / "after", [verdict("zpp-chl-6--r99", fp, "holds")])
    by = {f["id"]: f for f in a["findings"]}
    assert by[fid]["tier"] == "probable" and by[other]["tier"] == "signal"
    b = rejudge(registry, tmp_path / "again", [verdict(other, fp, "holds")])
    assert {f["id"]: f["tier"] for f in b["findings"]}[fid] == "signal"


def test_false_moves_a_finding_out_of_the_counts(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    _, fps = judged
    fid, fp = fps["chl-6>chl-9"]
    out = tmp_path / "after"
    a = rejudge(registry, out, [verdict(fid, fp, "false", reason="Чл. 9 е от друг закон.")])
    assert fid not in {f["id"] for f in a["findings"]}
    assert [(f["id"], f["review"]["verdict"], f["review"]["reason"]) for f in a["rejected"]] == [
        (fid, "false", "Чл. 9 е от друг закон.")
    ]
    assert a["summary"]["health"]["findings"] == {"proven": 0, "probable": 0, "signal": 1}
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["totalsAutomatic"]["signal"] == 1
    # certify keeps the rejected reference's defect on the reference, not as a mismatch
    em = certify(out, tmp_path / "kernel", build=False)
    assert not em.mismatches
    assert any("ai-rejected" in line for line in em.no_finding)


@pytest.mark.parametrize("v", ["unsettled", "stale"])
def test_unsettled_or_stale_changes_nothing(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]], v: str
) -> None:
    before, fps = judged
    fid, fp = fps["chl-6>chl-9"]
    line = verdict(fid, fp, "unsettled") if v == "unsettled" else verdict(fid, "0" * 16, "false")
    a = rejudge(registry, tmp_path / "after", [line])
    assert a["findings"] == load(before)["findings"]
    assert "rejected" not in a


def test_a_later_line_supersedes(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    _, fps = judged
    fid, fp = fps["chl-6>chl-9"]
    lines = [verdict(fid, fp, "false"), verdict(fid, fp, "holds", date="2026-12-17")]
    a = rejudge(registry, tmp_path / "after", lines)
    f = next(f for f in a["findings"] if f["id"] == fid)
    assert f["review"]["verdict"] == "holds" and f["review"]["date"] == "2026-12-17"


def test_a_curated_finding_gets_the_review_only(
    registry: Registry, tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    _, fps = judged
    (fid, fp), (fid2, fp2) = fps["chl-6>chl-9"], fps["chl-8>chl-10"]
    a = rejudge(registry, tmp_path / "after",
                [verdict(fid, fp, "holds"), verdict(fid2, fp2, "false")], curated=True)  # fmt: skip
    [f] = a["findings"]
    assert f["id"] == fid and f["tier"] == "probable" and f["review"]["by"] == "ai"
    assert aireview.AI_HOLDS_BG not in f["explanation"]["bg"]
    assert [r["id"] for r in a["rejected"]] == [fid2]
    assert a["summary"]["health"]["findings"] == {"proven": 0, "probable": 1, "signal": 0}


def test_the_fingerprint_follows_the_target() -> None:
    f = {"asOf": "2026-12-15", "kind": "repealed", "tgt": {"act": "x", "slug": "chl-9"}}
    v = {"span": {"from": "2020-01-01"}, "status": "live", "text": "Чл. 9. Девет."}
    src = {
        "slug": "chl-6",
        "versions": [{"span": {"from": "2019-01-01"}, "status": "live", "text": "Виж чл. 9."}],
    }
    tgt = {"slug": "chl-9", "versions": [v]}
    a = aireview.fingerprint(f, src, tgt)
    assert a == aireview.fingerprint(f, src, json.loads(json.dumps(tgt)))
    assert a != aireview.fingerprint(
        f, src, {"slug": "chl-9", "versions": [{**v, "status": "repealed"}]}
    )
    assert a != aireview.fingerprint({**f, "kind": "dangling"}, src, tgt)
    assert aireview.nearest({"chl-9": tgt}, "chl-9/al-2/t-1") is tgt


def _script(name: str) -> Any:
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dossiers_check_and_merge(
    tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]]
) -> None:
    export, fps = judged
    ds, ar = _script("dossiers"), _script("ai-review")
    cache: dict[str, Any] = {}
    items = ds.pool(export, "unreviewed", tmp_path / "none", cache)
    assert [(f["id"], fp) for f, fp in items] == sorted(fps.values())
    out = tmp_path / "dossiers"
    out.mkdir()
    md: list[str] = []
    for f, fp in items:
        md += ds.dossier(f, export, cache, {}, None, fp)
    (out / "batch-0001.md").write_text("\n".join(md) + "\n", "utf-8")
    rows = [{"file": "batch-0001.md", "id": f["id"], "act": f["act"], "fingerprint": fp}
            for f, fp in items]  # fmt: skip
    (out / "manifest-00.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    text = (out / "batch-0001.md").read_text("utf-8")
    assert "### Checklist" in text and f"fingerprint: `{items[0][1]}`" in text

    fid, fp = fps["chl-6>chl-9"]
    blocks, acts = ar.dossier_blocks(out)
    assert acts[fid] == "zpp"
    head = next(h for h, _ in blocks[fid] if h.startswith("### Citing provision"))
    dv = ar.ISSUE_RE.search(head).group(0)
    good = verdict(fid, fp, "holds", evidence=[{"dv": dv, "quote": "Виж  чл. 9."}])
    bad = verdict(fid, fp, "false", evidence=[{"dv": dv, "quote": "Виж чл. 99."}])
    junk = {**verdict(fid, "xyz", "maybe"), "extra": 1}
    v = tmp_path / "v.jsonl"
    v.write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in (good, bad, junk)), "utf-8"
    )
    errors, warnings = ar.check([v], out, export)
    assert not [e for e in errors if ":1:" in e]
    assert any(":2:" in e and "quote not found" in e for e in errors)
    assert any(":3:" in e and "fingerprint" in e for e in errors)
    assert any(":3:" in e and "verdict" in e for e in errors)
    assert any(":3:" in e and "unknown fields" in e for e in errors)

    stale = verdict(fid, "0" * 16, "unsettled", evidence=[])
    v.write_text(json.dumps(stale) + "\n" + json.dumps(good, ensure_ascii=False) + "\n", "utf-8")
    errors, warnings = ar.check([v], out, export)
    assert not errors and any("stale" in w for w in warnings)
    store = tmp_path / "store"
    assert ar.merge([v], out, store) == 0
    assert ar.merge([v], out, store) == 0  # already there: nothing added twice
    assert len((store / "zpp.jsonl").read_text("utf-8").splitlines()) == 2
    # the dossiers leave out a finding whose latest verdict is current
    assert [f["id"] for f, _ in ds.pool(export, "unreviewed", store, {})] == [
        fps["chl-8>chl-10"][0]
    ]


def test_the_store_is_valid() -> None:
    ar = _script("ai-review")
    files = sorted(ar.STORE.glob("*.jsonl"))
    errors, _ = ar.check(files, None, None)
    assert not errors


def test_a_dossier_that_says_same_as_reads_the_first_ones_blocks(tmp_path: Path) -> None:
    ar = _script("ai-review")
    (tmp_path / "batch-0001.md").write_text(
        "## `a`\n\n### Citing provision: чл. 1 (ДВ бр. 5/2020)\n\n> Виж чл. 9.\n\n"
        "## `b`\n\n### Citing provision: чл. 1 (ДВ бр. 5/2020)\n\n- same as `a` above\n",
        "utf-8",
    )
    blocks, _ = ar.dossier_blocks(tmp_path)
    v = verdict("b", "0" * 16, "holds", evidence=[{"dv": "ДВ бр. 5/2020", "quote": "Виж чл. 9."}])
    assert ar.quote_errors(v, blocks) == ([], [])


def test_the_dossiers_script_cuts_files_by_count_and_size(
    tmp_path: Path, judged: tuple[Path, dict[str, tuple[str, str]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    export, fps = judged
    ds = _script("dossiers")
    data = tmp_path / "data"
    (data / "registry").mkdir(parents=True)
    (data / "registry" / "consolidation.yaml").write_text("acts: {}\n", "utf-8")
    for shard in (0, 1):
        argv = ["dossiers.py", "--export", str(export), "--data", str(data), "--review",
                str(tmp_path / "none"), "--max-bytes", "10", "--shard", str(shard), "--shards", "2",
                "--out", str(tmp_path / "out")]  # fmt: skip
        monkeypatch.setattr("sys.argv", argv)
        assert ds.main() == 0
    out = tmp_path / "out"
    assert sorted(p.name for p in out.glob("batch-*.md")) == ["batch-0001.md", "batch-0002.md"]
    rows = [
        json.loads(x)
        for m in sorted(out.glob("manifest-*.jsonl"))
        for x in m.read_text().split("\n")
        if x
    ]
    assert sorted(r["id"] for r in rows) == sorted(fid for fid, _ in fps.values())


def test_the_cap_sentence_is_found_in_the_wording_build_writes_and_in_the_old_one() -> None:
    new = build._AUTOMATIC_BG
    assert "проблемът е най-много" in new and "находка" not in new
    old = new.replace("проблемът", "находката")
    for text in (f"Нещо. {new}", f"Нещо. {old}"):
        assert aireview._CAP_RE["bg"].search(text)
        assert "най-много" not in aireview._swap(text, "bg")
