# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Pydantic models mirroring ``packages/schema/murtvi.schema.json`` ``$defs``.

The JSON Schema is the single source of truth. ``tests/test_model_schema.py``
checks both directions: exported instances validate against the schema, and the
models' property/required sets match each ``$defs`` entry, so drift fails CI.

Export with :func:`dump` (``by_alias=True, exclude_none=True``): several schema
property names (``from``) are Python keywords and are aliased.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Date = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
ActSlug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]*$")]

ActKind = Literal[
    "konstitutsiya",
    "kodeks",
    "zakon",
    "zid",
    "pravilnik",
    "naredba",
    "postanovlenie",
    "reshenie-ks",
    "other",
]
Zone = Literal["dr", "pr", "zr", "pzr", "pdr"]
SegType = Literal[
    "part", "division", "chapter", "section", "art", "para", "item", "letter", "sec", "annex"
]
ReferenceKind = Literal["explicit", "self", "definition", "delegation", "deadline"]
DefectKind = Literal[
    "dangling",
    "absent",
    "repealed",
    "act-repealed",
    "pending",
    "ks-voided",
    "ks-partial",
    "misdirected",
    "orphan-delegation",
    "expired-deadline",
    "cycle",
]
Tier = Literal["proven", "probable", "signal"]
CauseType = Literal[
    "enacted", "amended", "inserted", "renumbered", "repealed", "ks-voided", "lapsed", "seed"
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Segment(_Model):
    """One structural step; ``s`` is the 1-based Cyrillic suffix index (а=1)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, frozen=True)

    t: SegType
    n: int = Field(ge=0)
    s: int = Field(default=0, ge=0)
    sup: int = Field(default=0, ge=0)
    """Superscript on a stacked suffix: чл. 143я¹ = (art, 143, s=30, sup=1)."""
    zone: Zone | None = None


Path = tuple[Segment, ...]


class UnitRef(_Model):
    act: ActSlug
    path: list[Segment]
    label: str
    slug: str


class DvIssue(_Model):
    year: int
    number: int
    date: Date
    idObj: int | None = None  # noqa: N815 - schema property name


class Interval(_Model):
    from_: Date = Field(alias="from")
    to: Date | None = None


class Cause(_Model):
    type: CauseType
    dv: DvIssue | None = None
    by: UnitRef | None = None
    ruling: str | None = None
    from_: list[Segment] | None = Field(default=None, alias="from")


class Version(_Model):
    span: Interval
    published: Date | None = None
    status: Literal["live", "repealed", "voided", "pending"]
    cause: Cause
    text: str | None = None
    textSha256: Sha256 | None = None  # noqa: N815
    consolidation: Literal["verbatim", "derived", "partial"] | None = None
    lineage: int | None = Field(default=None, ge=0)


class Unit(_Model):
    slug: str
    path: list[Segment]
    label: str
    heading: str | None = None
    parent: str | None = None
    versions: list[Version]


class Anchor(_Model):
    source: Literal["dv", "parliament", "constcourt", "derived"]
    url: str
    sha256: Sha256 | None = None
    start: int | None = None
    end: int | None = None
    quote: str | None = None
    fact: str | None = None


class RefKernel(_Model):
    """What the Lean kernel established about a reference's verdict on the export's day.

    Checked: ``theorem`` states the verdicts of a list of references, this one at ``index``,
    and ``verdict`` is its entry (``ok``, ``inactive`` or ``defect:<kind>``). Out of scope:
    ``scope`` says why nothing judges it (``outside``: the cited act is not in the corpus;
    ``act``: the act as a whole is cited). In scope but not checked: ``unchecked`` says why."""

    theorem: str | None = None
    index: int | None = Field(default=None, ge=0)
    verdict: str | None = None
    scope: Literal["outside", "act"] | None = None
    unchecked: str | None = None


class Reference(_Model):
    id: str
    src: UnitRef
    tgt: UnitRef
    kind: ReferenceKind
    quote: str
    start: int | None = None
    end: int | None = None
    live: Interval
    intended: int | None = Field(default=None, ge=0)
    kernel: RefKernel | None = None


class Proof(_Model):
    module: str
    theorem: str
    statement: str
    source: str | None = None
    axioms: list[str] | None = None
    checked: str | None = None
    leanVersion: str | None = None  # noqa: N815


class BrokenSince(_Model):
    date: Date
    cause: Cause | None = None


class Explanation(_Model):
    bg: str
    en: str


class Finding(_Model):
    id: str
    act: ActSlug
    reference: str
    src: UnitRef
    tgt: UnitRef
    kind: DefectKind
    tier: Tier
    asOf: Date  # noqa: N815
    brokenSince: BrokenSince | None = None  # noqa: N815
    anchors: list[Anchor]
    proof: Proof | None = None
    explanation: Explanation


class FindingCounts(_Model):
    proven: int
    probable: int
    signal: int


class Labyrinth(_Model):
    median: float | None = None
    p90: float | None = None
    maxDepth: int | None = None  # noqa: N815


class Health(_Model):
    score: float = Field(ge=0, le=100)
    references: int
    findings: FindingCounts
    labyrinth: Labyrinth | None = None


class ActKernel(_Model):
    """Per act: how many of its references the kernel judged on ``asOf``, and where."""

    asOf: Date  # noqa: N815
    checked: int = Field(ge=0)
    ok: int = Field(ge=0)
    inactive: int = Field(ge=0)
    defect: int = Field(ge=0)
    outOfScope: int = Field(ge=0)  # noqa: N815
    unchecked: int = Field(ge=0)
    modules: list[str]
    lemma: str
    leanVersion: str | None = None  # noqa: N815


class ActSummary(_Model):
    slug: ActSlug
    kind: ActKind
    title: str
    titleEn: str | None = None  # noqa: N815
    short: str
    promulgated: DvIssue | None = None
    lastAmended: DvIssue  # noqa: N815
    status: Literal["in-force", "repealed", "pending"] | None = None
    consolidation: Literal["complete", "partial"]
    health: Health
    kernel: ActKernel | None = None


class TimelineEntry(_Model):
    dv: DvIssue
    change: str
    by: UnitRef | None = None
    units: list[str] | None = None


class Act(_Model):
    summary: ActSummary
    timeline: list[TimelineEntry]
    units: list[Unit]
    references: list[Reference]
    findings: list[Finding]


class GraphNode(_Model):
    id: str
    act: str
    label: str
    inDegree: int | None = None  # noqa: N815
    depth: int | None = None


class GraphEdge(_Model):
    source: str
    target: str
    status: Literal["ok", "defect", "signal"]
    finding: str | None = None
    live: Interval | None = None


class Graph(_Model):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class Totals(_Model):
    acts: int
    references: int
    proven: int
    probable: int
    signal: int


class Index(_Model):
    generatedAt: str  # noqa: N815
    asOf: Date  # noqa: N815
    demo: bool
    acts: list[ActSummary]
    totals: Totals


def dump(model: BaseModel) -> dict[str, Any]:
    """Serialize a model in export form (schema property names, no nulls)."""
    return model.model_dump(mode="json", by_alias=True, exclude_none=True)


#: Map of schema ``$defs`` name → model, for contract tests and codegen checks.
SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "Segment": Segment,
    "UnitRef": UnitRef,
    "DvIssue": DvIssue,
    "Interval": Interval,
    "Cause": Cause,
    "Version": Version,
    "Unit": Unit,
    "Anchor": Anchor,
    "RefKernel": RefKernel,
    "Reference": Reference,
    "Proof": Proof,
    "Finding": Finding,
    "Health": Health,
    "ActKernel": ActKernel,
    "ActSummary": ActSummary,
    "Act": Act,
    "Graph": Graph,
    "Index": Index,
}

__all__ = [
    "SCHEMA_MODELS",
    "Act",
    "ActKernel",
    "ActKind",
    "ActSlug",
    "ActSummary",
    "Anchor",
    "Cause",
    "Date",
    "DvIssue",
    "Finding",
    "Graph",
    "Health",
    "Index",
    "Interval",
    "Path",
    "Proof",
    "RefKernel",
    "Reference",
    "ReferenceKind",
    "SegType",
    "Segment",
    "Unit",
    "UnitRef",
    "Version",
    "Zone",
    "dump",
]
