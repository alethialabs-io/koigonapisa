# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Step dossiers out, proposals checked (docs/AI-STEPS.md).

* :func:`write` turns the dossiers a batch wrote (``ai-requests.jsonl``) into files for the
  proposals' authors: ``BRIEF.md`` (the brief, the line format), ``batch-NNN.md`` (dossiers
  rendered, laws that gain most first) and ``dossiers.jsonl`` (the same, as data).
* :func:`check` is the dry run: the gate on every proposal in the store against its dossier,
  as the build will run it, without a build. Authors run it before a proposal is committed.
* :func:`gains` ranks the held-back laws by what proposals could do for them.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema

from murtvi.amend.ai.applier import accepted_attempt
from murtvi.amend.ai.gate import GATE_VERSION
from murtvi.amend.ai.request import BRIEF, BRIEF_VERSION, PROPOSAL_SCHEMA, render
from murtvi.amend.ai.store import LINE_FIELDS, ProposalStore

#: The bar (export.build.HOLD_BACK_FAILED)
BAR = 0.10


def gains(requests: list[dict[str, Any]], held: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per held-back law (``index.heldBack`` entries with failed steps): steps over the bar,
    dossiers it has, and whether proposals for all of them would bring it under."""
    per = Counter(r["act"] for r in requests)
    out = []
    for h in held:
        if h.get("reason") != "failed-steps" or not h.get("slug") or not h.get("steps"):
            continue
        need = h["failedSteps"] - math.floor(BAR * h["steps"])
        out.append({"act": h["slug"], "short": h.get("short"), "steps": h["steps"],
                    "failed": h["failedSteps"], "need": need, "dossiers": per[h["slug"]],
                    "reachable": per[h["slug"]] >= need})  # fmt: skip
    return sorted(out, key=lambda g: (not g["reachable"], g["need"], g["act"]))


def order(requests: list[dict[str, Any]], ranked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dossiers of the reachable held-back laws first (fewest needed first), then the
    other held-back laws, then the published acts, each by act and key."""
    rank = {g["act"]: i for i, g in enumerate(ranked)}
    return sorted(requests, key=lambda r: (rank.get(r["act"], len(rank)), r["act"], r["key"]))


def write(
    requests: list[dict[str, Any]],
    out: Path,
    *,
    per_file: int = 25,
    held: list[dict[str, Any]] | None = None,
    store: ProposalStore | None = None,
) -> dict[str, Any]:
    """The dossiers for the proposals' authors; the ones the store already answers are left
    out. Returns the manifest."""
    if store is not None:
        requests = [r for r in requests if store.get(r["key"]) is None]
    ranked = gains(requests, held or [])
    requests = order(requests, ranked)
    out.mkdir(parents=True, exist_ok=True)
    (out / "BRIEF.md").write_text(brief_md(), encoding="utf-8")
    files = []
    for i in range(0, len(requests), per_file):
        part = requests[i : i + per_file]
        name = f"batch-{i // per_file + 1:03d}.md"
        body = "\n\n---\n\n".join(render(r) for r in part)
        (out / name).write_text(f"# Step dossiers {name[6:9]}\n\n{body}\n", encoding="utf-8")
        files.append({"file": name, "keys": [r["key"] for r in part],
                      "acts": sorted({r["act"] for r in part})})  # fmt: skip
    with (out / "dossiers.jsonl").open("w", encoding="utf-8") as f:
        for r in requests:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    manifest = {"dossiers": len(requests), "brief": BRIEF_VERSION, "gate": GATE_VERSION,
                "gains": ranked, "files": files}  # fmt: skip
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return manifest


def brief_md() -> str:
    example = {
        "key": "<the dossier's key>", "act": "<act slug>", "author": "claude-code",
        "model": "<model id>", "date": "<YYYY-MM-DD>", "brief": BRIEF_VERSION,
        "proposal": {"applicable": True, "note": "…",
                     "edits": [{"unit": "<slug>", "old": "<exact words>", "new": "<words>"}]},
    }  # fmt: skip
    return (
        f"# Brief for step proposals (v{BRIEF_VERSION}, gate v{GATE_VERSION})\n\n{BRIEF}\n\n"
        "## One line per proposal\n\n"
        "Append to `data/review/applier/<act>.jsonl`, one JSON object a line:\n\n"
        f"```json\n{json.dumps(example, ensure_ascii=False)}\n```\n\n"
        "The proposal's schema:\n\n"
        f"```json\n{json.dumps(PROPOSAL_SCHEMA, ensure_ascii=False, indent=1)}\n```\n"
    )


@dataclass
class Checked:
    outcomes: Counter[str] = field(default_factory=Counter)
    by_act: dict[str, Counter[str]] = field(default_factory=dict)
    refusals: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def count(self, act: str, what: str) -> None:
        self.outcomes[what] += 1
        self.by_act.setdefault(act, Counter())[what] += 1

    def markdown(self) -> str:
        keys = sorted(self.outcomes)
        lines = [f"Step proposals checked by gate v{GATE_VERSION}: "
                 + (", ".join(f"{k} {self.outcomes[k]}" for k in keys) or "none")]  # fmt: skip
        if self.by_act:
            lines += ["", "| act | " + " | ".join(keys) + " |", "|---|" + "---:|" * len(keys)]
            for a, c in sorted(self.by_act.items()):
                lines.append(f"| {a} | " + " | ".join(str(c.get(k, 0)) for k in keys) + " |")
        if self.refusals:
            lines += ["", "Refused:", *(f"- {r}" for r in self.refusals)]
        if self.errors:
            lines += ["", "Errors:", *(f"- {e}" for e in self.errors)]
        return "\n".join(lines)


def check(requests: list[dict[str, Any]], store: ProposalStore) -> Checked:
    """The dry run: each dossier's outcome as the build will read it (accepted, refused by
    the gate, declined by its author, pending), every line's shape, and the store's lines
    whose dossier is not among ``requests``."""
    out = Checked()
    val = jsonschema.Draft202012Validator(PROPOSAL_SCHEMA)
    known = {r["key"] for r in requests}
    for key in store.keys():  # noqa: SIM118 - a store, not a dict
        rec = store.get(key) or {}
        for a in rec.get("attempts") or []:
            missing = [k for k in LINE_FIELDS if k not in a]
            if missing:
                out.errors.append(f"{key[:12]}: line lacks {', '.join(missing)}")
            for e in val.iter_errors(a.get("proposal")):
                out.errors.append(f"{key[:12]}: proposal {e.message}")
        if key not in known:
            out.count((rec.get("attempts") or [{}])[0].get("act", "?"), "not in this run")
    for r in requests:
        got = store.get(r["key"])
        if got is None:
            out.count(r["act"], "pending")
            continue
        n, last, res = accepted_attempt(r, got)
        withdrawn = last is not None and not (last.get("proposal") or {}).get("applicable")
        if n is not None:
            out.count(r["act"], "accepted")
        elif res is not None and not withdrawn:
            out.count(r["act"], "refused")
            out.refusals.append(f"{r['key'][:12]} {r['act']} {r.get('label')}: {res.reason()}")
        else:
            out.count(r["act"], "declined")
    return out
