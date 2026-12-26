# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The gated AI step applier (docs/AI-STEPS.md): the gate, the cache, the engine's hook,
superseded failures, the „За проверка“ cap, the dossiers and the dry run."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import jsonschema
import pytest
from referencing import Registry, Resource

from murtvi.amend.ai import dossiers, provenance
from murtvi.amend.ai.applier import AiApplier
from murtvi.amend.ai.gate import GATE_VERSION, Edit, GateInput, gate, quotes
from murtvi.amend.ai.request import gate_input, request_key, signature
from murtvi.amend.ai.store import ProposalStore, read_requests
from murtvi.config import schema_path
from murtvi.export.build import Consolidated, consolidate_sources
from murtvi.model import DvIssue
from murtvi.timeline import Source

FIXTURES = Path(__file__).parent / "fixtures" / "ai-steps"
TITLE = "Закон за примерните препратки"
ZID = "Закон за изменение и допълнение на Закона за примерните препратки"


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗПП", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="0" * 64, id_mat=0)  # fmt: skip


# --------------------------------------------------------------------------- the gate


def _prototype_input(p: dict[str, Any]) -> GateInput:
    """A prototype step (docs/research-heldback, 12 real failing steps) as the gate sees it."""
    op = {"kind": "unparsed", **p["op"]}
    req = {"raw": p["instruction"], "op": op, "unit": "chl-1/al-2",
           "scope": [{"slug": "chl-1/al-2", "text": p["text"]}]}  # fmt: skip
    return gate_input(req)


@pytest.mark.parametrize(
    "p", json.loads((FIXTURES / "prototype.json").read_text("utf-8")), ids=lambda p: p["id"][:40]
)
def test_the_prototype_steps_get_the_researched_verdicts(p: dict[str, Any]) -> None:
    """11 accepted, read by hand as doing what the instruction says; refused: the closing dot
    lost (№ 3, accepted when retried as 3b) and a base error papered over (№ 12)."""
    res = gate(_prototype_input(p), [Edit("chl-1/al-2", e["old"], e["new"]) for e in p["edits"]],
               reparse=signature)  # fmt: skip
    assert res.ok is p["expect"], res.reason()


def test_the_refusals_name_their_checks() -> None:
    ps = {p["id"][:2].strip(): p for p in json.loads((FIXTURES / "prototype.json").read_text())}
    r3 = gate(_prototype_input(ps["3"]), [Edit("chl-1/al-2", e["old"], e["new"])
                                          for e in ps["3"]["edits"]])  # fmt: skip
    assert [c.name for c in r3.failed()] == ["tidy"]
    r12 = gate(_prototype_input(ps["12"]), [Edit("chl-1/al-2", e["old"], e["new"])
                                            for e in ps["12"]["edits"]])  # fmt: skip
    assert {c.name for c in r12.failed()} == {"quote", "numbers"}


def _inp(text: str, raw: str, *, old: str, new: str | None = None, **kw: Any) -> GateInput:
    op: dict[str, Any] = {"kind": "replace-words" if new else "delete-words", "old": old}
    if new:
        op["new"] = new
    req = {"raw": raw, "op": op, "unit": "chl-1",
           "scope": [{"slug": "chl-1", "text": text}, *kw.get("more", [])],
           "written": kw.get("written", [])}  # fmt: skip
    return gate_input(req)


def test_a_span_must_be_once_in_the_scope_and_on_the_resolved_unit() -> None:
    raw = "В чл. 1 думите „в срок“ се заменят с „в едномесечен срок“."
    inp = _inp("Плаща се в срока, в срок.", raw, old="в срок", new="в едномесечен срок")
    assert [c.name for c in gate(inp, [Edit("chl-1", "в срок", "в едномесечен срок")]).failed()
            ] == ["once"]  # fmt: skip
    assert gate(inp, [Edit("chl-1", "в срок.", "в едномесечен срок.")]).ok
    assert [c.name for c in gate(inp, [Edit("chl-2", "в срок.", "в срок")]).failed()] == ["unit"]


def test_new_words_and_numbers_come_from_the_quotes() -> None:
    raw = "В чл. 1 думите „100 лв.“ се заменят с „200 лв.“."
    inp = _inp("Глобата е от 100 лева.", raw, old="100 лв.", new="200 лв.")
    assert gate(inp, [Edit("chl-1", "100 лева", "200 лв.")]).ok
    bad = gate(inp, [Edit("chl-1", "100 лева", "300 лв.")])
    assert [c.name for c in bad.failed()] == ["words"]
    assert "300" in bad.reason()
    wrong_number = gate(_inp("Глобата е от 150 лева.", raw, old="100 лв.", new="200 лв."),
                        [Edit("chl-1", "150 лева", "200 лв.")])  # fmt: skip
    assert "numbers" in {c.name for c in wrong_number.failed()}


def test_edits_apply_at_once_never_on_words_this_instruction_put_in() -> None:
    raw = ("В ал. 2 думите „19.00 ч.“ се заменят с „20.00 ч.“, а думите „20.00 ч.“ се заменят "
           "с „21.00 ч.“.")  # fmt: skip
    text = "След 19,00 ч., но не по-късно от 20,00 ч."
    inp = gate_input({"raw": raw, "op": {"kind": "unparsed"}, "unit": "chl-1",
                      "scope": [{"slug": "chl-1", "text": text}]})  # fmt: skip
    res = gate(inp, [Edit("chl-1", "19,00 ч.", "20.00 ч."), Edit("chl-1", "20,00 ч.", "21.00 ч.")])
    assert res.ok and res.texts["chl-1"] == "След 20.00 ч., но не по-късно от 21.00 ч."
    # the engine already turned 19.00 into 20.00 (put in at 5): that 20.00 is not the old one
    put = gate_input({"raw": raw, "op": {"kind": "replace-words", "old": "20.00 ч.",
                                         "new": "21.00 ч."}, "unit": "chl-1",
                      "scope": [{"slug": "chl-1",
                                 "text": "След 20.00 ч., но не по-късно от 20,00 ч."}],
                      "written": [["chl-1", 5, "20.00 ч."]]})  # fmt: skip
    assert [c.name for c in gate(put, [Edit("chl-1", "20.00 ч.,", "21.00 ч.,")]).failed()] == [
        "together"]  # fmt: skip
    assert gate(put, [Edit("chl-1", "20,00 ч.", "21.00 ч.")]).ok


def test_tidy_and_reparse() -> None:
    raw = "В чл. 1 думите „и в чуждестранна валута“ се заличават."
    inp = _inp("Сметки в левове и в чуждестранна валута, по ред.", raw,
               old="и в чуждестранна валута")  # fmt: skip
    assert [c.name for c in gate(inp, [Edit("chl-1", "и в чуждестранна валута", "")]).failed()
            ] == ["tidy"]  # fmt: skip
    assert gate(inp, [Edit("chl-1", " и в чуждестранна валута", "")]).ok
    # a designator put into the text is a new unit, not words
    raw2 = "В ал. 1 думите „по ред“ се заменят с „(2) по ред“."
    inp2 = _inp("Сметките се водят по ред.", raw2, old="по ред", new="(2) по ред")
    assert signature("chl-1/al-1", "(2) по ред.") != signature("chl-1/al-1", "Сметките.")
    assert "reparse" not in {c.name for c in gate(inp2, [Edit("chl-1", "по ред", "по ред")]).checks}


def test_everywhere_edits_every_unit_of_the_scope_that_has_it() -> None:
    raw = "В чл. 1 навсякъде думата „министъра“ се заменя с „председателя“."
    more = [{"slug": "chl-1/al-2", "text": "Министъра определя, а министъра одобрява."}]
    inp = _inp("Решава министъра.", raw, old="министъра", new="председателя", more=more)
    assert inp.everywhere
    one = gate(inp, [Edit("chl-1", "министъра", "председателя")])
    assert [c.name for c in one.failed()] == ["once"]
    both = gate(inp, [Edit("chl-1", "министъра", "председателя"),
                      Edit("chl-1/al-2", "министъра", "председателя")])  # fmt: skip
    assert both.ok and both.texts["chl-1/al-2"] == "Министъра определя, а председателя одобрява."


def test_quotes_reads_nested_quotes_whole() -> None:
    raw = "думите „служба „Военна информация““ се заменят с „агенцията“"
    assert quotes(raw) == ["служба „Военна информация“", "агенцията"]


# --------------------------------------------------------------------------- the engine's hook

BASE = ["ЗАКОН", "за примерните препратки",
        "Чл. 1. Годишният процент не може да е по-висок от лихвата в левове, както и в "
        "чуждестранна валута, определена от Министерския съвет.",
        "Чл. 2. Глобата е от 100 до 500 лв.",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“."]  # fmt: skip
AMEND = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
         "(обн., ДВ, бр. 12 от 2019 г.)",
         # after ЗКНИП бр. 70/2024, § 23, whose quote lacks a „в“ (the engine now reads that
         # one itself): the quote lacks „, както“ and „в“
         "§ 1. В чл. 1 думите „в левове и чуждестранна валута“ се заличават.",
         "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
         "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip


def _build(store: ProposalStore, requests: Path, amend: list[str] = AMEND) -> Consolidated:
    return consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), amend)],
        ai=AiApplier("zpp", store, requests_path=str(requests)),
    )  # fmt: skip


def _put(store: ProposalStore, req: dict[str, Any], *proposals: dict[str, Any]) -> None:
    for p in proposals:
        store.append({"key": req["key"], "act": req["act"], "author": "claude-code",
                      "model": "claude-opus-5-5", "date": "2026-12-19", "brief": "1",
                      "proposal": p})  # fmt: skip


def _schema_validator(defname: str) -> jsonschema.Draft202012Validator:
    schema = json.loads(schema_path().read_text(encoding="utf-8"))
    reg = Registry().with_resource(schema["$id"], Resource.from_contents(schema))
    return jsonschema.Draft202012Validator({"$ref": f"{schema['$id']}#/$defs/{defname}"},
                                           registry=reg)  # fmt: skip


def test_without_a_proposal_the_step_fails_and_its_request_is_recorded(tmp_path: Path) -> None:
    store, reqs = ProposalStore(tmp_path / "ai-steps"), tmp_path / "requests.jsonl"
    c = _build(store, reqs)
    (step,) = c.failed
    assert step["ai"]["outcome"] == "pending" and "by" not in step
    (req,) = read_requests([reqs])
    assert req["unit"] == "chl-1" and req["op"]["kind"] == "delete-words"
    assert req["key"] == step["ai"]["key"] == request_key(req)
    # the key is the content, not the day or the engine's words
    assert request_key({**req, "failure": "other", "inForce": "2030-01-01"}) == req["key"]
    assert request_key({**req, "scope": [{**req["scope"][0], "text": "x"}]}) != req["key"]
    # the same build again asks for the same request
    reqs2 = tmp_path / "again.jsonl"
    _build(store, reqs2)
    assert read_requests([reqs2])[0]["key"] == req["key"]


def test_an_accepted_proposal_applies_the_step_as_ai(tmp_path: Path) -> None:
    store, reqs = ProposalStore(tmp_path / "ai-steps"), tmp_path / "requests.jsonl"
    _build(store, reqs)
    (req,) = read_requests([reqs])
    _put(store, req, {"applicable": True, "note": "the quote lacks „, както“ and „в“",
                      "edits": [{"unit": "chl-1", "old": " в левове, както и в "
                                 "чуждестранна валута", "new": ""}]})  # fmt: skip
    c = _build(store, tmp_path / "none.jsonl")
    assert not (tmp_path / "none.jsonl").exists()
    assert not c.failed
    step = c.step_log()[0]
    assert step["ok"] and step["by"] == "ai" and step["touched"] == ["chl-1"]
    ai = step["ai"]
    assert ai["outcome"] == "accepted" and ai["attempt"] == 1 and ai["gate"]["ok"]
    assert ai["gateVersion"] == GATE_VERSION and ai["author"] == "claude-code"
    assert ai["model"] == "claude-opus-5-5" and ai["date"] == "2026-12-19"
    v = c.history.versions["chl-1"][-1].node
    assert v.consolidation == "ai"
    assert v.text == ("Годишният процент не може да е по-висок от лихвата, определена от "
                      "Министерския съвет.")  # fmt: skip
    assert provenance.ai_units(c.step_log()) == {"chl-1"}
    val = _schema_validator("StepLogEntry")
    for s in c.step_log():
        val.validate(s)


def test_a_refused_proposal_leaves_the_step_failed_with_its_record(tmp_path: Path) -> None:
    store, reqs = ProposalStore(tmp_path / "ai-steps"), tmp_path / "requests.jsonl"
    _build(store, reqs)
    (req,) = read_requests([reqs])
    wrong = {"applicable": True, "note": "", "edits": [
        {"unit": "chl-1", "old": "в левове, както и в чуждестранна валута",
         "new": ""}]}  # fmt: skip
    _put(store, req, wrong)
    c = _build(store, tmp_path / "none.jsonl")
    (step,) = c.failed
    assert step["ai"]["outcome"] == "refused"
    assert not step["ai"]["gate"]["ok"] and "by" not in step
    assert c.history.versions["chl-1"][-1].node.consolidation == "partial"
    _schema_validator("StepLogEntry").validate(step)
    other = ProposalStore(tmp_path / "other")
    _put(other, req, {"applicable": False, "edits": [], "note": "cannot"})
    assert _build(other, tmp_path / "n.jsonl").failed[0]["ai"]["outcome"] == "declined"


def test_never_for_a_missing_target(tmp_path: Path) -> None:
    store, reqs = ProposalStore(tmp_path / "ai-steps"), tmp_path / "requests.jsonl"
    amend = [*AMEND[:3], "§ 1. В чл. 7 думите „в левове“ се заличават.", *AMEND[4:]]
    (step,) = _build(store, reqs, amend).failed
    assert "ai" not in step and not reqs.exists()


# --------------------------------------------------------------------------- superseded


def _two_laws(second: list[str]) -> Consolidated:
    first = [*AMEND[:3], "§ 1. В чл. 2 думите „от 200 до 600 лв.“ се заменят с „от 300 лв.“.",
             *AMEND[4:]]  # fmt: skip
    zid2 = "Закон за допълнение на Закона за примерните препратки"
    return consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), first),
                    (src("zid-zpp-2024-10", 10, "2024-02-02", zid2), second)],
    )  # fmt: skip


def test_a_failed_step_whose_unit_a_later_law_replaces_whole_is_superseded() -> None:
    later = ["ЗАКОН", "за допълнение на Закона за примерните препратки",
             "§ 1. Член 2 се изменя така:", "„Чл. 2. Глобата е от 300 лв.“",
             "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 март 2024 г.",
             "Законът е приет от 49-ото Народно събрание на 1 февруари 2024 г."]  # fmt: skip
    c = _two_laws(later)
    log = c.step_log()
    failed = [s for s in log if not s["ok"]]
    assert len(failed) == 1
    sup = failed[0]["superseded"]
    assert sup["unit"] == "chl-2" and sup["kind"] == "replace" and sup["dv"] == "бр. 10/2024"
    _schema_validator("StepLogEntry").validate(failed[0])


def test_a_later_change_of_words_supersedes_nothing() -> None:
    later = ["ЗАКОН", "за допълнение на Закона за примерните препратки",
             "§ 1. В чл. 2 думите „Глобата е“ се заменят с „Глобата е в размер“.",
             "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 март 2024 г.",
             "Законът е приет от 49-ото Народно събрание на 1 февруари 2024 г."]  # fmt: skip
    failed = [s for s in _two_laws(later).step_log() if not s["ok"]]
    assert len(failed) == 1 and "superseded" not in failed[0]


def test_a_renumbering_in_between_breaks_the_chain() -> None:
    def st(kind: str, targets: list[str], ok: bool, to: list[str] | None = None) -> Any:
        from murtvi.legal.paths import parse_slug

        op = SimpleNamespace(kind=kind, targets=[parse_slug(t) for t in targets],
                             to=[parse_slug(t) for t in to or []], heading=False,
                             sentence=None, note=None)  # fmt: skip
        return SimpleNamespace(op=op, ok=ok)

    g = SimpleNamespace(top_label="§ 9", source=SimpleNamespace(
        id="z", dv=SimpleNamespace(number=1, year=2024)), in_force="2024-01-01")  # fmt: skip
    steps = [(g, st("replace-words", ["chl-2/al-1"], False)),
             (g, st("renumber", ["chl-2"], True, ["chl-3"])),
             (g, st("replace", ["chl-2"], True))]  # fmt: skip
    assert provenance.superseded(cast(Any, steps)) == {}
    assert 0 in provenance.superseded(cast(Any, [steps[0], steps[2]]))


# --------------------------------------------------------------------------- the cap


def test_a_finding_on_an_ai_written_unit_is_a_signal_and_stays_one() -> None:
    def finding(src_slug: str, tier: str) -> Any:
        return SimpleNamespace(
            src=SimpleNamespace(act="zpp", slug=src_slug),
            tgt=SimpleNamespace(act="gpk", slug="chl-5"),
            tier=tier, explanation=SimpleNamespace(bg="Б.", en="E."),
        )  # fmt: skip

    fs = [finding("chl-1/al-2", "probable"), finding("chl-3", "probable")]
    a = cast(Any, SimpleNamespace(findings=fs))
    assert provenance.cap(a, {"zpp": {"chl-1"}}) == 1
    assert fs[0].tier == "signal" and provenance.capped(fs[0]) and fs[1].tier == "probable"
    assert provenance.cap(a, {"zpp": {"chl-1"}}) == 0
    assert fs[0].explanation.en.count("language model") == 1


# --------------------------------------------------------------------------- dossiers, dry run

GOOD = {"applicable": True, "note": "", "edits": [
    {"unit": "chl-1", "old": " в левове, както и в чуждестранна валута", "new": ""}]}  # fmt: skip
BAD = {"applicable": True, "note": "", "edits": [
    {"unit": "chl-1", "old": "в левове, както и в чуждестранна валута", "new": ""}]}  # fmt: skip


def test_dossiers_for_the_authors_and_the_dry_run(tmp_path: Path) -> None:
    store, reqs_path = ProposalStore(tmp_path / "applier"), tmp_path / "requests.jsonl"
    _build(store, reqs_path)
    reqs = read_requests([reqs_path])
    held = [{"slug": "zpp", "short": "ЗПП", "reason": "failed-steps", "steps": 5,
             "failedSteps": 1, "title": TITLE}]  # fmt: skip
    m = dossiers.write(reqs, tmp_path / "out", per_file=10, held=held, store=store)
    assert m["dossiers"] == 1 and m["gains"][0] == {
        "act": "zpp", "short": "ЗПП", "steps": 5, "failed": 1, "need": 1, "dossiers": 1,
        "reachable": True}  # fmt: skip
    md = (tmp_path / "out" / "batch-001.md").read_text()
    assert reqs[0]["key"] in md and "„в левове и чуждестранна валута“" in md
    assert "claude-code" in (tmp_path / "out" / "BRIEF.md").read_text()
    assert dossiers.check(reqs, store).outcomes == {"pending": 1}
    _put(store, reqs[0], BAD)
    first = dossiers.check(reqs, store)
    assert first.outcomes == {"refused": 1} and "tidy" in first.refusals[0]
    _put(store, reqs[0], GOOD)  # the corrected second line
    assert dossiers.check(reqs, store).outcomes == {"accepted": 1}
    # a dossier the store answers is not written out again
    assert dossiers.write(reqs, tmp_path / "again", store=store)["dossiers"] == 0
    # and the build applies the second line, recorded as attempt 2
    step = _build(store, tmp_path / "n.jsonl").step_log()[0]
    assert step["by"] == "ai" and step["ai"]["attempt"] == 2 and step["ai"]["attempts"] == 2


def test_a_malformed_line_is_an_error(tmp_path: Path) -> None:
    store, reqs_path = ProposalStore(tmp_path / "applier"), tmp_path / "requests.jsonl"
    _build(store, reqs_path)
    reqs = read_requests([reqs_path])
    with pytest.raises(ValueError, match="lacks"):
        store.append({"key": reqs[0]["key"], "act": "zpp", "proposal": GOOD})
    _put(store, reqs[0], {"applicable": True, "edits": []})
    assert any("note" in e for e in dossiers.check(reqs, store).errors)
