# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Engine round 4 (docs/SCALE.md): annex tables as rows, columns and cells, amended cell by
cell (ДВ бр. 31/2018, § 21 on the zones' table of ЗУЗСО)."""

from __future__ import annotations

import re
from pathlib import Path as FsPath

import pytest

from murtvi.amend.engine import ActState, Change, Step, _sentence_span, apply_group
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


def _apply(st: ActState, texts: list[tuple[str, list[str]]]) -> list[Step]:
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
def test_table_instructions_are_read(
    text: str, want: list[tuple[str, list[str], str | None]]
) -> None:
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
    # words in a column of such an annex are words of its row, as before (ДВ бр. 61/2014 on
    # ЗПК: „част IV, т. 4, колона първа думите „…“ се заличават“); a line of a form named
    # „ред „…““ with no column is no table's (ДВ бр. 58/2018 on ППЗДДС)
    ops, _ = classify_text("В приложение № 1 към чл. 32, ал. 1, т. 2, колона първа думата "
                           "„Услуги“ се заменя с „Работи“.", _Ctx(), unit="par-1")  # fmt: skip
    (step,) = apply_group(st, [(o, Change("amended", "x")) for o in ops])
    assert step.ok and st.nodes["pril-1/t-2"].text == "Работи."
    ops, _ = classify_text("Ред „Дата: …“ се изменя така: „Дата“.",
                           _Ctx(path=(Segment(t="annex", n=20),)), unit="par-1")  # fmt: skip
    assert [path_slug(x) for o in ops for x in o.targets] == ["pril-20"]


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


# --------------------------------------------------------------------------- КС rulings


def _ks_build(amendments: list[tuple[str, int, str, str, list[str], bool]], base: list[str]):
    from dataclasses import replace as dc_replace

    from tests.test_sample_round5 import _src

    title = "Закон за примерните препратки"
    return build.consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 15, "1992-02-21", title), base),
        amendments=[(dc_replace(_src(i, n, d, t), ks=ks), ls) for i, n, d, t, ls, ks in amendments],
    )  # fmt: skip


ZID = "Закон за изменение и допълнение на Закона за примерните препратки"
BASE = ["ЗАКОН", "за примерните препратки", "Чл. 1. Първият текст на закона.",
        "Чл. 2. Вторият текст на закона.", "Чл. 3. Третият текст."]  # fmt: skip


def test_a_ruling_voids_one_paragraph_of_an_amending_law() -> None:
    """A КС ruling that voids one § of an amending law that changed words the act had: the
    unit takes back its words from the ruling's day; the law's other §§ stay."""
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. В чл. 1 думите „Първият текст“ се заменят с „Новият текст“.",
           "§ 2. В чл. 2 думата „Вторият“ се заменя с „Другият“.",
           "Законът е приет от 37-о Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 11", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен § 1 от Закона за изменение и допълнение на "
              "Закона за примерните препратки (ДВ, бр. 51 от 1996 г.).",
              "Председател: Асен Манов"]  # fmt: skip
    c = _ks_build([("zid51", 51, "1996-06-14", ZID, zid, False),
                   ("ks61", 61, "1996-07-19", "Решение № 11", ruling, True)], BASE)  # fmt: skip
    assert c.failed == []
    v = c.history.versions
    assert [r.node.text for r in v["chl-1"]][-3:] == ["Първият текст на закона.",
                                                  "Новият текст на закона.",
                                                  "Първият текст на закона."]  # fmt: skip
    assert v["chl-1"][-1].start == "1996-07-23"
    assert v["chl-2"][-1].node.text == "Другият текст на закона."


def test_a_voided_paragraph_a_later_law_built_on_is_not_undone() -> None:
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. В чл. 1 думите „Първият текст“ се заменят с „Новият текст“.",
           "Законът е приет от 37-о Народно събрание."]  # fmt: skip
    later = ["ЗАКОН", "за изменение на Закона за примерните препратки",
             "§ 1. В чл. 1 думата „Новият“ се заменя с „Последният“.",
             "Законът е приет от 37-о Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 11", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен § 1 от Закона за изменение и допълнение на "
              "Закона за примерните препратки (ДВ, бр. 51 от 1996 г.).",
              "Председател: Асен Манов"]  # fmt: skip
    c = _ks_build([("zid51", 51, "1996-06-14", ZID, zid, False),
                   ("zid55", 55, "1996-06-28", ZID, later, False),
                   ("ks61", 61, "1996-07-19", "Решение № 11", ruling, True)], BASE)  # fmt: skip
    (bad,) = c.failed
    assert "changed the same units after the voided §" in bad["reason"]


def test_a_corrected_ruling_is_read_as_corrected() -> None:
    """КС Решение № 16/1996 (ДВ бр. 87/1996) corrects № 11/1996 (бр. 61/1996): „§ 4
    ЗИДЗВСОНИ (ДВ, бр. 51 от 1996 г.)“ is to be read as the act's own ДР § 4, created by § 2,
    т. 2 of that law; the ruling voids that §, from its own day."""
    corr = ["Р Е Ш Е Н И Е № 16", "Конституционният съд Р Е Ш И :",
            "Допуска поправка на очевидна фактическа грешка в Решение № 11 от 9 юли 1996 г. по "
            "к.д. № 10 от 1996 г. (ДВ, бр. 61 от 1996 г.), като изразът „§ 4 ЗИДЗВСОНИ (ДВ, бр. "
            "51 от 1996 г.)“ навсякъде в решението да се чете „§ 4 от допълнителните разпоредби "
            "на Закона за примерните препратки, създаден с § 2, т. 2 от Закона за изменение и "
            "допълнение на Закона за примерните препратки (ДВ, бр. 51 от 1996 г.)“.",
            "Председател: Асен Манов"]  # fmt: skip
    got = build.ks_corrections([(None, corr)])  # type: ignore[list-item]
    assert list(got) == [(61, 1996)]
    (reading,) = got[(61, 1996)]
    assert reading.startswith("§ 4 от допълнителните разпоредби на Закона за примерните")
    base = [*BASE, "Допълнителни разпоредби", "§ 1. Текст.", "§ 4. Определение."]
    ruling = ["Р Е Ш Е Н И Е № 11", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен § 4 от Закона за изменение и допълнение на "
              "Закона за примерните препратки (ДВ, бр. 51 от 1996 г.).",
              "Председател: Асен Манов"]  # fmt: skip
    c = _ks_build([("ks61", 61, "1996-07-19", "Решение № 11 от 1996 г.", ruling, True),
                   ("ks87", 87, "1996-10-15", "Решение № 16", corr, True)], base)  # fmt: skip
    assert c.failed == []
    last = c.history.versions["dr/par-4"][-1]
    assert last.node.status == "voided" and last.start == "1996-07-23"


def test_a_ruling_on_words_another_act_added_to_ours() -> None:
    """КС Решение № 4/1998 (ДВ бр. 30/1998) on the ЗОСОИ: of its provisions, the part of §
    1, т. 1, б. „а“ that added words to ЗВСВОНИ чл. 2, ал. 1 is ours: those words go (quoted
    loosely, the quote left open); the ЗОСОИ's own provisions are not ours."""
    from murtvi.parse.ks import ks_ops

    name = "Закона за възстановяване собствеността върху одържавени недвижими имоти"
    lines = ["Р Е Ш И :",
             "I. Обявява за противоконституционни следните разпоредби от Закона за обезщетяване "
             "на собственици на одържавени имоти (ДВ, бр. 107 от 1997 г.):",
             "1. Член 3, ал. 4, изр. 2.",
             f"3. Параграф 1, т. 1, буква „а“ от преходните и заключителните разпоредби в частта, "
             f"с която към чл. 2, ал. 1 от {name} се добавя „по Закона за конфискуване (обн., ДВ, "
             "бр. 78 от 1946 г.) и по Наредба-закон за снабдяване и цените (обн., ДВ, бр. 213 от "
             "1945 г.; изм., бр. 62 от 1988 г.).",
             f"4. Параграф 2 в частта относно думите „по чл. 7 от {name}“.",
             "II. Отхвърля искането в останалата част. Председател: Живко Сталев"]  # fmt: skip
    (op,) = ks_ops(lines, [name])
    assert (op.kind, op.note, [path_slug(t) for t in op.targets]) == (
        "delete-words",
        "ks-voided-words",
        ["chl-2/al-1"],
    )
    assert op.old is not None and op.old.endswith("бр. 62 от 1988 г.)")
    st = ActState.from_parsed(parse_structure([
        "ЗАКОН", "за възстановяване", "Чл. 2. (1) Възстановява се собствеността по: Закона за "
        "тютюна (обн., ДВ, бр. 96 от 1947 г.) и по Закона за конфискуване (обн., ДВ, бр. 78 от "
        "1946 г.) и по Наредбата-закон за снабдяване и цените (обн., ДВ, бр. 213 от 1945 г.; "
        "изм., бр. 62 от 1988 г.), както и по указите."])[0], "z")  # fmt: skip
    (step,) = apply_group(st, [(op, Change("amended", "ks30"))])
    assert step.ok, step.reason
    assert st.nodes["chl-2/al-1"].text == (
        "Възстановява се собствеността по: Закона за тютюна (обн., ДВ, бр. 96 от 1947 г.), "
        "както и по указите."
    )


def test_a_ruling_on_two_laws_voids_each_by_its_own_issue() -> None:
    lines = ["Р Е Ш И :",
             "Обявява за противоконституционен Закона за изменение и допълнение на Закона за "
             "примерните препратки (ДВ, бр.20 от 1995г.). Обявява за противоконституционен "
             "Закона за изменение и допълнение на Закона за примерните препратки (ДВ, бр.40 от "
             "1995 г.). Председател: Асен Манов"]  # fmt: skip
    assert "бр.40" in build.ks_sentence(lines, "т. 2")
    assert "бр.20" in build.ks_sentence(lines, "т. 1")


def test_a_ruling_voids_the_paragraph_it_names() -> None:
    """КС Решение № 11/2011 (ДВ бр. 95/2011) on ЗДС: „… чл. 33, ал. 2 и § 52 от Закона за
    изменение и допълнение на Закона за дипломатическата служба (ДВ, бр. 69 от 2011 г.)“ —
    § 52 (a provision of that law of its own), not the § 2 that amended чл. 3."""
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 2. Член 1 се изменя така:", "„Чл. 1. Изменен текст.“",
           "§ 52. Започнатите производства се довършват.",
           "Законът е приет от 41-во Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 11", "Конституционният съд РЕШИ:",
              "Отхвърля искането за § 2 от Закона за изменение и допълнение на Закона за "
              "примерните препратки (ДВ, бр. 69 от 2011 г.).",
              "Обявява за противоконституционни следните разпоредби от Закона за примерните "
              "препратки: чл. 3 и § 52 от Закона за изменение и допълнение на Закона за "
              "примерните препратки (ДВ, бр. 69 от 2011 г.).",
              "Председател: Евгени Танчев"]  # fmt: skip
    c = _ks_build([("zid69", 69, "2011-09-02", ZID, zid, False),
                   ("ks95", 95, "2011-12-02", "Решение № 11", ruling, True)], BASE)  # fmt: skip
    assert c.history.versions["chl-1"][-1].node.text == "Изменен текст."


def test_amounts_under_a_thousand_old_leva_are_denominated_before_1999() -> None:
    """ЗМДТ чл. 101 (ДВ бр. 117/1997) „от 50 до 150 лв. на 1 куб. м“ is „от 0,05 до 0,15 лв.“
    from 5.07.1999 (Закон за деноминация на лева, бр. 20/1999); a text of 1999 may already
    state new leva, so only texts promulgated before 1999 have their small amounts read so."""
    from murtvi.parse.dvpdf import denominate_leva

    assert denominate_leva("от 50 до 150 лв. на 1 куб. м", small=True) == (
        "от 0,05 до 0,15 лв. на 1 куб. м"
    )
    assert denominate_leva("от 5000 до 12 500 лв.", small=True) == "от 5 до 12,5 лв."
    assert denominate_leva("от 50 до 150 лв.") == "от 50 до 150 лв."
    st = ActState.from_parsed(
        parse_structure(["ЗАКОН", "за таксите", "Чл. 85. Такса от 5 до 12,5 лв. на ден."])[0], "z"
    )
    ops, _ = classify_text("В чл. 85 думите „от 5 до 12,50 лв.“ се заменят с „определен“.", _Ctx(),
                           unit="par-25")  # fmt: skip
    (step,) = apply_group(st, [(o, Change("amended", "x")) for o in ops])
    assert step.ok and st.nodes["chl-85"].text == "Такса определен на ден."
