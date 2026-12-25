# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""``python -m murtvi.amend.ai …``: step dossiers out, proposals checked (docs/AI-STEPS.md).
Nothing here calls an API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from murtvi.amend.ai import dossiers as dossiers_mod
from murtvi.amend.ai.store import ProposalStore, read_requests

app = typer.Typer(no_args_is_help=True, add_completion=False)

Store = Annotated[Path, typer.Option(help="The proposal store (data/review/applier).")]
Requests = Annotated[list[Path], typer.Argument(help="Dossier files (JSON lines).")]


@app.command()
def dossiers(
    requests: Requests,
    out: Annotated[Path, typer.Option(help="Directory to write the dossiers to.")],
    store: Store = Path("data/review/applier"),
    index: Annotated[Path | None, typer.Option(help="The batch's index.json (heldBack).")] = None,
    per_file: Annotated[int, typer.Option(help="Dossiers per Markdown file.")] = 25,
) -> None:
    """Write the dossiers of the failed steps the store has no proposal for."""
    reqs = read_requests([p for p in requests if p.is_file()])
    held = json.loads(index.read_text("utf-8")).get("heldBack") or [] if index else []
    m = dossiers_mod.write(reqs, out, per_file=per_file, held=held, store=ProposalStore(store))
    print(f"{m['dossiers']} dossiers in {len(m['files'])} files")
    for g in m["gains"]:
        mark = "reachable" if g["reachable"] else ""
        print(f"  {g['act']}: {g['failed']} of {g['steps']} failed, {g['need']} over the bar, "
              f"{g['dossiers']} dossiers {mark}")  # fmt: skip


@app.command()
def check(
    requests: Requests,
    store: Store = Path("data/review/applier"),
    summary: Annotated[Path | None, typer.Option(help="Write the report (Markdown).")] = None,
) -> None:
    """The dry run: the gate on every proposal against its dossier, as the build runs it."""
    reqs = read_requests([p for p in requests if p.is_file()])
    res = dossiers_mod.check(reqs, ProposalStore(store))
    md = res.markdown()
    print(md)
    if summary:
        summary.write_text(md + "\n", encoding="utf-8")
    if res.errors:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
