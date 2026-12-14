# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Run the certify stage end to end: emit Lean, build with Lake, audit axioms, annotate."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from murtvi.certify import lean
from murtvi.certify import semantics as sem
from murtvi.model import Act, BrokenSince, Index, dump

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


class CertifyError(RuntimeError):
    pass


def _lake() -> str:
    found = shutil.which("lake") or str(Path.home() / ".elan" / "bin" / "lake")
    if not Path(found).exists():
        raise CertifyError("lake not found: install elan (https://github.com/leanprover/elan)")
    return found


def load_export(export: Path) -> tuple[Index, list[Act]]:
    index = Index.model_validate_json((export / "index.json").read_text(encoding="utf-8"))
    acts = [
        Act.model_validate_json(p.read_text(encoding="utf-8"))
        for p in sorted((export / "acts").glob("*.json"))
    ]
    return index, acts


MIN_FREE_GIB = float(os.environ.get("MURTVI_MIN_FREE_GB", "5"))
"""Certify refuses to start below this much free disk (shared machines run many sessions)."""


def disk_guard(path: Path) -> None:
    # The kernel directory may not exist yet (tests certify into a fresh tmp dir).
    while not path.exists() and path != path.parent:
        path = path.parent
    free = shutil.disk_usage(path).free / 2**30
    if free < MIN_FREE_GIB:
        raise CertifyError(f"only {free:.1f} GiB free (< {MIN_FREE_GIB:g} GiB); free space first")


def certify(export: Path, kernel: Path, *, build: bool = True, write: bool = False) -> lean.Emitted:
    disk_guard(kernel)
    index, acts = load_export(export)
    out = kernel / "Corpus"
    if out.exists():
        shutil.rmtree(out)
    em = lean.emit(acts, index.asOf, out)
    lean.write(em)
    if em.mismatches:
        raise CertifyError("findings disagree with the data:\n  " + "\n  ".join(em.mismatches))
    if not build:
        return em
    lake = _lake()
    env = {**os.environ, "PATH": f"{Path(lake).parent}:{os.environ.get('PATH', '')}"}
    mods = sorted(f"Corpus.{p.stem}" for p in em.files)
    # #6: time and peak memory of the build, and each module's own time, in the log
    timed = (
        ["/usr/bin/time", "-v"]
        if Path("/usr/bin/time").exists() and sys.platform == "linux"
        else []
    )
    t0 = time.monotonic()
    r = subprocess.run(
        [*timed, lake, "build", "-v", *mods], cwd=kernel, env=env, capture_output=True,
        text=True, check=False,
    )  # fmt: skip
    print(f"certify: lake build {time.monotonic() - t0:.0f} s for {len(mods)} modules")
    built = [ln for ln in r.stdout.splitlines() if re.search(r"Built Corpus\.\S+.*\(\d", ln)]
    for line in built:
        print("certify:", line.strip())
    print(f"certify: {len(built)} of {len(mods)} modules built, the rest reused from the cache")
    if mrss := re.search(r"Maximum resident set size \(kbytes\): (\d+)", r.stderr):
        print(f"certify: peak memory {int(mrss.group(1)) / 1024 / 1024:.2f} GB")
    if r.returncode != 0:
        raise CertifyError(f"lake build failed:\n{r.stdout[-4000:]}\n{r.stderr[-2000:]}")
    t1 = time.monotonic()
    axioms = audit_axioms(kernel, em, lake, env)
    print(f"certify: axiom audit {time.monotonic() - t1:.0f} s")
    bad = {t: a for t, a in axioms.items() if not set(a) <= ALLOWED_AXIOMS}
    if bad:
        raise CertifyError(f"non-standard axioms: {bad}")
    version = subprocess.run(
        [lake, "env", "lean", "--version"],
        cwd=kernel,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    m = re.search(r"version (\S+?),", version)
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    if write:
        for a in acts:
            lean.annotate(a.findings, em, m.group(1) if m else version, checked, axioms)
            for f in a.findings:
                p = em.proofs.get(f.id)
                if p and p["brokenSince"]:
                    cause = f.brokenSince.cause if f.brokenSince else None
                    f.brokenSince = BrokenSince(date=p["brokenSince"], cause=cause)
            rows = em.timelines.get(a.summary.slug, [])
            if rows:
                tl = export / "timelines" / f"{a.summary.slug}.json"
                tl.parent.mkdir(parents=True, exist_ok=True)
                doc = {
                    "act": a.summary.slug,
                    "lean": m.group(1) if m else version,
                    "checked": checked,
                    "lemma": "Murtvi.timeline_at",
                    "units": [
                        {
                            "unit": r["unit"],
                            "theorem": r["theorem"],
                            "timeline": [
                                [
                                    (sem.EPOCH + dt.timedelta(days=b)).isoformat(),
                                    v if isinstance(v, str) else f"defect:{v[1]}",
                                ]
                                for b, v in r["table"]
                            ],
                        }
                        for r in rows
                    ],
                }
                _write_if_changed(tl, doc)
            path = export / "acts" / f"{a.summary.slug}.json"
            text = json.dumps(dump(a), ensure_ascii=False, indent=2) + "\n"
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                path.write_text(text, encoding="utf-8")
    return em


def _write_if_changed(path: Path, doc: dict[str, Any]) -> None:
    """Write a timeline; if only its "checked" time would change, leave the file alone."""
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if {**old, "checked": doc["checked"]} == doc:
            return
    path.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")


def audit_axioms(
    kernel: Path, em: lean.Emitted, lake: str, env: dict[str, str]
) -> dict[str, list[str]]:
    timelines = [r["theorem"] for rows in em.timelines.values() for r in rows]
    theorems = [t for p in em.proofs.values() for t in p["theorems"].split()] + timelines
    if not theorems:
        return {}
    mods = sorted({t.rsplit(".", 1)[0] for t in theorems})
    src = "\n".join([*(f"import {m}" for m in mods), *(f"#print axioms {t}" for t in theorems)])
    tmp = kernel / ".lake" / "certify-axioms.lean"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(src, encoding="utf-8")
    r = subprocess.run(
        [lake, "env", "lean", str(tmp)],
        cwd=kernel,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise CertifyError(f"axiom audit failed: {r.stdout}\n{r.stderr}")
    found: dict[str, list[str]] = {}
    for line in r.stdout.splitlines():
        m = re.match(r"'(.+?)' depends on axioms: \[(.*)\]", line)
        if m:
            found[m.group(1)] = [x.strip() for x in m.group(2).split(",") if x.strip()]
        m2 = re.match(r"'(.+?)' does not depend on any axioms", line)
        if m2:
            found[m2.group(1)] = []
    # theorem-level: report the union over a finding's theorems under its main theorem name
    out: dict[str, list[str]] = {}
    for p in em.proofs.values():
        ax: set[str] = set()
        for t in p["theorems"].split():
            if t not in found:
                raise CertifyError(f"no axiom report for {t}")
            ax |= set(found[t])
        out[p["theorem"]] = sorted(ax)
    for t in timelines:
        if t not in found:
            raise CertifyError(f"no axiom report for {t}")
        out[t] = sorted(found[t])
    return out
