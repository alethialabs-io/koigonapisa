# SPDX-FileCopyrightText: 2026 Borislav Borisov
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
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

from murtvi.certify import lean
from murtvi.certify import semantics as sem
from murtvi.export.build import split_totals
from murtvi.model import Act, ActKernel, BrokenSince, Index, RefKernel, dump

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


def lake_env() -> tuple[str, dict[str, str]]:
    lake = _lake()
    return lake, {**os.environ, "PATH": f"{Path(lake).parent}:{os.environ.get('PATH', '')}"}


def emit(export: Path, kernel: Path) -> tuple[Index, list[Act], lean.Emitted]:
    """Load the export and write its Lean modules under ``kernel/Corpus``."""
    index, acts = load_export(export)
    out = kernel / "Corpus"
    if out.exists():
        shutil.rmtree(out)
    em = lean.emit(acts, index.asOf, out)
    lean.write(em)
    if em.mismatches:
        raise CertifyError("findings disagree with the data:\n  " + "\n  ".join(em.mismatches))
    return index, acts, em


def build_modules(kernel: Path, mods: list[str], lake: str, env: dict[str, str]) -> set[str]:
    """``lake build`` the modules; the verdict-list modules among them that failed. Any
    other module that fails stops certification."""
    # #6: time and peak memory of the build, and each module's own time, in the log
    timed = (
        ["/usr/bin/time", "-v"]
        if Path("/usr/bin/time").exists() and sys.platform == "linux"
        else []
    )
    t0 = time.monotonic()
    with MemoryPeak() as mem:
        r = subprocess.run(
            [*timed, lake, "build", "-v", *mods], cwd=kernel, env=env, capture_output=True,
            text=True, check=False,
        )  # fmt: skip
    print(f"certify: lake build {time.monotonic() - t0:.0f} s for {len(mods)} modules")
    built = [ln for ln in r.stdout.splitlines() if re.search(r"Built Corpus\.\S+.*\(\d", ln)]
    for line in built:
        print("certify:", line.strip())
    print(f"certify: {len(built)} of {len(mods)} modules built, the rest reused from the cache")
    for line in build_times(built):
        print("certify:", line)
    if mrss := re.search(r"Maximum resident set size \(kbytes\): (\d+)", r.stderr):
        print(f"certify: peak memory {int(mrss.group(1)) / 1024 / 1024:.2f} GB (largest process)")
    if mem.peak is not None:
        print(f"certify: peak memory {mem.peak / 2**30:.2f} GB (whole machine, above the start)")
    failed: set[str] = set()
    if r.returncode != 0:
        failed = failed_modules(r.stdout + "\n" + r.stderr) & set(mods)
        if not failed or not all(is_ref_module(x) for x in failed):
            raise CertifyError(f"lake build failed:\n{r.stdout[-4000:]}\n{r.stderr[-2000:]}")
        # A verdict list that does not build leaves its references unchecked, and the export
        # says so. Findings, timelines and the corpus itself must always build.
        print(f"certify: {len(failed)} verdict-list modules failed: {', '.join(sorted(failed))}")
        print(r.stdout[-4000:])
    return failed


def lean_version(kernel: Path, lake: str, env: dict[str, str]) -> str:
    version = subprocess.run(
        [lake, "env", "lean", "--version"],
        cwd=kernel,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    m = re.search(r"version (\S+?),", version)
    return m.group(1) if m else version


def certify(export: Path, kernel: Path, *, build: bool = True, write: bool = False) -> lean.Emitted:
    disk_guard(kernel)
    index, acts, em = emit(export, kernel)
    if not build:
        return em
    lake, env = lake_env()
    mods = sorted(f"Corpus.{p.stem}" for p in em.files)
    failed = build_modules(kernel, mods, lake, env)
    unchecked = drop_failed(em, failed)
    t1 = time.monotonic()
    axioms = audit_axioms(kernel, em, lake, env, unchecked=unchecked)
    print(f"certify: axiom audit {time.monotonic() - t1:.0f} s")
    bad = {t: a for t, a in axioms.items() if not set(a) <= ALLOWED_AXIOMS}
    if bad:
        raise CertifyError(f"non-standard axioms: {bad}")
    version = lean_version(kernel, lake, env)
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    if write:
        write_back(export, index=index, acts=acts, em=em, version=version, checked=checked,
                   axioms=axioms, unchecked=unchecked)  # fmt: skip
    report_refs(em, unchecked)
    return em


def write_back(
    export: Path,
    *,
    index: Index,
    acts: list[Act],
    em: lean.Emitted,
    version: str,
    checked: str,
    axioms: dict[str, list[str]],
    unchecked: dict[str, str],
) -> None:
    """Proofs, timelines, reference verdicts and the act and index totals, into the export.
    A file is rewritten only when its content changes."""
    for a in acts:
        lean.annotate(a.findings, em, version, checked, axioms)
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
                "lean": version,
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
        annotate_refs(a, em, index.asOf, unchecked, version)
        path = export / "acts" / f"{a.summary.slug}.json"
        text = json.dumps(dump(a), ensure_ascii=False, indent=2) + "\n"
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    kernels = {a.summary.slug: a.summary.kernel for a in acts}
    for s in index.acts:
        s.kernel = kernels.get(s.slug, s.kernel)
    index.totals, index.totalsAutomatic = split_totals(index.acts)
    ipath = export / "index.json"
    itext = json.dumps(dump(index), ensure_ascii=False, indent=2) + "\n"
    if ipath.read_text(encoding="utf-8") != itext:
        ipath.write_text(itext, encoding="utf-8")


def report_refs(em: lean.Emitted, unchecked: dict[str, str]) -> None:
    by = Counter(v["verdict"].split(":")[0] for k, v in em.refs.items() if k not in unchecked)
    print(
        f"certify: references kernel-checked on asOf: {sum(by.values())} "
        f"({', '.join(f'{k} {n}' for k, n in sorted(by.items()))}); "
        f"out of scope {len(em.scope)}; unchecked {len(unchecked)}"
    )
    for line in em.no_finding:
        print(f"certify: judged defective, a deliberate reference, no finding: {line}")


class MemoryPeak:
    """Peak memory in use on the machine while a build runs, above what was in use when it
    started (Linux, ``/proc/meminfo``). It counts every process Lake starts, not just one."""

    def __init__(self) -> None:
        self.peak: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def _used() -> int | None:
        try:
            info = Path("/proc/meminfo").read_text(encoding="utf-8")
        except OSError:
            return None
        kb: dict[str, int] = {}
        for ln in info.splitlines():
            k, _, v = ln.partition(":")
            if v.split():
                kb[k] = int(v.split()[0])
        if "MemTotal" not in kb or "MemAvailable" not in kb:
            return None
        return (kb["MemTotal"] - kb["MemAvailable"]) * 1024

    def __enter__(self) -> MemoryPeak:
        base = self._used()
        if base is None:
            return self
        start: int = base

        def run() -> None:
            top = 0
            while not self._stop.wait(1.0):
                now = self._used()
                if now is not None:
                    top = max(top, now - start)
                    self.peak = top

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()


_KINDS = (
    ("verdict lists, local", re.compile(r"Corpus\.(?:\w+B\d+(?:s\d+)?R|RefsAbsent)")),
    ("verdict lists, restated", re.compile(r"Corpus\.\w+Refs\d+")),
    ("buckets", re.compile(r"Corpus\.\w+B\d+(?:s\d+)?")),
    ("timelines", re.compile(r"Corpus\.\w+Tl\d+")),
)


def build_times(built: list[str]) -> list[str]:
    """Total and slowest build time per kind of module, from Lake's ``Built … (t)`` lines."""
    sums: dict[str, list[tuple[float, str]]] = {}
    for ln in built:
        x = re.search(r"Built (Corpus\.\S+).*\((\d+(?:\.\d+)?)(ms|s)\)", ln)
        if not x:
            continue
        t = float(x.group(2)) / (1000 if x.group(3) == "ms" else 1)
        kind = next((k for k, rx in _KINDS if rx.fullmatch(x.group(1))), "other")
        sums.setdefault(kind, []).append((t, x.group(1)))
    out = []
    for kind, ts in sums.items():
        ts.sort(reverse=True)
        slow = ", ".join(f"{n} {t:.0f} s" for t, n in ts[:3])
        out.append(f"{kind}: {len(ts)} built, {sum(t for t, _ in ts):.0f} s in all; slowest {slow}")
    return out


def is_ref_module(name: str) -> bool:
    return any(rx.fullmatch(name) for _, rx in _KINDS[:2])


def failed_modules(log: str) -> set[str]:
    """Modules Lake reports as failed: ``✖ … Corpus.X``, ``error: …/Corpus/X.lean``, and
    ``- Corpus.X`` in its closing list."""
    out: set[str] = set()
    for ln in log.splitlines():
        if not re.search(r"✖|error|^\s*- ", ln):
            continue
        out |= {f"Corpus.{x}" for x in re.findall(r"Corpus[./](\w+)", ln)}
    return out


def drop_failed(em: lean.Emitted, failed: set[str]) -> dict[str, str]:
    """References whose verdict list did not build: reference id -> why. A restated list
    fails with any local module it restates."""
    bad = {vm for vm, deps in em.ref_deps.items() if vm in failed or deps & failed}
    return {
        rid: f"module {p['module']} did not build"
        for rid, p in em.refs.items()
        if p["module"] in bad
    }


def annotate_refs(
    a: Act, em: lean.Emitted, as_of: str, unchecked: dict[str, str], lean_version: str
) -> None:
    """Each reference's kernel verdict, or why it has none, and the act's totals."""
    counts: Counter[str] = Counter()
    modules: set[str] = set()
    for r in a.references:
        p = em.refs.get(r.id)
        if r.id in em.scope:
            sc = em.scope[r.id]
            r.kernel = RefKernel(
                scope="outside" if sc == "outside" else "spent" if sc == "spent" else "act"
            )
            counts["outOfScope"] += 1
        elif p is None or r.id in unchecked:
            r.kernel = RefKernel(unchecked=unchecked.get(r.id, "not emitted"))
            counts["unchecked"] += 1
        else:
            r.kernel = RefKernel(theorem=p["theorem"], index=p["index"], verdict=p["verdict"])
            counts["checked"] += 1
            counts[p["verdict"].split(":")[0]] += 1
            modules.add(p["module"])
    a.summary.kernel = ActKernel(
        asOf=as_of,
        checked=counts["checked"],
        ok=counts["ok"],
        inactive=counts["inactive"],
        defect=counts["defect"],
        outOfScope=counts["outOfScope"],
        unchecked=counts["unchecked"],
        modules=sorted(modules),
        lemma="Murtvi.ok_of_map",
        leanVersion=lean_version,
    )


def _write_if_changed(path: Path, doc: dict[str, Any]) -> None:
    """Write a timeline; if only its "checked" time would change, leave the file alone."""
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if {**old, "checked": doc["checked"]} == doc:
            return
    path.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")


def audit_axioms(
    kernel: Path,
    em: lean.Emitted,
    lake: str,
    env: dict[str, str],
    *,
    unchecked: dict[str, str] | None = None,
    modules: set[str] | None = None,
) -> dict[str, list[str]]:
    """The axioms of every theorem the export cites, by ``#print axioms``; with ``modules``,
    only of the theorems in those modules (a shard of the build, ``certify.shard``)."""

    def mine(theorem: str) -> bool:
        return modules is None or theorem.rsplit(".", 1)[0] in modules

    timelines = [r["theorem"] for rows in em.timelines.values() for r in rows]
    skip = unchecked or {}
    lists = sorted({p["theorem"] for rid, p in em.refs.items() if rid not in skip})
    timelines = [t for t in timelines + lists if mine(t)]
    proofs = [p for p in em.proofs.values() if mine(p["theorem"])]
    theorems = [t for p in proofs for t in p["theorems"].split()] + timelines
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
    return _axioms_of(r.stdout, proofs, timelines)


def parse_axioms(out: str) -> dict[str, list[str]]:
    """``#print axioms`` reports. Lean wraps a long one over lines (``'Corpus.X.f_…_blame'
    depends on axioms: [propext,⏎ Classical.choice, Quot.sound]``)."""
    found: dict[str, list[str]] = {}
    for m in re.finditer(r"'([^'\n]+)'\s+depends on axioms:\s*\[(.*?)\]", out, re.S):
        found[m.group(1)] = [x.strip() for x in m.group(2).split(",") if x.strip()]
    for m in re.finditer(r"'([^'\n]+)'\s+does not depend on any axioms", out):
        found[m.group(1)] = []
    return found


def _axioms_of(
    stdout: str, proofs: list[dict[str, str]], timelines: list[str]
) -> dict[str, list[str]]:
    found = parse_axioms(stdout)
    # theorem-level: report the union over a finding's theorems under its main theorem name
    out: dict[str, list[str]] = {}
    for p in proofs:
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
