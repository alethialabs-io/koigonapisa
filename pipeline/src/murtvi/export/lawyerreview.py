# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Lawyers' verdicts in the export (docs/REVIEW-LAWYERS.md, :mod:`murtvi.lawyers`).

Every finding with a current verdict of a verified lawyer gets ``lawyers`` (status, counts,
pseudonymous ids, the names of those who opted in). A **confirmed** finding becomes
„Потвърдено от юрист“ (``proven``) when the kernel checks it (:func:`liftable`), it is not a range
member (a signal by design) and it rests on no AI-applied step (docs/AI-STEPS.md). Nothing else
changes a tier: a dispute, even an upheld one, is a correction for a maintainer to make
(review/README.md §5), not something the export decides.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from murtvi import config, lawyers
from murtvi.amend.ai import provenance
from murtvi.certify.lean import KIND_TO_LEAN
from murtvi.export.aireview import finding_fingerprint
from murtvi.model import Act, LawyerReview

CONFIRMED_BG = "Двама юристи провериха този проблем спрямо Държавен вестник и го потвърдиха."
CONFIRMED_EN = "Two lawyers checked this finding against the State Gazette and confirmed it."


#: the cap's sentence on a probable finding (export.build); a confirmed finding drops it
UNREVIEWED_BG = (
    "Непрегледано от юрист: до първия кръг човешки преглед проблемът е най-много „Вероятно“."
)
#: the same sentence as exports before 12.2026 wrote it („находката“), still swapped if met
UNREVIEWED_BG_BEFORE = (
    "Непрегледано от юрист: до първия кръг човешки преглед находката е най-много „Вероятно“."
)
UNREVIEWED_EN = (
    "Not yet reviewed by a lawyer: capped at Probable until the first human review round."
)


def _swap(text: str, old: str, new: str) -> str:
    return text.replace(old, new) if old in text else f"{text} {new}".strip()


@dataclass
class Store:
    registry: dict[str, dict[str, Any]]
    verdicts: dict[str, list[lawyers.Verdict]]


def reviews_dir() -> Path:
    env = os.environ.get("MURTVI_REVIEWS")
    return Path(env) if env else config.repo_root() / "data" / "reviews"


def load(root: Path | None = None) -> Store:
    root = root or reviews_dir()
    return Store(
        registry=lawyers.load_registry(root / "lawyers.json"),
        verdicts=lawyers.by_finding(lawyers.load_verdicts(root / "lawyer-verdicts.json")),
    )


def liftable(f: Any) -> bool:
    """Whether two lawyers' confirmation may make the finding „Потвърдено от юрист“: the kernel
    checks it (it has a proof, or ``murtvi certify`` will prove it: every finding of a kind the
    kernel models gets one, or certification fails), it is no range member and it rests on no
    AI-applied step."""
    kernel = f.proof is not None or f.kind in KIND_TO_LEAN
    return kernel and not f.range and not provenance.capped(f)


def apply(a: Act, store: Store, units_of: Callable[[str], Mapping[str, Any] | None]) -> int:
    """Record the lawyers' status on ``a``'s findings and lift the confirmed ones (module doc).
    Returns how many findings changed tier."""
    if not store.verdicts:
        return 0
    lifted = 0
    for f in a.findings:
        lines = store.verdicts.get(f.id)
        if not lines:
            continue
        fp = finding_fingerprint(f, units_of)
        now = lawyers.current(
            lines, store.registry, fingerprint=fp, kind=f.kind, tgt=f"{f.tgt.act}/{f.tgt.slug}"
        )
        if not now:
            continue
        d = lawyers.decide(now)
        names = lawyers.public_names(d.confirm, store.registry)
        f.lawyers = LawyerReview(
            status=d.status,
            confirm=len(d.confirm),
            dispute=len(d.dispute),
            unclear=len(d.unclear),
            reviewers=[v.reviewer for v in d.counted],
            names=names or None,
            date=d.date,
        )
        if d.status == "confirmed" and f.tier != "proven" and liftable(f):
            f.tier = "proven"
            bg = f.explanation.bg.replace(UNREVIEWED_BG_BEFORE, UNREVIEWED_BG)
            f.explanation.bg = _swap(bg, UNREVIEWED_BG, CONFIRMED_BG)
            f.explanation.en = _swap(f.explanation.en, UNREVIEWED_EN, CONFIRMED_EN)
            lifted += 1
    return lifted
