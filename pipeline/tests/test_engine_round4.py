# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Engine round 4 (docs/SCALE.md): annex tables as rows, columns and cells, amended cell by
cell (ДВ бр. 31/2018, § 21 on the zones' table of ЗУЗСО)."""

from __future__ import annotations

import re
from pathlib import Path as FsPath

import pytest

from murtvi.amend.engine import ActState, Change, _sentence_span, apply_group
from murtvi.certify.lean import lean_seg, seg_key
from murtvi.export import build
from murtvi.legal.paths import format_path, parse_slug, path_slug
from murtvi.model import Segment
from murtvi.parse.amending import NAMED_ROW, _Ctx, classify_text
from murtvi.parse.seed import sha256_text
from murtvi.parse.structure import parse_structure

TABLE = [
    "Приложение към чл. 3, ал. 2",
    "Общ устройствен план",
    "⟦таблица⟧",
    "⟦колони 2 – 3⟧ Устройствени параметри",
    "⟦колона 1⟧ Устройствена категория",
    "⟦колона 2⟧ макс. плътност на застр. в %",
    "⟦колона 3⟧ макс. кинт",
    "⟦колона 6⟧ Предназначение, основни и допълващи функции, ограничения",
    "⟦колона 7⟧ Индекс",
    "⟦ред⟧",
    "⟦клетка 1⟧ УРБАНИЗИРАНИ ТЕРИТОРИИ",
    "⟦ред⟧",
    "⟦клетка 1⟧ ГРУПА ЖИЛИЩНИ УСТРОЙСТВЕНИ ЗОНИ",
    "⟦клетка 6⟧ Жилищните зони се застрояват с жилищни сгради. Допуска се изграждане на "
    "хотели. При спазване на изискванията се допуска промяна. В тези случаи се издава виза.",
    "В УПИ с лице на две улици параметрите не се надвишават.",
    "⟦клетка 7⟧ Ж",
    "⟦ред 1⟧",
    "⟦клетка 1⟧ Жилищна зона с преобладаващо високоетажно застрояване",
    "⟦клетка 2⟧ 60",
    "⟦клетка 3⟧ 3,5",
    "⟦клетка 6⟧ Преобладаващо жилищно застрояване. Допуска се промяна на функцията в "
    "обществена. Задължително подземно ниво PG.",
    "⟦ред 2⟧",
    "⟦клетка 1⟧ Вилна зона",
    "⟦клетка 2⟧ 25",
    "20",
    "⟦клетка 6⟧ Зоната обхваща квартали и гр. Банкя, за които минималната площ на УПИ е 500 "
    "кв.м и минималното лице – 16 м.",
    "И в двата случая мин. 50 % от озеленената площ е с висока дървесна растителност.",
    "⟦ред⟧",
    "⟦клетка 1⟧ ГРУПА ЦЕНТРАЛНИ УСТРОЙСТВЕНИ ЗОНИ",
    "⟦клетка 6⟧ Специфичен режим. Средата е за инвалиди.",
    "⟦ред 4⟧",
    "⟦клетка 1⟧ Зона на новия делови център",
    "⟦клетка 6⟧ Параметрите се определят с ПУП.",
    "⟦ред 5⟧",
    "⟦клетка 1⟧ Суфозионен карст",
    "⟦ред⟧",
    "1. За териториите с проблеми се изготвят правила.",
    "2. Териториите за далекоперспективно развитие се маркират.",
    "⟦край на таблицата⟧",
]


def _act_lines() -> list[str]:
    return ["ЗАКОН", "за устройството на столицата", "Чл. 1. Текст.", "Чл. 3. (1) Текст.",
            "(2) Правилата са по приложението.",
            "Законът е приет от 40-то Народно събрание на 20 декември 2006 г.",
            *TABLE]  # fmt: skip


def _state() -> ActState:
    return ActState.from_parsed(parse_structure(_act_lines())[0], "zuzso")


def _apply(st: ActState, texts: list[tuple[str, list[str]]]) -> list:
    """Each (instruction, its quoted lines) as a point of one § „В приложението към чл. 3,
    ал. 2 се правят следните изменения:“; a буква („а) …“) under the point before it."""
    _head, _ = classify_text("В приложението към чл. 3, ал. 2 се правят следните изменения:",
                            _Ctx(), unit="par-21")  # fmt: skip
    top = _
    sub = top
    ops = []
    for text, payload in texts:
        m = re.match(r"^[а-я]\)\s*", text)
        if m is None:
            got, ctx = classify_text(text, top, unit="par-21", payload=payload)
            sub = ctx
        else:
            rest = text[m.end() :]
            got, _c = classify_text(rest[:1].upper() + rest[1:], sub, unit="par-21",
                                    payload=payload)  # fmt: skip
        ops += got
    change = Change("amended", "zid-zuzso-2018-31", (Segment(t="sec", n=21),), "§ 21")
    st.today = "2018-04-13"
    return apply_group(st, [(o, change) for o in ops])


# --------------------------------------------------------------------------- the table


def test_a_table_annex_is_columns_rows_and_cells() -> None:
    act = parse_structure(_act_lines())[0]
    by = {u.slug: u for u in act.units}
    assert by["pril"].text_lines == ["Общ устройствен план"]
    assert by["pril/kol-2"].heading == "Устройствени параметри"
    assert by["pril/kol-2"].text_lines == ["макс. плътност на застр. в %"]
    assert by["pril/kol-6"].heading is None
    # rows without a number by their place, named by their first cell
    assert by["pril/red-1"].heading == "УРБАНИЗИРАНИ ТЕРИТОРИИ"
    assert by["pril/red-2"].heading == "ГРУПА ЖИЛИЩНИ УСТРОЙСТВЕНИ ЗОНИ"
    # the group under its category, the numbered rows under their group
    assert by["pril/red-1"].parent == "pril"
    assert by["pril/red-2"].parent == "pril/red-1"
    assert by["pril/t-1"].parent == by["pril/t-2"].parent == "pril/red-2"
    assert by["pril/red-3"].parent == "pril"
    assert by["pril/t-4"].parent == "pril/red-3"
    # a cell keeps its lines; points of a row across the table are its points
    assert by["pril/t-2/kol-2"].text_lines == ["25", "20"]
    assert by["pril/t-2/kol-6"].parent == "pril/t-2"
    assert [u.slug for u in act.units if u.slug.startswith("pril/red-4/")] == [
        "pril/red-4/t-1",
        "pril/red-4/t-2",
    ]
    st = ActState.from_parsed(act, "zuzso")
    assert st.nodes["pril/t-2/kol-2"].text == "25\n20"
    assert st.nodes["pril/t-1"].text == ""


def test_the_table_keeps_its_order() -> None:
    order = [n.slug for n in _state().ordered() if n.path[0].t == "annex" and len(n.path) == 2]
    assert order == [
        "pril/kol-1", "pril/kol-2", "pril/kol-3", "pril/kol-6", "pril/kol-7",
        "pril/red-1", "pril/red-2", "pril/t-1", "pril/t-2", "pril/red-3", "pril/t-4",
        "pril/t-5", "pril/red-4",
    ]  # fmt: skip


def test_row_and_column_paths() -> None:
    p = (Segment(t="annex", n=0), Segment(t="item", n=5), Segment(t="col", n=6))
    assert path_slug(p) == "pril/t-5/kol-6"
    assert parse_slug("pril/t-5/kol-6") == p
    assert parse_slug("pril/red-2") == (Segment(t="annex", n=0), Segment(t="row", n=2))
    assert format_path(p) == "Приложение, т. 5, колона 6"
    assert lean_seg(seg_key(Segment(t="row", n=2))) == ".row 2 0 0"
    assert lean_seg(seg_key(Segment(t="col", n=6))) == ".col 6 0 0"


# --------------------------------------------------------------------------- reading


def _targets(text: str, ctx: _Ctx) -> list[tuple[str, list[str], str | None]]:
    ops, _ = classify_text(text, ctx, unit="par-21")
    return [(o.kind, [path_slug(t) for t in o.targets], o.row) for o in ops]


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("В наименованието на колона 6 след думата „ограничения“ се добавя „и специфични "
         "изисквания“.", [("insert-words", ["pril/kol-6"], None)]),
        ("В колона 6 на т. 1 думите „Допуска се промяна.“ се заличават.",
         [("delete-words", ["pril/t-1/kol-6"], None)]),
        ("В т. 7, колона 6 думата „третия“ се заменя с „втория“.",
         [("replace-words", ["pril/t-7/kol-6"], None)]),
        ("В колона 3 на т. 3 числото „2,3“ се заменя с числото „2,5“.",
         [("replace-words", ["pril/t-3/kol-3"], None)]),
        ("В текста на ред „Група смесени зони“ в колона 6 изречение второ се заличава.",
         [("delete-words", ["pril/red-0/kol-6"], "Група смесени зони")]),
        ("Точки 1 – 2 след досегашната т. 5 се отменят.",
         [("repeal", ["pril/red-0/t-1", "pril/red-0/t-2"], None)]),
    ],
)  # fmt: skip
def test_table_instructions_are_read(text: str, want: list) -> None:
    ctx = _Ctx(path=(Segment(t="annex", n=0),))
    assert _targets(text, ctx) == want


def test_a_cell_named_after_the_annex_and_its_article() -> None:
    """бр. 82/2012, § 147: „в приложението по чл. 3, ал. 2, в колона 6 на графа „ГРУПА …““;
    бр. 41/2007, § 31: „В приложението на ред 28, колона първа думата …“."""
    ops, _ = classify_text(
        "В Закона за устройството на столицата (обн., ДВ, бр. 106 от 2006 г.) в приложението "
        "по чл. 3, ал. 2, в колона 6 на графа „ГРУПА ЦЕНТРАЛНИ УСТРОЙСТВЕНИ ЗОНИ“ думата "
        "„инвалиди“ се заменя с „лица с увреждания“.",
        _Ctx(),
        unit="par-147",
    )
    assert [(path_slug(t), o.row) for o in ops for t in o.targets] == [
        ("pril/red-0/kol-6", "ГРУПА ЦЕНТРАЛНИ УСТРОЙСТВЕНИ ЗОНИ")
    ]
    ops, _ = classify_text("В приложението на ред 28, колона първа думата „далекосъобщенията“ "
                           "се заменя с „електронните съобщения“.",
                           _Ctx(), unit="par-31")  # fmt: skip
    assert [path_slug(t) for o in ops for t in o.targets] == ["pril/t-28/kol-1"]


def test_a_new_row_with_its_cells_is_read() -> None:
    ops, _ = classify_text(
        "Създава се нов ред т. 11а: „Смесена зона за много високо строителство“, като в нея в "
        "колона 6 се вписва текстът „Показателите се доказват с ПУП“, в колона 7 се вписва "
        "„Смфв“, а в колона 8 се вписва „керемидено“.",
        _Ctx(path=(Segment(t="annex", n=0),)),
        unit="par-21",
    )
    (o,) = ops
    assert (o.kind, o.note, [path_slug(t) for t in o.targets]) == ("insert", "table row",
                                                                    ["pril/t-11a"])  # fmt: skip
    assert o.payload == ["⟦клетка 1⟧ Смесена зона за много високо строителство",
                         "⟦клетка 6⟧ Показателите се доказват с ПУП", "⟦клетка 7⟧ Смфв",
                         "⟦клетка 8⟧ керемидено"]  # fmt: skip


def test_renumbered_row_then_its_cell() -> None:
    ops, _ = classify_text("Досегашната т. 61 става т. 60 и в нея в колона 6 думите „ЗВ“ се "
                           "заменят със „Закона за водите“.",
                           _Ctx(path=(Segment(t="annex", n=0),)), unit="par-21")  # fmt: skip
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("renumber", ["pril/t-61"]),
        ("replace-words", ["pril/t-60/kol-6"]),
    ]


# --------------------------------------------------------------------------- applying


def test_cells_amended_by_row_name_number_and_sentence() -> None:
    st = _state()
    steps = _apply(st, [
        ("В наименованието на колона 6 след думата „ограничения“ се добавя „и специфични "
         "изисквания“.", []),
        ("В колона 6 на ред „Урбанизирани територии“ се създава нов текст:",
         ["„1. При спазване на изискванията се допуска промяна.", "2. Допуска се промяна в "
          "характера на застрояване.“"]),
        ("В колона 6 на ред „Група жилищни устройствени зони“:", []),
        ("а) след изречение второ се създава ново изречение трето: „За зони Жм1 параметрите се "
         "конкретизират.“;", []),
        ("б) досегашните изречения трето, четвърто и пето се заличават.", []),
    ])  # fmt: skip
    assert all(s.ok for s in steps), [s.reason for s in steps]
    assert st.nodes["pril/kol-6"].text.endswith("ограничения и специфични изисквания")
    assert st.nodes["pril/red-1/kol-6"].text == (
        "1. При спазване на изискванията се допуска промяна.\n"
        "2. Допуска се промяна в характера на застрояване."
    )
    assert st.nodes["pril/red-1/kol-6"].parent == "pril/red-1"
    assert st.nodes["pril/red-2/kol-6"].text == (
        "Жилищните зони се застрояват с жилищни сгради. Допуска се изграждане на хотели. За "
        "зони Жм1 параметрите се конкретизират."
    )


def test_cells_of_numbered_rows_a_new_row_and_the_notes() -> None:
    st = _state()
    steps = _apply(st, [
        ("В колона 6 на т. 1 думите „Допуска се промяна на функцията в обществена. "
         "Задължително подземно ниво РG.“ се заличават.", []),
        ("В т. 2:", []),
        ("а) в колона 2 след числото „25“ се добавя „до“;", []),
        ("В т. 2, колона 6:", []),
        ("а) в изречение първо думите „за които минималната площ на УПИ е 500 кв. м и "
         "минималното лице – 16 м“ се заличават;", []),
        ("б) в изречение второ думите „И в двата случая мин.“ се заменят с „Минимум“.", []),
        ("Създава се нов ред т. 1а: „Смесена зона“, като в нея в колона 6 се вписва текстът "
         "„Показателите се доказват с ПУП“, а в колона 7 се вписва „Смфв“.", []),
        ("Досегашната т. 5 става т. 3.", []),
        ("Точки 1 – 2 след досегашната т. 5 се отменят.", []),
    ])  # fmt: skip
    assert all(s.ok for s in steps), [s.reason for s in steps]
    # a Latin look-alike in the print („PG“) is found; the cell's words close up
    assert st.nodes["pril/t-1/kol-6"].text == "Преобладаващо жилищно застрояване."
    assert st.nodes["pril/t-2/kol-2"].text == "25 до\n20"
    # „гр. Банкя“ does not end the sentence; „кв. м“ is the print's „кв.м“
    assert st.nodes["pril/t-2/kol-6"].text == (
        "Зоната обхваща квартали и гр. Банкя.\n"
        "Минимум 50 % от озеленената площ е с висока дървесна растителност."
    )
    assert st.nodes["pril/t-1a/kol-7"].text == "Смфв"
    assert st.nodes["pril/t-1a"].parent == "pril/red-2"
    assert st.nodes["pril/red-4/t-1"].status == "repealed"
    order = [
        n.slug
        for n in st.ordered()
        if n.path[0].t == "annex" and len(n.path) == 2 and n.path[1].t != "col"
    ]
    assert order == ["pril/red-1", "pril/red-2", "pril/t-1", "pril/t-1a", "pril/t-2",
                     "pril/red-3", "pril/t-3", "pril/t-4", "pril/red-4"]  # fmt: skip


def test_a_row_named_and_everywhere_in_the_annex() -> None:
    st = _state()
    steps = _apply(st, [
        ("В текста на ред „ГРУПА ЦЕНТРАЛНИ УСТРОЙСТВЕНИ ЗОНИ“ в колона 6 думата „инвалиди“ се "
         "заменя с „лица с увреждания“.", []),
    ])  # fmt: skip
    assert all(s.ok for s in steps), [s.reason for s in steps]
    assert st.nodes["pril/red-3/kol-6"].text.endswith("за лица с увреждания.")
    st2 = _state()
    ops, _ = classify_text("В приложението към чл. 3, ал. 2 навсякъде думата „ПУП“ се заменя с "
                           "„подробния устройствен план“.", _Ctx(), unit="par-96")  # fmt: skip
    steps = apply_group(st2, [(o, Change("amended", "x")) for o in ops])
    assert all(s.ok for s in steps), [s.reason for s in steps]
    assert (
        st2.nodes["pril/t-4/kol-6"].text == "Параметрите се определят с подробния устройствен план."
    )


def test_a_row_name_not_in_the_table_fails() -> None:
    st = _state()
    steps = _apply(st, [("В колона 6 на ред „Група горски зони“ думата „x“ се заличава.", [])])
    assert not steps[0].ok and "found 0×" in (steps[0].reason or "")


def test_a_cell_of_an_annex_that_is_no_table_stays_unread() -> None:
    """ЗДДС (ДВ бр. 14/2022, § 47: „наименованието на колона 2 се изменя така“) and ЗПК (бр.
    91/2012: „т. 4 колона втора се изменя така“): their annexes are no tables of ours; the
    step is the edit not read it was, on the row, never on the whole annex."""
    act = parse_structure(["ЗАКОН", "за данъка", "Чл. 1. Текст.", "Законът е приет.",
                           "Приложение № 1 към чл. 32, ал. 1", "1. Стоки.",
                           "2. Услуги."])[0]  # fmt: skip
    st = ActState.from_parsed(act, "zdds")
    for text in ("В приложение № 1 към чл. 32, ал. 1 наименованието на колона 2 се изменя "
                 "така: „Код по КН“.",
                 "В приложение № 1 към чл. 32, ал. 1, т. 2 колона втора се изменя така: "
                 "„Х“."):  # fmt: skip
        ops, _ = classify_text(text, _Ctx(), unit="par-47")
        (step,) = apply_group(st, [(o, Change("amended", "x")) for o in ops])
        assert not step.ok and step.reason == "op kind 'unparsed' cannot be applied"
    assert st.nodes["pril-1/t-2"].text == "Услуги."


# --------------------------------------------------------------------------- loading


def test_an_annex_left_to_the_pdf_is_put_in(tmp_path: FsPath, monkeypatch) -> None:
    text = "\n".join(TABLE) + "\n"
    (tmp_path / "dvpdf" / "annex").mkdir(parents=True)
    (tmp_path / "dvpdf" / "annex" / "t.txt").write_text(text, encoding="utf-8")
    (tmp_path / "dvpdf" / "annexes.yaml").write_text(
        "annexes:\n  - idMat: 3040\n    text: dvpdf/annex/t.txt\n"
        f"    textSha256: {sha256_text(text)}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("MURTVI_DATA", str(tmp_path))
    lines = [
        "Чл. 1. Текст.",
        "79208",
        "(Забележка на редакцията: виж приложението в PDF-а на броя)",
    ]
    got = build.with_pdf_annexes(3040, lines)
    assert got[:2] == lines[:2] and got[2:] == TABLE
    assert build.with_pdf_annexes(1, lines) == lines
    (tmp_path / "dvpdf" / "annex" / "t.txt").write_text(text + "x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sha256"):
        build.with_pdf_annexes(3040, lines)


def test_a_row_is_labelled_by_its_words() -> None:
    class Rec:
        def __init__(self, heading: str | None) -> None:
            self.node = type("N", (), {"heading": heading})()

    p = (Segment(t="annex", n=0), Segment(t="row", n=2), Segment(t="col", n=6))
    assert build.table_label(p, {"pril/red-2": [Rec("ГРУПА ЖИЛИЩНИ  ЗОНИ")]}) == (
        "Приложение, ред „ГРУПА ЖИЛИЩНИ ЗОНИ“, колона 6"
    )
    assert build.table_label(p, {}) == "Приложение, ред 2, колона 6"


def test_a_place_abbreviation_does_not_end_a_sentence() -> None:
    text = "Зоната е в гр. Банкя и ж.к. Младост. Второ изречение."
    assert _sentence_span(text, "второ") == (text.index("Второ"), len(text))
    assert NAMED_ROW.t == "row"
