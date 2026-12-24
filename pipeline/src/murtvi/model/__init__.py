# SPDX-FileCopyrightText: 2026 Borislav Borisov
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
Zone = Literal["dr", "pr", "zr", "pzr", "pdr", "dzr"]
SegType = Literal[
    "part",
    "division",
    "chapter",
    "section",
    "art",
    "para",
    "item",
    "letter",
    "sec",
    "annex",
    "row",
    "col",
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
    "ambiguous",
    "orphan-delegation",
    "expired-deadline",
    "cycle",
]
Tier = Literal["proven", "probable", "signal"]
#: How a finding is known (Lexifina STANDARDS §3): ``proved`` by the kernel; the others reserved.
Basis = Literal["proved", "mechanical", "reading"]
#: Lexifina's reference fault kinds (STANDARDS §2), our kinds mapped onto them.
LexifinaKind = Literal["danglingRef", "refToInactive", "wrongReference"]
#: When the target broke, against the day the citing words were enacted (VLRS timing cases).
TimingCase = Literal["ended-after-source", "born-broken", "before-coverage", "undetermined"]
#: Why a reference the rule judges defective is kept on purpose, not reported as a finding.
DeliberateRule = Literal[
    "named-repealed",
    "transitional-after-break",
    "repealed-together",
    "recreated-together",
    "predecessor-act",
    "no-overlap",
    "range-gap",
    "deferred-together",
    "moved-within-range",
    "moved-together",
]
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
    consolidation: Literal["verbatim", "derived", "partial", "ai"] | None = None
    lineage: int | None = Field(default=None, ge=0)


class Unit(_Model):
    slug: str
    path: list[Segment]
    label: str
    heading: str | None = None
    parent: str | None = None
    versions: list[Version]
    #: A second unit under the same number while a numbering clash in ДВ lasts: two laws
    #: gave the number to units of their own (ДВ бр. 84 and 85/2023, ЗКФН чл. 13, ал. 1, т.
    #: 44), and the act has both until a later law numbers one of them again
    parallel: list[Version] | None = None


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
    scope: Literal["outside", "act", "spent"] | None = None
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
    #: The citing words stood, under an earlier number of the citing unit, from this day:
    #: the unit was renumbered with them (:func:`murtvi.export.build.carry_renumbered`). The
    #: kernel checks the reference from then, so a break before the renumbering is dated.
    carriedFrom: Date | None = None  # noqa: N815
    #: The cited unit, written by the same ДВ issue as the citing words, enters into force on
    #: this day, later ("Разпоредбата на чл. 38, ал. 2 влиза в сила шест месеца след
    #: обнародването …", ЗДД ПЗР § 6): the citation waits for it, and the kernel checks the
    #: reference from then (:func:`murtvi.export.build.wait_for_deferred`).
    waitsFrom: Date | None = None  # noqa: N815
    kernel: RefKernel | None = None

    @property
    def checked_from(self) -> str:
        """The first day the kernel checks the reference over."""
        return self.waitsFrom or self.carriedFrom or self.live.from_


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


class Timing(_Model):
    """When the target broke (``brokenSince``), against ``enacted``: the start of the citing
    unit's current text (for a seed's text, its latest "Нов/Изм. – ДВ, бр. …" note)."""

    case: TimingCase
    enacted: Date | None = None


class Review(_Model):
    """A recorded check of a finding against the official ДВ text (``data/review/ai``,
    docs/REVIEW-AI.md). ``ai``: an AI reviewer; it may make a finding „Вероятно“, never
    „Потвърдено от юрист“."""

    by: Literal["ai"]
    date: Date
    verdict: Literal["holds", "false"]
    reason: str | None = None


class LawyerReview(_Model):
    """Lawyers' verdicts on the finding (data/reviews, docs/REVIEW-LAWYERS.md): only verified
    lawyers without a declared conflict count. ``confirmed``: at least two confirmed it and no
    dissent is left unsettled; that, on a kernel-checked finding, is „Потвърдено от юрист“.
    ``reviewers`` are pseudonymous ids; ``names`` only those who opted in to be named."""

    status: Literal["open", "confirmed", "contested", "disputed"]
    confirm: int = Field(ge=0)
    dispute: int = Field(ge=0)
    unclear: int = Field(ge=0)
    reviewers: list[str]
    names: list[str] | None = None
    date: Date | None = None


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
    timing: Timing | None = None
    basis: Basis | None = None
    lexifinaKind: LexifinaKind | None = None  # noqa: N815
    #: A member inside a range („чл. 164, ал. 1 – 7“): the range's key, shared by its members
    range: str | None = None
    review: Review | None = None
    lawyers: LawyerReview | None = None


class Deliberate(_Model):
    """A reference the rule judges defective that the legislator wrote, or left, on purpose:
    counted and listed, never a finding. Its kernel verdict stays on the reference."""

    reference: str
    src: UnitRef
    tgt: UnitRef
    quote: str
    kind: DefectKind
    rule: DeliberateRule
    brokenSince: Date | None = None  # noqa: N815
    reason: Explanation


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


class Coverage(_Model):
    """Denominators: what the act's references and amendment steps were, and where each went.
    ``extracted`` = ``inScope`` + ``outside`` + ``wholeAct`` + ``spent``; the kernel-checked
    count is ``kernel.checked``."""

    extracted: int = Field(ge=0)
    inScope: int = Field(ge=0)  # noqa: N815
    outside: int = Field(ge=0)
    wholeAct: int = Field(ge=0)  # noqa: N815
    steps: int = Field(ge=0)
    failedSteps: int = Field(ge=0)  # noqa: N815
    failedAnnexSteps: int = Field(ge=0)  # noqa: N815
    signalRanges: int = Field(ge=0)  # noqa: N815
    deliberate: int = Field(ge=0)
    #: of ``failedSteps``, those a later step superseded (docs/AI-STEPS.md)
    supersededSteps: int | None = Field(default=None, ge=0)  # noqa: N815
    #: steps applied from a model's proposal the deterministic gate accepted
    aiSteps: int | None = Field(default=None, ge=0)  # noqa: N815
    #: references in a spent amending § (kept, never judged)
    spent: int | None = Field(default=None, ge=0)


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
    #: None: curated (written only for automatic acts, docs/SCALE.md)
    curation: Literal["curated", "automatic"] | None = None
    #: True: an automatic act built without its promulgated text (a law promulgated before
    #: ДВ is online, 1989), from its later amendments alone; no verdict rests on it
    partial: bool | None = None
    health: Health
    kernel: ActKernel | None = None
    coverage: Coverage | None = None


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
    deliberate: list[Deliberate] | None = None
    #: findings a review found false against ДВ: out of the counts, kept for the engine's fixes
    rejected: list[Finding] | None = None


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
    extracted: int | None = None
    inScope: int | None = None  # noqa: N815
    checked: int | None = None
    outside: int | None = None
    wholeAct: int | None = None  # noqa: N815
    steps: int | None = None
    failedSteps: int | None = None  # noqa: N815
    signalRanges: int | None = None  # noqa: N815
    deliberate: int | None = None
    spent: int | None = None


class HeldBack(_Model):
    """A law in force not built or not published (docs/SCALE.md)."""

    slug: ActSlug | None = None
    title: str
    short: str
    reason: Literal["failed-steps", "no-html-base", "no-base", "build-error"]
    steps: int | None = Field(default=None, ge=0)
    failedSteps: int | None = Field(default=None, ge=0)  # noqa: N815
    supersededSteps: int | None = Field(default=None, ge=0)  # noqa: N815
    aiSteps: int | None = Field(default=None, ge=0)  # noqa: N815
    detail: str | None = None


class GateCheck(_Model):
    name: str
    ok: bool
    detail: str | None = None


class GateVerdict(_Model):
    version: str
    ok: bool
    checks: list[GateCheck]


class AiEdit(_Model):
    unit: str
    old: str
    new: str


class AiProposal(_Model):
    applicable: bool
    edits: list[AiEdit]
    note: str


class AiStep(_Model):
    """The AI step applier's record on a step of ``consolidation/<act>.json``
    (docs/AI-STEPS.md)."""

    outcome: Literal["accepted", "refused", "declined", "pending"]
    key: Sha256
    author: str | None = None
    model: str | None = None
    date: Date | None = None
    brief: str | None = None
    gateVersion: str  # noqa: N815
    engineReason: str  # noqa: N815
    attempt: int | None = Field(default=None, ge=1)
    attempts: int | None = Field(default=None, ge=0)
    proposal: AiProposal | None = None
    gate: GateVerdict | None = None


class SupersededBy(_Model):
    """A failed step a later step that applied replaced or repealed whole."""

    by: str
    source: str
    dv: str
    inForce: Date  # noqa: N815
    unit: str
    kind: Literal["replace", "repeal"]


class StepLogEntry(_Model):
    """One step of ``consolidation/<act>.json``."""

    scope: Literal["body", "annex"]
    source: str
    dv: str
    url: str
    instruction: str
    inForce: Date  # noqa: N815
    inForceRule: str  # noqa: N815
    op: dict[str, Any]
    ok: bool
    reason: str | None
    touched: list[str]
    warnings: list[str]
    by: Literal["ai"] | None = None
    ai: AiStep | None = None
    superseded: SupersededBy | None = None


class Index(_Model):
    generatedAt: str  # noqa: N815
    asOf: Date  # noqa: N815
    demo: bool
    acts: list[ActSummary]
    #: over the curated acts only (the headline counts)
    totals: Totals
    totalsAutomatic: Totals | None = None  # noqa: N815
    heldBack: list[HeldBack] | None = None  # noqa: N815
    #: a slug an act was published under before a rename → its slug now (registry
    #: ``former[].slug``); the site redirects the old URLs (308)
    formerSlugs: dict[str, str] | None = None  # noqa: N815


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
    "Review": Review,
    "LawyerReview": LawyerReview,
    "Timing": Timing,
    "Deliberate": Deliberate,
    "Coverage": Coverage,
    "Health": Health,
    "ActKernel": ActKernel,
    "ActSummary": ActSummary,
    "Act": Act,
    "Graph": Graph,
    "HeldBack": HeldBack,
    "Totals": Totals,
    "Index": Index,
    "AiStep": AiStep,
    "SupersededBy": SupersededBy,
    "StepLogEntry": StepLogEntry,
}

__all__ = [
    "SCHEMA_MODELS",
    "Act",
    "ActKernel",
    "ActKind",
    "ActSlug",
    "ActSummary",
    "AiStep",
    "Anchor",
    "Cause",
    "Coverage",
    "Date",
    "Deliberate",
    "DvIssue",
    "Finding",
    "Graph",
    "Health",
    "HeldBack",
    "Index",
    "Interval",
    "LawyerReview",
    "Path",
    "Proof",
    "RefKernel",
    "Reference",
    "ReferenceKind",
    "Review",
    "SegType",
    "Segment",
    "StepLogEntry",
    "SupersededBy",
    "Timing",
    "Unit",
    "UnitRef",
    "Version",
    "Zone",
    "dump",
]
