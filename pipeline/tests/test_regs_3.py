# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Regulations wave 3 (docs/research-regulations.md): what the held правилници ППЗАДС and
ППЗЗКИ needed, each with the ДВ wording that called for it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from murtvi.amend.instructions import split_instructions
from murtvi.bulk import decrees as dc
from murtvi.bulk.pre2003 import HandText, IssuePdf
from murtvi.legal.paths import parse_heading
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp, _Ctx, classify_text

NOTE = "Забележка на редакцията: виж приложението в PDF-а на броя"


def _ops(text: str, payload: list[str] | None = None) -> list[AmendOp]:
    ops, _ = classify_text(text, _Ctx(), unit="1", payload=payload or [])
    return ops


def _annexes(ops: list[AmendOp]) -> list[tuple[str, int, int, list[str]]]:
    return [(o.kind, o.targets[0][0].n, o.targets[0][0].s, list(o.payload or [])) for o in ops
            if o.targets and o.targets[0][0].t == "annex"]  # fmt: skip


def test_an_annex_whose_text_is_in_the_pdf_only_is_made_with_its_heading() -> None:
    """ДВ бр. 70/2006, § 20 and бр. 24/2010, §§ 78, 106 on ППЗАДС: „Създава се ново приложение
    № 1:“ / „Приложение № 1а се изменя така:“ with the editor's note on the next line, which
    the instruction's line takes in."""
    assert _annexes(_ops(f"Създава се ново приложение № 1: {NOTE}")) == [
        ("insert", 1, 0, ["„Приложение № 1“"])
    ]
    assert _annexes(_ops(f"Приложение № 1а се изменя така: {NOTE}")) == [
        ("replace", 1, 1, ["„Приложение № 1а“"])
    ]
    assert _annexes(_ops(f"Приложение № 14 към чл. 80, ал. 1 и 2 се изменя така: {NOTE}")) == [
        ("replace", 14, 0, ["„Приложение № 14 към чл. 80, ал. 1 и 2“"])
    ]
    # the minister's signature run on into the last § (бр. 70/2006, § 24)
    assert _annexes(_ops(f"Създава се приложение № 21: {NOTE} Министър: Пл. Орешарски 57555")) == [
        ("insert", 21, 0, ["„Приложение № 21“"])
    ]


def test_several_annexes_created_at_once() -> None:
    """ДВ бр. 24/2010, § 107: two annexes named with what they are attached to, their text in
    the PDF; бр. 8/2007, § 71: „Приложение № 9a“ (Latin) and „№ 9бкъм“ in the headings; бр.
    65/2022, § 55: „Създават се приложения № 36 – 46:“, each from its own heading on."""
    got = _annexes(_ops("Създават се приложение № 14а към чл. 80а, ал. 1 и приложение № 14б "
                        f"към чл. 80г, ал. 2: {NOTE}"))  # fmt: skip
    assert got == [("insert", 14, 1, ["„Приложение № 14а към чл. 80а, ал. 1“"]),
                   ("insert", 14, 2, ["„Приложение № 14б към чл. 80г, ал. 2“"])]  # fmt: skip
    got = _annexes(_ops("Създават се приложения № 9а и 9б:", [
        "„Приложение № 9a към чл. 56в, ал. 2", "Приложение № 9бкъм чл. 56д, ал. 2",
        "(Забележка на редакцията: виж приложенията в PDF-а на броя)“"]))  # fmt: skip
    assert got == [("insert", 9, 1, ["„Приложение № 9а към чл. 56в, ал. 2“"]),
                   ("insert", 9, 2, ["„Приложение № 9б към чл. 56д, ал. 2“"])]  # fmt: skip
    got = _annexes(_ops("Създават се приложения № 36 – 38:", [
        "„Приложение № 36 към чл. 56о, ал. 1", "Вх. № ....", "Приложение № 37", "ДО",
        "Приложение № 38", "ИСКАНЕ“"]))  # fmt: skip
    assert [(k, n, s) for k, n, s, _ in got] == [("insert", 36, 0), ("insert", 37, 0),
                                                 ("insert", 38, 0)]  # fmt: skip
    assert got[1][3] == ["Приложение № 37", "ДО"]
    # a list whose headings do not match is not split
    assert _annexes(_ops("Създават се приложения № 7ж и 7з:", ["„Приложение № 7ж", "Текст“"])) == []


def test_a_single_annex_with_its_text_and_an_odd_spelling() -> None:
    """ДВ бр. 28/2009, §§ 21, 28 on ППЗАДС: „Създава се приложение№ 4б: (Забележка …)“ with its
    text below all the same, „Създава се приложение 12б:“; бр. 26/2009, § 27 on ППЗСП: the new
    annex's heading „Приложение № 1a“ with a Latin „a“."""
    got = _annexes(
        _ops(
            "Създава се приложение№ 4б: (Забележка на редакцията: виж този материал "
            "в PDF-а на броя)",
            ["„Приложение № 4б към чл. 23а, ал. 1", "ТМУ ....“"],
        )
    )
    assert got == [("insert", 4, 2, ["„Приложение № 4б към чл. 23а, ал. 1", "ТМУ ....“"])]
    got = _annexes(_ops("Създава се приложение 12б:", ["„Приложение № 12б към чл. 66б, ал. 3",
                                                       "Изх. № ....“"]))  # fmt: skip
    assert [(k, n, s) for k, n, s, _ in got] == [("insert", 12, 2)]
    got = _annexes(_ops("Създава се приложение № 1а към чл. 20, ал. 2:",
                        ["„Приложение № 1a към чл. 20, ал. 2", "ДО“"]))  # fmt: skip
    assert got and got[0][3][0] == "„Приложение № 1а към чл. 20, ал. 2"


def test_a_section_letter_set_apart_on_its_line() -> None:
    """ДВ бр. 24/2010, § 41 on ППЗАДС: „В глава трета след чл. 55 се създават раздели ІVа, ІVб
    и ІVв:“ / „„Раздел IV a“ (Latin, set apart) / its title on the next line."""
    assert parse_heading("Раздел IV a") == (Segment(t="section", n=4, s=1), "")
    assert parse_heading("Раздел IVб") == (Segment(t="section", n=4, s=2), "")
    assert parse_heading("Раздел IV Акцизни стоки") == (Segment(t="section", n=4), "Акцизни стоки")


def test_the_next_paragraph_ends_a_quote_whose_outer_close_is_missing() -> None:
    """ДВ бр. 25/2013, § 82 on ППЗАДС: the new чл. 109а ends „… с траен надпис „природен газ за
    битови нужди“." and § 83 follows: § 83 is the amending act's, not new text of § 82 (it
    stood as a § of the правилник outside any zone, which held the act back)."""
    tops = split_instructions([
        "§ 82. Създава се чл. 109а:",
        "„Чл. 109а. Съдовете … с траен надпис „природен газ за битови нужди“.",
        "§ 83. В чл. 111:",
        "1. Създава се нова ал. 2:",
        "„(2) Извън случаите по ал. 1 …“",
    ])  # fmt: skip
    assert [t.path[0].n for t in tops] == [82, 83]
    assert len(tops[0].payload) == 1


def test_annexes_read_by_hand_go_into_the_text_layers_cut() -> None:
    """ДВ бр. 115/2002, ПМС № 276 (ППЗЗКИ): приложения № 14, 15 and 17 – 20 are printed as
    images (pp. 89, 91, 92); read by hand (data/dvpdf/hand, kind „annexes“), they go into the
    text layer's cut, each in its place among the annexes the layer gives; such a text does not
    make the issue a hand-read one."""
    hand = HandText("x.txt", "Постановление № 276 от 2 декември 2002 г. за приемане на …",
                    "Приложение № 14\nкъм чл. 148, ал. 1\nИСКАНЕ\nПриложение № 17\nИСКАНЕ\n",
                    kind="annexes")  # fmt: skip

    class Reader:
        def __init__(self) -> None:
            self.hand: dict[str, Any] = {"s": [hand]}

    c = dc.Cutter(Reader())  # type: ignore[arg-type]
    ip = IssuePdf(115, 2002, "2002-12-10", 1, 2, "s", text_layer=True)
    assert c._hand(ip) == [] and c.readable(ip)
    mat = dc.Material(276, "2 декември 2002", "за приемане на …", 0, 0, True)
    cut = ["Чл. 1. …", "Приложение № 13 към чл. 145, ал. 2", "ОТКАЗ",
           "Приложение № 16 към чл. 153", "БЛАНКА"]  # fmt: skip
    assert c.annexes(ip, mat, cut) == [
        "Чл. 1. …", "Приложение № 13 към чл. 145, ал. 2", "ОТКАЗ",
        "Приложение № 14", "към чл. 148, ал. 1", "ИСКАНЕ",
        "Приложение № 16 към чл. 153", "БЛАНКА", "Приложение № 17", "ИСКАНЕ",
    ]  # fmt: skip
    other = dc.Material(275, "2 декември 2002", "за …", 0, 0, True)
    assert c.annexes(ip, other, cut) == cut


def test_the_hand_read_annexes_of_ppzzki_are_on_file() -> None:
    from murtvi.bulk.pre2003 import hand_texts

    root = Path(__file__).resolve().parents[2] / "data" / "dvpdf" / "hand"
    hs = [h for v in hand_texts(root).values() for h in v if h.kind == "annexes"]
    heads = [x for h in hs for x in h.text.splitlines() if x.startswith("Приложение №")]
    assert heads == [f"Приложение № {n}" for n in (14, 15, 17, 18, 19, 20, 21)]


def test_an_annex_body_the_layer_read_before_its_heading_goes_under_it() -> None:
    """ДВ бр. 115/2002, p. 93 (ППЗЗКИ, приложение № 21): the layer reads the form's body
    before its heading, at the end of приложение № 16; the hand-read block quotes those lines
    verbatim, and they move under the heading."""
    block = "Приложение № 21\nкъм чл. 163, ал. 1\nИСКАНЕ\n1. Молител\n2. Име\nПодпис:\n"
    hand = HandText("x.txt", "Постановление № 276 от 2 декември 2002 г. за …", block, "annexes")

    class Reader:
        def __init__(self) -> None:
            self.hand: dict[str, Any] = {"s": [hand]}

    c = dc.Cutter(Reader())  # type: ignore[arg-type]
    ip = IssuePdf(115, 2002, "2002-12-10", 1, 2, "s", text_layer=True)
    mat = dc.Material(276, "2 декември 2002", "за …", 0, 0, True)
    cut = ["Приложение № 16 към чл. 153", "БЛАНКА", "ИСКАНЕ", "1. Молител", "2. Име",
           "Приложение № 21 към чл. 163, ал. 1 Подпис:", "Приложение № 22"]  # fmt: skip
    assert c.annexes(ip, mat, cut) == [
        "Приложение № 16 към чл. 153", "БЛАНКА", "Приложение № 21", "към чл. 163, ал. 1",
        "ИСКАНЕ", "1. Молител", "2. Име", "Подпис:", "Приложение № 22",
    ]  # fmt: skip
