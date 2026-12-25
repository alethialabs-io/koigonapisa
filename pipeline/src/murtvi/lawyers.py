# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Lawyers' verdicts on single findings (docs/REVIEW-LAWYERS.md): who counts, when a finding is
„Потвърдено от юрист“, and the κ / per-kind precision report.

Standard library only (``scripts/collect-reviews.py`` imports it without the pipeline's
dependencies). Two public, CC0 files feed it, both written by that script from bot-filed
GitHub issues:

``data/reviews/lawyers.json``
    ``{"lawyers": {"L-…": {"route": "advocate", "verified": "2026-12-23",
    "by": "kep|maintainer|register", "name": "…"}}}``. Only pseudonymous ids: ``name`` is there only
    when the lawyer opted in. Ids not in it (not yet checked against a public register) never
    count.

``data/reviews/lawyer-verdicts.json``
    ``{"verdicts": [{"issue": 7, "url": "…", "date": "…", "finding": "<id>", "fingerprint":
    "<16 hex>|null", "kind": "…", "tgt": "<act>/<slug>", "reviewer": "L-…", "verdict":
    "confirm|dispute|unclear", "classification": "…|null", "note": "…", "conflict": false,
    "adjudicates": false}]}``.

The rule (:func:`decide`), per finding, over the current verdicts of verified lawyers without a
declared conflict, each lawyer's latest verdict only:

- no dispute: **confirmed** with at least two confirmations, else **open**;
- a dispute: settled by the latest **adjudication** after it, the answer of a third lawyer who had
  not answered the finding before and who saw both sides (``adjudicates``). It upholds the
  finding (confirmed, if two lawyers now confirm it) or the dispute (**disputed**);
- a dispute not settled yet: **contested**, or **disputed** when at least two lawyers dispute it
  and none confirms it.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from murtvi import review

VERDICTS = ("confirm", "dispute", "unclear")
STATUSES = ("open", "confirmed", "contested", "disputed")
ROUTES = ("advocate", "magistrate", "notary", "academic")
#: the sharper legal readings a lawyer may add (the web form's list, lib/lawyer.ts)
CLASSIFICATIONS = (
    "obsolete-harmless",
    "implicit-amendment",
    "redirect-clause",
    "deliberate",
    "drafting-error",
    "reading-error",
    "other",
)
#: how many independent lawyers' confirmations make a finding „Потвърдено от юрист“
NEEDED = 2


@dataclass(frozen=True)
class Verdict:
    issue: int
    finding: str
    reviewer: str
    verdict: str
    date: str = ""
    fingerprint: str | None = None
    kind: str = ""
    tgt: str = ""
    classification: str | None = None
    note: str = ""
    conflict: bool = False
    adjudicates: bool = False
    url: str = ""

    @classmethod
    def from_json(cls, d: Mapping[str, Any]) -> Verdict:
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})


@dataclass
class Decision:
    status: str = "open"
    confirm: list[str] = field(default_factory=list)
    dispute: list[str] = field(default_factory=list)
    unclear: list[str] = field(default_factory=list)
    #: the issue of the verdict that settled the status (the last one counted)
    date: str | None = None
    #: the ordered verdicts that counted, after the rules above
    counted: list[Verdict] = field(default_factory=list)


def load_registry(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    return dict(doc.get("lawyers") or {})


def load_verdicts(path: Path) -> list[Verdict]:
    if not path.exists():
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    return [Verdict.from_json(v) for v in doc.get("verdicts") or [] if v.get("verdict") in VERDICTS]


def by_finding(verdicts: Iterable[Verdict]) -> dict[str, list[Verdict]]:
    out: dict[str, list[Verdict]] = defaultdict(list)
    for v in verdicts:
        out[v.finding].append(v)
    return dict(out)


def current(
    lines: Iterable[Verdict],
    registry: Mapping[str, Any],
    *,
    fingerprint: str | None = None,
    kind: str | None = None,
    tgt: str | None = None,
) -> list[Verdict]:
    """The lines that may count on a finding as the export has it now: from verified lawyers,
    without a declared conflict, given on the same reading (fingerprint; a line without one
    on the same kind and target). With no ``fingerprint`` given, every line is current."""
    out = []
    for v in lines:
        if v.reviewer not in registry or registry[v.reviewer].get("revoked") or v.conflict:
            continue
        if fingerprint is not None:
            if v.fingerprint is not None and v.fingerprint != fingerprint:
                continue
            if v.fingerprint is None and ((kind and v.kind != kind) or (tgt and v.tgt != tgt)):
                continue
        out.append(v)
    return out


def decide(lines: Iterable[Verdict]) -> Decision:
    """The finding's status from its current lines (module doc)."""
    ordered = sorted(lines, key=lambda v: v.issue)
    first: dict[str, int] = {}
    latest: dict[str, Verdict] = {}
    for v in ordered:
        first.setdefault(v.reviewer, v.issue)
        latest[v.reviewer] = v
    votes = sorted(latest.values(), key=lambda v: v.issue)
    d = Decision(counted=votes)
    for v in votes:
        getattr(d, v.verdict).append(v.reviewer)
    if votes:
        d.date = votes[-1].date or None
    # an adjudication: a lawyer's first answer on the finding, given seeing both sides
    adjudications = [
        v for v in votes
        if v.adjudicates and first[v.reviewer] == v.issue and v.verdict != "unclear"
    ]  # fmt: skip
    plain_disputes = [v for v in votes if v.verdict == "dispute" and v not in adjudications]
    if not d.dispute:
        d.status = "confirmed" if len(d.confirm) >= NEEDED else "open"
        return d
    last_dispute = max((v.issue for v in plain_disputes), default=-1)
    settling = [v for v in adjudications if v.issue > last_dispute]
    if settling:
        final = settling[-1]
        d.date = final.date or d.date
        if final.verdict == "dispute":
            d.status = "disputed"
        else:
            d.status = "confirmed" if len(d.confirm) >= NEEDED else "open"
        return d
    d.status = "disputed" if len(d.dispute) >= NEEDED and not d.confirm else "contested"
    return d


def public_names(reviewers: Sequence[str], registry: Mapping[str, Any]) -> list[str]:
    """The names of those who opted in to be named, in the order given."""
    return [str(registry[r]["name"]) for r in reviewers if registry.get(r, {}).get("name")]


# --------------------------------------------------------------------------- the report


def answers(
    per_finding: Mapping[str, Sequence[Verdict]],
) -> tuple[list[review.Item], list[review.Answer]]:
    """The verdicts as a review round (murtvi.review): the first two lawyers on a finding are
    ``first`` and ``second``, an adjudication is ``adjudicator``; later ones are left out of κ
    (and of the final verdict, unless they adjudicate)."""
    items: list[review.Item] = []
    out: list[review.Answer] = []
    for fid, lines in sorted(per_finding.items()):
        d = decide(lines)
        if not d.counted:
            continue
        head = d.counted[0]
        item = f"f:{fid}"
        items.append(review.Item(item, head.tgt.split("/")[0], head.kind or "?", "", ""))
        n = 0
        for v in d.counted:
            if v.adjudicates:
                role = "adjudicator"
            elif n < 2:
                role = ("first", "second")[n]
                n += 1
            else:
                continue
            out.append(review.Answer(item, v.reviewer, v.verdict, role, v.conflict))
    return items, out


def report(verdicts: Sequence[Verdict], registry: Mapping[str, Any]) -> dict[str, Any]:
    """κ between the first two lawyers, per-kind precision with Wilson bounds (as a round's
    report, review/README.md §6) and the statuses, from the stored verdicts. Only verified
    lawyers without a declared conflict count."""
    per = by_finding(current(verdicts, registry))
    items, ans = answers(per)
    scored = review.score(items, ans)
    statuses: dict[str, int] = {s: 0 for s in STATUSES}
    for lines in per.values():
        statuses[decide(lines).status] += 1
    classes: dict[str, int] = defaultdict(int)
    for lines in per.values():
        for v in decide(lines).counted:
            if v.classification:
                classes[v.classification] += 1
    return {
        "lawyers": {
            "verified": sum(1 for r in registry.values() if not r.get("revoked")),
            "answering": len({v.reviewer for lines in per.values() for v in lines}),
        },
        "verdicts": sum(len(v) for v in per.values()),
        "findings": statuses,
        "classifications": dict(sorted(classes.items())),
        "kinds": scored["kinds"],
        "agreement": scored["agreement"],
    }
