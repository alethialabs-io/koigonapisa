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
from pathlib import Path

from murtvi.certify import lean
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


def certify(export: Path, kernel: Path, *, build: bool = True, write: bool = False) -> lean.Emitted:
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
    mods = ["Corpus.Facts", *sorted({p["module"] for p in em.proofs.values()})]
    r = subprocess.run(
        [lake, "build", *mods], cwd=kernel, env=env, capture_output=True, text=True, check=False
    )
    if r.returncode != 0:
        raise CertifyError(f"lake build failed:\n{r.stdout[-4000:]}\n{r.stderr[-2000:]}")
    axioms = audit_axioms(kernel, em, lake, env)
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
            path = export / "acts" / f"{a.summary.slug}.json"
            path.write_text(
                json.dumps(dump(a), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    return em


def audit_axioms(
    kernel: Path, em: lean.Emitted, lake: str, env: dict[str, str]
) -> dict[str, list[str]]:
    theorems = [t for p in em.proofs.values() for t in p["theorems"].split()]
    if not theorems:
        return {}
    mods = sorted({p["module"] for p in em.proofs.values()})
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
    return out
