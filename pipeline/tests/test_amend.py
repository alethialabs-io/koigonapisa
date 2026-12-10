# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Consolidation engine: instruction splitting, checked application, lineage."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from murtvi.amend.engine import ActState, Change, apply_group, parse_payload
from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp
from murtvi.parse.structure import parse_structure

TITLE = "Закон за примерните препратки"

BASE = [
    "ЗАКОН",
    "за примерните препратки",
    "Чл. 1. (1) Мерките по ал. 2 се прилагат от органа.",
    "(2) Органът е Комисията.",
    "(3) Мерките по ал. 2 се отчитат ежегодно.",
    "Чл. 2. Срокът по чл. 1, ал. 3 е 7 дни.",
    "Чл. 3. Лицето, което:",
    "1. подаде сигнал;",
    "2. оповести информация.",
]

ZID = [
    "ЗАКОН",
    "за изменение и допълнение на Закона за примерните препратки",
    "(обн., ДВ, бр. 1 от 2020 г.)",
    "§ 1. В чл. 1 се правят следните изменения:",
    "1. Създава се нова ал. 2:",
    "„(2) Нов текст.“",
    "2. Досегашните ал. 2 и 3 стават съответно ал. 3 и 4.",
    "§ 2. В чл. 2 думите „7 дни“ се заменят с „14 дни“.",
    "§ 3. В чл. 2 думите „несъществуващ текст“ се заменят с „нещо“.",
    "§ 4. В чл. 3 се правят следните изменения:",
    "1. Досегашният текст става ал. 1.",
    "2. Създава се ал. 2:",
    "„(2) Алинея 1 не се прилага за т. 2.“",
    "Законът е приет от 99-ото Народно събрание на 1 януари 2020 г.",
]


def base_state() -> ActState:
    act = parse_structure(BASE)[0]
    return ActState.from_parsed(act, "base")


def P(slug: str) -> tuple[Segment, ...]:  # noqa: N802
    return parse_slug(slug)


def ch(by: int = 1) -> Change:
    return Change("amended", "zid", (Segment(t="sec", n=by),), f"§ {by}")


def run_zid(st_: ActState) -> list[tuple[str, bool, str | None]]:
    tops = split_instructions(ZID)
    located, _ = ops_for_act(tops, own=True, target_title=TITLE)
    groups: dict[str, list[AmendOp]] = {}
    for loc in located:
        groups.setdefault(loc.top.label, []).append(loc.op)
    out: list[tuple[str, bool, str | None]] = []
    for i, ops in enumerate(groups.values(), start=1):
        for s in apply_group(st_, [(o, ch(i)) for o in ops]):
            out.append((s.op.kind, s.ok, s.reason))
    return out


def test_instruction_tree_pairs_each_payload_with_its_instruction() -> None:
    lines = [
        "§ 19. В Закона за примерите (ДВ, бр. 11 от 2023 г.) се правят следните изменения:",
        "1. В чл. 20:",
        "а) в ал. 1:",
        "аа) точка 2 се изменя така:",
        "„2. нов текст две;“",
        "бб) точка 11 се изменя така:",
        "„11. нов текст единадесет;“",
        "б) създава се ал. 5:",
        "„(5) Нова алинея.“",
    ]
    tops = split_instructions(lines)
    assert len(tops) == 1
    a = tops[0].children[0].children[0]
    assert [c.payload for c in a.children] == [
        ["„2. нов текст две;“"],
        ["„11. нов текст единадесет;“"],
    ]
    located, _ = ops_for_act(tops, own=False, target_title="Закон за примерите")
    got = [(loc.op.kind, [path_slug(t) for t in loc.op.targets]) for loc in located]
    assert got == [
        ("replace", ["chl-20/al-1/t-2"]),
        ("replace", ["chl-20/al-1/t-11"]),
        ("insert", ["chl-20/al-5"]),
    ]


def test_missing_closing_quote_does_not_swallow_the_next_instruction() -> None:
    lines = [
        "§ 1. В чл. 5 се създава ал. 3:",
        "„(3) Текст с „Регламент (ЕС) 2022/858“.",  # outer “ dropped in the source
        "2. В чл. 6 думата „стар“ се заменя с „нов“.",
    ]
    tops = split_instructions(lines)
    assert tops[0].payload == ["„(3) Текст с „Регламент (ЕС) 2022/858“."]
    assert [c.text for c in tops[0].children] == ["В чл. 6 думата „стар“ се заменя с „нов“."]


def test_zid_end_to_end_with_partial_step() -> None:
    st_ = base_state()
    lin = {s: st_.nodes[s].lineage for s in ("chl-1/al-2", "chl-1/al-3", "chl-3/t-1")}
    steps = run_zid(st_)
    assert ("replace-words", False, "text not found: „несъществуващ текст“") in steps
    assert sum(1 for _, ok, _ in steps if not ok) == 1
    n = st_.nodes
    assert n["chl-1/al-2"].text == "Нов текст."
    assert n["chl-1/al-3"].lineage == lin["chl-1/al-2"]  # moved with the content
    assert n["chl-1/al-4"].lineage == lin["chl-1/al-3"]
    assert n["chl-1/al-2"].lineage not in lin.values()  # fresh
    assert n["chl-2"].text == "Срокът по чл. 1, ал. 3 е 14 дни."
    assert n["chl-2"].consolidation == "partial"  # § 3 could not be applied
    assert n["chl-3/al-1/t-1"].lineage == lin["chl-3/t-1"]
    assert "chl-3/t-1" not in n
    assert n["chl-3/al-1"].text == "Лицето, което:"
    assert n["chl-3"].text == ""


def test_words_ops_check_before_and_after() -> None:
    st_ = base_state()
    ok = st_.apply(
        AmendOp(
            "insert-words",
            "§ 1",
            "след думите „по ал. 2“ се добавя „и 3“",
            targets=[P("chl-1/al-1")],
            anchor="по ал. 2",
            new="и 3",
            note="след",
        ),
        ch(),
    )
    assert ok.ok and st_.nodes["chl-1/al-1"].text == "Мерките по ал. 2 и 3 се прилагат от органа."
    ap = st_.apply(
        AmendOp(
            "append-words",
            "§ 2",
            "накрая се добавя „и съда“",
            targets=[P("chl-1/al-2")],
            new="и съда",
        ),
        ch(2),
    )
    assert ap.ok and st_.nodes["chl-1/al-2"].text == "Органът е Комисията и съда."
    de = st_.apply(
        AmendOp(
            "delete-words",
            "§ 3",
            "думата „ежегодно“ се заличава",
            targets=[P("chl-1/al-3")],
            old="ежегодно",
        ),
        ch(3),
    )
    assert de.ok and st_.nodes["chl-1/al-3"].text == "Мерките по ал. 2 се отчитат."
    bad = st_.apply(
        AmendOp(
            "delete-words",
            "§ 4",
            "думата „никога“ се заличава",
            targets=[P("chl-1/al-3")],
            old="никога",
        ),
        ch(4),
    )
    assert not bad.ok and st_.nodes["chl-1/al-3"].text == "Мерките по ал. 2 се отчитат."
    assert st_.nodes["chl-1/al-3"].consolidation == "partial"


def test_unknown_target_and_occupied_slot_fail() -> None:
    st_ = base_state()
    gone = st_.apply(
        AmendOp("repeal", "§ 1", "Алинея 9 се отменя.", targets=[P("chl-1/al-9")]), ch()
    )
    assert not gone.ok and "does not exist" in (gone.reason or "")
    occ = st_.apply(
        AmendOp(
            "insert",
            "§ 2",
            "Създава се ал. 2:",
            targets=[P("chl-1/al-2")],
            payload=["„(2) Друго.“"],
        ),
        ch(2),
    )
    assert not occ.ok and "already exists" in (occ.reason or "")
    assert st_.nodes["chl-1/al-2"].text == "Органът е Комисията."


def test_elided_paragraph_is_resolved_only_when_unique() -> None:
    st_ = ActState.from_parsed(
        parse_structure(
            [
                "ЗАКОН",
                "за примерите",
                "Чл. 6. (1) Лицето има право на защита, при условие че:",
                "1. е подало сигнал;",
                "2. е спазило реда.",
                "(2) Друго.",
            ]
        )[0],
        "base",
    )
    s = st_.apply(
        AmendOp(
            "replace-words",
            "§ 4",
            "В чл. 6 в текста преди т. 1 думите „при условие че“ се заменят с „когато“.",
            targets=[P("chl-6/t-1")],
            old="при условие че",
            new="когато",
            note="lead text",
        ),
        ch(4),
    )
    assert s.ok, s.reason
    assert st_.nodes["chl-6/al-1"].text == "Лицето има право на защита, когато:"
    assert any("elided" in w for w in s.warnings)


def test_payload_parser_places_units_under_anchor() -> None:
    nodes = parse_payload(
        ["„2. за сигнали по буква „б“:", "а) до КФН;", "б) до БНБ;“"], P("chl-20/al-1")
    )
    assert [path_slug(n.path) for n in nodes] == [
        "chl-20/al-1/t-2",
        "chl-20/al-1/t-2/b-a",
        "chl-20/al-1/t-2/b-b",
    ]
    art = parse_payload(["„Временни мерки", "Чл. 34а. (1) Първо.", "(2) Второ.“"], ())
    assert art[0].heading == "Временни мерки" and path_slug(art[1].path) == "chl-34a/al-1"


# --------------------------------------------------------------------------- properties


def article(n: int) -> ActState:
    lines = ["ЗАКОН", "за свойствата", "Чл. 1. (1) Текст 1."]
    lines += [f"({k}) Текст {k}." for k in range(2, n + 1)]
    return ActState.from_parsed(parse_structure(lines)[0], "base")


def live_paras(st_: ActState) -> list[tuple[int, int, str]]:
    return sorted(
        (n.path[1].n, n.lineage, n.text)
        for n in st_.nodes.values()
        if len(n.path) == 2 and n.status == "live"
    )


@st.composite
def programs(draw: st.DrawFn) -> tuple[int, list[tuple[str, int]]]:
    n = draw(st.integers(min_value=1, max_value=6))
    ops = draw(
        st.lists(
            st.tuples(
                st.sampled_from(["shift-insert", "append", "words", "repeal"]),
                st.integers(min_value=1, max_value=8),
            ),
            max_size=8,
        )
    )
    return n, ops


def _para(k: int) -> tuple[Segment, ...]:
    return (Segment(t="art", n=1), Segment(t="para", n=k))


@settings(max_examples=150, deadline=None)
@given(programs())
def test_renumbering_keeps_lineage_with_content(prog: tuple[int, list[tuple[str, int]]]) -> None:
    n, ops = prog
    st_ = article(n)
    text_of = {lin: text for _, lin, text in live_paras(st_)}
    seen = set(text_of)
    for i, (kind, k) in enumerate(ops, start=1):
        live = [p for p, _, _ in live_paras(st_)]
        top = max(live, default=0)
        before = {lin: text for _, lin, text in live_paras(st_)}
        pos = {lin: p for p, lin, _ in live_paras(st_)}
        if kind == "shift-insert" and k in live:
            # "Създава се нова ал. k … Досегашните ал. k – top стават ал. k+1 – top+1."
            src = [_para(j) for j in live if j >= k]
            dst = [_para(j + 1) for j in live if j >= k]
            steps = apply_group(
                st_,
                [
                    (
                        AmendOp(
                            "insert",
                            f"§ {i}",
                            "",
                            targets=[_para(k)],
                            payload=[f"„({k}) Нов {i}.“"],
                        ),
                        ch(i),
                    ),
                    (AmendOp("renumber", f"§ {i}", "", targets=src, to=dst), ch(i)),
                ],
            )
            assert all(s.ok for s in steps), [s.reason for s in steps]
            after = live_paras(st_)
            new = [lin for _, lin, _ in after if lin not in before]
            assert len(new) == 1 and new[0] not in seen  # fresh lineage
            seen.add(new[0])
            for p, lin, text in after:
                if lin in before:
                    assert text == before[lin]  # content travels with lineage
                    q = pos[lin]
                    assert p == (q + 1 if q >= k else q)  # and moves exactly one slot
            text_of.update({lin: text for _, lin, text in after})
        elif kind == "append":
            pp = _para(top + 1)
            s = st_.apply(
                AmendOp("insert", f"§ {i}", "", targets=[pp], payload=[f"„({top + 1}) Края {i}.“"]),
                ch(i),
            )
            assert s.ok
            seen.add(st_.nodes[path_slug(pp)].lineage)
        elif kind == "words" and live:
            pp = _para(live[min(k, len(live)) - 1])
            lin = st_.nodes[path_slug(pp)].lineage
            s = st_.apply(AmendOp("append-words", f"§ {i}", "", targets=[pp], new=f"и {i}"), ch(i))
            assert s.ok and st_.nodes[path_slug(pp)].lineage == lin  # text edits keep lineage
        elif kind == "repeal" and live:
            pp = _para(live[min(k, len(live)) - 1])
            lin = st_.nodes[path_slug(pp)].lineage
            s = st_.apply(AmendOp("repeal", f"§ {i}", "", targets=[pp]), ch(i))
            assert s.ok and st_.nodes[path_slug(pp)].status == "repealed"
            assert st_.nodes[path_slug(pp)].lineage == lin
        # invariant: lineages of live units are unique
        lins = [lin for _, lin, _ in live_paras(st_)]
        assert len(lins) == len(set(lins))


@settings(max_examples=100, deadline=None)
@given(st.text(alphabet="абвгдежзийклмнопрстуфхцчшщъьюя ", min_size=3, max_size=20))
def test_unknown_text_marks_partial_and_changes_nothing(needle: str) -> None:
    st_ = article(3)
    before = {k: (v.text, v.lineage) for k, v in st_.nodes.items()}
    target = _para(2)
    if needle in st_.nodes[path_slug(target)].text or not needle.strip():
        return
    s = st_.apply(AmendOp("replace-words", "§ 1", "", targets=[target], old=needle, new="x"), ch())
    assert not s.ok
    assert {k: (v.text, v.lineage) for k, v in st_.nodes.items()} == before
    assert st_.nodes[path_slug(target)].consolidation == "partial"


def test_payload_section_with_first_paragraph() -> None:
    # ДВ бр. 18/2021, § 1: "§ 12б. (1) …" opens ал. 1 of the new §
    nodes = parse_payload(["„§ 12б. (1) Първо.", "(2) Второ по ал. 1.“"], ())
    assert [(path_slug(n.path), n.text) for n in nodes] == [
        ("par-12b", ""),
        ("par-12b/al-1", "Първо."),
        ("par-12b/al-2", "Второ по ал. 1."),
    ]
