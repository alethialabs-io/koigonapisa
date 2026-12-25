# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Bulgarian ordinal words (1–99) and Roman numerals for structural headings.

Част/Глава take feminine ordinals ("Глава тридесет и трета"), Дял takes
masculine ("Дял първи"), Раздел usually takes Roman numerals ("Раздел II").
"""

from __future__ import annotations

from typing import Literal

Gender = Literal["f", "m"]

_UNITS_STEM = {1: "първ", 2: "втор", 3: "трет", 4: "четвърт", 5: "пет", 6: "шест", 7: "седм",
               8: "осм", 9: "девет"}  # fmt: skip
_TEENS = {10: "десет", 11: "единадесет", 12: "дванадесет", 13: "тринадесет",
          14: "четиринадесет", 15: "петнадесет", 16: "шестнадесет", 17: "седемнадесет",
          18: "осемнадесет", 19: "деветнадесет"}  # fmt: skip
_TENS = {20: "двадесет", 30: "тридесет", 40: "четиридесет", 50: "петдесет", 60: "шестдесет",
         70: "седемдесет", 80: "осемдесет", 90: "деветдесет"}  # fmt: skip


def _ending(gender: Gender) -> str:
    return "а" if gender == "f" else "и"


def ordinal_word(n: int, gender: Gender = "f") -> str:
    """1 → 'първа' (f) / 'първи' (m); 33 → 'тридесет и трета'."""
    e = _ending(gender)
    if 1 <= n <= 9:
        return _UNITS_STEM[n] + e
    if 10 <= n <= 19:
        return _TEENS[n] + e
    if 20 <= n <= 99:
        tens, unit = divmod(n, 10)
        if unit == 0:
            return _TENS[n] + e
        return f"{_TENS[tens * 10]} и {_UNITS_STEM[unit]}{e}"
    raise ValueError(f"ordinal out of range: {n}")


_WORD_TO_INT: dict[str, int] = {}
for _n in range(1, 100):
    for _g in ("f", "m"):
        _WORD_TO_INT[ordinal_word(_n, _g)] = _n
# Colloquial contractions occasionally seen in older texts.
for _n, _stem in ((11, "единайсет"), (12, "дванайсет"), (13, "тринайсет"), (14, "четиринайсет")):
    _WORD_TO_INT[_stem + "а"] = _n
    _WORD_TO_INT[_stem + "и"] = _n

_MAX_ORDINAL_WORDS = 3  # "тридесет и трета"


def parse_ordinal_prefix(words: list[str]) -> tuple[int, int] | None:
    """Parse the longest ordinal at the start of ``words``.

    Returns ``(value, words_consumed)`` or ``None``.
    """
    for k in range(min(_MAX_ORDINAL_WORDS, len(words)), 0, -1):
        phrase = " ".join(w.lower() for w in words[:k]).rstrip(",.;:")
        if phrase in _WORD_TO_INT:
            return _WORD_TO_INT[phrase], k
    return None


_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
          (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]  # fmt: skip
#: Cyrillic look-alikes used in Word documents for Roman numerals.
_ROMAN_HOMOGLYPHS = str.maketrans({"І": "I", "Х": "X", "С": "C", "М": "M", "Ⅰ": "I", "Ⅴ": "V"})


def to_roman(n: int) -> str:
    if n <= 0:
        raise ValueError(f"roman numeral out of range: {n}")
    out = []
    for value, sym in _ROMAN:
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


def from_roman(s: str) -> int:
    """Strict Roman numeral parser (accepts Cyrillic homoglyphs І, Х, С, М)."""
    t = s.translate(_ROMAN_HOMOGLYPHS).upper()
    if not t or any(c not in "IVXLCDM" for c in t):
        raise ValueError(f"not a roman numeral: {s!r}")
    total, i = 0, 0
    for value, sym in _ROMAN:
        while t.startswith(sym, i):
            total += value
            i += len(sym)
    if i != len(t) or to_roman(total) != t:
        raise ValueError(f"not a canonical roman numeral: {s!r}")
    return total
