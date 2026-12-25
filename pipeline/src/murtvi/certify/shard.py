# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Certification split across runners (docs/SCALE.md, ``.github/workflows/scale.yml``).

The generated modules (``lean.emit``) fall in three layers by what they import:

1. ``Acts``, every bucket ``<Act>B<n>`` and its local verdict lists ``<Act>B<n>R``, and
   ``RefsAbsent``: they import ``Acts`` and at most their own bucket. Cut by act, so a
   shard keeps the same acts from run to run (and its build cache stays useful).
2. ``Facts``: the corpus, joined from every bucket. One runner.
3. Each act's findings ``<Act>``, timelines ``<Act>Tl<n>`` and restated verdict lists
   ``<Act>Refs<n>``: they import ``Facts``. Cut by module.

``plan`` emits the modules once and writes the cut; ``build`` builds one shard of a
layer (with the earlier layers' build products unpacked into ``.lake``) and, in layer 3,
audits the axioms of its theorems; ``join`` takes every shard's result and writes the
proofs into the export exactly as ``murtvi certify --write`` does (``run.write_back``).
Lake decides from its traces what is up to date, so a shard rebuilds nothing another
shard built::

    python -m murtvi.certify.shard plan --export E --kernel K --out W --shards1 16 --shards3 16
    python -m murtvi.certify.shard build --work W --layer 1 --shard 0 --kernel K
    python -m murtvi.certify.shard build --work W --layer 2 --shard 0 --kernel K
    python -m murtvi.certify.shard build --work W --layer 3 --shard 5 --kernel K
    python -m murtvi.certify.shard join --work W --results R --export E --kernel K
"""

from __future__ import annotations

import datetime as dt
import json
import pickle
import re
import sys
import tarfile
import time
from pathlib import Path
from typing import Annotated, Any

import typer

from murtvi.certify import lean
from murtvi.certify import run as cr

app = typer.Typer(no_args_is_help=True, add_completion=False)

LIB = "Corpus"


def layer_of(stem: str, text: str) -> int:
    """1, 2 or 3, from the module's own imports."""
    if stem == "Facts":
        return 2
    return 3 if f"import {LIB}.Facts" in text else 1


def act_of(stem: str, pascals: list[str]) -> str:
    """The act a module belongs to: the longest act name it starts with (``Acts`` and
    ``RefsAbsent`` belong to none)."""
    if stem in ("Acts", "RefsAbsent", "Facts"):
        return ""
    best = ""
    for p in pascals:
        if (
            stem.startswith(p)
            and len(p) > len(best)
            and re.fullmatch(r"(?:B\d+(?:s\d+)?R?|Tl\d+|Refs\d+)?", stem[len(p) :])
        ):
            best = p
    return best


def cut(weights: dict[str, int], groups: dict[str, list[str]], shards: int) -> list[list[str]]:
    """Groups of modules, heaviest first, to the lightest shard; empty shards dropped."""
    load = [0] * max(1, shards)
    out: list[list[str]] = [[] for _ in load]
    for _, mods in sorted(groups.items(), key=lambda kv: (-sum(weights[m] for m in kv[1]), kv[0])):
        i = min(range(len(load)), key=lambda j: (load[j], j))
        out[i] += sorted(mods)
        load[i] += sum(weights[m] for m in mods)
    return [x for x in out if x]


def make_plan(em: lean.Emitted, shards1: int, shards3: int) -> dict[str, Any]:
    pascals = [lean.pascal(s) for s in em.act_ids]
    weights: dict[str, int] = {}
    layer: dict[str, int] = {}
    for p, text in em.files.items():
        weights[p.stem] = len(text.encode("utf-8"))
        layer[p.stem] = layer_of(p.stem, text)
    g1: dict[str, list[str]] = {}
    g3: dict[str, list[str]] = {}
    for m, k in layer.items():
        if k == 1 and m != "Acts":
            g1.setdefault(act_of(m, pascals) or m, []).append(m)
        elif k == 3:
            g3.setdefault(m, []).append(m)
    l1 = cut(weights, g1, shards1)
    for x in l1:
        x.insert(0, "Acts")  # every shard builds it (it is small); all the same bytes
    return {
        "layers": {"1": l1, "2": [["Facts"]], "3": cut(weights, g3, shards3)},
        "modules": len(layer),
        "bytes": sum(weights.values()),
    }


def matrix(n: int) -> str:
    return json.dumps(list(range(n)))


@app.command()
def plan(
    *,
    export: Annotated[Path, typer.Option()],
    kernel: Annotated[Path, typer.Option()],
    work: Annotated[Path, typer.Option(help="Where the plan and the emitted proofs go.")],
    shards1: Annotated[int, typer.Option()] = 16,
    shards3: Annotated[int, typer.Option()] = 16,
    github_output: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Emit the Lean modules into ``kernel/Corpus`` and cut them into shards."""
    t0 = time.monotonic()
    _, _, em = cr.emit(export.resolve(), kernel.resolve())
    doc = make_plan(em, shards1, shards3)
    work.mkdir(parents=True, exist_ok=True)
    (work / "plan.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    em.files = {p: "" for p in em.files}  # the sources travel as files, not in the pickle
    with (work / "emitted.pkl").open("wb") as f:
        pickle.dump(em, f, protocol=pickle.HIGHEST_PROTOCOL)
    n1, n3 = len(doc["layers"]["1"]), len(doc["layers"]["3"])
    typer.echo(
        f"plan: {doc['modules']} modules, {doc['bytes'] / 2**20:.0f} MiB of Lean; "
        f"layer 1 in {n1} shards, layer 3 in {n3}; {time.monotonic() - t0:.0f} s"
    )
    for k in ("1", "3"):
        for i, mods in enumerate(doc["layers"][k]):
            typer.echo(f"plan: layer {k} shard {i}: {len(mods)} modules")
    if github_output:
        with github_output.open("a", encoding="utf-8") as f:
            f.write(f"layer1={matrix(n1)}\nlayer3={matrix(n3)}\n")


def pack(kernel: Path, stems: set[str], out: Path) -> int:
    """The build products of ``stems`` (``.olean``, ``.ilean``, traces, hashes, ``.c``)
    into a tarball, paths relative to the kernel, times kept (Lake reads its traces)."""
    n = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz") as tar:
        for p in sorted((kernel / ".lake" / "build").rglob("*")):
            if p.is_file() and p.parent.name == LIB and p.name.split(".")[0] in stems:
                tar.add(p, arcname=str(p.relative_to(kernel)))
                n += 1
    return n


def unpack(kernel: Path, products: Path) -> int:
    n = 0
    for t in sorted(products.rglob("*.tar.gz")):
        with tarfile.open(t, "r:gz") as tar:
            tar.extractall(kernel, filter="data")
            n += 1
    return n


@app.command()
def build(
    *,
    work: Annotated[Path, typer.Option()],
    kernel: Annotated[Path, typer.Option()],
    layer: Annotated[int, typer.Option()],
    shard: Annotated[int, typer.Option()],
    products: Annotated[Path | None, typer.Option(help="Earlier layers' tarballs.")] = None,
    out: Annotated[Path | None, typer.Option(help="Directory for this shard's outputs.")] = None,
) -> None:
    """Build one shard of a layer. Layers 1 and 2 pack their build products for the
    next layer; layer 3 audits its theorems' axioms. Each writes ``result-<layer>-<shard>.json``
    (the verdict-list modules that failed, the axioms)."""
    kernel = kernel.resolve()
    doc = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    mods = doc["layers"][str(layer)][shard]
    if products is not None:
        typer.echo(f"unpacked {unpack(kernel, products)} tarballs of earlier layers")
    lake, env = cr.lake_env()
    names = [f"{LIB}.{m}" for m in mods]
    failed = cr.build_modules(kernel, names, lake, env)
    result: dict[str, Any] = {"layer": layer, "shard": shard, "modules": names,
                              "failed": sorted(failed)}  # fmt: skip
    out = out or work / "out"
    out.mkdir(parents=True, exist_ok=True)
    if layer in (1, 2):
        n = pack(
            kernel,
            {m for m in mods if f"{LIB}.{m}" not in failed},
            out / f"l{layer}-{shard}.tar.gz",
        )
        typer.echo(f"packed {n} build products")
    else:
        with (work / "emitted.pkl").open("rb") as f:
            em: lean.Emitted = pickle.load(f)  # our own, from the plan job
        # a verdict list whose local lists failed in layer 1 fails here too
        unchecked = cr.drop_failed(em, failed)
        t1 = time.monotonic()
        result["axioms"] = cr.audit_axioms(
            kernel, em, lake, env, unchecked=unchecked, modules=set(names)
        )
        typer.echo(f"certify: axiom audit {time.monotonic() - t1:.0f} s, "
                   f"{len(result['axioms'])} theorems")  # fmt: skip
        result["lean"] = cr.lean_version(kernel, lake, env)
    (out / f"result-{layer}-{shard}.json").write_text(
        json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8"
    )


@app.command()
def join(
    *,
    work: Annotated[Path, typer.Option()],
    results: Annotated[Path, typer.Option(help="Every shard's result-*.json, any depth.")],
    export: Annotated[Path, typer.Option()],
    write: Annotated[bool, typer.Option()] = True,
) -> None:
    """Check that every shard of every layer reported, and write the proofs into the export
    (as ``murtvi certify --write``)."""
    doc = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    got: dict[tuple[int, int], dict[str, Any]] = {}
    for p in sorted(results.rglob("result-*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        got[(r["layer"], r["shard"])] = r
    want = {(int(k), i) for k, shards in doc["layers"].items() for i in range(len(shards))}
    if missing := sorted(want - set(got)):
        raise typer.BadParameter(f"no result from shards (layer, shard) {missing}")
    with (work / "emitted.pkl").open("rb") as f:
        em: lean.Emitted = pickle.load(f)  # our own, from the plan job
    failed: set[str] = set()
    axioms: dict[str, list[str]] = {}
    versions: set[str] = set()
    for r in got.values():
        failed |= set(r["failed"])
        axioms |= r.get("axioms", {})
        if "lean" in r:
            versions.add(r["lean"])
    if len(versions) != 1:
        raise cr.CertifyError(f"shards ran different Lean versions: {versions}")
    if failed:
        print(f"certify: {len(failed)} verdict-list modules failed: {', '.join(sorted(failed))}")
    unchecked = cr.drop_failed(em, failed)
    # every theorem the export will cite has its axioms from some shard
    need = {p["theorem"] for p in em.proofs.values()}
    need |= {r["theorem"] for rows in em.timelines.values() for r in rows}
    need |= {p["theorem"] for rid, p in em.refs.items() if rid not in unchecked}
    if lost := sorted(need - set(axioms)):
        raise cr.CertifyError(f"no axiom report for {len(lost)} theorems, e.g. {lost[:5]}")
    bad = {t: a for t, a in axioms.items() if not set(a) <= cr.ALLOWED_AXIOMS}
    if bad:
        raise cr.CertifyError(f"non-standard axioms: {bad}")
    index, acts = cr.load_export(export)
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    if write:
        cr.write_back(export, index=index, acts=acts, em=em, version=versions.pop(),
                      checked=checked, axioms=axioms, unchecked=unchecked)  # fmt: skip
    cr.report_refs(em, unchecked)
    print(f"certify: {len(em.proofs)} findings kernel-checked, from {len(got)} shards")


if __name__ == "__main__":
    sys.exit(app())
