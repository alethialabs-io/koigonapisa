# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Text normalization for official Bulgarian texts.

Applied to every line before structural parsing, so offsets in references and
anchors are offsets into *normalized* text. The transformation is deterministic
and documented here:

* NBSP, narrow NBSP, figure space, tabs → space; runs of whitespace → one space;
* soft hyphen (U+00AD), zero-width space/joiners, BOM → removed;
* quotes: Bulgarian typography uses „…“. ”/″/« → “ or „; ASCII ``"`` becomes „
  when it opens (start of line or after whitespace/opening bracket) and “ otherwise;
  an opening “ (ДВ until about 2009 prints “…“) becomes „;
* Latin look-alike letters inside an otherwise Cyrillic word are mapped to
  Cyrillic (the ДВ text of ГПК's ЗИД in бр. 92/2026 spells "oбн." with a Latin o),
  and so is a Latin letter suffix of a designator number ("Чл. 388a." in ДВ бр. 13/2026).
"""

from __future__ import annotations

import re
import unicodedata

_SPACE_RE = re.compile("[ \\t\\u00a0\\u2007\\u202f\\u2009\\u200a\\u3000]+")
_DROP = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\ufeff\u2060"), None)
_QUOTE_MAP = str.maketrans({"”": "“", "″": "“", "«": "„", "»": "“", "‟": "„"})
_ASCII_QUOTE_RE = re.compile(r'(^|[\s(\[„])"|"')
#: “ in opening position: ДВ issues before about 2009 open quotes with “ ("думите “а“"),
#: sometimes padded ("след думата “ граждански“": a closing “ follows before any „).
_OPEN_CURLY_RE = re.compile(r"(^|[\s(\[])“(?:(?=[^\s“.,;:)])| (?=[а-яА-Я][^„“]*“))")

#: Latin letters that are visually identical to Cyrillic ones.
_HOMOGLYPHS = str.maketrans(
    {
        "a": "а",
        "e": "е",
        "o": "о",
        "p": "р",
        "c": "с",
        "x": "х",
        "y": "у",
        "A": "А",
        "B": "В",
        "E": "Е",
        "K": "К",
        "M": "М",
        "H": "Н",
        "O": "О",
        "P": "Р",
        "C": "С",
        "T": "Т",
        "X": "Х",
    }
)
_WORD_RE = re.compile(r"[^\W\d_]+")
_CYR_RE = re.compile(r"[а-яА-ЯѝЍ]")
_LAT_RE = re.compile(r"[A-Za-z]")
_HOMOGLYPH_LATIN = set("aeopcxyABEKMHOPCTX")


def _fix_word(m: re.Match[str]) -> str:
    w = m.group(0)
    if not (_CYR_RE.search(w) and _LAT_RE.search(w)):
        return w
    if any(ch.isascii() and ch.isalpha() and ch not in _HOMOGLYPH_LATIN for ch in w):
        return w  # a genuine mixed token (e.g. "IRIS-Tсистеми"), leave it alone
    return w.translate(_HOMOGLYPHS)


#: "Чл. 388a." / "т. 2a" with a Latin suffix letter.
_LATIN_SUFFIX_RE = re.compile(
    r"((?<![\w.])(?:Чл|чл|ал|т|§)\.?\s*\d+)([aeopcxy])(?=[\s.,;:)–-]|\d|$)"
    # a point's own designator: "„7a. приема с решение …" (ДВ бр. 16/2010, § 4, ЗОВСРБ чл.
    # 16), "„1a. привежда в изпълнение …" (бр. 100/2025, § 3)
    r"|((?:^|(?<=[\s„]))\d+)([aeopcxy])(?=\.\s)"
)


def _ascii_quotes(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        return (m.group(1) + "„") if m.group(1) is not None else "“"

    return _ASCII_QUOTE_RE.sub(repl, text)


def normalize_text(text: str) -> str:
    """Normalize one line (or paragraph) of official text. Idempotent."""
    t = unicodedata.normalize("NFC", text).translate(_DROP)
    t = t.translate(_QUOTE_MAP)
    # Doubled single quotes / commas typed in place of „ and “ ("мерки‘‘", ",,Да").
    t = t.replace("\u2018\u2018", "\u201c").replace("\u2019\u2019", "\u201c")
    t = re.sub(r"(^|[\s(]),,(?=\w)", "\\1\u201e", t)
    t = _ascii_quotes(t)
    t = _OPEN_CURLY_RE.sub("\\1„", t)
    t = _WORD_RE.sub(_fix_word, t)
    t = _LATIN_SUFFIX_RE.sub(
        lambda m: (m.group(1) or m.group(3)) + (m.group(2) or m.group(4)).translate(_HOMOGLYPHS), t
    )
    t = _SPACE_RE.sub(" ", t)
    t = re.sub(r" *\n *", "\n", t)
    return t.strip()


def normalize_inline(text: str) -> str:
    """Like :func:`normalize_text` but also folds newlines (titles, TOC entries)."""
    return " ".join(normalize_text(text).split())


__all__ = ["normalize_inline", "normalize_text"]
