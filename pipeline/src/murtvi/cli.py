# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""``murtvi`` command line.

Every ``fetch`` goes through the manifest: a URL already fetched is served from
``data/raw`` and never requested again unless ``--refresh`` is given.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Annotated, Any

import typer

from murtvi import blast, config, lawyers, review, watch
from murtvi.certify.run import CertifyError, certify
from murtvi.export.build import export, load_recipes
from murtvi.model import DvIssue, Interval, dump
from murtvi.parse.amending import classify_act, extract_in_force
from murtvi.parse.dvpdf import issue_text, pdf_material_lines
from murtvi.parse.normalize import normalize_text
from murtvi.parse.seed import sha256_text
from murtvi.parse.structure import ParsedAct, parse_structure, to_schema_units
from murtvi.refs.extract import extract_refs, to_references
from murtvi.refs.registry import load_registry
from murtvi.sources import constcourt, dv, parliament
from murtvi.sources.fetcher import Fetched, Fetcher
from murtvi.store import RawStore
from murtvi.timeline import in_force_date

app = typer.Typer(no_args_is_help=True, help="koigonapisa.bg ingestion pipeline.")
fetch_app = typer.Typer(no_args_is_help=True, help="Fetch official sources (cache-first).")
parse_app = typer.Typer(no_args_is_help=True, help="Parse fetched material.")
app.add_typer(fetch_app, name="fetch")
app.add_typer(parse_app, name="parse")
review_app = typer.Typer(no_args_is_help=True, help="Human review rounds (review/README.md).")
app.add_typer(review_app, name="review")

Refresh = Annotated[bool, typer.Option("--refresh", help="Fetch again even if in the manifest.")]


def _fetcher(refresh: bool = False, refetch_missing: bool = False) -> Fetcher:
    return Fetcher(
        RawStore(config.raw_dir()),
        config.manifests_dir(),
        refresh=refresh,
        refetch_missing=refetch_missing,
    )


def _emit(obj: Any) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def _status(f: Fetched) -> None:
    state = "cached" if f.cached else "fetched"
    typer.echo(f"{state} {f.entry.method} {f.entry.url} sha256={f.sha256} size={f.entry.size}",
               err=True)  # fmt: skip


# --------------------------------------------------------------------------- fetch


@fetch_app.command("parliament-acts")
def fetch_parliament_acts(
    assembly: Annotated[int | None, typer.Option(help="Народно събрание id (A_ns_id).")] = None,
    refresh: Refresh = False,
) -> None:
    """Adopted laws of the current (or given) Народно събрание."""
    f, acts = parliament.fetch_acts(_fetcher(refresh), assembly)
    _status(f)
    _emit([a.model_dump() for a in acts])


@fetch_app.command("parliament-act")
def fetch_parliament_act(act_id: int, refresh: Refresh = False) -> None:
    """One adopted law, incl. L_Act_dv_ID (= ДВ idObj). Word-HTML body omitted from output."""
    f, act = parliament.fetch_act(_fetcher(refresh), act_id)
    _status(f)
    _emit(act.model_dump(include={"id", "title", "bill_title", "date", "date2", "dv_number",
                                  "dv_year", "dv_id", "sign"}))  # fmt: skip


@fetch_app.command("assemblies")
def fetch_assemblies(refresh: Refresh = False) -> None:
    f, items = parliament.fetch_assemblies(_fetcher(refresh))
    _status(f)
    _emit([a.model_dump() for a in items])


@fetch_app.command("dv-issue")
def fetch_dv_issue(idobj: int, refresh: Refresh = False) -> None:
    """ДВ issue table of contents (materials with idMat)."""
    f, toc = dv.fetch_issue(_fetcher(refresh), idobj)
    _status(f)
    _emit({"idObj": idobj, **asdict(toc)})


@fetch_app.command("dv-material")
def fetch_dv_material(idmat: int, refresh: Refresh = False) -> None:
    """One ДВ material (Word-HTML act text)."""
    f, mat = dv.fetch_material(_fetcher(refresh), idmat)
    _status(f)
    d = asdict(mat)
    d["lines"] = len(mat.lines)
    _emit({"idMat": idmat, **d})


@fetch_app.command("dv-rss")
def fetch_dv_rss(refresh: Refresh = False) -> None:
    f, items = dv.fetch_rss(_fetcher(refresh))
    _status(f)
    _emit([asdict(i) for i in items])


@fetch_app.command("constcourt-index")
def fetch_constcourt_index(
    refresh: Refresh = False,
    limit: Annotated[int | None, typer.Option(help="Print only the first N entries.")] = None,
) -> None:
    """All Constitutional Court acts with their Диспозитив (one ~2 MB page)."""
    f, entries = constcourt.fetch_index(_fetcher(refresh))
    _status(f)
    typer.echo(f"{len(entries)} acts", err=True)
    _emit([asdict(e) for e in entries[:limit]])


@fetch_app.command("constcourt-act")
def fetch_constcourt_act(act_id: int, refresh: Refresh = False) -> None:
    f, act = constcourt.fetch_act(_fetcher(refresh), act_id)
    _status(f)
    d = asdict(act)
    d["lines"] = len(act.lines)
    _emit({"act_id": act_id, **d})


# --------------------------------------------------------------------------- parse


def _act_json(a: ParsedAct, mat: dv.Material) -> dict[str, Any]:
    out: dict[str, Any] = {
        "title": a.title,
        "kind": a.kind,
        "amending": a.amending,
        "amends": a.amends,
        "historyNote": a.history_note,
        "units": [
            {
                "slug": u.slug,
                "label": u.label,
                "parent": u.parent,
                "heading": u.heading,
                "text": u.text,
                "quoted": u.quoted or None,
                "line": u.line,
            }
            for u in a.units
        ],
        "closing": a.closing,
        "annexes": [{"title": x.title, "lines": len(x.lines)} for x in a.annexes],
        "inForce": [o.to_json() for o in extract_in_force(a)],
    }
    if a.amending:
        out["operations"] = [o.to_json() for o in classify_act(a)]
    if mat.issue_date:
        published = mat.issue_date
        default, _ = in_force_date(published, None, None)  # ЗНА чл. 40, ал. 1, as the timeline
        issue = DvIssue(year=int(published[:4]), number=mat.issue_number or 0, date=published)
        out["schemaUnits"] = [
            dump(u) for u in to_schema_units(a, published=published, in_force=default, dv=issue)
        ]
    return out


@parse_app.command("dv-material")
def parse_dv_material(
    idmat: Annotated[int | None, typer.Argument(help="idMat (fetched cache-first).")] = None,
    file: Annotated[Path | None, typer.Option(help="Parse a local HTML file instead.")] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Full JSON output.")] = False,
    refresh: Refresh = False,
) -> None:
    """Structure (units with paths), ЗИД operations and in-force clauses of a material.

    ``schemaUnits`` use the ЗНА чл. 40, ал. 1 default (three days counted from the day
    after the ДВ date, in force the next day: ДВ date + 4) as the
    in-force date; per-provision overrides are listed under ``inForce``.
    """
    if file is not None:
        mat = dv.parse_material(dv.decode_html(file.read_bytes()))
        source = str(file)
    elif idmat is not None:
        f, mat = dv.fetch_material(_fetcher(refresh), idmat)
        _status(f)
        source = dv.material_url(idmat)
    else:
        raise typer.BadParameter("give IDMAT or --file")
    acts = parse_structure(mat.lines)
    result: dict[str, Any] = {
        "source": source,
        "title": mat.title,
        "issue": {"number": mat.issue_number, "date": mat.issue_date, "section": mat.section},
        "acts": [_act_json(a, mat) for a in acts],
    }
    if as_json:
        _emit(result)
        return
    for a in result["acts"]:
        ops = a.get("operations", [])
        typer.echo(f"{a['kind']:14} {len(a['units']):4} units {len(ops):3} ops  {a['title']}")
        for u in a["units"]:
            typer.echo(f"  {u['slug']:32} {(u['heading'] or u['text'])[:70]}")


@parse_app.command("dv-pdf")
def parse_dv_pdf(
    idfileatt: Annotated[int, typer.Argument(help="idFileAtt of a whole-issue PDF.")],
    *,
    start: Annotated[str, typer.Option(help="Regex of the act's first line (its УКАЗ).")],
    end: Annotated[str, typer.Option(help="Regex of its last line.")] = (
        r"^Председател на Народното"
    ),
    out: Annotated[Path | None, typer.Option(help="Write the lines here.")] = None,
    pdftotext: Annotated[str, typer.Option(help="pdftotext (poppler) binary.")] = "pdftotext",
    refresh: Refresh = False,
) -> None:
    """Cut one act out of a pre-2003 ДВ issue PDF (parse.dvpdf), one provision per line.

    Prints the issue PDF's sha256 and the text's sha256 for consolidation.yaml.
    """
    fetcher = _fetcher(refresh)
    f = fetcher.get(dv.issue_pdf_url(idfileatt))
    _status(f)
    text = issue_text(fetcher.store.path_for(f.sha256), pdftotext)
    body = "\n".join(pdf_material_lines(text, start=start, end=end)) + "\n"
    if out is None:
        sys.stdout.write(body)
    else:
        out.write_text(body, encoding="utf-8")
    typer.echo(f"sha256={f.sha256} textSha256={sha256_text(body)}", err=True)


@app.command("refs")
def refs_cmd(
    file: Annotated[Path, typer.Argument(help="ДВ material HTML or a plain-text file.")],
    act: Annotated[str, typer.Option(help="Slug of the citing act (for self-references).")] = (
        "self"
    ),
    live_from: Annotated[str, typer.Option(help="Start of the citing text's life.")] = (
        "1879-01-01"
    ),
) -> None:
    """Extract references; prints one schema ``Reference`` per line (JSONL)."""
    registry = load_registry()
    raw = file.read_bytes()
    live = Interval(**{"from": live_from})
    sniff = raw[:2048].lower()
    if b"<html" in sniff or b"<p" in sniff:
        mat = dv.parse_material(dv.decode_html(raw))
        for parsed in parse_structure(mat.lines):
            for u in parsed.units:
                matches = extract_refs(u.text, act=act, src=u.path, registry=registry)
                for r in to_references(matches, act=act, src=u.path, live=live,
                                       registry=registry):  # fmt: skip
                    sys.stdout.write(json.dumps(dump(r), ensure_ascii=False) + "\n")
        return
    text = normalize_text(raw.decode("utf-8"))
    matches = extract_refs(text, act=act, src=(), registry=registry)
    for r in to_references(matches, act=act, src=(), live=live, registry=registry):
        sys.stdout.write(json.dumps(dump(r), ensure_ascii=False) + "\n")


@app.command("export")
def export_cmd(
    acts: Annotated[list[str], typer.Argument(help="Act slugs with a consolidation recipe.")],
    as_of: Annotated[
        str | None,
        typer.Option(
            "--as-of",
            help="Judge references on this day; default the published export's "
            "(data/export.json asOf), else today.",
        ),
    ] = None,
    out: Annotated[Path | None, typer.Option(help="Export dir; default <data>/export.")] = None,
) -> None:
    """Rebuild acts from ДВ, extract references, judge them, write schema-valid JSON."""
    res = export(acts, out=out, as_of=as_of or config.default_as_of())
    for a, c in zip(res.acts, res.consolidated, strict=True):
        steps = c.step_log()
        kinds: dict[str, int] = {}
        for f in a.findings:
            kinds[f"{f.kind}/{f.tier}"] = kinds.get(f"{f.kind}/{f.tier}", 0) + 1
        typer.echo(
            f"{a.summary.slug}: {len(c.history.sources) - 1} amending sources, "
            f"{len(steps)} ops ({len(c.failed)} not applied), {len(a.units)} units, "
            f"{len(a.references)} references, findings {kinds or 'none'}, "
            f"deliberate {len(a.deliberate or [])}, health {a.summary.health.score}"
        )
    typer.echo(f"wrote {res.out}")


@app.command("watch")
def watch_cmd(
    out: Annotated[Path | None, typer.Option(help="Write the report JSON here.")] = None,
    md: Annotated[Path | None, typer.Option(help="Write the report Markdown here.")] = None,
    max_materials: Annotated[int, typer.Option(help="Laws read per issue at most.")] = 40,
    days: Annotated[
        int,
        typer.Option(help="Also read every issue of the ДВ issue list of the last N days."),
    ] = 14,
    issue: Annotated[
        list[int] | None,
        typer.Option(help="Scan this ДВ issue (idObj) instead of the RSS; repeatable."),
    ] = None,
) -> None:
    """Read the ДВ RSS and the issue list's last ``days`` days; report which materials of
    issues no recipe uses amend an act of the corpus.

    Exit status 3 when an amendment is missing from the recipes, or a law could not be read
    (for CI alerts)."""
    from murtvi.bulk import issues as issues_mod  # noqa: PLC0415

    reg = load_registry()
    recipes = load_recipes()
    acts = [watch.Tracked(a.slug, a.short, a.genitive) for a in reg.acts if a.slug in recipes]
    raw = {slug: {"base": r.base, "amendments": r.amendments} for slug, r in recipes.items()}
    # Issues and materials do not change once published. On a CI runner the manifests are
    # committed but data/raw is not, so fetch again what the store lacks.
    fetcher = _fetcher(refetch_missing=True)
    if issue:
        todo: list[tuple[int, str | None]] = [(i, None) for i in issue]
    else:
        fresh = _fetcher(refresh=True)
        _, items = dv.fetch_rss(fresh)
        since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        try:
            listed = issues_mod.recent(fresh, since) if days > 0 else []
        except Exception as exc:  # the RSS still covers the latest issue
            typer.echo(f"ДВ issue list not read: {exc}")
            listed = []
        todo = watch.to_scan(items, listed, watch.known_issues(raw))
    reports = [
        watch.scan_issue(fetcher, id_obj, pub, acts, max_materials=max_materials)
        for id_obj, pub in todo
    ]
    if out:
        out.write_text(json.dumps(watch.report_json(reports), ensure_ascii=False, indent=1) + "\n")
    text = watch.report_markdown(reports)
    if md:
        md.write_text(text + "\n")
    typer.echo(text)
    if watch.alerts(reports):
        raise typer.Exit(3)


@app.command("watch-apply")
def watch_apply_cmd(
    report: Annotated[Path, typer.Argument(help="The JSON written by `murtvi watch --out`.")],
) -> None:
    """Add the watcher's hits to consolidation.yaml; print the slugs that changed, one a line."""
    path = config.registry_path().parent / "consolidation.yaml"
    text, changed = watch.apply_hits(
        path.read_text(encoding="utf-8"),
        json.loads(report.read_text(encoding="utf-8")),
        today=dt.date.today().isoformat(),
    )
    if changed:
        path.write_text(text, encoding="utf-8")
        load_recipes()  # the edited file must still load
    for slug in changed:
        typer.echo(slug)


@app.command("blast")
def blast_cmd(
    bill: Annotated[int, typer.Argument(help="parliament.bg bill id (L_Act_id).")],
    slug: Annotated[str, typer.Option(help="Act the bill amends (acts.yaml slug).")],
    as_of: Annotated[str | None, typer.Option(help="Day to test against; default: today.")] = None,
    md: Annotated[Path | None, typer.Option(help="Write the report Markdown here.")] = None,
) -> None:
    """Which references in force would a draft bill break (repeal, renumber, drop a part)?"""
    reg = load_registry()
    act_reg = reg.get(slug)
    fetcher = _fetcher()
    d = json.loads(fetcher.get(f"{parliament.BASE}/bill/{bill}").content)
    files = [f["FILENAME"] for f in d.get("file_list") or []]
    name = next((f for f in files if f.lower().endswith(".rtf")), None) or next(
        (f for f in files if f.lower().endswith(".pdf")), None
    )
    if name is None:
        raise typer.BadParameter(f"bill {bill} has no RTF or PDF file: {files}")
    folder = d.get("A_ns_folder") or name.split("-")[0]
    raw = fetcher.get(f"https://www.parliament.bg/bills/{folder}/{name}").content
    exp = config.data_dir() / "export" / "acts"
    act = json.loads((exp / f"{slug}.json").read_text(encoding="utf-8"))
    refs = [
        r
        for f in sorted(exp.glob("*.json"))
        for r in json.loads(f.read_text("utf-8"))["references"]
    ]
    rep = blast.blast_radius(
        blast.bill_text(raw, name),
        act,
        refs,
        title=act_reg.title,
        genitive=act_reg.genitive,
        as_of=as_of or date.today().isoformat(),
    )
    text = blast.report_markdown(
        rep, bill=d.get("L_Act_sign") or str(bill), title=d.get("L_ActL_title") or ""
    )
    if md:
        md.write_text(text + "\n", encoding="utf-8")
    typer.echo(text)


_ASSEMBLIES = "1,2,7,50,51,52,55,56,57,58,59,60,61,62"


@app.command("discover")
def discover_cmd(
    slug: Annotated[str, typer.Argument(help="Act slug from acts.yaml.")],
    note_mat: Annotated[
        int, typer.Option(help="idMat of a ДВ material that prints the act's history note.")
    ],
    after: Annotated[
        str, typer.Option(help="Only issues after this one, 'N/YYYY' (e.g. a seed's last issue).")
    ] = "0/0",
    assemblies: Annotated[str, typer.Option(help="parliament.bg A_ns_id list.")] = _ASSEMBLIES,
    only: Annotated[str, typer.Option(help="Only these issues, 'N/YYYY,N/YYYY'.")] = "",
) -> None:
    """Locate the ДВ material of every amendment in the act's history note (cache-first).

    Prints recipe entries for data/registry/consolidation.yaml; unresolved issues as comments.
    """
    from murtvi.sources import discover  # noqa: PLC0415 — only this command needs it

    registry = load_registry()
    gen = registry.get(slug).genitive
    fx = _fetcher()
    _, mat = dv.fetch_material(fx, note_mat)
    text = " ".join(mat.lines)
    m = re.search(re.escape(gen) + r"\s*(\((?:обн|ДВ)[^()]*(?:\([^()]*\)[^()]*)*\))", text)
    if m is None and (parsed := parse_structure(mat.lines)) and parsed[0].history_note:
        note = parsed[0].history_note
    elif m is not None:
        note = m.group(1)
    else:
        raise typer.BadParameter(f"no history note of '{gen}' in idMat={note_mat}")
    an, ay = (int(x) for x in after.split("/"))
    issues = [i for i in discover.parse_history_note(note)[1:] if (i.year, i.number) > (ay, an)]
    issues.append(discover.NoteIssue(mat.issue_number or 0, int((mat.issue_date or "0")[:4])))
    if only:
        want = {tuple(int(x) for x in t.split("/")) for t in only.split(",")}
        issues = [i for i in discover.parse_history_note(note) if (i.number, i.year) in want]
    index = discover.parliament_index(fx, [int(a) for a in assemblies.split(",")])
    _, current = parliament.fetch_acts(fx, None)
    for x in current:
        if x.dv_number and x.dv_year and x not in index.get((x.dv_number, x.dv_year), []):
            index.setdefault((x.dv_number, x.dv_year), []).append(x)
    seen: set[tuple[int, int]] = set()
    for i in issues:
        if (i.number, i.year) in seen:
            continue
        seen.add((i.number, i.year))
        if i.kind == "ks":
            typer.echo(
                f"      # бр. {i.number}/{i.year}: Constitutional Court ruling (not an amendment)"
            )
            continue
        for loc in discover.locate_all(fx, i, index, genitive=gen):
            if loc.id_mat is None:
                typer.echo(
                    f"      # бр. {i.number}/{i.year}: UNRESOLVED ({loc.note}; tried {loc.tried})"
                )
                continue
            r = loc.recipe()
            typer.echo(
                f"      - {{idMat: {r['idMat']}, idObj: {r['idObj']}, "
                f"parliament: {r['parliament']},"
                f' short: {r["short"]},\n         act: "{r["act"]}"}}'
            )


@app.command("certify")
def certify_cmd(
    export: Annotated[Path, typer.Argument(help="Export dir with index.json and acts/*.json.")],
    kernel: Annotated[
        Path | None, typer.Option(help="Lean kernel (Lake package); default <repo>/kernel.")
    ] = None,
    build: Annotated[bool, typer.Option(help="Run `lake build` on the generated modules.")] = True,
    write: Annotated[bool, typer.Option(help="Write proof metadata back into the export.")] = False,
) -> None:
    """Emit Lean facts + one theorem per finding, have the kernel check them, annotate."""
    try:
        # absolute: lake and lean run with the kernel as cwd
        k = (kernel or config.repo_root() / "kernel").resolve()
        em = certify(export.resolve(), k, build=build, write=write)
    except CertifyError as e:
        typer.echo(f"certify: {e}", err=True)
        raise typer.Exit(1) from e
    n = len(em.proofs)
    typer.echo(f"certify: {n} findings {'kernel-checked' if build else 'emitted'}"
               f" across {len(em.files) - 1} act modules")  # fmt: skip


# --------------------------------------------------------------------------- review


@review_app.command("sample")
def review_sample(
    export: Annotated[Path, typer.Argument(help="Export dir with acts/*.json.")],
    out: Annotated[Path, typer.Option(help="Write the sample here (JSON Lines).")],
    size: Annotated[int, typer.Option(help="Items in the round.")] = 400,
    in_order: Annotated[int, typer.Option(help="References without a finding.")] = 100,
    seed: Annotated[int, typer.Option(help="Seed of the draw; publish it with the round.")] = 0,
) -> None:
    """Draw a round's blind sample: findings stratified by kind, plus in-order references."""
    acts = review.load_acts(export)
    items = review.sample(
        acts, size=size, in_order=in_order, seed=seed, as_of=review.export_day(export)
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for it in items:
            f.write(json.dumps(it.__dict__, ensure_ascii=False) + "\n")
    kinds = Counter(it.kind for it in items)
    typer.echo(f"sample: {len(items)} items (seed {seed}): {dict(sorted(kinds.items()))}", err=True)


@review_app.command("score")
def review_score(
    sample_file: Annotated[Path, typer.Argument(help="The round's sample (JSON Lines).")],
    answers: Annotated[
        Path, typer.Argument(help="Answers, JSON Lines: item, reviewer, verdict, role, conflict.")
    ],
) -> None:
    """Precision per kind (Wilson 95%), misses, Cohen's κ and the Доказано bar for a round."""
    items = [review.Item(**json.loads(x)) for x in sample_file.read_text().splitlines() if x]
    ans = [review.Answer(**json.loads(x)) for x in answers.read_text().splitlines() if x]
    _emit(review.score(items, ans))


@review_app.command("lawyers")
def review_lawyers(
    reviews: Annotated[
        Path, typer.Argument(help="data/reviews: lawyers.json and lawyer-verdicts.json.")
    ] = Path("data/reviews"),
) -> None:
    """κ, per-kind precision and statuses from the lawyers' verdicts (docs/REVIEW-LAWYERS.md)."""
    registry = lawyers.load_registry(reviews / "lawyers.json")
    _emit(lawyers.report(lawyers.load_verdicts(reviews / "lawyer-verdicts.json"), registry))


if __name__ == "__main__":  # pragma: no cover
    app()
