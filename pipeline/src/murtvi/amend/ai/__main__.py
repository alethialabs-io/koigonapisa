# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""``python -m murtvi.amend.ai …``: fill and audit the proposal cache (docs/AI-STEPS.md)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Annotated

import typer

from murtvi.amend.ai import propose as propose_mod
from murtvi.amend.ai.applier import accepted_attempt
from murtvi.amend.ai.gate import GATE_VERSION
from murtvi.amend.ai.store import ProposalStore, read_requests

app = typer.Typer(no_args_is_help=True, add_completion=False)

Store = Annotated[Path, typer.Option(help="The proposal cache (data/ai-steps).")]


@app.command()
def propose(  # noqa: PLR0917 - typer options
    requests: Annotated[list[Path], typer.Argument(help="Request files (JSON lines).")],
    store: Store = Path("data/ai-steps"),
    budget: Annotated[float, typer.Option(help="Cost cap for this run, US dollars.")] = 40.0,
    dry_run: Annotated[bool, typer.Option(help="Ask nothing; count and estimate.")] = False,
    workers: Annotated[int, typer.Option(help="Requests in flight.")] = 6,
    act: Annotated[list[str] | None, typer.Option(help="Only these acts.")] = None,
    limit: Annotated[int, typer.Option(help="At most this many requests (0: all).")] = 0,
    report: Annotated[Path | None, typer.Option(help="Write the report (JSON) here.")] = None,
    summary: Annotated[Path | None, typer.Option(help="Write the report (Markdown) here.")] = None,
) -> None:
    """Ask the model for every request the cache has no proposal for, within the budget."""
    reqs = read_requests([p for p in requests if p.is_file()])
    if act:
        reqs = [r for r in reqs if r["act"] in set(act)]
    if limit:
        reqs = reqs[:limit]
    rep = propose_mod.run(reqs, ProposalStore(store), budget_usd=budget, dry_run=dry_run,
                          workers=workers)  # fmt: skip
    md = rep.markdown()
    print(md)
    if report:
        report.write_text(json.dumps(rep.to_json(), ensure_ascii=False, indent=1) + "\n", "utf-8")
    if summary:
        summary.write_text(md + "\n", "utf-8")
    if any("authentication" in e for e in rep.errors):
        raise typer.Exit(2)


@app.command()
def audit(store: Store = Path("data/ai-steps")) -> None:
    """Re-run the current gate on every cached proposal: the outcome the build will read,
    and every record whose verdict differs from the one stored when it was asked."""
    st = ProposalStore(store)
    counts: Counter[str] = Counter()
    changed: list[str] = []
    cost = 0.0
    for key in st.keys():  # noqa: SIM118 - a store, not a dict
        rec = st.get(key)
        if rec is None:
            continue
        req = rec["request"]
        cost += float(rec.get("costUsd") or 0)
        counts[propose_mod.outcome(req, rec)] += 1
        n, _, _ = accepted_attempt(req, rec)
        stored = [a.get("gate", {}).get("ok") for a in rec.get("attempts") or []]
        if (n is not None) != any(x is True for x in stored):
            changed.append(
                f"{key[:12]} {req['act']} {req.get('instruction')}: stored "
                f"{stored}, gate v{GATE_VERSION} {'accepts' if n else 'refuses'}"
            )
    print(
        f"{sum(counts.values())} proposals, ${cost:.2f}: "
        + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    )
    for c in changed:
        print("changed:", c)


if __name__ == "__main__":
    app()
