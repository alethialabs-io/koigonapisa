# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The pydantic models must stay in lock-step with packages/schema/murtvi.schema.json."""

from __future__ import annotations

import json
from typing import Any

import jsonschema
import pytest
from referencing import Registry, Resource

from murtvi import model as m
from murtvi.config import schema_path
from murtvi.legal.paths import parse_path, path_slug
from murtvi.parse.structure import to_schema_units

SCHEMA: dict[str, Any] = json.loads(schema_path().read_text(encoding="utf-8"))


def validator_for(defname: str) -> jsonschema.Draft202012Validator:
    resource = Resource.from_contents(SCHEMA)
    reg = Registry().with_resource(SCHEMA["$id"], resource)
    return jsonschema.Draft202012Validator(
        {"$ref": f"{SCHEMA['$id']}#/$defs/{defname}"}, registry=reg
    )


def ref(act: str, label: str) -> m.UnitRef:
    path = parse_path(label)
    return m.UnitRef(act=act, path=list(path), label=label, slug=path_slug(path))


DV = m.DvIssue(year=2026, number=92, date="2026-10-06", idObj=12700)
HEALTH = m.Health(
    score=97.5,
    references=40,
    findings=m.FindingCounts(proven=1, probable=0, signal=0),
    labyrinth=m.Labyrinth(median=2.0, p90=5.0, maxDepth=9),
)
SUMMARY = m.ActSummary(
    slug="gpk", kind="kodeks", title="Граждански процесуален кодекс", short="ГПК",
    promulgated=m.DvIssue(year=2007, number=59, date="2007-07-20"), lastAmended=DV,
    status="in-force", consolidation="partial", health=HEALTH,
    coverage=m.Coverage(extracted=44, inScope=40, outside=3, wholeAct=1, steps=12,
                        failedSteps=1, failedAnnexSteps=0, signalRanges=0, deliberate=1),
)  # fmt: skip
SRC = ref("gpk", "чл. 388ц, ал. 1")
TGT = ref("gpk", "чл. 388т, ал. 3")
REFERENCE = m.Reference(
    id="chl-388ts/al-1--r1", src=SRC, tgt=TGT, kind="explicit", quote="по чл. 388т, ал. 3",
    start=37, end=55, live=m.Interval(**{"from": "2026-10-09"}),
)  # fmt: skip
CAUSE = m.Cause(type="renumbered", dv=DV, by=ref("zid-gpk-2026-92", "§ 1"),
                **{"from": [m.Segment(t="art", n=388)]})  # fmt: skip
FINDING = m.Finding(
    id="gpk-chl-388ts-al-1--r1", act="gpk", reference=REFERENCE.id, src=SRC, tgt=TGT,
    kind="repealed", tier="probable", asOf="2026-12-10",
    brokenSince=m.BrokenSince(date="2026-10-09", cause=CAUSE),
    anchors=[m.Anchor(source="dv", url="https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=246208",
                      sha256="0" * 64, start=1, end=5, quote="x", fact="f")],
    proof=m.Proof(module="Corpus.Gpk.Findings", theorem="t", statement="s", axioms=["propext"]),
    explanation=m.Explanation(bg="пример", en="example"),
    timing=m.Timing(case="ended-after-source", enacted="2007-07-21"), basis="proved",
    lexifinaKind="refToInactive",
    review=m.Review(by="ai", date="2026-12-16", verdict="holds", reason="Чл. 388т е отменен."),
    lawyers=m.LawyerReview(status="confirmed", confirm=2, dispute=0, unclear=0,
                           reviewers=["L-aaaa", "L-bbbb"], names=["Иван Петров"],
                           date="2026-12-23"),
)  # fmt: skip
DELIBERATE = m.Deliberate(
    reference="chl-388ts/al-1--r2", src=SRC, tgt=TGT, quote="по отменения чл. 388т",
    kind="repealed", rule="named-repealed", brokenSince="2026-10-09",
    reason=m.Explanation(bg="умишлено", en="on purpose"),
)  # fmt: skip
UNIT = m.Unit(
    slug="chl-388ts/al-1", path=SRC.path, label=SRC.label, parent="chl-388ts",
    versions=[m.Version(span=m.Interval(**{"from": "2026-10-09"}), published="2026-10-06",
                        status="live", cause=m.Cause(type="inserted", dv=DV), text="…",
                        textSha256="a" * 64, consolidation="verbatim")],
)  # fmt: skip
ACT = m.Act(
    summary=SUMMARY,
    timeline=[m.TimelineEntry(dv=DV, change="ЗИД", by=ref("zid-gpk-2026-92", "§ 1"),
                              units=["chl-388s"])],
    units=[UNIT], references=[REFERENCE], findings=[FINDING], deliberate=[DELIBERATE],
    rejected=[FINDING.model_copy(update={"review": m.Review(by="ai", date="2026-12-16",
                                                            verdict="false")})],
)  # fmt: skip
GRAPH = m.Graph(
    nodes=[m.GraphNode(id="gpk/chl-1", act="gpk", label="чл. 1 ГПК", inDegree=3, depth=1)],
    edges=[m.GraphEdge(source="gpk/chl-1", target="gpk/chl-2", status="ok",
                       live=m.Interval(**{"from": "2007-07-21", "to": "2026-10-09"}))],
)  # fmt: skip
HELD = m.HeldBack(slug="zx", title="Закон за X", short="ЗX", reason="failed-steps", steps=40,
                  failedSteps=9, detail="9 of 40 steps not applied (22.5 %)")  # fmt: skip
INDEX = m.Index(
    generatedAt="2026-12-10T12:00:00Z", asOf="2026-12-10", demo=False, acts=[SUMMARY],
    totals=m.Totals(acts=1, references=40, proven=1, probable=0, signal=0, extracted=44,
                    inScope=40, checked=38, deliberate=1),
    totalsAutomatic=m.Totals(acts=0, references=0, proven=0, probable=0, signal=0),
    heldBack=[HELD],
)  # fmt: skip

AI_STEP = m.AiStep(
    outcome="accepted", key="a" * 64, author="claude-code", model="claude-opus-5-5",
    date="2026-12-19", brief="1", gateVersion="1",
    engineReason="text not found: „в левове и чуждестранна валута“", attempt=1, attempts=1,
    proposal=m.AiProposal(applicable=True, note="the quote lacks „в“",
                          edits=[m.AiEdit(unit="chl-1", old=" в левове и в чуждестранна валута",
                                          new="")]),
    gate=m.GateVerdict(version="1", ok=True, checks=[m.GateCheck(name="once", ok=True)]),
)  # fmt: skip
SUPERSEDED = m.SupersededBy(by="§ 1", source="zid-zpp-2024-10", dv="бр. 10/2024",
                            inForce="2024-03-01", unit="chl-2", kind="replace")  # fmt: skip

SAMPLES: dict[str, Any] = {
    "Segment": m.Segment(t="sec", n=5, s=1, zone="pzr"),
    "UnitRef": SRC,
    "DvIssue": DV,
    "Interval": m.Interval(**{"from": "2026-01-01", "to": "2027-01-01"}),
    "Cause": CAUSE,
    "Version": UNIT.versions[0],
    "Unit": UNIT,
    "Anchor": FINDING.anchors[0],
    "Reference": REFERENCE,
    "RefKernel": m.RefKernel(theorem="Corpus.GpkRefs0.v1_1_0", index=3, verdict="ok"),
    "Proof": FINDING.proof,
    "Finding": FINDING,
    "Review": FINDING.review,
    "LawyerReview": FINDING.lawyers,
    "Timing": FINDING.timing,
    "Deliberate": DELIBERATE,
    "Coverage": SUMMARY.coverage,
    "Health": HEALTH,
    "ActSummary": SUMMARY,
    "ActKernel": m.ActKernel(
        asOf="2026-12-10",
        checked=38,
        ok=36,
        inactive=1,
        defect=1,
        outOfScope=2,
        unchecked=0,
        modules=["Corpus.GpkRefs0"],
        lemma="Murtvi.ok_of_map",
        leanVersion="4.36.0",
    ),
    "Act": ACT,
    "Graph": GRAPH,
    "HeldBack": HELD,
    "Totals": INDEX.totals,
    "Index": INDEX,
    "AiStep": AI_STEP,
    "SupersededBy": SUPERSEDED,
    "StepLogEntry": m.StepLogEntry(
        scope="body",
        source="zid-zpp-2023-50",
        dv="бр. 50/2023",
        url="u",
        instruction="§ 1",
        inForce="2023-07-01",
        inForceRule="date",
        op={"kind": "delete-words", "raw": "…"},
        ok=False,
        reason="text not found: „в левове“",
        touched=["chl-1"],
        warnings=[],
        ai=AI_STEP.model_copy(update={"outcome": "refused"}),
        superseded=SUPERSEDED,
    ),
}


@pytest.mark.parametrize("name", sorted(m.SCHEMA_MODELS))
def test_sample_exports_validate(name):
    validator_for(name).validate(m.dump(SAMPLES[name]))


def test_every_schema_object_def_has_a_model():
    object_defs = {k for k, v in SCHEMA["$defs"].items() if v.get("type") == "object"}
    assert object_defs == set(m.SCHEMA_MODELS)


def _props(schema: dict[str, Any], defs: dict[str, Any]) -> tuple[set[str], set[str]]:
    if "$ref" in schema:
        schema = defs[schema["$ref"].split("/")[-1]]
    return set(schema.get("properties", {})), set(schema.get("required", []))


@pytest.mark.parametrize("name", sorted(m.SCHEMA_MODELS))
def test_model_json_schema_matches_contract(name):
    """Property names and required sets of model_json_schema() equal the contract's."""
    generated = m.SCHEMA_MODELS[name].model_json_schema(by_alias=True)
    gen_props, gen_req = _props(generated, generated.get("$defs", {}))
    want_props, want_req = _props(SCHEMA["$defs"][name], SCHEMA["$defs"])
    assert gen_props == want_props
    # A field with a default (Segment.s) is optional in pydantic and in the schema alike.
    assert gen_req == want_req


def test_extra_fields_are_rejected():
    with pytest.raises(ValueError):
        m.Segment.model_validate({"t": "art", "n": 1, "x": 2})
    with pytest.raises(ValueError):
        m.Segment.model_validate({"t": "nope", "n": 1})


def test_parsed_units_export_validates(zid_gpk, naredba_iems):
    v = validator_for("Unit")
    for act in (zid_gpk, naredba_iems):
        units = to_schema_units(act, published="2026-10-06", in_force="2026-10-09", dv=DV)
        assert units
        for u in units:
            v.validate(m.dump(u))
