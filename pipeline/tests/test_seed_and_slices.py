# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Seeds (#9) and the parser/engine rules the slice acts (ДОПК, #19) needed."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change
from murtvi.legal.paths import format_path, parse_citation, parse_slug, path_slug
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp, _Ctx, classify_text
from murtvi.parse.seed import REPEALED_MARK, read_seed, strip_notes
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import load_registry
from murtvi.sources.discover import acronym, parse_history_note
from murtvi.timeline import resolve_in_force

SEED = """ДАНЪЧНО-ОСИГУРИТЕЛЕН ПРОЦЕСУАЛЕН КОДЕКС
Обн. ДВ. бр.105 от 29 Декември 2005г., изм. ДВ. бр.30 от 11 Април 2006г.
Глава първа.
ОБЩИ ПОЛОЖЕНИЯ
Чл. 1. (Изм. - ДВ, бр. 30 от 2006 г., в сила от 01.05.2006 г.) Кодексът урежда реда.
Чл. 2. (Отм. - ДВ, бр. 30 от 2006 г.)
Чл. 3. (1) Текст - с тире.
(2) (Предишен текст на ал. 1 - ДВ, бр. 30 от 2006 г.) Втори.
Преходни и заключителни разпоредби
§ 1. Кодексът влиза в сила от 1 януари 2006 г.
Преходни и заключителни разпоредби
КЪМ ЗАКОНА ЗА ИЗМЕНЕНИЕ НА ДАНЪЧНО-ОСИГУРИТЕЛНИЯ ПРОЦЕСУАЛЕН КОДЕКС
§ 99. Чужда разпоредба.
"""


def test_seed_strips_notes_cuts_foreign_zones_and_marks_repeals() -> None:
    doc = read_seed(SEED, type_word="КОДЕКС")
    text = "\n".join(doc.lines)
    assert "Изм." not in text and "Предишен" not in text and "§ 99" not in text
    assert "Текст – с тире." in text  # spaced hyphen → en dash, as in ДВ
    assert [(d.year, d.number) for d in doc.history] == [(2005, 105), (2006, 30)]
    repealed = [ln for ln in doc.lines if ln.endswith(REPEALED_MARK)]
    assert repealed == [f"Чл. 2. {REPEALED_MARK}"]
    act = parse_structure(doc.lines)[0]
    assert any(path_slug(u.path) == "chl-3/al-2" for u in act.units)


def test_strip_notes_keeps_promulgation_parentheses() -> None:
    line, notes = strip_notes("(обн., ДВ, бр. 1 от 2020 г.) Текст")
    assert line.startswith("(обн.") and notes == []


def test_history_note_and_acronym() -> None:
    note = (
        "(обн., ДВ, бр. 105 от 2005 г.; изм., бр. 30 и 33 от 2006 г.; "
        "Решение № 1 на КС – бр. 5 от 2007 г.)"
    )
    got = [(n.number, n.year, n.kind) for n in parse_history_note(note)]
    assert {(30, 2006, "amend"), (33, 2006, "amend")} <= set(got)
    assert (
        acronym("Закон за изменение и допълнение на Закона за кредитните институции")
        == "ЗИД на ЗКИ"
    )


def test_stacked_suffix_round_trips() -> None:
    cm = parse_citation("чл. 143я1, ал. 2", 0)
    assert cm is not None
    path = cm.targets[0].start
    assert path[0].s == 30 and path[0].sup == 1
    assert path_slug(path) == "chl-143ya1/al-2" and parse_slug("chl-143ya1/al-2") == path
    assert format_path(path) == "чл. 143я1, ал. 2"


def test_bare_conjunction_is_not_a_letter() -> None:
    cm = parse_citation("т. 2, буква „е“, и предоставящата", 0)
    assert cm is not None and len(cm.targets) == 1


def _state(*lines: str) -> ActState:
    return ActState.from_parsed(parse_structure(["ЗАКОН", "за проба", *lines])[0], "base")


def _change() -> Change:
    return Change("amended", "zid", (Segment(t="sec", n=1),), "§ 1")


def test_sentence_replace_takes_only_the_first_quote() -> None:
    st = _state("Чл. 1. (1) Първо изречение. Второ по 100 лв.")
    ops, _ = classify_text(
        "В ал. 1 изречение първо се изменя така: „Ново първо.“, а в изречение второ думите "
        "„100 лв.“ се заменят с „50 евро“;",
        _Ctx(path=parse_slug("chl-1")),
        unit="§ 1",
    )
    for o in ops:
        assert st.apply(o, _change()).ok
    assert st.nodes["chl-1/al-1"].text == "Ново първо. Второ по 50 евро"


def test_conjunction_to_comma_and_homoglyphs() -> None:
    st = _state("Чл. 1. Директива (ОВ, L 1/1 от 2018 г.) и Регламент.")
    ops, _ = classify_text(
        "В чл. 1 след думите „(OB, L 1/1 от 2018 г.)“ съюзът „и“ се заменя със запетая.",
        _Ctx(),
        unit="§ 1",
    )
    assert [o.kind for o in ops] == ["replace-words"]
    assert st.apply(ops[0], _change()).ok
    assert st.nodes["chl-1"].text == "Директива (OB, L 1/1 от 2018 г.), Регламент."


def test_number_needle_does_not_match_inside_a_range() -> None:
    st = _state("Чл. 1. По чл. 5, ал. 1 – 4 и лицата по чл. 5, ал. 1.")
    op = AmendOp("insert-words", "§ 1", "", targets=[parse_slug("chl-1")], anchor="чл. 5, ал. 1",
                 new="и 2", note="след")  # fmt: skip
    assert st.apply(op, _change()).ok
    assert st.nodes["chl-1"].text == "По чл. 5, ал. 1 – 4 и лицата по чл. 5, ал. 1 и 2."


def test_unconsumed_words_instruction_is_logged() -> None:
    ops, _ = classify_text(
        "В т. 50 след думите „МИП процедури“ се добавя „и „Процедури за проверка“ и навсякъде "
        "след думите „институция“ се поставя запетая и се добавя „съответно доставчик“;",
        _Ctx(path=parse_slug("chl-1")),
        unit="§ 1",
    )
    assert "unparsed" in [o.kind for o in ops]


def test_extractor_foreign_instruments_same_act_and_bare_article() -> None:
    reg = load_registry()
    src = parse_slug("chl-143ya7/al-2/t-6")

    def refs(text: str) -> list[tuple[str, str]]:
        return [
            (m.act, path_slug(m.path))
            for m in extract_refs(text, act="dopk", src=src, registry=reg)
        ]

    assert refs("съгласно чл. 4, ал. 7 от FATCA споразумението") == [(UNRESOLVED, "chl-4/al-7")]
    assert refs("по чл. 14, параграф 1 и чл. 15 от Регламент (ЕС) 2016/679")[0][0] == UNRESOLVED
    got = refs(
        "по чл. 36, ал. 3 от Закона за адвокатурата и наредбата по чл. 36, ал. 4 от същия закон"
    )
    assert [a for a, _ in got] == [UNRESOLVED, UNRESOLVED]
    assert refs("съгласно 143я10, ал. 9") == [("dopk", "chl-143ya10/al-9")]
    # the bare article holds its own алинея only, not the articles named after it (КСО чл.
    # 123ч, ал. 2, т. 3, ДВ бр. 27/2026)
    assert refs("по 143я10, ал. 9, чл. 143я11, ал. 2 и чл. 170, ал. 9, т. 1") == [
        ("dopk", "chl-143ya10/al-9"),
        ("dopk", "chl-143ya11/al-2"),
        ("dopk", "chl-170/al-9/t-1"),
    ]


def test_except_points_keep_the_alineas_after_them_out_of_the_alinea() -> None:
    """ "по ал. 1, с изключение на т. 11, 12, 15 и 16 и ал. 1а – 1г" (ЗЗО чл. 45, ал. 2, as ДВ
    бр. 115/2026 words it): the points are ал. 1's, the алинеи the article's."""
    reg = load_registry()
    text = "Помощта по ал. 1, с изключение на т. 11 и 16 и ал. 1а – 1г, е пакет."
    got = [
        path_slug(m.path)
        for m in extract_refs(text, act="zzo", src=parse_slug("chl-45/al-2"), registry=reg)
    ]
    assert got == [
        "chl-45/al-1",
        "chl-45/al-1/t-11",
        "chl-45/al-1/t-16",
        "chl-45/al-1a",
        "chl-45/al-1g",
    ]


def test_in_force_most_specific_clause_wins() -> None:
    ops, _ = classify_text(
        "Законът влиза в сила от 1 януари 2023 г., с изключение на параграфи 4 и 12, "
        "които влизат в сила от 1 януари 2024 г.",
        _Ctx(),
        unit="§ 40",
    )
    clauses = [o for o in ops if o.kind == "set-in-force"]
    assert resolve_in_force("2022-12-16", clauses, parse_slug("par-4"))[0] == "2024-01-01"
    assert resolve_in_force("2022-12-16", clauses, parse_slug("par-5"))[0] == "2023-01-01"


def test_history_note_without_br_before_a_year_group() -> None:
    # ДВ бр. 85/2026 (ЗИД на ЗВО): "… бр. 48 и 70 от 2004 г., 77, 83 и 103 от 2005 г., бр. 30 …"
    note = "(обн., ДВ, бр. 112 от 1995 г.; изм., бр. 48 и 70 от 2004 г., 77, 83 и 103 от 2005 г., бр. 30 от 2006 г.)"  # noqa: E501
    got = [(n.number, n.year) for n in parse_history_note(note)]
    assert got == [(112, 1995), (48, 2004), (70, 2004), (77, 2005), (83, 2005), (103, 2005),
                   (30, 2006)]  # fmt: skip
