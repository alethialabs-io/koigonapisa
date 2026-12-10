# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""In-force resolution and per-unit version history.

Entry into force (ЗНА чл. 40, ал. 1): an act takes effect three days after its
promulgation in Държавен вестник unless it says otherwise. Overrides are read
from the amending act's own § clauses ("Законът влиза в сила от деня на
обнародването", "§ 9 … от 1 март 2024 г.", "три месеца след обнародването").
A clause naming §§ applies to those §§; one without targets to the whole act.

Every amending § becomes a *group* dated by its entry into force. Groups are
applied in date order (ties: promulgation, then document order). After each date
the state is snapshotted. Versions are the runs of identical snapshots per unit
path. A unit that appears at an in-force date later than the promulgation of the
§ that created it is ``pending`` in between.
"""

from __future__ import annotations

import calendar
import copy as _copy
import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass, field

from murtvi.amend.engine import ActState, Change, Node, Step, apply_group
from murtvi.amend.instructions import Located
from murtvi.model import DvIssue, Path
from murtvi.parse.amending import AmendOp

DEFAULT_DAYS = 3  # ЗНА чл. 40, ал. 1


@dataclass(frozen=True)
class Source:
    """One ДВ material that contributes to the act's history."""

    id: str  # stable slug of the source act, e.g. "zid-zzlpspoin-2023-88"
    title: str
    short: str
    dv: DvIssue
    url: str
    sha256: str
    id_mat: int
    #: An official consolidated text (not ДВ) used as the starting state; see parse.seed.
    seed: bool = False
    #: A Constitutional Court ruling (parse.ks), not an amending act.
    ks: bool = False

    @property
    def promulgated(self) -> str:
        return self.dv.date


def add_months(d: dt.date, months: int) -> dt.date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def in_force_date(promulgated: str, rule: str | None, iso: str | None) -> tuple[str, str]:
    """(ISO date, rule label) for one in-force clause.

    "N дни/месеца след обнародването": the term runs from the day after the issue
    date and the act takes effect the day after the term ends. ДВ бр. 27/27.03.2018
    (+3 дни) → 31.03.2018; ДВ бр. 11/02.02.2023 (+3 месеца) → 04.05.2023.
    """
    p = dt.date.fromisoformat(promulgated)
    start = p + dt.timedelta(days=1)
    if rule == "date" and iso:
        return iso, f"от {iso}"
    if rule == "promulgation":
        return p.isoformat(), "от деня на обнародването"
    if rule and rule.startswith("promulgation+"):
        k = rule.removeprefix("promulgation+")
        n, unit = int(k[:-1]), k[-1]
        if unit == "d":
            end = start + dt.timedelta(days=n - 1)
            word = "дни"
        else:
            end = add_months(start, n if unit == "m" else 12 * n)  # ЗЗД чл. 60, ал. 2
            word = "месеца" if unit == "m" else "години"
        return (end + dt.timedelta(days=1)).isoformat(), f"{n} {word} след обнародването"
    end = start + dt.timedelta(days=DEFAULT_DAYS - 1)
    return (end + dt.timedelta(days=1)).isoformat(), "ЗНА чл. 40, ал. 1: три дни след обнародването"


def _covers(target: Path, path: Path) -> int:
    """Length of ``target`` if it names ``path`` or an ancestor of it, else 0. Zones are
    ignored: an in-force clause writes "параграф 34", the instruction sits in the ПЗР."""
    if not target or len(target) > len(path):
        return 0
    for a, b in zip(target, path, strict=False):
        if (a.t, a.n, a.s) != (b.t, b.n, b.s):
            return 0
    return len(target)


def resolve_in_force(promulgated: str, clauses: Iterable[AmendOp], top: Path) -> tuple[str, str]:
    """In-force date of the amending instruction at ``top`` (a § or a point in it).

    The clause naming the most specific enclosing unit wins ("параграф 34, т. 8 …" over
    "параграф 34 …"); then the act-wide clause ("Законът влиза в сила от …", the first
    clause without targets); then the ЗНА default."""
    whole: tuple[str, str] | None = None
    best: tuple[int, tuple[str, str]] | None = None
    for c in clauses:
        if not c.targets:
            if whole is None:
                whole = in_force_date(promulgated, c.in_force_rule, c.in_force)
            continue
        k = max((_covers(t, top) for t in c.targets), default=0)
        if k and (best is None or k > best[0]):
            best = (k, in_force_date(promulgated, c.in_force_rule, c.in_force))
    if best is not None:
        return best[1]
    return whole or in_force_date(promulgated, None, None)


@dataclass
class Group:
    source: Source
    top: Path
    top_label: str
    ops: list[Located]
    in_force: str
    rule: str
    order: int


@dataclass
class Snap:
    node: Node

    def key(self) -> tuple[object, ...]:
        n = self.node
        return (n.status, n.text, n.heading, n.lineage, n.consolidation, n.change, n.enactment)


@dataclass
class VersionRec:
    start: str
    stop: str | None
    status: str  # live | repealed | pending
    node: Node
    published: str
    source: Source


@dataclass
class History:
    sources: dict[str, Source]
    steps: list[tuple[Group, Step]] = field(default_factory=list)
    versions: dict[str, list[VersionRec]] = field(default_factory=dict)
    final: ActState | None = None
    groups: list[Group] = field(default_factory=list)
    base_in_force: str = ""


def build_groups(
    source: Source, located: list[Located], clauses: list[AmendOp], order0: int
) -> list[Group]:
    groups: dict[tuple[str, str], Group] = {}
    for i, loc in enumerate(located):
        top = loc.top.path
        date, rule = resolve_in_force(source.promulgated, clauses, loc.instruction.path)
        key = (loc.top.label, date)
        if key not in groups:
            groups[key] = Group(source, top, loc.top.label, [], date, rule, order0 + i)
        groups[key].ops.append(loc)
    return list(groups.values())


def run(
    base: ActState,
    base_source: Source,
    base_in_force: str,
    groups: list[Group],
) -> History:
    """Apply all groups in in-force order and record per-unit versions."""
    hist = History(sources={base_source.id: base_source}, groups=groups)
    hist.base_in_force = base_in_force
    for g in groups:
        hist.sources[g.source.id] = g.source
    snaps: list[tuple[str, dict[str, Snap]]] = [(base_in_force, _snapshot(base))]
    ordered = sorted(groups, key=lambda g: (g.in_force, g.source.promulgated, g.order))
    i = 0
    while i < len(ordered):
        date = ordered[i].in_force
        while i < len(ordered) and ordered[i].in_force == date:
            g = ordered[i]
            pairs = [
                (loc.op, Change("amended", g.source.id, g.top, g.top_label, loc.op.raw))
                for loc in g.ops
            ]
            hist.steps += [(g, s) for s in apply_group(base, pairs)]
            i += 1
        snaps.append((date, _snapshot(base)))
    hist.final = base
    hist.versions = _versions(snaps, hist, base_source)
    return hist


def _snapshot(st: ActState) -> dict[str, Snap]:
    return {slug: Snap(_copy.copy(n)) for slug, n in st.nodes.items()}


def _versions(
    snaps: list[tuple[str, dict[str, Snap]]], hist: History, base_source: Source
) -> dict[str, list[VersionRec]]:
    out: dict[str, list[VersionRec]] = {}
    slugs: list[str] = []
    for _, s in snaps:
        slugs += [k for k in s if k not in out]
        for k in s:
            out.setdefault(k, [])
    for slug in slugs:
        recs: list[VersionRec] = []
        prev: Snap | None = None
        for date, s in snaps:
            cur = s.get(slug)
            if prev is not None and (cur is None or cur.key() != prev.key()):
                recs[-1].stop = date
            if cur is not None and (prev is None or cur.key() != prev.key()):
                src = hist.sources.get(
                    cur.node.change.source if cur.node.change else "", base_source
                )
                recs.append(VersionRec(date, None, cur.node.status, cur.node, src.promulgated, src))
            prev = cur
        recs = [r for r in recs if r.stop is None or r.stop > r.start]
        _pending(recs)
        out[slug] = recs
    return out


def _pending(recs: list[VersionRec]) -> None:
    """Promulgated but not yet in force: a unit that did not exist before."""
    if not recs:
        return
    first = recs[0]
    # A seed's units were in force before the seed was taken; they were never pending.
    if first.published < first.start and not first.source.seed:
        recs.insert(
            0,
            VersionRec(
                first.published, first.start, "pending", first.node, first.published, first.source
            ),
        )
    for k in range(len(recs) - 1, 0, -1):
        a, b = recs[k - 1], recs[k]
        if a.stop is not None and a.stop < b.start and b.published < b.start:
            gap_from = max(a.stop, b.published)
            recs.insert(k, VersionRec(gap_from, b.start, "pending", b.node, b.published, b.source))


__all__ = [
    "DEFAULT_DAYS",
    "Group",
    "History",
    "Source",
    "VersionRec",
    "add_months",
    "build_groups",
    "in_force_date",
    "resolve_in_force",
    "run",
]
