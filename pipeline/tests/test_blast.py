# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Blast radius of a draft bill (#86), on a small act and a bill in RTF."""

from __future__ import annotations

from typing import Any

from murtvi.blast import blast_radius, draft_lines, report_markdown
from murtvi.parse.rtf import rtf_text


def _unit(slug: str, path: list[dict[str, Any]], text: str = "т") -> dict[str, Any]:
    v = {"span": {"from": "2020-01-01"}, "status": "live", "text": text}
    return {"slug": slug, "path": path, "label": slug, "versions": [v]}


def _ref(src: str, tgt: str, act: str = "x", tgt_act: str = "x") -> dict[str, Any]:
    return {"src": {"act": act, "slug": src}, "tgt": {"act": tgt_act, "slug": tgt},
            "live": {"from": "2020-01-01"}}  # fmt: skip


A = {"t": "art", "n": 5}
ACT = {
    "summary": {"slug": "x"},
    "units": [
        _unit("chl-5", [A]),
        _unit("chl-5/al-1", [A, {"t": "para", "n": 1}]),
        _unit("chl-5/al-2", [A, {"t": "para", "n": 2}]),
        _unit("chl-5/al-2/t-1", [A, {"t": "para", "n": 2}, {"t": "item", "n": 1}]),
        _unit("chl-5/al-2/t-2", [A, {"t": "para", "n": 2}, {"t": "item", "n": 2}]),
        _unit("chl-6", [{"t": "art", "n": 6}]),
    ],
}
REFS = [
    _ref("chl-6", "chl-5/al-1"),  # repealed by § 1
    _ref("chl-6", "chl-5/al-2/t-2"),  # dropped from the new text of ал. 2
    _ref("chl-5/al-1", "chl-5/al-2/t-1"),  # still there
    _ref("chl-9", "chl-5/al-1", act="y"),  # another act citing ours
]


def _rtf(lines: list[str], unicode_line: int) -> bytes:
    """An RTF file of ``lines``: Windows-1251 bytes as \\'hh, one line as \\uN? escapes."""
    out = [b"{\\rtf1\\ansi\\ansicpg1251{\\fonttbl{\\f0 Times;}}"]
    for k, line in enumerate(lines):
        if k == unicode_line:
            body = "".join(f"\\u{ord(c)}?" if ord(c) > 127 else c for c in line)
        else:
            body = "".join(f"\\'{b:02x}" if b > 127 else chr(b) for b in line.encode("cp1251"))
        out.append(b"\\par " + body.encode("ascii"))
    return b"\n".join([*out, b"}"])


BILL = _rtf(
    [
        "Проект",
        "З А К О Н",
        "ЗА изменение на Закона за пробата",
        "§ 1. В чл. 5 ал. 1 се отменя.",
        "§ 2. В чл. 5 ал. 2 се изменя така:",
        "„(2) Нов текст:",
        "1. първа точка.“",
        "М О Т И В И",
        "§ 9. В чл. 6 се отменя.",
    ],
    unicode_line=2,
)


def test_rtf_text_reads_code_page_and_unicode() -> None:
    t = rtf_text(BILL)
    assert "З А К О Н" in t and "ЗА изменение на Закона за пробата" in t
    assert "§ 1. В чл. 5 ал. 1 се отменя." in t
    # the motives are not part of the draft law
    lines = draft_lines(t)
    assert lines[0] == "З А К О Н" and not any("§ 9" in x for x in lines)


def test_repeal_and_a_part_dropped_from_new_text_break_references() -> None:
    rep = blast_radius(rtf_text(BILL), ACT, REFS, title="Закон за пробата",
                       genitive="Закона за пробата", as_of="2026-01-01")  # fmt: skip
    got = {(b.source, b.target) for b in rep.breaks}
    assert got == {
        ("x/chl-6", "x/chl-5/al-1"),
        ("y/chl-9", "x/chl-5/al-1"),
        ("x/chl-6", "x/chl-5/al-2/t-2"),
    }
    # the reference from ал. 1 is in a unit the bill itself changes (repeals)
    md = report_markdown(rep, bill="52-0", title="проба")
    assert "would break" in md


def test_a_bill_with_nothing_read_is_not_an_all_clear() -> None:
    rep = blast_radius("", ACT, REFS, title="Закон за пробата", genitive="Закона за пробата",
                       as_of="2026-01-01")  # fmt: skip
    md = report_markdown(rep, bill="52-0", title="проба")
    assert "nothing was checked" in md and "would break" not in md
