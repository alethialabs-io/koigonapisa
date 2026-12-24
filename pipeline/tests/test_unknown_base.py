# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""An act whose earliest text is not available (ЗАНН before ДВ бр. 94/1990, #138): it is
rebuilt from its amendments alone; the units they name are put in with unknown words."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change, apply_group
from murtvi.certify import semantics as sem
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import DvIssue
from murtvi.parse.amending import AmendOp, _Ctx, classify_text
from murtvi.timeline import Source


def _state() -> ActState:
    return ActState(unknown_base=True, unknown_source="unknown-x")


def _op(kind: str, *targets: str, **kw: object) -> AmendOp:
    return AmendOp(kind=kind, unit="§ 1", raw=str(kw.pop("raw", "")),  # type: ignore[arg-type]
                   targets=[parse_slug(t) for t in targets], **kw)  # type: ignore[arg-type]  # fmt: skip


def test_named_units_are_put_in_with_unknown_words() -> None:
    st = _state()
    step = st.apply(_op("repeal", "chl-28/b-b"), Change("amended", "zid"))
    assert step.ok
    assert {path_slug(p) for p in st.assumed} == {"chl-28", "chl-28/b-b"}
    n = st.nodes["chl-28"]
    assert n.unknown and n.text == "" and n.consolidation == "partial"
    assert n.change is not None and n.change.type == "seed"
    assert st.nodes["chl-28/b-b"].status == "repealed"


def test_words_of_an_unknown_unit_are_not_applied() -> None:
    st = _state()
    step = st.apply(_op("replace-words", "chl-31", old="50", new="1000"), Change("amended", "z"))
    assert not step.ok and "unknown" in (step.reason or "")
    assert st.nodes["chl-31"].unknown


def test_a_unit_rewritten_whole_gets_its_words() -> None:
    st = _state()
    op = _op("replace", "chl-15/al-1",
             payload=["„Чл. 15. (1) Глобата е наказание, което се изразява в заплащане на "
                      "определена парична сума.“"])  # fmt: skip
    assert st.apply(op, Change("amended", "z")).ok
    al = st.nodes["chl-15/al-1"]
    assert not al.unknown and al.text.startswith("Глобата е наказание")
    assert al.consolidation == "derived"
    assert st.nodes["chl-15"].unknown  # the rest of the article is still unknown


def test_a_known_text_that_lacks_the_unit_is_not_patched() -> None:
    """A unit missing under a parent whose words are known is not put in: the op fails."""
    st = _state()
    op = _op("replace", "chl-59", payload=["„Чл. 59. (1) Текст.“"])
    assert st.apply(op, Change("amended", "z")).ok
    step = st.apply(
        _op("replace-words", "chl-59/al-3", old="20", new="200"), Change("amended", "z")
    )
    assert not step.ok and "chl-59/al-3" not in st.nodes


def test_a_number_an_amendment_gave_is_never_put_in() -> None:
    st = _state()
    ins = _op("insert", "chl-39a", payload=["„Чл. 39а. Текст.“"])
    assert st.apply(ins, Change("amended", "z")).ok
    st.apply(_op("repeal", "chl-39a"), Change("amended", "z2"))
    st.nodes.pop("chl-39a")
    step = st.apply(_op("repeal", "chl-39a"), Change("amended", "z3"))
    assert not step.ok and "chl-39a" not in [path_slug(p) for p in st.assumed]


def test_renumbering_of_an_unknown_unit_runs_before_a_new_one_takes_its_number() -> None:
    """ДВ бр. 12/1996, § 9 on ЗАНН чл. 34: "1. Създава се нова ал. 2: … 2. Алинея 2 става
    ал. 3." The old ал. 2, whose words we do not hold, moves first."""
    st = _state()
    ops, _ = classify_text("Алинея 2 става ал. 3.", _Ctx(path=parse_slug("chl-34")), unit="§ 9")
    new = _op("insert", "chl-34/al-2", payload=["„(2) Нов текст.“"], raw="Създава се нова ал. 2:")
    steps = apply_group(st, [(new, Change("amended", "z")), (ops[0], Change("amended", "z"))])
    assert all(s.ok for s in steps)
    assert st.nodes["chl-34/al-3"].unknown
    assert st.nodes["chl-34/al-2"].text == "Нов текст."


def test_repeal_with_the_verb_first() -> None:
    """ДВ бр. 94/1990, § 3 and бр. 105/1991, § 2: "Отменя се … от Закона за …"."""
    act = "Закона за административните нарушения и наказания"
    ops, _ = classify_text(f"Отменя се чл. 38 от {act} (обн., ДВ, бр. 92 от 1969 г.).", _Ctx())
    assert [(o.kind, o.act, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("repeal", act, ["chl-38"])
    ]
    assert ops[0].raw.startswith("Отменя се чл. 38")
    ops, _ = classify_text(f"Отменя се буква „б“ на чл. 28 от {act} (обн., ДВ, бр. 92 от "
                           "1969 г.).", _Ctx())  # fmt: skip
    assert [path_slug(t) for t in ops[0].targets] == ["chl-28/b-b"]


def test_second_replacement_without_its_verb() -> None:
    """ДВ бр. 11/1998, § 3: "числото „10 000“ се заменя с „40 000“, а числото „100 000“ – с
    „300 000“"."""
    ops, _ = classify_text("В ал. 2 числото „10 000“ се заменя с „40 000“, а числото "
                           "„100 000“ – с „300 000“.", _Ctx(path=parse_slug("chl-32")))  # fmt: skip
    assert [(o.old, o.new) for o in ops] == [("10 000", "40 000"), ("100 000", "300 000")]


def test_a_new_supplementary_section_beside_the_acts_own_sections() -> None:
    """ДВ бр. 10/2011, § 10 on ЗАНН: "В „Изменение на други закони“ досегашният § 1 става
    § 1а" and "След чл. 87 се създава „Допълнителна разпоредба“ с § 1"."""
    st = _state()
    ren, _ = classify_text("В „Изменение на други закони“ досегашният § 1 става § 1а.", _Ctx())
    ins = _op("insert", "par-1", payload=["„§ 1. По смисъла на този закон …“"],
              raw="След чл. 87 се създава „Допълнителна разпоредба“ с § 1:")  # fmt: skip
    steps = apply_group(st, [(ins, Change("amended", "z")), (ren[0], Change("amended", "z"))])
    assert all(s.ok for s in steps)
    assert st.nodes["dr/par-1a"].unknown  # read in the ДР, as the kernel knows §§
    assert st.nodes["dr/par-1"].text.startswith("По смисъла")


def test_a_unit_with_no_record_in_an_unknown_act_is_not_judged() -> None:
    rec = sem.Rec(("zann", (("art", 28, 0, 0, ""),)), sem.Span(100, None), "live", 1)
    acts = (sem.ActRec("zann", sem.Span(0, None), "inForce"),)
    known = sem.Corpus(acts, (rec,), frozenset({"zann"}))
    unknown = sem.Corpus(acts, (rec,), frozenset({"zann"}), frozenset({"zann"}))
    missing = ("zann", (("art", 7, 0, 0, ""),))
    live = sem.Span(200, None)
    ref = sem.Ref(
        "r", ("zdvp", ()), missing, "explicit", sem.checkable(known, "zann", live, missing), None
    )
    assert sem.check(known, ref, 300) == ("defect", "dangling")
    span = sem.checkable(unknown, "zann", live, missing)
    assert span.start == span.stop
    ref = sem.Ref("r", ("zdvp", ()), missing, "explicit", span, None)
    assert sem.check(unknown, ref, 300) == "inactive"
    # a unit the amendments name is judged as usual
    assert sem.checkable(unknown, "zann", live, rec.unit) == live


def test_postponement_by_points_of_a_single_section() -> None:
    """ДВ бр. 89/1998 moves the in-force date of the Закон за митниците (бр. 15/1998), whose
    § 6 of the ПЗР amends ЗАНН: "Параграф единствен. В преходните и заключителните разпоредби
    се правят следните изменения: 1. В § 14 думите „шест месеца след обнародването му в
    „Държавен вестник“ се заменят с „от 1 януари 1999 г.“"."""
    from murtvi.export.build import postponements

    src = Source(id="x", title="ЗИ на ЗМ", short="ЗИ на ЗМ",
                 dv=DvIssue(year=1998, number=89, date="1998-08-03"), url="", sha256="",
                 id_mat=0)  # fmt: skip
    lines = ["ЗАКОН", "за изменение на Закона за митниците (ДВ, бр. 15 от 1998 г.)",
             "Параграф единствен. В преходните и заключителните разпоредби се правят следните "
             "изменения:",
             "1. В § 14 думите „шест месеца след обнародването му в „Държавен вестник“ се "
             "заменят с „от 1 януари 1999 г.“."]  # fmt: skip
    got = postponements([(src, lines)], ["Закона за административните нарушения и наказания"])
    assert got[(15, 1998)][0][:3] == (14, "promulgation+6m", "1999-01-01")
