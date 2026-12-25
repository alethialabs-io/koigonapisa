# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A line-for-line Python mirror of ``kernel/Murtvi/Defects/Check.lean`` and ``Blame.lean``.

The pipeline uses it to *predict* each verdict; the generated Lean theorems then make the
kernel confirm every prediction independently. If the two ever disagree, ``lake build``
fails. The mirror is never trusted on its own.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Literal

EPOCH = dt.date(1879, 1, 1)

UStatus = Literal["live", "repealed", "voided", "pending"]
AStatus = Literal["inForce", "repealed", "pending"]
DefectKind = Literal[
    "actRepealed",
    "dangling",
    "repealed",
    "voided",
    "pending",
    "absent",
    "ambiguous",
    "misdirected",
]
SegKey = tuple[str, int, int, int, str]  # (t, n, s, sup, zone)
UnitKey = tuple[str, tuple[SegKey, ...]]  # (act slug, path)


def day(d: str | dt.date) -> int:
    """Days since 1879-01-01, matching ``Murtvi.Date.ymd``."""
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    return (d - EPOCH).days


@dataclass(frozen=True)
class Span:
    start: int
    stop: int | None

    def contains(self, d: int) -> bool:
        return self.start <= d and (self.stop is None or d < self.stop)

    def endpoints(self) -> list[int]:
        return [self.start] if self.stop is None else [self.start, self.stop]


@dataclass(frozen=True)
class Rec:
    unit: UnitKey
    span: Span
    status: UStatus
    lineage: int


@dataclass(frozen=True)
class ActRec:
    act: str
    span: Span
    status: AStatus


@dataclass(frozen=True)
class Ref:
    id: str
    src: UnitKey
    tgt: UnitKey
    kind: str
    live: Span
    intended: int | None


@dataclass(frozen=True)
class Corpus:
    acts: tuple[ActRec, ...]
    records: tuple[Rec, ...]
    #: Acts built from a seed: their records start at the seed's date, not at the act's.
    seeded: frozenset[str] = frozenset()
    #: Acts whose earliest text is not available (ЗАНН before ДВ бр. 94/1990): they hold
    #: only the units their amendments name, so a unit with no record is unknown, not
    #: dangling.
    unknown: frozenset[str] = frozenset()
    #: Acts published as partial (``summary.partial``: a law promulgated before ДВ is online,
    #: built from its later amendments alone): nothing that cites them is checked.
    partial: frozenset[str] = frozenset()


Verdict = Literal["inactive", "outOfScope", "ok"] | tuple[Literal["defect"], DefectKind]


def check(c: Corpus, r: Ref, d: int) -> Verdict:
    if not r.live.contains(d):
        return "inactive"
    if any(a.act == r.tgt[0] and a.span.contains(d) and a.status == "repealed" for a in c.acts):
        return ("defect", "actRepealed")
    if not any(a.act == r.tgt[0] for a in c.acts):
        return "outOfScope"
    mine = [v for v in c.records if v.unit == r.tgt]
    if not mine:
        return ("defect", "dangling")
    now = [v for v in mine if v.span.contains(d)]
    # only records of the unit the words meant count as its repeal (Check.lineageOk, #114)
    meant = [v for v in now if r.intended is None or v.lineage == r.intended]
    for status in ("repealed", "voided", "pending"):
        if any(v.status == status for v in meant):
            return ("defect", status)
    if not now:
        return ("defect", "absent")
    # two units in force under the cited number, of two lineages: a numbering clash in ДВ
    if len({v.lineage for v in now if v.status == "live"}) > 1:
        return ("defect", "ambiguous")
    if r.intended is not None and not any(v.lineage == r.intended for v in now):
        return ("defect", "misdirected")
    return "ok"


def checkable(c: Corpus, act: str, live: Span, unit: UnitKey | None = None) -> Span:
    """The part of a reference's span that the corpus can check: from the first day the
    cited act has any record. An act built from a seed (a consolidated text, НК or ДОПК)
    has records only from the seed's date; before it the citation is unknown, not
    dangling or absent. In an act whose earliest text is not available (``c.unknown``) a
    cited ``unit`` with no record at all is unknown too: nothing is checked; in a partial
    act (``c.partial``) no unit is checked. An empty span
    (start == stop) checks nothing."""
    if act in c.partial:
        return Span(live.start, live.start)
    if act in c.unknown and unit is not None and not any(v.unit == unit for v in c.records):
        return Span(live.start, live.start)
    if act not in c.seeded:
        return live
    starts = [v.span.start for v in c.records if v.unit[0] == act]
    if not starts or live.start >= min(starts):
        return live
    start = min(starts)
    if live.stop is not None and live.stop <= start:
        return Span(live.stop, live.stop)
    return Span(start, live.stop)


def breakpoints(c: Corpus, r: Ref) -> list[int]:
    """Only intervals relevant to ``r`` (mirrors ``Corpus.breakpoints`` in Blame.lean)."""
    out = list(r.live.endpoints())
    for a in c.acts:
        if a.act == r.tgt[0]:
            out += a.span.endpoints()
    for v in c.records:
        if v.unit == r.tgt:
            out += v.span.endpoints()
    return out


def first_break(c: Corpus, r: Ref) -> int | None:
    cands = [
        b for b in breakpoints(c, r) if r.live.start <= b and isinstance(check(c, r, b), tuple)
    ]
    return min(cands) if cands else None
