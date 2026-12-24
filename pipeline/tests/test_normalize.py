# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from murtvi.parse.normalize import normalize_inline, normalize_text

NBSP, SHY = chr(0xA0), chr(0xAD)


def test_whitespace_and_soft_hyphens():
    assert normalize_text(f"чл.{NBSP}5,{NBSP}{NBSP} ал. 2") == "чл. 5, ал. 2"
    assert normalize_text(f"Репуб{SHY}лика") == "Република"
    assert normalize_inline("а\n  б") == "а б"


def test_quotes():
    assert normalize_text('думите "в срок" се заличават') == "думите „в срок“ се заличават"
    assert normalize_text("«Държавен вестник»") == "„Държавен вестник“"
    assert normalize_text("„X”") == "„X“"


def test_homoglyphs_only_inside_cyrillic_words():
    assert normalize_text("(oбн., ДВ)") == "(обн., ДВ)"
    assert normalize_text("IRIS-T SLM и LPG") == "IRIS-T SLM и LPG"
    assert normalize_text("Директива (ЕС) 2024/1069") == "Директива (ЕС) 2024/1069"


@given(st.text())
def test_idempotent(s):
    once = normalize_text(s)
    assert normalize_text(once) == once
