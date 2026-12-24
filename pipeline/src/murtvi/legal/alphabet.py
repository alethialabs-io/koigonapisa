# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Bulgarian alphabet, letter-suffix indices and official transliteration.

Insertions are designated with Cyrillic letter suffixes (чл. 12а, ал. 1б). The
export schema stores the suffix as a 1-based index into the 30-letter Bulgarian
alphabet (а=1, б=2, …, я=30).

Transliteration follows the Закон за транслитерацията (ДВ, бр. 19 от 2009 г.),
чл. 3, ал. 1. That table is not injective (ъ→a collides with а, ь→y with й), so
URL slugs for *suffix letters* use an escape for the two colliding letters:
ъ→``ax`` and ь→``yx``. ``x`` never occurs in official output, so the slug form
stays reversible. Neither letter is used as a suffix in practice.
"""

from __future__ import annotations

BG_ALPHABET = "абвгдежзийклмнопрстуфхцчшщъьюя"
assert len(BG_ALPHABET) == 30

#: Закон за транслитерацията, чл. 3, ал. 1 (lowercase).
TRANSLIT: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ж": "zh", "з": "z",
    "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p",
    "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "sht", "ъ": "a", "ь": "y", "ю": "yu", "я": "ya",
}  # fmt: skip

_SUFFIX_SLUG: dict[str, str] = {**TRANSLIT, "ъ": "ax", "ь": "yx"}
_SLUG_SUFFIX: dict[str, str] = {v: k for k, v in _SUFFIX_SLUG.items()}
assert len(_SLUG_SUFFIX) == len(_SUFFIX_SLUG), "suffix slug table must be injective"


def letter_index(letter: str) -> int:
    """'а' → 1 … 'я' → 30. Raises ValueError for anything else."""
    i = BG_ALPHABET.find(letter.lower())
    if len(letter) != 1 or i < 0:
        raise ValueError(f"not a Bulgarian letter: {letter!r}")
    return i + 1


def index_letter(index: int) -> str:
    """1 → 'а' … 30 → 'я'."""
    if not 1 <= index <= len(BG_ALPHABET):
        raise ValueError(f"letter index out of range: {index}")
    return BG_ALPHABET[index - 1]


def suffix_text(index: int) -> str:
    """Suffix index → Cyrillic suffix as written ('' for 0)."""
    return "" if index == 0 else index_letter(index)


def suffix_slug(index: int) -> str:
    """Suffix index → reversible Latin slug fragment ('' for 0)."""
    return "" if index == 0 else _SUFFIX_SLUG[index_letter(index)]


def parse_suffix_slug(fragment: str) -> int:
    """Inverse of :func:`suffix_slug`."""
    if fragment == "":
        return 0
    try:
        return letter_index(_SLUG_SUFFIX[fragment])
    except KeyError:
        raise ValueError(f"not a suffix slug: {fragment!r}") from None


def transliterate(text: str) -> str:
    """Official streamlined transliteration (lowercased), incl. word-final 'ия' → 'ia'."""
    out: list[str] = []
    low = text.lower()
    i = 0
    while i < len(low):
        ch = low[i]
        if ch == "и" and i + 1 < len(low) and low[i + 1] == "я":
            nxt = low[i + 2] if i + 2 < len(low) else ""
            if not nxt.isalpha():
                out.append("ia")
                i += 2
                continue
        out.append(TRANSLIT.get(ch, ch))
        i += 1
    return "".join(out)
