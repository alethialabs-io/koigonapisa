# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""What a step log says about AI-applied and superseded steps (docs/AI-STEPS.md).

* **Superseded.** A failed step whose unit a later step that applied replaced whole („…
  се изменя така“) or repealed, itself or a unit above it, no longer reaches the act's
  current text: only the versions in between are partial (and stay so marked). It stays in
  the log, failed, with ``superseded`` naming the later step; it does not count toward the
  10 % bar. A renumbering of the unit (or of one above or below it) in between breaks the
  chain: the later step may name another unit by the same number.
* **AI-applied.** A finding whose citing or cited unit, or a unit above or below either, was
  written by an AI-applied step is at most „За проверка“, whatever else holds (:func:`cap`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any

from murtvi.legal.paths import path_slug

if TYPE_CHECKING:
    from murtvi.amend.engine import Step
    from murtvi.model import Act
    from murtvi.timeline import Group

_WHOLE_NOTES = ("lead text", "main text")

AI_CAP_BG = (
    " Част от текста на засегнатата разпоредба е приложена по предложение на езиков модел, "
    "проверено от детерминистичен филтър: находката остава най-много „За проверка“."
)
AI_CAP_EN = (
    " Part of the text involved was applied from a language model's proposal checked by a "
    "deterministic gate: the finding stays at most a signal."
)


def _slugs(paths: Iterable[Any]) -> list[str]:
    return [path_slug(p) for p in paths if p]


def _related(a: str, b: str) -> bool:
    return a == b or a.startswith(f"{b}/") or b.startswith(f"{a}/")


def _covers(by: str, slug: str) -> bool:
    """``by`` is ``slug`` or a unit above it."""
    return slug == by or slug.startswith(f"{by}/")


def _whole(step: Step) -> list[str]:
    """The units a step that applied replaced whole or repealed (none for other steps)."""
    op = step.op
    if not step.ok or op.heading or op.sentence:
        return []
    if op.kind == "repeal":
        return _slugs(op.targets)
    if op.kind == "replace" and not (op.note and any(n in op.note for n in _WHOLE_NOTES)):
        return _slugs(op.targets)
    return []


def superseded(steps: Sequence[tuple[Group, Step]]) -> dict[int, dict[str, Any]]:
    """Failed steps (by their index in ``steps``) a later applied step supersedes, each with
    that step: ``{"by": instruction, "source", "dv", "inForce", "unit"}``."""
    whole = [(k, s) for k, (_, s) in enumerate(steps) if _whole(s)]
    moves = [
        (k, _slugs([*s.op.targets, *s.op.to]))
        for k, (_, s) in enumerate(steps)
        if s.ok and s.op.kind == "renumber"
    ]
    out: dict[int, dict[str, Any]] = {}
    # a КС ruling that voided the whole amending law (a "revive" applied, its anchor the
    # law's ДВ issue „87/1995“): the law's failed steps no longer matter from then on
    revived = [
        (j, g) for j, (g, s) in enumerate(steps)
        if s.ok and s.op.kind == "revive" and re.fullmatch(r"\d+/\d+", s.op.anchor or "")
    ]  # fmt: skip
    for k, (gk, s) in enumerate(steps if revived else []):
        if s.ok or gk.source.ks:
            continue
        issue = f"{gk.source.dv.number}/{gk.source.dv.year}"
        hit = next(((j, g) for j, g in revived if j > k and steps[j][1].op.anchor == issue), None)
        if hit is not None:
            j, g = hit
            out[k] = {"by": g.top_label or g.source.short, "source": g.source.id,
                      "dv": f"бр. {g.source.dv.number}/{g.source.dv.year}",
                      "inForce": g.in_force, "unit": "", "kind": "revive"}  # fmt: skip
    for k, (_, s) in enumerate(steps):
        if s.ok or k in out:
            continue
        targets = _slugs(s.op.targets)
        if not targets:
            continue  # a step that names no unit may have touched any
        for j, w in whole:
            if j <= k:
                continue
            units = _whole(w)
            if not all(any(_covers(u, t) for u in units) for t in targets):
                continue
            if any(k < m < j and any(_related(x, t) for x in moved for t in targets)
                   for m, moved in moves):  # fmt: skip
                break
            g = steps[j][0]
            out[k] = {
                "by": g.top_label,
                "source": g.source.id,
                "dv": f"бр. {g.source.dv.number}/{g.source.dv.year}",
                "inForce": g.in_force,
                "unit": next(u for u in units if any(_covers(u, t) for t in targets)),
                "kind": w.op.kind,
            }
            break
    return out


def ai_units(log: Iterable[dict[str, Any]]) -> set[str]:
    """The units AI-applied steps wrote (a step log, as ``consolidation/<act>.json``)."""
    return {u for s in log if s.get("by") == "ai" for u in s.get("touched") or []}


def capped(f: Any) -> bool:
    """Whether :func:`cap` marked the finding (``Finding``)."""
    return AI_CAP_EN.strip() in f.explanation.en


def cap(a: Act, ai: dict[str, set[str]]) -> int:
    """Lower to „За проверка“ (signal) every finding whose citing or cited unit, or one above
    or below either, was written by an AI-applied step (``ai``: act → such units). Returns
    how many were lowered. Nothing lifts them back: AI review never promotes."""
    lowered = 0
    for f in a.findings:
        hit = any(
            any(_related(ref.slug, u) for u in ai.get(ref.act, ()))
            for ref in (f.src, f.tgt)
        )  # fmt: skip
        if not hit:
            continue
        if not capped(f):
            f.explanation.bg += AI_CAP_BG
            f.explanation.en += AI_CAP_EN
        if f.tier in ("proven", "probable"):
            f.tier = "signal"
            lowered += 1
    return lowered
