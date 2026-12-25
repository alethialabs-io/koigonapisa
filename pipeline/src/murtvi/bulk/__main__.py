# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""``python -m murtvi.bulk …``: the bulk commands. Heavy ones run on GitHub Actions
(``.github/workflows/bulk.yml``), never on a laptop."""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from murtvi.bulk import census as census_mod
from murtvi.bulk import issues as issues_mod
from murtvi.bulk import recipes as recipes_mod
from murtvi.bulk import scan as scan_mod
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

app = typer.Typer(no_args_is_help=True, add_completion=False)

Data = Annotated[Path, typer.Option(help="Data dir with raw/ and manifests/.")]


def _fetcher(data: Path, interval: float) -> Fetcher:
    (data / "raw").mkdir(parents=True, exist_ok=True)
    (data / "manifests").mkdir(parents=True, exist_ok=True)
    return Fetcher(RawStore(data / "raw"), data / "manifests", PoliteClient(min_interval=interval))


def _index(
    path: Path, as_of: str | None = None
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]], list[dict[str, Any]]]:
    """The law index; with ``as_of``, as it stood that day: a material of a later issue
    (a law promulgated, amended or repealed after it) is left out."""
    recs = [r for r in scan_mod.load(path) if not as_of or (r.get("date") or "") <= as_of]
    by = {r["id_mat"]: r for r in recs}
    ks = [r for r in recs if r["kind"] == "ks"]
    return recs, by, ks


def _html_from(recs: list[dict[str, Any]]) -> tuple[str, tuple[int, int]]:
    first = min((r for r in recs if r.get("date")), key=lambda r: r["date"])
    return first["date"], (first["year"], first["number"])


@app.command()
def issues(
    out: Annotated[Path, typer.Option()],
    data: Data = Path("data"),
    max_pages: Annotated[int | None, typer.Option()] = None,
    interval: Annotated[float, typer.Option(help="Seconds between requests.")] = 2.0,
) -> None:
    """Every ДВ issue (number, date, idObj) from broeveList.faces, always read afresh. When
    ``out`` already lists issues (a crawl that continues an earlier one), the list is read
    from its newest page until a page holds only known issues, and the new ones are added."""
    fx = _fetcher(data, interval)
    known = issues_mod.load(out) if out.exists() and out.stat().st_size else []
    got: list[issues_mod.Issue] = []
    new: list[issues_mod.Issue] = []
    try:
        if known:
            got, new = issues_mod.update(fx, known, max_pages=max_pages)
        else:
            for i in issues_mod.crawl(fx, max_pages=max_pages):
                got.append(i)
    except Exception as exc:  # the issues read so far are still worth keeping
        typer.echo(f"issue list stopped after {len(got) or len(new)} issues: {exc}")
        got = got or [*known, *new]
    if not got:
        raise typer.Exit(1)
    issues_mod.write(got, out)
    got.sort(key=lambda i: i.date)
    typer.echo(
        f"{len(got)} issues, {got[0].date} … {got[-1].date}"
        + (f"; new since the earlier list: {len(new)}"
           + "".join(f"\n  бр. {i.number}/{i.year} ({i.date}) idObj={i.id_obj}" for i in new)
           if known else "")
        + f"; {fx.client.requests_sent} requests"
    )  # fmt: skip


@app.command()
def scan(
    *,
    issues_file: Annotated[Path, typer.Option("--issues")],
    out: Annotated[Path, typer.Option()],
    data: Data = Path("data"),
    since: Annotated[int, typer.Option(help="First year to read.")] = 2003,
    budget_min: Annotated[float, typer.Option(help="Stop cleanly after this many minutes.")] = 300,
    interval: Annotated[float, typer.Option()] = 2.0,
    newest_first: Annotated[bool, typer.Option()] = True,
) -> None:
    """Read every law and КС decision of every issue since ``since`` into the law index."""
    fx = _fetcher(data, interval)
    xs = [i for i in issues_mod.load(issues_file) if i.year >= since]
    xs.sort(key=lambda i: i.date, reverse=newest_first)
    t0 = time.monotonic()
    stats = scan_mod.scan(fx, xs, out, budget_s=budget_min * 60, log=typer.echo)
    typer.echo(f"{stats}; {fx.client.requests_sent} requests in {time.monotonic() - t0:.0f}s")


@app.command()
def remention(
    index: Annotated[Path, typer.Option()],
    data: Data = Path("data"),
) -> None:
    """Read every material's mentions again from the stored bytes (no fetching) and add the
    ones of a law's title with a date in words („Закона за мерките и действията по време на
    извънредното положение, обявено с решение на Народното събрание от 13 март 2020 г., …“),
    which the crawl's reading cut: they reach the census without a new crawl. Only those: the
    rest of today's reading waits for the next crawl, as the index is that crawl's. Rewrites
    ``index`` in place; a material not stored keeps its own."""
    from murtvi.sources import dv  # noqa: PLC0415

    fx = Fetcher(RawStore(data / "raw"), data / "manifests")
    out: list[str] = []
    changed = missing = 0
    for ln in index.read_text(encoding="utf-8").splitlines():
        if not ln:
            continue
        r = json.loads(ln)
        if r.get("kind") != "issue-done" and r.get("id_mat"):
            got = fx.cached("GET", dv.material_url(int(r["id_mat"])))
            if got is None:
                missing += 1
            else:
                lines = dv.parse_material(dv.decode_html(got.content, got.content_type)).lines
                had = list(r.get("mentions") or [])
                seen = {(m["key"], m["line"]) for m in had}
                dated = [
                    asdict(m)
                    for m in scan_mod.mentions(lines)
                    if scan_mod.dated_title(m.name) and (m.key, m.line) not in seen
                ]
                if dated:
                    changed += 1
                    r["mentions"] = had + dated
        out.append(json.dumps(r, ensure_ascii=False))
    index.write_text("\n".join(out) + "\n", encoding="utf-8")
    typer.echo(f"mentions read again: {changed} materials changed, {missing} not stored")


@app.command()
def census(
    index: Annotated[Path, typer.Option()],
    out: Annotated[Path, typer.Option()],
    excluded: Annotated[Path, typer.Option()],
    md: Annotated[Path | None, typer.Option()] = None,
    as_of: Annotated[
        str | None,
        typer.Option(
            "--as-of", help="The index as it stood that day (ISO): later issues left out."
        ),
    ] = None,
) -> None:
    """The laws in force on ``as_of`` (default: the index's last issue), from the law index."""
    recs, _, _ = _index(index, as_of)
    html_from, _ = _html_from(recs)
    acts = census_mod.build(recs)
    keep, left = census_mod.in_force(acts, html_from=html_from)
    census_mod.write(keep, out)
    census_mod.write(left, excluded)
    kinds = Counter(a.kind for a in keep)
    status = Counter(a.status for a in keep)
    html = sum(1 for a in keep if a.base.get("idMat"))
    reasons = Counter(x["reason"].split(":")[0] for x in left)
    typer.echo(f"in force: {len(keep)} {dict(kinds)} {dict(status)}; base in ДВ HTML: {html}; "
               f"left out: {dict(reasons)}; index from {html_from}")  # fmt: skip
    if md:
        lines = [
            f"# Laws in force, {len(keep)} (generated from the ДВ law index)",
            "",
            f"Index: {len(recs)} materials from {html_from}. Kinds: {dict(kinds)}. "
            f"Status: {dict(status)}. "
            f"Base in ДВ HTML: {html}. Left out: {dict(reasons)}.",
            "",
            "| # | Title | Short | Base ДВ | idMat | Last named | Status |",
            "|---:|---|---|---|---:|---|---|",
        ]
        for i, a in enumerate(keep, 1):
            b = a.base
            lines.append(
                f"| {i} | {a.title} | {a.short} | бр. {b.get('number')}/{b.get('year')} | "
                f"{b.get('idMat') or ''} | {a.last_seen} | {a.status} |"
            )
        md.write_text("\n".join(lines) + "\n", encoding="utf-8")


@app.command()
def evaluate(
    index: Annotated[Path, typer.Option()],
    out: Annotated[Path, typer.Option()],
    registry: Annotated[Path, typer.Option()] = Path("data/registry/acts.yaml"),
    recipes: Annotated[Path, typer.Option()] = Path("data/registry/consolidation.yaml"),
) -> None:
    """Score the generator against the hand-made recipes."""
    recs, by, ks = _index(index)
    _, html_issue = _html_from(recs)
    acts = census_mod.build(recs)
    through = max(r["date"] for r in recs if r.get("date"))
    res = recipes_mod.evaluate(acts, by, ks, registry=str(registry), recipes=str(recipes),
                               through=through, html_from=html_issue)  # fmt: skip
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=list), encoding="utf-8")
    t = res["totals"]
    typer.echo(f"totals: {t}")
    typer.echo(f"totals with amending laws of amending laws: {res['totalsWithZid']}")
    for r in res["acts"]:
        if "tp" in r:
            base = "=" if r["base_match"] else "seed" if r["base_curated"] == "seed" else "≠"
            typer.echo(f"{r['slug']:10} curated {r['curated']:3} generated {r['generated']:3} "
                       f"tp {r['tp']:3} fn {len(r['fn']):2} fp {len(r['fp']):2} "
                       f"base {base} unresolved {len(r['unresolved'])}")  # fmt: skip
        else:
            typer.echo(f"{r['slug']:10} {r.get('error')}")


@app.command()
def dryrun(
    *,
    index: Annotated[Path, typer.Option()],
    census_file: Annotated[Path, typer.Option("--census")],
    work: Annotated[Path, typer.Option(help="Work data dir (MURTVI_DATA for the export).")],
    repo_data: Annotated[Path, typer.Option()] = Path("data"),
    n: Annotated[int, typer.Option()] = 20,
    exclude: Annotated[str, typer.Option(help="Shorts to leave out, comma-separated.")] = "ЗКИ",
    out: Annotated[Path, typer.Option()] = Path("dryrun.json"),
    export: Annotated[bool, typer.Option(help="Run the export after the precheck.")] = True,
) -> None:
    """Pick the most cited laws, generate their recipes, export them with the curated acts."""
    from murtvi.bulk import dryrun as dr  # noqa: PLC0415

    recs, by, ks = _index(index)
    acts = census_mod.build(recs)
    acts_by_id = {a.id: a for a in acts}
    keep = [
        census_mod.InForce(**json.loads(x))
        for x in census_file.read_text("utf-8").splitlines()
        if x
    ]
    count, by_act = dr.citations(repo_data / "export" / "acts")
    reg = yaml.safe_load((repo_data / "registry" / "acts.yaml").read_text("utf-8"))["acts"]
    curated_keys = {scan_mod.name_key(a["title"]) for a in reg}
    for a in reg:
        curated_keys |= {scan_mod.name_key(f) for f in a.get("forms") or []}
    chosen, passed = dr.pick(keep, count, curated_keys=curated_keys,
                             exclude=set(filter(None, exclude.split(","))), n=n)  # fmt: skip
    dr.prepare_data(repo_data, work)
    through = max(r["date"] for r in recs if r.get("date"))
    added = dr.add_acts(work, chosen, acts_by_id, by, ks, through=through)
    for a in added:
        a["citations"] = count[scan_mod.name_key(a["title"])]
        a["citedBy"] = sorted(by_act[scan_mod.name_key(a["title"])])
    os.environ["MURTVI_DATA"] = str(work.resolve())
    curated = [a["slug"] for a in reg]
    new = [a["slug"] for a in added]
    t0 = time.monotonic()
    errors = dr.precheck(new)
    t_pre = time.monotonic() - t0
    result: dict[str, Any] = {
        "chosen": [asdict(c) for c in chosen],
        "passed": passed,
        "precheckErrors": errors,
        "precheckSeconds": round(t_pre),
    }
    if export:
        from murtvi.export.build import export as run_export  # noqa: PLC0415

        ok = [s for s in new if s not in errors]
        t1 = time.monotonic()
        try:
            run_export([*curated, *ok], out=work / "export")
        except Exception as exc:
            result["exportError"] = f"{type(exc).__name__}: {exc}"[:600]
        result["exportSeconds"] = round(time.monotonic() - t1)
        result |= dr.report(work / "export", added, errors)
        result["curatedDelta"] = dr.curated_delta(
            repo_data / "export" / "acts", work / "export" / "acts"
        )
    else:
        result["acts"] = added
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in result.get("acts", []):
        keys = ("slug", "short", "citations", "amendments", "units", "references", "steps",
                "failedSteps", "findings", "error")  # fmt: skip
        typer.echo(json.dumps({k: r.get(k) for k in keys}, ensure_ascii=False))


@app.command()
def shorts(
    census_file: Annotated[Path, typer.Option("--census")],
    data: Data,
    out: Annotated[Path, typer.Option()],
    regs: Annotated[
        Path | None, typer.Option(help="regs-wave1.jsonl: its materials are not read.")
    ] = None,
) -> None:
    """Each law in force's short name as official texts write it (bulk.shorts)."""
    from murtvi.bulk import shorts as sh  # noqa: PLC0415

    skip: set[str] | None = None
    if regs is not None and regs.exists():
        skip, keep_ids = set(), set[str]()
        for x in regs.read_text("utf-8").splitlines():
            if x:
                e = json.loads(x)
                ids = {str(a["idMat"]) for a in [e["base"], *e["amendments"]] if a.get("idMat")}
                # a curated правилник's materials were read before the regs index
                (keep_ids if e.get("curated") else skip).update(ids)
        skip -= keep_ids

    keep = [
        census_mod.InForce(**json.loads(x))
        for x in census_file.read_text("utf-8").splitlines()
        if x
    ]
    t0 = time.monotonic()
    found = sh.mine(sh.stored_materials(data, skip), keep)
    chosen = sh.choose(keep, found)
    out.write_text(json.dumps(chosen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    src = Counter(str(v["from"]) for v in chosen.values())
    changed = sum(1 for a in keep if chosen[a.id]["short"] != a.short)
    typer.echo(f"short names: {dict(src)}; {changed} differ from the initials; "
               f"{time.monotonic() - t0:.0f} s")  # fmt: skip
    for a in keep:
        c = chosen[a.id]
        if c["short"] != a.short:
            typer.echo(f"  {a.short} -> {c['short']} ({c['materials']} materials): {a.title}")


@app.command()
def batch(
    *,
    index: Annotated[Path, typer.Option()],
    census_file: Annotated[Path, typer.Option("--census")],
    work: Annotated[Path, typer.Option(help="Work data dir (MURTVI_DATA for the export).")],
    repo_data: Annotated[Path, typer.Option()] = Path("data"),
    exclude: Annotated[str, typer.Option(help="Titles curated elsewhere, comma-separated.")] = "",
    shorts_file: Annotated[
        Path | None, typer.Option("--shorts", help="bulk shorts' output.")
    ] = None,
    limit: Annotated[int, typer.Option(help="At most this many (0: all).")] = 0,
    out: Annotated[Path, typer.Option()] = Path("batch.json"),
    order: Annotated[Path, typer.Option(help="The act list, curated first, one per line.")] = Path(
        "order.txt"
    ),
    as_of: Annotated[
        str | None,
        typer.Option(
            "--as-of", help="The index as it stood that day (ISO): later issues left out."
        ),
    ] = None,
    regs_file: Annotated[
        Path | None,
        typer.Option("--regs", help="The правилници of the regs index (regs-wave1.jsonl)."),
    ] = None,
) -> None:
    """Every law in force with a ДВ HTML base that is not curated: a registry entry
    (``curation: automatic``) and a generated recipe each, in a work copy of data/; the act
    list in corpus order (the curated acts in the order of the committed export first)."""
    from murtvi.bulk import dryrun as dr  # noqa: PLC0415

    recs, by, ks = _index(index, as_of)
    acts = census_mod.build(recs)
    acts_by_id = {a.id: a for a in acts}
    keep = [
        census_mod.InForce(**json.loads(x))
        for x in census_file.read_text("utf-8").splitlines()
        if x
    ]
    reg = yaml.safe_load((repo_data / "registry" / "acts.yaml").read_text("utf-8"))["acts"]
    curated_keys = {scan_mod.name_key(a["title"]) for a in reg}
    for a in reg:
        curated_keys |= {scan_mod.name_key(f) for f in a.get("forms") or []}
        curated_keys |= {scan_mod.name_key(f if isinstance(f, str) else f["title"])
                         for f in a.get("former") or []}  # fmt: skip
    from murtvi.bulk import pre2003 as pre  # noqa: PLC0415

    pdf = pre.load(repo_data / "bulk" / "pre2003.json")
    # a renamed law cut under its former title (ЗСА was cut as the ЗНЦАН of ДВ бр. 113/1999,
    # census facts): the cut of the act is the one made under any of its titles
    for a in keep:
        if (pdf.get(a.id) or {}).get("status") == "ok":
            continue
        prefix = a.id.split(":", 1)[0]
        for f in a.former:
            old = pdf.get(f"{prefix}:{scan_mod.name_key(f['title'])}")
            if old and old.get("status") == "ok":
                pdf[a.id] = {**old, "id": a.id}
                break
    seeds_path = repo_data / "bulk" / "seeds.yaml"
    seeds = yaml.safe_load(seeds_path.read_text("utf-8")) if seeds_path.exists() else {}
    chosen, passed = dr.pick_all(keep, curated_keys=curated_keys, pdf=pdf, seeds=seeds,
                                 exclude=set(filter(None, exclude.split(","))))  # fmt: skip
    if limit:
        chosen = chosen[:limit]
    dr.prepare_data(repo_data, work)
    through = max(r["date"] for r in recs if r.get("date"))
    names: dict[str, str] = {}
    if shorts_file:
        names = {k: v["short"] for k, v in json.loads(shorts_file.read_text("utf-8")).items()}
    added = dr.add_acts(work, chosen, acts_by_id, by, ks, through=through,
                        curation="automatic", shorts=names, pdf=pdf,
                        seeds=seeds)  # fmt: skip
    curated = curated_order(repo_data, [a["slug"] for a in reg])
    regs_added: list[dict[str, Any]] = []
    regs_passed: list[dict[str, Any]] = []
    if regs_file:
        # each law's slug by its census id: the laws just added, and the curated ones by title
        law_slugs = {a["id"]: a["slug"] for a in added}
        cur_by_key: dict[str, str] = {}
        for a in reg:
            for t in [a["title"], *(a.get("forms") or [])]:
                cur_by_key.setdefault(scan_mod.name_key(t), a["slug"])
        for a in keep:
            if a.id not in law_slugs:
                for t in [a.title, *a.names]:
                    if (s := cur_by_key.get(scan_mod.name_key(t))) is not None:
                        law_slugs[a.id] = s
                        break
        entries = [json.loads(x) for x in regs_file.read_text("utf-8").splitlines() if x]
        # the правилници held back after review against ДВ, by short name, with the reason
        holds_path = regs_file.parent / "regs-holds.yaml"
        holds = yaml.safe_load(holds_path.read_text("utf-8")) or {} if holds_path.exists() else {}
        entries = [{**e, "hold": holds.get(e["id"]) or holds.get(e["short"])} for e in entries]
        from murtvi.bulk import decrees as dc  # noqa: PLC0415

        regs_pdf = dc.load(repo_data / "bulk" / "regs-pre2003.json")
        regs_added, regs_passed = dr.add_regs(work, entries, law_slugs=law_slugs, as_of=as_of,
                                              pdf=regs_pdf)  # fmt: skip
    order.write_text(
        "\n".join([*curated, *(a["slug"] for a in added), *(a["slug"] for a in regs_added)]) + "\n",
        "utf-8",
    )
    doc = {"added": added, "notBuilt": passed, "curated": curated,
           "regs": regs_added, "regsNotBuilt": regs_passed}  # fmt: skip
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    reasons = Counter(x["reason"] for x in passed)
    typer.echo(f"{len(added)} laws added (automatic), {len(curated)} curated; "
               f"not built: {dict(reasons)}")  # fmt: skip
    if regs_file:
        typer.echo(f"{len(regs_added)} правилници added (automatic); not built:")
        for x in regs_passed:
            typer.echo(f"  {x['short']}: {x['reason']}")


@app.command()
def pre2003(
    *,
    index: Annotated[Path, typer.Option()],
    census_file: Annotated[Path, typer.Option("--census")],
    issues_file: Annotated[Path, typer.Option("--issues")],
    data: Data = Path("data"),
    repo_data: Annotated[Path, typer.Option(help="Where the texts and the manifest go.")] = Path(
        "data"
    ),
    manifest: Annotated[Path, typer.Option()] = Path("data/bulk/pre2003.json"),
    interval: Annotated[float, typer.Option()] = 2.5,
    ocr: Annotated[bool, typer.Option(help="Read scans with OCR (bulk.ocr).")] = False,
    only: Annotated[str, typer.Option(help="Census ids or shorts, comma-separated.")] = "",
    exclude: Annotated[str, typer.Option(help="Titles curated elsewhere, comma-separated.")] = "",
    probe: Annotated[int, typer.Option(help="Print where an issue page links files; exit.")] = 0,
    show: Annotated[
        str, typer.Option(help="YEAR-NUMBER[:REGEX] …: print an issue's acts and lines; exit.")
    ] = "",
    pages: Annotated[
        Path | None,
        typer.Option(
            help="With --show: each issue's OCR text and sha256 per page, and the "
            "images of the pages its REGEX matches, under this folder."
        ),
    ] = None,
) -> None:
    """Every law in force promulgated before ДВ HTML, not curated: its base and its amending
    acts before 2003 cut from the issue PDFs (bulk.pre2003), or the reason it is held back."""
    import re  # noqa: PLC0415

    from murtvi.bulk import pre2003 as pre  # noqa: PLC0415
    from murtvi.bulk.dryrun import is_partial, pick_all  # noqa: PLC0415
    from murtvi.parse.dvpdf import issue_text  # noqa: PLC0415
    from murtvi.sources import dv  # noqa: PLC0415

    if probe:
        fx = _fetcher(data, interval)
        fx.refetch_missing = True
        for url in [dv.issue_url(probe)] if probe > 0 else [issues_mod.LIST_URL]:
            f = fx.get(url)
            html = dv.decode_html(f.content, f.content_type)
            typer.echo(f"{url}: {len(html)} chars")
            for m in list(re.finditer(r"(?i)изтегл|idFileAtt|fileUpload|\.pdf", html))[:12]:
                typer.echo(repr(html[max(0, m.start() - 400) : m.end() + 400]))
        return

    if show:
        fx = _fetcher(data, interval)
        fx.refetch_missing = True
        ocr_show = None
        if ocr:
            from murtvi.bulk.ocr import ocr_texts  # noqa: PLC0415

            ocr_show = ocr_texts
        rd = pre.Reader(fx, issues_mod.load(issues_file), text_of=issue_text, ocr=ocr_show,
                        text_columns=lambda p: issue_text(p, columns=True), log=typer.echo,
                        known=pre.known_files(manifest),
                        hand=pre.hand_texts(manifest.parent.parent / "dvpdf" / "hand"))  # fmt: skip
        for spec in show.split():
            key, _, pat = spec.partition(":")
            key, _, span = key.partition("@")  # „1998-153@6103-6937“: those lines whole
            col = 1 if key.endswith("c") else 0  # „1998-58c“: the column order
            y, n = (int(x) for x in key.rstrip("c").split("-"))
            ip = rd.issue(n, y)
            if pages is not None and (n, y) in rd._path:
                from murtvi.bulk.ocr import ocr_pages  # noqa: PLC0415

                ocr_pages(rd._path[(n, y)], pages / f"{y}-{n:03}", pat or "(?!)")
            raw, vocab, bs = rd._get(ip, col)
            typer.echo(f"\n## бр. {n}/{y}: {len(raw)} lines, {len(bs)} acts: "
                       f"{[(b.i0, b.i1, b.closed, b.title[:80]) for b in bs]}")  # fmt: skip
            for b in bs:
                c = pre.cut(raw, b, (n, y), vocab, amending=False)
                arts = [x[:40] for x in c.lines if re.match(r"^(?:Чл\.|§)\s*\d", x)]
                typer.echo(f"   cut {b.index} {b.title[:50]}: {c.problems[:4]} :: {arts[:60]}")
            rx = re.compile(pat or r"(?i)у\s?к\s?а\s?з|обнародва|председател", re.I)
            near = sorted({j for i, x in enumerate(raw) if rx.search(x)
                           for j in range(i - 2, i + 3) if 0 <= j < len(raw)})  # fmt: skip
            if span:
                lo, hi = (int(x) for x in span.split("-"))
                near = list(range(max(0, lo), min(len(raw), hi + 1)))
            for j in near[: 2000 if span else 160]:
                typer.echo(f"{j:6} {raw[j][:200]}")
        return

    recs, _, _ = _index(index)
    acts = {a.id: a for a in census_mod.build(recs)}
    keep = [
        census_mod.InForce(**json.loads(x))
        for x in census_file.read_text("utf-8").splitlines()
        if x
    ]
    reg = yaml.safe_load((repo_data / "registry" / "acts.yaml").read_text("utf-8"))["acts"]
    picked, passed = pick_all(keep, curated_keys=_curated_keys(reg),
                              exclude=set(filter(None, exclude.split(","))))  # fmt: skip
    # the laws without a base in ДВ HTML: held back, or partial acts (before 1989), whose
    # amendments before 2003 are cut here too
    todo_ids = {p["id"] for p in passed if "curated" not in p["reason"]}
    todo_ids |= {a.id for a in picked if is_partial(a)}
    todo = [a for a in keep if a.id in todo_ids]
    if only:
        want = set(only.split(","))
        todo = [a for a in todo if a.id in want or a.short in want]
    ocr_fn = None
    if ocr:
        from murtvi.bulk.ocr import ocr_texts  # noqa: PLC0415

        ocr_fn = ocr_texts
    fx = _fetcher(data, interval)
    fx.refetch_missing = True  # the committed manifests name pages a runner's store may lack
    rd = pre.Reader(fx, issues_mod.load(issues_file), text_of=issue_text, ocr=ocr_fn,
                    text_columns=lambda p: issue_text(p, columns=True),
                    log=typer.echo, known=pre.known_files(manifest),
                        hand=pre.hand_texts(manifest.parent.parent / "dvpdf" / "hand"))  # fmt: skip
    t0 = time.monotonic()
    results = []
    for a in todo:
        r = pre.build_one(a, acts[a.id], rd)
        results.append(r)
        typer.echo(f"{r.status:4} {a.short:12} {a.base.get('number')}/{a.base.get('year')} "
                   f"amendments={len(r.amendments)} unresolved={len(r.unresolved)} "
                   f"{r.reason or ''}")  # fmt: skip
        for k, v in r.problems.items():
            typer.echo(f"     {k}: {'; '.join(v)[:700]}")
    pre.write(results, rd, repo_data, manifest, keep_others=bool(only))
    st = Counter(r.status for r in results)
    typer.echo(f"{len(results)} laws: {dict(st)}; {len(rd.pdfs)} issues; "
               f"{rd.fx.client.requests_sent} requests, {time.monotonic() - t0:.0f} s")  # fmt: skip


@app.command("regs-pre2003")
def regs_pre2003(
    *,
    issues_file: Annotated[Path, typer.Option("--issues")],
    data: Data = Path("data"),
    repo_data: Annotated[Path, typer.Option(help="Where the texts and the manifest go.")] = Path(
        "data"
    ),
    wave1_file: Annotated[Path, typer.Option("--wave1")] = Path("../data/bulk/regs-wave1.jsonl"),
    laws: Annotated[Path, typer.Option()] = Path("../data/bulk/in-force.jsonl"),
    manifest: Annotated[Path, typer.Option()] = Path("data/bulk/regs-pre2003.json"),
    interval: Annotated[float, typer.Option()] = 2.5,
    only: Annotated[str, typer.Option(help="Census ids or shorts, comma-separated.")] = "",
) -> None:
    """The правилници за прилагане promulgated before ДВ HTML (2003): the base and the
    amending decrees before 2003 cut from the issue PDFs (bulk.decrees), or the reason each
    is held back."""
    from murtvi.bulk import decrees as dc  # noqa: PLC0415
    from murtvi.bulk import pre2003 as pre  # noqa: PLC0415
    from murtvi.bulk import regs  # noqa: PLC0415
    from murtvi.parse.dvpdf import issue_text  # noqa: PLC0415

    entries = [json.loads(x) for x in wave1_file.read_text("utf-8").splitlines() if x]
    todo = [e for e in entries if not e["base"].get("html") and not e.get("curated")]
    if only:
        want = set(only.split(","))
        todo = [e for e in todo if e["id"] in want or e["short"] in want]
    names: list[str] = []
    for x in laws.read_text("utf-8").splitlines():
        if x:
            lw = json.loads(x)
            names += [lw["title"], *lw.get("names", [])]
            names += [f["title"] if isinstance(f, dict) else f for f in lw.get("former", [])]
    dc.LAWS = frozenset(regs._law_key(n) for n in names)
    known = pre.known_files(repo_data / "bulk" / "pre2003.json") | pre.known_files(manifest)
    fx = _fetcher(data, interval)
    fx.refetch_missing = True
    rd = pre.Reader(fx, issues_mod.load(issues_file), text_of=issue_text,
                    text_columns=lambda p: issue_text(p, columns=True), log=typer.echo,
                    known=known, hand=pre.hand_texts(repo_data / "dvpdf" / "hand"))  # fmt: skip
    ex_path = repo_data / "bulk" / "regs-pre2003-explained.yaml"
    explained = (yaml.safe_load(ex_path.read_text("utf-8")) or {}) if ex_path.exists() else {}
    cutter = dc.Cutter(rd, explained)
    results = []
    for e in todo:
        r = cutter.build(e)
        results.append(r)
        typer.echo(f"{r.status:4} {r.short:12} {e['base'].get('number')}/{e['base'].get('year')} "
                   f"amendments={len(r.amendments)} {r.reason or ''}")  # fmt: skip
        for k, v in r.problems.items():
            typer.echo(f"     {k}: {'; '.join(v)[:500]}")
    dc.write(results, cutter, repo_data, manifest)
    typer.echo(f"{len(results)} правилници: {dict(Counter(r.status for r in results))}; "
               f"{len(rd.pdfs)} issues; {rd.fx.client.requests_sent} requests")  # fmt: skip


@app.command("regs-contents")
def regs_contents(
    *,
    issues_file: Annotated[Path, typer.Option("--issues")],
    out: Annotated[Path, typer.Option()],
    data: Data = Path("data"),
    since: Annotated[int, typer.Option()] = 2003,
    interval: Annotated[float, typer.Option()] = 2.5,
) -> None:
    """Every подзаконов акт material of the issue contents, classified by its title
    (:mod:`murtvi.bulk.regs`). Cache-first: on the crawl's stored contents nothing is sent."""
    from murtvi.bulk import regs  # noqa: PLC0415

    fx = _fetcher(data, interval)
    xs = [i for i in issues_mod.load(issues_file) if i.year >= since]
    n = 0
    with out.open("w", encoding="utf-8") as fh:
        for r in regs.contents(fx, xs, log=typer.echo):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    typer.echo(f"{n} materials; {fx.client.requests_sent} requests")


@app.command("regs-scan")
def regs_scan(
    *,
    contents: Annotated[Path, typer.Option()],
    out: Annotated[Path, typer.Option()],
    data: Data = Path("data"),
    budget_min: Annotated[float, typer.Option()] = 300,
    interval: Annotated[float, typer.Option()] = 2.5,
    wave1: Annotated[
        bool, typer.Option(help="Also read the amendments of правилници за прилагане.")
    ] = True,
    index: Annotated[
        bool,
        typer.Option(
            "--index",
            help="The regs index (wave 0b): every amendment, budget decree, correction and ВАС "
            "ruling too, the Council of Ministers first; a text read before without its "
            "mentions is read again from the stored bytes.",
        ),
    ] = False,
) -> None:
    """Read the texts of the base, repeal and omnibus materials (and, with ``--wave1``, the
    amendments of the правилници за прилагане), newest first."""
    from murtvi.bulk import regs  # noqa: PLC0415

    fx = _fetcher(data, interval)
    rows = [json.loads(x) for x in contents.read_text(encoding="utf-8").splitlines() if x]
    rows.sort(key=lambda r: r["date"], reverse=True)
    if index:
        rows.sort(key=regs.read_priority)
    also = {
        r["id_mat"] for r in rows if r["op"] == "amend" and r["kind"] == "правилник за прилагане"
    }
    t0 = time.monotonic()
    stats = regs.scan(fx, rows, out, also=also if wave1 else None, budget_s=budget_min * 60,
                      ops=regs.INDEX_OPS if index else regs.READ_OPS,
                      log=typer.echo)  # fmt: skip
    typer.echo(f"{stats}; {fx.client.requests_sent} requests in {time.monotonic() - t0:.0f}s")


@app.command("regs-census")
def regs_census(
    *,
    contents: Annotated[Path, typer.Option()],
    reads: Annotated[Path | None, typer.Option()] = None,
    out: Annotated[Path, typer.Option()],
) -> None:
    """The подзаконови актове in force, by kind, issuer and era (JSON Lines, one act a line)."""
    from murtvi.bulk import regs  # noqa: PLC0415

    rows = [json.loads(x) for x in contents.read_text(encoding="utf-8").splitlines() if x]
    rd: dict[int, dict[str, Any]] = {}
    if reads and reads.exists():
        for x in reads.read_text(encoding="utf-8").splitlines():
            if x:
                d = json.loads(x)
                rd[d["id_mat"]] = d
    acts = regs.census(rows, rd)
    with out.open("w", encoding="utf-8") as fh:
        for a in acts:
            fh.write(json.dumps({**asdict(a), "in_force": a.in_force, "era": a.era},
                                ensure_ascii=False) + "\n")  # fmt: skip
    c = regs.counts(acts)
    for k, v in sorted(c.items()):
        typer.echo(f"{v:5} {' | '.join(k)}")
    typer.echo(f"{len(acts)} acts, {sum(a.in_force for a in acts)} in force; {len(rd)} texts read")


@app.command("regs-wave1")
def regs_wave1(
    *,
    contents: Annotated[Path, typer.Option()],
    reads: Annotated[Path, typer.Option()],
    laws: Annotated[Path, typer.Option()] = Path("../data/bulk/in-force.jsonl"),
    registry: Annotated[Path, typer.Option()] = Path("../data/registry/acts.yaml"),
    out: Annotated[Path, typer.Option()] = Path("../data/bulk/regs-wave1.jsonl"),
) -> None:
    """Wave 1: the правилници за прилагане in force of the laws in the census."""
    from murtvi.bulk import regs  # noqa: PLC0415

    rows = [json.loads(x) for x in contents.read_text(encoding="utf-8").splitlines() if x]
    rd = {
        (d := json.loads(x))["id_mat"]: d
        for x in reads.read_text(encoding="utf-8").splitlines()
        if x
    }
    lw = [json.loads(x) for x in laws.read_text(encoding="utf-8").splitlines() if x]
    reg = yaml.safe_load(registry.read_text("utf-8"))["acts"]
    cur = {regs._law_key(a["title"]): a["slug"] for a in reg if a.get("kind") == "pravilnik"}
    entries = regs.wave1(regs.census(rows, rd), lw, rd, cur)
    with out.open("w", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    html = sum(1 for e in entries if e["base"]["html"])
    typer.echo(f"{len(entries)} правилници за прилагане in force; base in ДВ HTML: {html}; "
               f"curated: {sorted(e['curated'] for e in entries if e['curated'])}")  # fmt: skip


@app.command("regs-index")
def regs_index(
    *,
    contents: Annotated[Path, typer.Option()],
    reads: Annotated[Path, typer.Option()],
    wave1_file: Annotated[Path, typer.Option("--wave1")] = Path("../data/bulk/regs-wave1.jsonl"),
    out: Annotated[Path | None, typer.Option(help="Default: --wave1, rewritten.")] = None,
    laws: Annotated[
        Path,
        typer.Option(help="The laws in force (bulk census): each law's names and former titles."),
    ] = Path("../data/bulk/in-force.jsonl"),
) -> None:
    """Wave 0b: each wave-1 правилник's full amendment list from the regs index (its own
    amending materials, other decrees' §§ that amend it, corrections, ВАС rulings), the
    issues of its history notes left unexplained, and any repeal."""
    from collections import defaultdict  # noqa: PLC0415

    from murtvi.bulk import regs  # noqa: PLC0415

    rows = [json.loads(x) for x in contents.read_text(encoding="utf-8").splitlines() if x]
    rd = {
        (d := json.loads(x))["id_mat"]: d
        for x in reads.read_text(encoding="utf-8").splitlines()
        if x
    }
    by_issue: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_issue[(r["number"], r["year"])].append(r)
    entries = [json.loads(x) for x in wave1_file.read_text(encoding="utf-8").splitlines() if x]
    # issues one material's history note misprints, read against ДВ, by the act's short name
    errs_path = wave1_file.parent / "regs-note-errors.yaml"
    errs = yaml.safe_load(errs_path.read_text("utf-8")) or {} if errs_path.exists() else {}
    # each law's names and former titles: a правилник is named after its law as it was then
    law_names: dict[str, list[str]] = {}
    if laws.exists():
        for ln in laws.read_text(encoding="utf-8").splitlines():
            if ln:
                lw = json.loads(ln)
                law_names[lw["id"]] = list(
                    dict.fromkeys(
                        [
                            lw["title"],
                            *lw.get("names", []),
                            *(
                                f["title"] if isinstance(f, dict) else f
                                for f in lw.get("former", [])
                            ),
                        ]
                    )
                )
    # materials that change words in every act of the Council, read against ДВ
    bl_path = wave1_file.parent / "regs-blanket.yaml"
    blanket: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for x in (yaml.safe_load(bl_path.read_text("utf-8")) or []) if bl_path.exists() else []:
        n_, y_ = (int(v) for v in str(x["issue"]).split("/"))
        blanket[(n_, y_)].append(
            {"idMat": int(x["idMat"]), "act": x["act"], "evidence": x["evidence"]}
        )
    # materials that amend a правилник by an abbreviation they give it, read against ДВ
    ab_path = wave1_file.parent / "regs-abbrevs.yaml"
    abbrevs = (yaml.safe_load(ab_path.read_text("utf-8")) or {}) if ab_path.exists() else {}
    law_keys = frozenset(regs._law_key(n) for ns in law_names.values() for n in ns) or None
    done = []
    for e in entries:
        if e.get("basis") in law_names:
            e["lawNames"] = law_names[e["basis"]]
        mis: dict[tuple[int, int, int], str] = {
            (
                int(x["idMat"]),
                int(str(x["issue"]).split("/")[0]),
                int(str(x["issue"]).split("/")[1]),
            ): (f"бр. {x['issue']} in idMat={x['idMat']}: {x['evidence']}")
            for x in errs.get(e["short"], [])
        }
        e.pop("noteMisprints", None)
        e.pop("blanket", None)
        x = regs.index_entry(
            e,
            rows,
            rd,
            by_issue=by_issue,
            misprints=mis,
            laws=law_keys,
            blanket=blanket,
            abbrevs=abbrevs.get(e["short"]),
        )
        done.append(x)
        via = Counter(v for a in x["amendments"] for v in a["via"])
        rep = f"; REPEAL? {[r['idMat'] for r in x['repeals']]}" if x["repeals"] else ""
        typer.echo(f"{x['short']:14} {len(e['amendments']):3} by title -> "
                   f"{len(x['amendments']):3} {dict(via)}; unresolved "
                   f"{x['unresolved'] or '-'}{rep}")  # fmt: skip
    with (out or wave1_file).open("w", encoding="utf-8") as fh:
        for x in done:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    typer.echo(f"{len(rd)} texts read; {sum(len(x['amendments']) for x in done)} amending "
               f"materials of {len(done)} правилници")  # fmt: skip


def _curated_keys(reg: list[dict[str, Any]]) -> set[str]:
    keys = {scan_mod.name_key(a["title"]) for a in reg}
    for a in reg:
        keys |= {scan_mod.name_key(f) for f in a.get("forms") or []}
        keys |= {scan_mod.name_key(f if isinstance(f, str) else f["title"])
                 for f in a.get("former") or []}  # fmt: skip
    return keys


def curated_order(repo_data: Path, slugs: list[str]) -> list[str]:
    """The curated acts in corpus order: a law before its правилник (``basis``), otherwise
    the registry's order."""
    reg = yaml.safe_load((repo_data / "registry" / "acts.yaml").read_text("utf-8"))["acts"]
    basis = {a["slug"]: a.get("basis") for a in reg}
    out: list[str] = []
    for s in slugs:
        b = basis.get(s)
        if b and b in slugs and b not in out:
            out.append(b)
        if s not in out:
            out.append(s)
    return out


if __name__ == "__main__":
    app()
