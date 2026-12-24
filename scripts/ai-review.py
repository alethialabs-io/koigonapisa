#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Check and merge AI review verdicts (docs/REVIEW-AI.md).

    ai-review.py check [FILE.jsonl …] [--dossiers DIR] [--export DIR]
        Every line of the given files (default: data/review/ai/*.jsonl) against the schema.
        --dossiers: each evidence quote must occur, verbatim up to white space, in a block of
        the finding's dossier headed by the evidence's ДВ issue (an error if not; a warning when
        the finding's dossier is not there). --export: an id the export does not have, or a
        fingerprint that is not the finding's (stale), is a warning.
    ai-review.py merge --dossiers DIR FILE.jsonl …
        Check the files, then append their lines to data/review/ai/<act>.jsonl (the act from
        the dossiers' manifest), skipping lines already there. Nothing is written on an error.

Exit status 1 on any error; warnings never fail. The schema check and merge need only the
standard library; --export imports murtvi (run with the pipeline's Python).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "data" / "review" / "ai"
FIELDS = {"id", "fingerprint", "verdict", "reason", "evidence", "reviewer", "date"}
VERDICTS = ("holds", "false", "unsettled")
ISSUE_RE = re.compile(r"ДВ бр\. (\d+)/(\d{4})")
MAX_QUOTE = 200
MAX_REASON = 600


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def schema_errors(v: Any) -> list[str]:
    if not isinstance(v, dict):
        return ["not a JSON object"]
    errs = []
    if set(v) != FIELDS:
        missing, extra = FIELDS - set(v), set(v) - FIELDS
        errs += [f"missing {sorted(missing)}"] if missing else []
        errs += [f"unknown fields {sorted(extra)}"] if extra else []
    if not isinstance(v.get("id"), str) or not v.get("id"):
        errs.append("id: a finding id")
    if not isinstance(v.get("fingerprint"), str) or not re.fullmatch(r"[0-9a-f]{16}", v["fingerprint"]):
        errs.append("fingerprint: 16 hex digits, as the dossier gives it")
    if v.get("verdict") not in VERDICTS:
        errs.append(f"verdict: one of {', '.join(VERDICTS)}")
    r = v.get("reason")
    if not isinstance(r, str) or not r.strip() or len(r) > MAX_REASON:
        errs.append(f"reason: one or two plain sentences (1–{MAX_REASON} characters)")
    ev = v.get("evidence")
    if not isinstance(ev, list):
        errs.append("evidence: a list")
        ev = []
    if v.get("verdict") in ("holds", "false") and not ev:
        errs.append("evidence: at least one quote for holds or false")
    for k, e in enumerate(ev):
        if not isinstance(e, dict) or set(e) != {"dv", "quote"}:
            errs.append(f"evidence[{k}]: {{dv, quote}}")
            continue
        if not isinstance(e["dv"], str) or not ISSUE_RE.fullmatch(e["dv"]):
            errs.append(f"evidence[{k}].dv: „ДВ бр. N/YYYY“, as the dossier's heading gives it")
        q = e["quote"]
        if not isinstance(q, str) or not q.strip() or len(q) > MAX_QUOTE:
            errs.append(f"evidence[{k}].quote: 1–{MAX_QUOTE} characters")
    if v.get("reviewer") != "claude":
        errs.append("reviewer: \"claude\"")
    d = v.get("date")
    try:
        if not isinstance(d, str) or dt.date.fromisoformat(d) > dt.date.today() + dt.timedelta(days=1):
            raise ValueError
    except ValueError:
        errs.append("date: YYYY-MM-DD, not in the future")
    return errs


# --------------------------------------------------------------------------- dossiers


def dossier_blocks(dossiers: Path) -> tuple[dict[str, list[tuple[str, str]]], dict[str, str]]:
    """Per finding id: (heading, normalised text) of each block of its dossier; and the
    finding's act from the manifests."""
    blocks: dict[str, list[tuple[str, str]]] = {}
    acts: dict[str, str] = {}
    for m in sorted(dossiers.glob("manifest*.jsonl")):
        for line in m.read_text("utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                acts[row["id"]] = row["act"]
    for p in sorted(dossiers.glob("batch-*.md")):
        # (finding id, heading, lines) of each block; a new block at every heading
        parts: list[tuple[str | None, str, list[str]]] = [(None, "", [])]
        for ln in p.read_text("utf-8").splitlines():
            m = re.match(r"## `([^`]+)`$", ln)
            if m:
                parts.append((m.group(1), "", []))
            elif ln.startswith("#"):
                parts.append((parts[-1][0], ln, []))
            else:
                parts[-1][2].append(ln[1:].lstrip() if ln.startswith(">") else ln)
        same: list[tuple[str, str]] = []
        for fid, head, buf in parts:
            if fid is not None:
                blocks.setdefault(fid, []).append((head, norm(" ".join(buf))))
                same += [(fid, m.group(1)) for ln in buf if (m := re.match(r"- same as `([^`]+)` above", ln))]
        # „same as `<id>` above“: that finding's blocks are this one's too
        for fid, first in same:
            blocks[fid] = blocks[fid] + [b for b in blocks.get(first, []) if b not in blocks[fid]]
    return blocks, acts


def quote_errors(v: dict, blocks: dict[str, list[tuple[str, str]]]) -> tuple[list[str], list[str]]:
    if v["id"] not in blocks:
        return [], [f"{v['id']}: no dossier among --dossiers; quotes not checked"]
    errs = []
    for k, e in enumerate(v["evidence"]):
        want = norm(e["quote"])
        heads = [(h, t) for h, t in blocks[v["id"]] if e["dv"] in h]
        if not heads:
            errs.append(f"evidence[{k}]: the dossier has no block headed {e['dv']}")
        elif not any(want in t for _, t in heads):
            errs.append(f"evidence[{k}]: quote not found in the dossier's {e['dv']} block(s): „{want[:80]}“")
    return errs, []


# --------------------------------------------------------------------------- check / merge


def read_lines(files: Iterable[Path]) -> list[tuple[str, int, Any]]:
    out = []
    for p in files:
        for n, line in enumerate(p.read_text("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append((str(p), n, json.loads(line)))
            except json.JSONDecodeError as ex:
                out.append((str(p), n, ex))
    return out


def check(files: list[Path], dossiers: Path | None, export: Path | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    blocks, _ = dossier_blocks(dossiers) if dossiers else ({}, {})
    fps: dict[str, tuple[str, str]] | None = None
    if export:
        fps = export_fingerprints(export)
    for path, n, v in read_lines(files):
        where = f"{path}:{n}"
        if isinstance(v, Exception):
            errors.append(f"{where}: not JSON ({v})")
            continue
        errs = schema_errors(v)
        errors += [f"{where}: {e}" for e in errs]
        if errs:
            continue
        if dossiers:
            e2, w2 = quote_errors(v, blocks)
            errors += [f"{where}: {e}" for e in e2]
            warnings += [f"{where}: {w}" for w in w2]
        if fps is not None:
            if v["id"] not in fps:
                warnings.append(f"{where}: {v['id']} is not a finding of the export")
            else:
                act, fp = fps[v["id"]]
                if fp != v["fingerprint"]:
                    warnings.append(f"{where}: {v['id']} stale (the export's fingerprint is {fp})")
                if Path(path).parent.resolve() == STORE.resolve() and Path(path).stem != act:
                    errors.append(f"{where}: {v['id']} belongs in {act}.jsonl")
    return errors, warnings


def export_fingerprints(export: Path) -> dict[str, tuple[str, str]]:
    sys.path.insert(0, str(ROOT / "pipeline" / "src"))
    from murtvi.export import aireview  # noqa: PLC0415

    cache: dict[str, dict | None] = {}

    def units_of(act: str) -> dict | None:
        if act not in cache:
            p = export / "acts" / f"{act}.json"
            cache[act] = ({u["slug"]: u for u in json.loads(p.read_text("utf-8"))["units"]}
                          if p.exists() else None)  # fmt: skip
        return cache[act]

    out = {}
    for p in sorted((export / "acts").glob("*.json")):
        for f in json.loads(p.read_text("utf-8")).get("findings", []):
            out[f["id"]] = (f["act"], aireview.finding_fingerprint(f, units_of))
    return out


def merge(files: list[Path], dossiers: Path, store: Path = STORE) -> int:
    _, acts = dossier_blocks(dossiers)
    lines = [(p, n, v) for p, n, v in read_lines(files)]
    unknown = [f"{p}:{n}: {v['id']} is in no manifest of {dossiers}" for p, n, v in lines
               if isinstance(v, dict) and v.get("id") not in acts]  # fmt: skip
    if unknown:
        print("\n".join(unknown), file=sys.stderr)
        return 1
    added = 0
    store.mkdir(parents=True, exist_ok=True)
    by_act: dict[str, list[str]] = {}
    for _, _, v in lines:
        by_act.setdefault(acts[v["id"]], []).append(json.dumps(v, ensure_ascii=False))
    for act, new in sorted(by_act.items()):
        p = store / f"{act}.jsonl"
        have = set(p.read_text("utf-8").splitlines()) if p.exists() else set()
        fresh = [x for x in new if x not in have]
        if fresh:
            with p.open("a", encoding="utf-8") as fh:
                fh.write("".join(x + "\n" for x in fresh))
            added += len(fresh)
    print(f"merged {added} verdict lines into {len(by_act)} act files under {store}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("files", type=Path, nargs="*")
    c.add_argument("--dossiers", type=Path)
    c.add_argument("--export", type=Path)
    m = sub.add_parser("merge")
    m.add_argument("files", type=Path, nargs="+")
    m.add_argument("--dossiers", type=Path, required=True)
    m.add_argument("--store", type=Path, default=STORE)
    a = ap.parse_args()
    files = a.files or sorted(STORE.glob("*.jsonl"))
    errors, warnings = check(files, a.dossiers, getattr(a, "export", None))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    n = sum(1 for _ in read_lines(files))
    print(f"{n} verdict lines in {len(files)} files: {len(errors)} errors, {len(warnings)} warnings",
          file=sys.stderr)
    if errors:
        return 1
    if a.cmd == "merge":
        return merge(files, a.dossiers, a.store)
    return 0


if __name__ == "__main__":
    sys.exit(main())
