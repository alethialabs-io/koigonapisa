# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The export split across runners (docs/SCALE.md, ``.github/workflows/scale.yml``).

``plan`` cuts the act list into shards (a правилник stays with its law, whose units it
reads); ``prepare`` rebuilds one shard's acts from ДВ and extracts their references, the
costly part, and pickles them; ``judge`` loads every shard, in the list's order, and judges
and writes the export exactly as ``murtvi export`` does (``build.judge_all``)::

    python -m murtvi.export.shard plan --shards 16 --out plan.json zzd gpk …
    python -m murtvi.export.shard prepare --plan plan.json --shard 3 --out prep/3.pkl
    python -m murtvi.export.shard judge --plan plan.json --prep prep --out ../data/export
"""

from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path
from typing import Annotated

import typer

from murtvi import config
from murtvi.export.build import Prepared, judge_all, load_recipes, on_day, prepare_all
from murtvi.model import HeldBack
from murtvi.refs.registry import Registry, load_registry
from murtvi.sources.dv import issue_pdf_url, material_url
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

app = typer.Typer(no_args_is_help=True, add_completion=False)


def cut(
    slugs: list[str], registry: Registry, weights: dict[str, int], shards: int
) -> list[list[str]]:
    """At most ``shards`` lists of acts, each in the order of ``slugs``. A правилник goes
    with its law when the law is in the list; groups go, heaviest first, to the lightest
    shard (the same list always gives the same cut)."""
    basis = {a.slug: a.basis for a in registry.acts if a.basis}
    order = {s: i for i, s in enumerate(slugs)}
    head: dict[str, str] = {}
    for s in slugs:
        b = basis.get(s)
        head[s] = head.get(b, b) if b in order and order[b] < order[s] else s
    groups: dict[str, list[str]] = {}
    for s in slugs:
        groups.setdefault(head[s], []).append(s)
    load = [0] * max(1, shards)
    out: list[list[str]] = [[] for _ in load]
    for _, members in sorted(
        groups.items(), key=lambda kv: (-sum(weights.get(m, 1) for m in kv[1]), order[kv[0]])
    ):
        i = min(range(len(load)), key=lambda j: (load[j], j))
        out[i] += members
        load[i] += sum(weights.get(m, 1) for m in members)
    return [sorted(x, key=order.__getitem__) for x in out if x]


@app.command()
def plan(
    slugs: Annotated[list[str], typer.Argument(help="Act slugs, in corpus order.")],
    out: Annotated[Path, typer.Option()],
    shards: Annotated[int, typer.Option()] = 16,
    as_of: Annotated[str | None, typer.Option("--as-of")] = None,
) -> None:
    """Cut the act list into shards; weight = amending sources in the recipe. ``as_of``:
    the day to judge on; default the published export's (``config.default_as_of``)."""
    recipes = load_recipes()
    missing = [s for s in slugs if s not in recipes]
    if missing:
        raise typer.BadParameter(f"no consolidation recipe for {missing}")
    day = as_of or config.default_as_of()
    weights = {s: 4 + len(on_day(recipes[s], day).amendments) for s in slugs}
    parts = cut(slugs, load_registry(), weights, shards)
    doc = {
        "asOf": day,
        "order": slugs,
        "shards": parts,
        "weights": [sum(weights[s] for s in p) for p in parts],
    }
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    typer.echo(f"{len(slugs)} acts in {len(parts)} shards, weights {doc['weights']}")


@app.command()
def prefetch(
    plan_file: Annotated[Path, typer.Option("--plan")],
    interval: Annotated[float, typer.Option(help="Seconds between requests.")] = 2.5,
) -> None:
    """Fetch, on one runner, every ДВ page the shards will read (bases and amendments) that
    the raw store lacks, at a polite rate; the shards then read them from the store."""
    doc = json.loads(plan_file.read_text(encoding="utf-8"))
    recipes = load_recipes()
    fx = Fetcher(RawStore(config.raw_dir()), config.manifests_dir(),
                 PoliteClient(min_interval=interval), refetch_missing=True)  # fmt: skip
    urls: list[str] = []
    for slug in doc["order"]:
        r = on_day(recipes[slug], doc["asOf"])
        for spec in [r.base, *r.amendments]:
            if "pdf" in spec:
                urls.append(issue_pdf_url(int(spec["pdf"]["idFileAtt"])))
            elif spec.get("idMat"):
                urls.append(material_url(int(spec["idMat"])))
    fetched = failed = 0
    for url in dict.fromkeys(urls):
        try:
            if not fx.get(url).cached:
                fetched += 1
        except Exception as exc:  # a page that cannot be read fails its act, later
            failed += 1
            typer.echo(f"prefetch: {url}: {type(exc).__name__}: {exc}")
    typer.echo(f"prefetch: {len(set(urls))} pages, {fetched} fetched, {failed} failed, "
               f"{fx.client.requests_sent} requests")  # fmt: skip


@app.command()
def prepare(
    plan_file: Annotated[Path, typer.Option("--plan")],
    shard: Annotated[int, typer.Option()],
    out: Annotated[Path, typer.Option()],
) -> None:
    """Rebuild one shard's acts from ДВ and pickle them for ``judge``."""
    doc = json.loads(plan_file.read_text(encoding="utf-8"))
    slugs = doc["shards"][shard]
    t0 = time.monotonic()
    errors: dict[str, str] = {}
    prepared = prepare_all(
        slugs,
        as_of=doc["asOf"],
        fetcher=Fetcher(RawStore(config.raw_dir()), config.manifests_dir()),
        registry=load_registry(),
        errors=errors,
    )
    for slug, err in errors.items():
        typer.echo(f"{slug}: not built: {err}")
    (out.parent / f"errors-{shard}.json").parent.mkdir(parents=True, exist_ok=True)
    (out.parent / f"errors-{shard}.json").write_text(
        json.dumps(errors, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for p in prepared:
        typer.echo(f"{p.c.slug}: {len(p.units)} units, {len(p.refs)} references, "
                   f"{len(p.c.step_log())} steps ({len(p.c.failed)} not applied)")  # fmt: skip
    out.parent.mkdir(parents=True, exist_ok=True)
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 100000))
    with out.open("wb") as f:
        pickle.dump(prepared, f, protocol=pickle.HIGHEST_PROTOCOL)
    typer.echo(f"shard {shard}: {len(slugs)} acts in {time.monotonic() - t0:.0f} s, "
               f"{out.stat().st_size / 2**20:.0f} MiB pickled")  # fmt: skip


@app.command()
def judge(
    *,
    plan_file: Annotated[Path, typer.Option("--plan")],
    prep: Annotated[Path, typer.Option(help="Directory with every shard's pickle.")],
    out: Annotated[Path, typer.Option(help="Export directory to write.")],
    batch: Annotated[Path | None, typer.Option(help="bulk batch's batch.json")] = None,
    shard: Annotated[int | None, typer.Option(help="Judge only this shard's acts.")] = None,
    shards: Annotated[int, typer.Option(help="Judging shards (with --shard).")] = 1,
    index_only: Annotated[bool, typer.Option(help="Write only index and graph.")] = False,
) -> None:
    """Judge every act against all of them and write the export (as ``murtvi export``).
    Automatic acts that failed to build, or were not built (``batch``), are listed in the
    index as held back."""
    doc = json.loads(plan_file.read_text(encoding="utf-8"))
    reg = load_registry()
    held: list[HeldBack] = []
    for e in sorted(prep.rglob("errors-*.json")):
        for slug, err in json.loads(e.read_text(encoding="utf-8")).items():
            ra = reg.get(slug)
            held.append(HeldBack(slug=slug, title=ra.title, short=ra.short,
                                 reason="build-error", detail=err))  # fmt: skip
    if batch is not None:
        for x in json.loads(batch.read_text(encoding="utf-8")).get("notBuilt", []):
            why = x["reason"]
            if why.startswith("promulgated"):
                held.append(HeldBack(title=x["title"], short=x["short"],
                                     reason="no-html-base", detail=why))  # fmt: skip
            elif why.startswith("promulgation not found"):
                held.append(HeldBack(title=x["title"], short=x["short"],
                                     reason="no-base", detail=why))  # fmt: skip
    failed = {h.slug for h in held if h.reason == "build-error"}
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 100000))
    by: dict[str, Prepared] = {}
    for pkl in sorted(prep.rglob("*.pkl")):
        with pkl.open("rb") as fh:
            for p in pickle.load(fh):  # our own pickles, from this run
                by[p.c.slug] = p
    missing = [s for s in doc["order"] if s not in by and s not in failed]
    if missing:
        raise typer.BadParameter(f"no prepared act for {missing}")
    t0 = time.monotonic()
    order = [s for s in doc["order"] if s in by]
    only: set[str] | None = None
    if index_only:
        only = set()
    elif shard is not None:
        weights = {s: len(by[s].refs) + len(by[s].units) for s in order}
        only = set(cut(order, reg, weights, shards)[shard]) if shard < shards else set()
    res = judge_all([by[s] for s in order], out=out, as_of=doc["asOf"], extra_held=held,
                    only=only, write_index=shard is None)  # fmt: skip
    for a, c in zip(res.acts, res.consolidated, strict=True):
        kinds: dict[str, int] = {}
        for f in a.findings:
            kinds[f"{f.kind}/{f.tier}"] = kinds.get(f"{f.kind}/{f.tier}", 0) + 1
        typer.echo(
            f"{a.summary.slug}: {len(c.history.sources) - 1} amending sources, "
            f"{len(c.step_log())} ops ({len(c.failed)} not applied), {len(a.units)} units, "
            f"{len(a.references)} references, findings {kinds or 'none'}, "
            f"deliberate {len(a.deliberate or [])}, health {a.summary.health.score}"
        )
    if shard is not None:
        typer.echo(f"judged shard {shard}: {len(res.acts)} acts in {time.monotonic() - t0:.0f} s")
        return
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    for h in index.get("heldBack") or []:
        typer.echo(f"held back: {h.get('slug') or h['short']}: {h['reason']}: {h.get('detail')}")
    typer.echo(f"judged {len(res.acts)} acts in {time.monotonic() - t0:.0f} s; wrote {res.out}")


if __name__ == "__main__":
    app()
