# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The engine's hook: a step the engine failed, applied from a cached, gated proposal.

:class:`AiApplier` is set on an :class:`~murtvi.amend.engine.ActState` (``state.ai``). When an
op fails, the engine asks it to rescue the step. It does so only for the two kinds of
failure a model can help with (docs/research-heldback.md § 3 c): quoted words the engine
could not find in the unit it resolved, and an instruction the parser could not read. Never
for a missing target (the input is missing; a model would invent it), an annex, a heading, a
КС ruling or a unit whose words are unknown.

It never calls a model or any API. It looks the step's dossier up in the proposal store
(``data/review/applier``): with no proposal there, the dossier is written out
(``MURTVI_AI_REQUESTS``) for the proposals' authors and the step stays failed; with one, the
gate decides, and an accepted proposal is applied to the units at once, each marked
``consolidation: "ai"``. Either way the step's log entry carries the record (``Step.ai``).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from murtvi.amend.ai.gate import GATE_VERSION, GateResult, edits_from, gate, quotes
from murtvi.amend.ai.request import (
    SCHEMA,
    gate_input,
    op_fields,
    request_key,
    signature,
)
from murtvi.amend.ai.store import ProposalStore, append_request
from murtvi.amend.engine import ActState, Change, Step, StepError
from murtvi.legal.paths import format_path, path_slug
from murtvi.parse.amending import AmendOp

WORD_KINDS = frozenset(
    {"replace-words", "delete-words", "insert-words", "append-words", "prepend-words"}
)
#: An engine reason that means the target is missing: never the applier's
MISSING = (
    "does not exist",
    "no target unit",
    "are unknown",
    "no enclosing unit",
    "numbering clash",
)
#: A request is kept small: the unit and at most this many of its own units, this many
#: characters in all
MAX_SCOPE_UNITS = 16
MAX_SCOPE_CHARS = 9000


def provenance_of(attempt: dict[str, Any] | None) -> dict[str, Any]:
    """Who wrote a proposal: author, model, date, the brief it followed."""
    a = attempt or {}
    return {k: a[k] for k in ("author", "model", "date", "brief") if a.get(k)}


def accepted_attempt(
    req: dict[str, Any], record: dict[str, Any]
) -> tuple[int, dict[str, Any], GateResult] | tuple[None, dict[str, Any] | None, GateResult | None]:
    """The first attempt of ``record`` the gate accepts on ``req``: (its number from 1, the
    attempt, the gate's result); else (None, the last attempt, the last gate result)."""
    inp = gate_input(req)
    last: dict[str, Any] | None = None
    last_gate: GateResult | None = None
    for i, a in enumerate(record.get("attempts") or [], 1):
        last = a
        p = a.get("proposal")
        if not p or not p.get("applicable"):
            continue
        res = gate(inp, edits_from(p), reparse=signature)
        last_gate = res
        if res.ok:
            return i, a, res
    return None, last, last_gate


class AiApplier:
    def __init__(
        self,
        act: str,
        store: ProposalStore,
        *,
        is_annex: Callable[[AmendOp], bool] | None = None,
        requests_path: str | None = None,
    ) -> None:
        self.act = act
        self.store = store
        self.is_annex = is_annex
        self.requests_path = requests_path
        self.counts: Counter[str] = Counter()

    # -- eligibility ---------------------------------------------------------------------

    def _target(self, state: ActState, op: AmendOp, resolved: AmendOp | None) -> AmendOp | None:
        if resolved is not None:
            return resolved
        try:  # an unparsed op never reached its handler: resolve it as the engine would
            return state._resolved(state._zoned(op), Step(op=op, source="", ok=True))
        except StepError:
            return None

    def why_not(self, state: ActState, op: AmendOp, reason: str) -> str | None:
        """Why the step is not one for the applier (None: it is)."""
        if state.unknown_base:
            return "an act whose earliest text is not available"
        if op.kind not in WORD_KINDS and op.kind != "unparsed":
            return f"a {op.kind} op (only words and unread instructions)"
        if op.kind == "unparsed" and op.note and ("annex" in op.note or "void" in op.note):
            return f"unparsed: {op.note}"
        if op.heading:
            return "a heading"
        if op.everywhere and not op.targets:
            return "an act-wide change"
        if any(m in reason for m in MISSING):
            return "the target is missing"
        if any(t and t[0].t == "annex" for t in op.targets) or (
            self.is_annex is not None and self.is_annex(op)
        ):
            return "an annex"
        if op.kind != "unparsed" and not (op.old or op.anchor):
            return "no quoted words to find"
        return None

    def request(
        self, state: ActState, op: AmendOp, target: AmendOp, change: Change, reason: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        if len(target.targets) != 1:
            return None, f"{len(target.targets)} targets"
        t = target.targets[0]
        node = state.live(t)
        if node is None or node.unknown:
            return None, "the target is missing"
        scope = [
            n for n in state.subtree(t) if n.status == "live" and n.text.strip() and not n.unknown
        ]
        if not scope:
            return None, "the target has no text"
        if len(scope) > MAX_SCOPE_UNITS or sum(len(n.text) for n in scope) > MAX_SCOPE_CHARS:
            return None, "the target's text is too long for one request"
        slugs = {n.slug for n in scope}
        key = f"{change.source}|{change.by_label}|{op.raw}"
        written = [[s, i, w] for s, i, w in state._put.get(key, []) if s in slugs]
        req: dict[str, Any] = {
            "schema": SCHEMA,
            "act": self.act,
            "source": change.source,
            "instruction": change.by_label,
            "raw": op.raw,
            "op": op_fields(target),
            "unit": path_slug(t),
            "label": format_path(t),
            "scope": [
                {"slug": n.slug, "label": format_path(n.path), "text": n.text} for n in scope
            ],
            "written": written,
            "quotes": quotes(op.raw),
            "inForce": state.today,
            "failure": reason,
        }
        parent = state.get(t[:-1]) if len(t) > 1 else None
        if parent is not None and parent.text.strip():
            req["context"] = {"parent": {"slug": parent.slug, "text": parent.text}}
        req["key"] = request_key(req)
        return req, None

    # -- the hook --------------------------------------------------------------------------

    def rescue(
        self,
        state: ActState,
        op: AmendOp,
        *,
        resolved: AmendOp | None,
        change: Change,
        step: Step,
        reason: str,
    ) -> bool:
        if self.why_not(state, op, reason) is not None:
            return False
        target = self._target(state, op, resolved)
        if target is None:
            return False
        req, _ = self.request(state, op, target, change, reason)
        if req is None:
            return False
        key = req["key"]
        base = {"key": key, "gateVersion": GATE_VERSION, "engineReason": reason}
        record = self.store.get(key)
        if record is None:
            append_request(req, self.requests_path)
            step.ai = {**base, "outcome": "pending"}
            self.counts["pending"] += 1
            return False
        n, attempt, res = accepted_attempt(req, record)
        if n is None or attempt is None or res is None:
            # the last line decides: its author withdrew (applicable=false), or the gate refused
            withdrawn = attempt is not None and not (attempt.get("proposal") or {}).get(
                "applicable"
            )
            outcome = "declined" if withdrawn or res is None else "refused"
            step.ai = {
                **base,
                "outcome": outcome,
                **provenance_of(attempt),
                "attempts": len(record.get("attempts") or []),
                **({"proposal": attempt["proposal"]} if attempt else {}),
                **({"gate": res.to_json()} if res is not None else {}),
            }
            self.counts[outcome] += 1
            return False
        self._apply(state, op, change=change, step=step, proposal=attempt["proposal"], res=res)
        step.ai = {
            **base,
            "outcome": "accepted",
            **provenance_of(attempt),
            "attempt": n,
            "attempts": len(record.get("attempts") or []),
            "proposal": attempt["proposal"],
            "gate": res.to_json(),
        }
        step.warnings.append(
            f"applied from an AI proposal the gate accepted (gate v{GATE_VERSION}, "
            f"proposal {key[:12]})"
        )
        self.counts["accepted"] += 1
        return True

    @staticmethod
    def _apply(
        state: ActState,
        op: AmendOp,
        *,
        change: Change,
        step: Step,
        proposal: dict[str, Any],
        res: GateResult,
    ) -> None:
        put = state._put.setdefault(f"{change.source}|{change.by_label}|{op.raw}", [])
        edits = edits_from(proposal)
        for slug, text in res.texts.items():
            n = state.nodes[slug]
            n.text = text
            n.consolidation = "ai"
            n.change = replace(change, type="amended")
            for e in edits:
                if e.unit != slug or not e.new:
                    continue
                if (i := text.find(e.new)) >= 0:
                    put.append((slug, i, e.new))
                state._reenact_if_cites(n, replace(op, kind="replace-words", old=e.old, new=e.new))
            if slug not in step.touched:
                step.touched.append(slug)
