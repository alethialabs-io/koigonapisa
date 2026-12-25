# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Consolidation engine: instruction splitting, checked application, lineage."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from murtvi.amend.engine import ActState, Change, Step, apply_group, parse_payload
from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp, OpKind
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


def test_a_numbered_list_inside_a_point_is_its_text() -> None:
    # ЗКПО ДР § 1, ДВ бр. 94/2010, § 22, т. 3: "64. „Юрисдикции …“ са: / 1. … / 2. …"
    nodes = parse_payload(
        ["„63. „Норми“ са размерите.", "64. „Юрисдикции“ са:", "1. Андора;",
         "2. държави без спогодба.“"],
        P("dr/par-1"),
    )  # fmt: skip
    assert [path_slug(n.path) for n in nodes] == ["dr/par-1/t-63", "dr/par-1/t-64"]
    assert nodes[1].text == "„Юрисдикции“ са: 1. Андора; 2. държави без спогодба."
    # a list under an алинея is still its points
    al = parse_payload(["„(2) Лицата са:", "1. първите;", "2. вторите.“"], P("chl-5"))
    assert [path_slug(n.path) for n in al] == ["chl-5/al-2", "chl-5/al-2/t-1", "chl-5/al-2/t-2"]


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
    # A lowercase word also matches its capitalised form at the start of a sentence
    # ("текст" in "Текст 2."), so any case-insensitive occurrence is not "unknown".
    if needle.lower() in st_.nodes[path_slug(target)].text.lower() or not needle.strip():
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


def test_text_to_the_end_is_deleted_after_the_words() -> None:
    """ "след думите „X“ се поставя точка и текстът докрая се заличава" (ДВ бр. 100/2010,
    § 2): the text ends after X with the mark put; with none put, its own mark stays."""
    st_ = base_state()
    s = st_.apply(
        AmendOp("delete-words", "§ 1",
                "В ал. 1 след думите „Мерките по ал. 2“ се поставя точка и текстът докрая се "
                "заличава.",
                targets=[P("chl-1/al-1")], anchor="Мерките по ал. 2", new=".", note="to end"),
        ch(),
    )  # fmt: skip
    assert s.ok and st_.nodes["chl-1/al-1"].text == "Мерките по ал. 2."
    s = st_.apply(
        AmendOp("delete-words", "§ 2", "В т. 1 след думата „подаде“ текстът до края се заличава;",
                targets=[P("chl-3/t-1")], anchor="подаде", note="to end"),
        ch(2),
    )  # fmt: skip
    assert s.ok and st_.nodes["chl-3/t-1"].text == "подаде;"
    bad = st_.apply(
        AmendOp("delete-words", "§ 3", "…", targets=[P("chl-1/al-2")], anchor="никога",
                note="to end"),
        ch(3),
    )  # fmt: skip
    assert not bad.ok and st_.nodes["chl-1/al-2"].text == "Органът е Комисията."


def test_comma_belongs_to_its_own_anchor() -> None:
    """ДВ бр. 100/2010, § 4, т. 2 (ЗИД на СК): the comma is put after „приемно семейство“
    only; the words added after „Социално подпомагане“ follow the quoted name with a space
    (ЗСУ, ДВ бр. 24/2019, § 2 of the ПЗР, quotes the result without a comma)."""
    act = parse_structure([
        "ЗАКОН", "за примерните препратки",
        "Чл. 1. Детето се настанява в приемно семейство или в специализирана институция, "
        "посочени от дирекция „Социално подпомагане“.",
    ])[0]  # fmt: skip
    st_ = ActState.from_parsed(act, "base")
    raw = ("В ал. 7, изречение второ след думите „приемно семейство“ се поставя запетая, "
           "съюзът „или“ се заличава, а след думите „Социално подпомагане“ се добавя „или му се "
           "предоставя социална услуга – резидентен тип“.")  # fmt: skip
    t = [P("chl-1")]
    steps = [
        st_.apply(AmendOp("insert-words", "§ 4", raw, targets=t, anchor="приемно семейство",
                          new=",", note="след"), ch()),
        st_.apply(AmendOp("delete-words", "§ 4", raw, targets=t, old="или"), ch()),
        st_.apply(AmendOp("insert-words", "§ 4", raw, targets=t, anchor="Социално подпомагане",
                          new="или му се предоставя социална услуга – резидентен тип",
                          note="след"), ch()),
    ]  # fmt: skip
    assert all(s.ok for s in steps), [s.reason for s in steps]
    assert st_.nodes["chl-1"].text == (
        "Детето се настанява в приемно семейство, в специализирана институция, посочени от "
        "дирекция „Социално подпомагане“ или му се предоставя социална услуга – резидентен тип."
    )


def test_words_that_open_a_sentence_match_capitalised() -> None:
    """ "В ал. 5 след думата „разрешението“ се добавя „по ал. 3“" in "Разрешението се издава
    за срок две години." (ДВ бр. 106/2023, § 10, т. 5 of the ЗИД на СК). Only at the start
    of a sentence: mid-sentence the capitalised word is another one."""
    st_ = base_state()
    s = st_.apply(
        AmendOp("insert-words", "§ 1", "след думата „органът“ се добавя „по ал. 1“",
                targets=[P("chl-1/al-2")], anchor="органът", new="по ал. 1", note="след"),
        ch(),
    )  # fmt: skip
    assert s.ok and st_.nodes["chl-1/al-2"].text == "Органът по ал. 1 е Комисията."
    bad = st_.apply(
        AmendOp("replace-words", "§ 2", "думата „комисията“ се заменя с „агенцията“",
                targets=[P("chl-1/al-2")], old="комисията", new="агенцията"),
        ch(2),
    )  # fmt: skip
    assert not bad.ok and st_.nodes["chl-1/al-2"].text == "Органът по ал. 1 е Комисията."


def test_comma_put_after_the_added_words_goes_before_them() -> None:
    """ "В т. 9 след думата „заеми“ се добавя „включително банкови кредити“ и се поставя
    запетая" (ДВ бр. 86/2018, § 3 of the ЗИД на ЗОП) in "за заеми, независимо …": the
    text's own comma now follows the added words, and the comma put goes before them."""
    act = parse_structure(["ЗАКОН", "за примерните препратки",
                           "Чл. 1. За заеми, независимо от това дали са свързани."])[0]  # fmt: skip
    st_ = ActState.from_parsed(act, "base")
    raw = ("В чл. 1 след думата „заеми“ се добавя „включително банкови кредити“ и се поставя "
           "запетая.")  # fmt: skip
    s = st_.apply(AmendOp("insert-words", "§ 3", raw, targets=[P("chl-1")], anchor="заеми",
                          new="включително банкови кредити", note="след"), ch())  # fmt: skip
    assert s.ok and st_.nodes["chl-1"].text == (
        "За заеми, включително банкови кредити, независимо от това дали са свързани."
    )


def _one_unit(text: str) -> ActState:
    act = parse_structure(["ЗАКОН", "за примерните препратки", f"Чл. 1. {text}"])[0]
    return ActState.from_parsed(act, "base")


def _insert(st_: ActState, raw: str, anchor: str, new: str | None = None) -> Step:
    kind: OpKind = "delete-words" if new is None else "insert-words"
    note = "to end" if new is None else "след"
    return st_.apply(AmendOp(kind, "§ 1", raw, targets=[P("chl-1")], anchor=anchor, new=new,
                             note=note), ch())  # fmt: skip


def test_comma_put_after_the_added_words_where_there_is_none() -> None:
    """ "В т. 4 след думата „категории“ се добавя „М2, М3“ и се поставя запетая" (ДВ бр.
    64/2025, § 45 of the ЗИД на ЗДвП) in "категории N2, N3": the comma follows М3."""
    st_ = _one_unit("Превозни средства от категории N2, N3 и О4.")
    s = _insert(st_, "В чл. 1 след думата „категории“ се добавя „М2, М3“ и се поставя запетая.",
                "категории", "М2, М3")  # fmt: skip
    assert s.ok and st_.nodes["chl-1"].text == "Превозни средства от категории М2, М3, N2, N3 и О4."


def test_words_after_a_quoted_name_continue_it_or_join_another_member() -> None:
    """„Гражданска отговорност“ + „на автомобилистите“ (ДВ бр. 103/2005) continues the
    name; „глоба“ + „или имуществена санкция“ (ДВ бр. 64/2025) joins another member."""
    st_ = _one_unit("Застраховка „Гражданска отговорност“ и наказание „глоба“.")
    _insert(st_, "след думите „Гражданска отговорност“ се добавя „на автомобилистите“",
            "Гражданска отговорност", "на автомобилистите")  # fmt: skip
    _insert(st_, "след думата „глоба“ се добавя „или имуществена санкция“", "глоба",
            "или имуществена санкция")  # fmt: skip
    assert st_.nodes["chl-1"].text == (
        "Застраховка „Гражданска отговорност на автомобилистите“ и наказание „глоба“ или "
        "имуществена санкция."
    )


def test_text_to_the_end_after_a_quoted_name_keeps_the_quote() -> None:
    """ "В т. 1 след думите „Гражданска отговорност“ текстът до края се заличава;" (ДВ бр.
    43/2002, § 71 of the ЗИД на ЗДвП)."""
    st_ = _one_unit("застраховка „Гражданска отговорност“ или други документи;")
    s = _insert(st_, "В т. 1 след думите „Гражданска отговорност“ текстът до края се заличава;",
                "Гражданска отговорност")  # fmt: skip
    assert s.ok and st_.nodes["chl-1"].text == "застраховка „Гражданска отговорност“;"


def test_comma_put_after_the_added_words_at_a_sentence_end_goes_before_them() -> None:
    """ "В ал. 2 след думите „органите на съдебната власт“ се добавя „омбудсмана“ и се
    поставя запетая" (ДВ бр. 63/2025, § 15 of the ЗИД на АПК), where the words end a
    sentence: the comma separates the members."""
    st_ = _one_unit("Изявления от органите на съдебната власт.")
    _insert(st_, "след думите „органите на съдебната власт“ се добавя „омбудсмана“ и се поставя "
                 "запетая.", "органите на съдебната власт", "омбудсмана")  # fmt: skip
    assert st_.nodes["chl-1"].text == "Изявления от органите на съдебната власт, омбудсмана."


def test_an_unclosed_quote_ends_at_the_amending_acts_own_heading() -> None:
    # ДВ бр. 106/2008, § 15: т. 55 opens three quotes and closes two
    lines = [
        "§ 15. В § 1 от допълнителните разпоредби се правят следните изменения и допълнения:",
        "1. Създават се т. 53 - 55:",
        "„53. „Допълнително доброволно осигуряване“ е това по смисъла на закона.",
        "55. „Застраховки „Живот“ са тези по смисъла на закона.“",
        "Допълнителна разпоредба",
        "§ 16. Навсякъде в закона думите „ЕО“ се заменят с „ЕС“.",
        "Преходни и заключителни разпоредби",
        "§ 19. Законът влиза в сила от 1 януари 2009 г.",
    ]
    tops = split_instructions(lines)
    assert [t.label for t in tops] == ["§ 15", "§ 16", "§ 19"]
    assert tops[0].children[0].payload[-1].startswith("55.")


def test_new_text_one_quote_short_ends_at_the_next_item() -> None:
    """ДВ бр. 106/2008, § 18 of the ЗИД на ЗДДФЛ: т. 14 of the new text opens „Застраховки
    „Живот“ and closes one quote, so the new text is never closed. "2. Точки 22 и 23 се
    отменят." is the § 's next item, not a point of the new text (which ran to 14)."""
    lines = [
        "§ 18. В § 1 от допълнителните разпоредби се правят следните изменения и допълнения:",
        "1. Точки 11 - 14 се изменят така:",
        "„11. „Разпореждане“ са сделките:",
        "а) с дялове;",
        "13. „Доброволно здравно осигуряване“ е осигуряването.",
        "14. „Застраховки „Живот“ са видовете застраховки по раздел I, т. 1 и 3.“",
        "2. Точки 22 и 23 се отменят.",
        "3. В т. 24 след думите „Лечебни заведения“ се добавя „за целите“.",
    ]
    (sec,) = split_instructions(lines)
    assert [c.label for c in sec.children] == ["§ 18, т. 1", "§ 18, т. 2", "§ 18, т. 3"]
    assert len(sec.children[0].payload) == 4
    assert sec.children[1].text == "Точки 22 и 23 се отменят."


def test_conjunction_deleted_after_the_named_words_only() -> None:
    """ДВ бр. 14/2020, § 13 (ЗИД на Валутния закон, ЗДДФЛ § 1, т. 12 ДР): "след думите
    „държава – членка на Европейския съюз“ съюзът „или“ се заличава": the "или" after those
    words; "осигуряване или с осигуряването" later in the point stays."""
    from murtvi.parse.amending import _Ctx, classify_text

    act = parse_structure([
        "ЗАКОН", "за примерните препратки",
        "Чл. 1. Лицата от държава - членка на Европейския съюз, или на друга държава, "
        "свързани с пенсионното осигуряване или с осигуряването.",
    ])[0]  # fmt: skip
    st_ = ActState.from_parsed(act, "base")
    raw = ("В чл. 1 след думите „държава – членка на Европейския съюз“ съюзът „или“ се "
           "заличава.")  # fmt: skip
    ops, _ = classify_text(raw, _Ctx(), unit="§ 13")
    assert [(o.kind, o.old, o.near) for o in ops] == [
        ("delete-words", "или", "държава – членка на Европейския съюз")
    ]
    s = st_.apply(ops[0], ch())
    assert s.ok, s.reason
    assert st_.nodes["chl-1"].text == (
        "Лицата от държава - членка на Европейския съюз, на друга държава, свързани с "
        "пенсионното осигуряване или с осигуряването."
    )


def test_abbreviation_deleted_from_a_slashed_list() -> None:
    """ "В чл. 23, т. 1 съкращението „ДЕЛК“ се заличава." in "ТЕЛК/ДЕЛК/НЕЛК" (ДВ бр.
    40/2012, § 20, ЗДДФЛ): "ТЕЛК/НЕЛК"."""
    act = parse_structure(["ЗАКОН", "за примерните препратки",
                           "Чл. 1. Копие на решение на ТЕЛК/ДЕЛК/НЕЛК."])[0]  # fmt: skip
    st_ = ActState.from_parsed(act, "base")
    s = st_.apply(AmendOp("delete-words", "§ 20", "съкращението „ДЕЛК“ се заличава",
                          targets=[P("chl-1")], old="ДЕЛК"), ch())  # fmt: skip
    assert s.ok and st_.nodes["chl-1"].text == "Копие на решение на ТЕЛК/НЕЛК."


def test_ppzdds_zoneless_section_and_article_text_to_paragraph() -> None:
    # ППЗДДС: "§ 11. В § 1 се правят … 1. Досегашният текст става ал. 1." (ДВ бр. 3/2007)
    # names the ДР § 1 without its zone; "Досегашният текст на чл. 54 става ал. 1." (бр.
    # 39/2008, § 17) gives the new number without the article
    lines = [
        "ПРАВИЛНИК", "за прилагане",
        "Чл. 54. Регистрирано лице начислява данъка.",
        "Допълнителни разпоредби",
        "§ 1. Лицата се идентифицират с номер.",
    ]  # fmt: skip
    st_ = ActState.from_parsed(parse_structure(lines)[0], "base")
    steps = apply_group(
        st_,
        [
            (AmendOp("renumber", "§ 11, т. 1", "Досегашният текст става ал. 1.",
                     targets=[], to=[(Segment(t="sec", n=1), Segment(t="para", n=1))]), ch(1)),
            (AmendOp("insert", "§ 11, т. 2", "Създава се ал. 2:",
                     targets=[(Segment(t="sec", n=1), Segment(t="para", n=2))],
                     payload=["„(2) Нова алинея.“"]), ch(1)),
            (AmendOp("renumber", "§ 17, т. 2", "Досегашният текст на чл. 54 става ал. 1.",
                     targets=[P("chl-54")], to=[(Segment(t="para", n=1),)]), ch(2)),
        ],
    )  # fmt: skip
    assert all(s.ok for s in steps), [s.reason for s in steps]
    assert st_.live(P("dr/par-1/al-1")) is not None and st_.live(P("dr/par-1/al-2")) is not None
    assert st_.live(P("chl-54")) is not None
    assert st_.get(P("chl-54/al-1")).text == "Регистрирано лице начислява данъка."  # type: ignore[union-attr]


def test_an_articles_designator_printed_before_the_paragraphs_an_op_names() -> None:
    # ДВ бр. 20/2013, § 9, т. 2 (ППЗДДС чл. 79а): "Алинеи 1 – 13 се изменят така: „Чл. 79а. (1)
    # В случаите по чл. 113, ал. 11 …“"; ДВ бр. 16/2007, § 3 (чл. 28): "1. Създава се нова ал.
    # 1: „Чл. 28. (1) За доказване на доставка …“". The paragraphs are the new text.
    st_ = ActState.from_parsed(parse_structure([
        "ЗАКОН", "за примерните препратки",
        "Чл. 1. (1) Старо едно.", "(2) Старо две:", "1. стара точка;", "2. друга.",
        "Чл. 2. (1) Втора.",
    ])[0], "base")  # fmt: skip

    def op(kind: OpKind, targets: list[str], raw: str, payload: list[str]) -> AmendOp:
        return AmendOp(kind=kind, unit="§ 9", targets=[P(t) for t in targets], raw=raw,
                       payload=payload)  # fmt: skip

    rewrite = op("replace", ["chl-1/al-1", "chl-1/al-2"], "Алинеи 1 и 2 се изменят така:",
                 ["„Чл. 1. (1) Ново едно.", "(2) Ново две:", "1. нова точка.“"])  # fmt: skip
    (s,) = apply_group(st_, [(rewrite, ch(9))])
    assert s.ok, s.reason
    assert st_.nodes["chl-1/al-2/t-1"].text == "нова точка."
    assert "chl-1/al-2/t-2" not in st_.nodes  # left out: gone with the old text
    assert st_.nodes["chl-1"].status == "live"
    new = op("insert", ["chl-2/al-2"], "Създава се ал. 2:", ["„Чл. 2. (2) Нова.“"])
    (s,) = apply_group(st_, [(new, ch(3))])
    assert s.ok, s.reason
    assert st_.nodes["chl-2/al-2"].text == "Нова."


def test_a_new_al_2_makes_the_text_of_an_article_without_alineas_al_1() -> None:
    # ЗЧРБ чл. 25 (ДВ бр. 36/2009, § 2): points and no алинеи; "Създава се ал. 2" and "в ал. 1
    # … т. 3": the text and its points are ал. 1, with or without "Досегашният текст става
    # ал. 1" after the insertion
    lines = ["ЗАКОН", "за чужденците", "Чл. 25. Получават:", "1. едни;", "2. други.",
             "Чл. 26. Друго."]  # fmt: skip
    for explicit in (False, True):
        st_ = ActState.from_parsed(parse_structure(lines)[0], "base")
        ops = [(AmendOp("insert", "§ 2, т. 1", "Създава се ал. 2:", targets=[P("chl-25/al-2")],
                        payload=["„(2) Нова.“"]), ch(2))]  # fmt: skip
        if explicit:
            ops.append((AmendOp("renumber", "§ 2, т. 2", "Досегашният текст става ал. 1.",
                                targets=[], to=[P("chl-25/al-1")]), ch(2)))  # fmt: skip
        t3 = AmendOp("insert", "§ 2, т. 3", "В ал. 1 се създава т. 3:",
                     targets=[P("chl-25/al-1/t-3")], payload=["„3. трети.“"])  # fmt: skip
        ops.append((t3, ch(2)))
        steps = apply_group(st_, ops)
        assert all(s.ok for s in steps), [s.reason for s in steps]
        assert st_.get(P("chl-25/al-1")).text == "Получават:"  # type: ignore[union-attr]
        for slug in ("chl-25/al-1/t-1", "chl-25/al-1/t-3", "chl-25/al-2"):
            assert st_.live(P(slug)) is not None, slug


def test_a_new_al_2_where_the_alineas_were_repealed_stays_as_it_was() -> None:
    # an article whose ал. 1 and 2 once were there (repealed): no text moves
    lines = ["ЗАКОН", "за чужденците", "Чл. 25. (1) Едно.", "(2) Две.", "Чл. 26. Друго."]
    st_ = ActState.from_parsed(parse_structure(lines)[0], "base")
    assert st_._paraless([P("chl-25/al-3")]) is None
