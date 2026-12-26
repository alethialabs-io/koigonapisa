# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Bulgarian structural path grammar: parse and format labels and URL slugs.

Label forms (``format_path`` output, all accepted by ``parse_path``)::

    чл. 12а, ал. 3, т. 2, б. „в“       art 12/1 → para 3 → item 2 → letter 3
    § 1, т. 2, б. „а“, б. „гг“ от ДР   … → letter 1 → subletter „гг“ (letter 4/4)
    § 5а от ПЗР                         sec 5/1 in zone pzr
    § 1, т. 5 от ДР
    глава тридесет и трета „б“, раздел II
    Приложение № 2, т. 3, б. „а“          annex 2 → item 3 → letter 1
    Приложение, част първа, раздел „Б“    the sole annex → part 1 → раздел „Б“ (section 0/2)

Citation forms (``parse_citation``): enumerations "ал. 1 и 3", "т. 1, 2 и 5",
ranges "чл. 5–8", several branches "чл. 388т, ал. 3 и чл. 388х, ал. 2".

Slug form (``path_slug``): ``chl-12a/al-3/t-2/b-v``, ``pzr/par-5a``,
``glava-33b/razdel-2``, ``dr/par-1/t-2/b-a/b-gg``,
``pril-2/t-3/b-a``, ``pril/chast-1/razdel-b``. Suffix letters use the official
transliteration with the reversible escape documented in :mod:`murtvi.legal.alphabet`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from murtvi.legal.alphabet import (
    index_letter,
    letter_index,
    parse_suffix_slug,
    suffix_slug,
    suffix_text,
)
from murtvi.legal.ordinals import (
    _WORD_TO_INT,
    from_roman,
    ordinal_word,
    parse_ordinal_prefix,
    to_roman,
)
from murtvi.model import Path, Segment, SegType, Zone

ZONES: tuple[Zone, ...] = ("dr", "pr", "zr", "pzr", "pdr", "dzr")
ZONE_SHORT: dict[Zone, str] = {
    "dr": "ДР",
    "pr": "ПР",
    "zr": "ЗР",
    "pzr": "ПЗР",
    "pdr": "ПДР",
    "dzr": "ДЗР",
}
ZONE_TITLE: dict[Zone, str] = {
    "dr": "Допълнителни разпоредби",
    "pr": "Преходни разпоредби",
    "zr": "Заключителни разпоредби",
    "pzr": "Преходни и заключителни разпоредби",
    "pdr": "Преходни и допълнителни разпоредби",
    "dzr": "Допълнителни и заключителни разпоредби",
}
_SHORT_ZONE: dict[str, Zone] = {v: k for k, v in ZONE_SHORT.items()}

# Order matters: combined zones before their parts.
# "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИРАЗПОРЕДБИ" (ДВ бр. 54/2003, Закон за ордените и медалите): the
# space before "разпоредби" lost in ДВ's own HTML
_ZONE_LONG_RE: list[tuple[Zone, str]] = [
    ("pzr", r"преходн\w*\s+и\s+заключителн(?:и|а|ите|ата)\s*разпоредб\w*"),
    ("pdr", r"преходн\w*\s+и\s+допълнителн(?:и|а|ите|ата)\s*разпоредб\w*"),
    # "Допълнителни и заключителни разпоредби" (ЗПГРРЛ, ДВ бр. 50/1991; ЗТТСТИ, ЗЗРН)
    ("dzr", r"допълнителн\w*\s+и\s+заключителн(?:и|а|ите|ата)\s*разпоредб\w*"),
    ("dr", r"допълнителн(?:и|а|ите|ата)\s*разпоредб\w*"),
    ("pr", r"преходн(?:и|а|ите|ата)\s*разпоредб\w*"),
    ("zr", r"заключителн(?:и|а|ите|ата)\s*разпоредб\w*"),
]
ZONE_PHRASE = (
    "(?:"
    + "|".join(f"(?P<z_{z}>{p})" for z, p in _ZONE_LONG_RE)
    + r"|(?P<zs>ПЗР|ПДР|ДЗР|ДР|ПР|ЗР)\b)"
)
_ZONE_PHRASE_RE = re.compile(ZONE_PHRASE, re.IGNORECASE)


def zone_from_match(m: re.Match[str]) -> Zone:
    """Zone from a match of :data:`ZONE_PHRASE` (named groups ``z_*``/``zs``)."""
    if m.group("zs"):
        return _SHORT_ZONE[m.group("zs").upper()]
    for z, _ in _ZONE_LONG_RE:
        if m.group(f"z_{z}"):
            return z
    raise ValueError("no zone in match")  # pragma: no cover


def parse_zone(text: str) -> Zone | None:
    """'Преходни и заключителни разпоредби' / 'ДР' / 'допълнителните разпоредби' → zone."""
    m = _ZONE_PHRASE_RE.fullmatch(text.strip())
    return zone_from_match(m) if m else None


# --------------------------------------------------------------------------- segments

_UNIT_KW: dict[SegType, str] = {"art": "чл.", "para": "ал.", "item": "т.", "sec": "§"}
_HEADING_KW: dict[SegType, str] = {
    "part": "част",
    "division": "дял",
    "chapter": "глава",
    "section": "раздел",
}
_SLUG_KW: dict[SegType, str] = {
    "part": "chast",
    "division": "dyal",
    "chapter": "glava",
    "section": "razdel",
    "art": "chl",
    "para": "al",
    "item": "t",
    "letter": "b",
    "sec": "par",
    "annex": "pril",
    "row": "red",
    "col": "kol",
}
_KW_SLUG: dict[str, SegType] = {v: k for k, v in _SLUG_KW.items()}

#: Nesting rank of reference-level segments (art and sec are both top level).
RANK: dict[SegType, int] = {
    "annex": -5,
    "part": -4,
    "division": -3,
    "chapter": -2,
    "section": -1,
    "art": 0,
    "sec": 0,
    "para": 1,
    "item": 2,
    "letter": 3,
    #: a row of an annex's table without a number of its own (a numbered row is a точка):
    #: a sibling of the numbered rows
    "row": 2,
    #: a column of an annex's table (its name), or a cell of a row: below everything else
    "col": 5,
}
#: A подбуква ("аа)") nests under its буква.
SUBLETTER_RANK = 4

#: Headings that an annex may designate by a letter alone ("раздел „Б“", n = 0).
_LETTERED_HEADINGS = ("part", "section")


def in_annex(path: Sequence[Segment]) -> bool:
    """A path inside an annex (приложение). Its paths nest fully: the part, раздел, точка
    and буква of an annex are numbered within the unit above them, not act-wide."""
    return bool(path) and path[0].t == "annex"


def is_subletter(seg: Segment) -> bool:
    """A подбуква: a letter segment with a second letter (подбуква „бб“ = letter 2/2)."""
    return seg.t == "letter" and seg.s > 0


def seg_rank(seg: Segment) -> int:
    """Nesting rank of a segment: :data:`RANK` of its type, a подбуква one below its буква."""
    return SUBLETTER_RANK if is_subletter(seg) else RANK[seg.t]


def letter_text(seg: Segment) -> str:
    """The designator of a буква or подбуква as written: "в", "гг"."""
    return index_letter(seg.n) + (index_letter(seg.s) if seg.s else "")


def format_segment(seg: Segment) -> str:
    """One segment as Bulgarian citation text (no zone). A stacked suffix is written
    with its superscript as plain digits, as ДВ HTML renders it: чл. 143я1 (= 143я¹)."""
    sup = str(seg.sup) if seg.sup else ""
    suf = suffix_text(seg.s) + (sup if seg.s else "".join(_SUP_DIGITS[int(c)] for c in sup))
    if seg.t in _UNIT_KW:
        return f"{_UNIT_KW[seg.t]} {seg.n}{suf}"
    if seg.t == "annex":
        return "Приложение" + (f" № {seg.n}{suf}" if seg.n else "")
    if seg.t in _LETTERED_HEADINGS and seg.n == 0 and seg.s:
        # "раздел „Б“" (ДВ бр. 88/2023, § 30 on the annex of ЗЗЛПСПОИН): a letter alone
        return f"{_HEADING_KW[seg.t]} „{suffix_text(seg.s).upper()}“"
    if seg.t == "letter":
        return f"б. „{letter_text(seg)}“"
    if seg.t == "chapter":
        return f"глава {ordinal_word(seg.n, 'f')}" + (f" „{suf}“" if suf else "")
    if seg.t == "part":
        return f"част {ordinal_word(seg.n, 'f')}" + (f" „{suf}“" if suf else "")
    if seg.t == "division":
        return f"дял {ordinal_word(seg.n, 'm')}" + (f" „{suf}“" if suf else "")
    if seg.t == "section":
        return f"раздел {to_roman(seg.n)}{suf}"
    if seg.t == "row":
        # a row of an annex's table without a number (its label in an export names it by
        # its heading, :func:`murtvi.export.build.build_units`)
        return f"ред {seg.n}{suf}"
    if seg.t == "col":
        return f"колона {seg.n}{suf}"
    raise ValueError(f"unknown segment type {seg.t}")  # pragma: no cover


def _path_zone(path: Sequence[Segment]) -> Zone | None:
    for seg in path:
        if seg.t == "sec" and seg.zone:
            return seg.zone
    return None


def format_path(path: Sequence[Segment], *, zone_style: str = "short") -> str:
    """Path → label, e.g. 'чл. 12а, ал. 3, т. 2, б. „в“' or '§ 5а от ПЗР'."""
    label = ", ".join(format_segment(s) for s in path)
    zone = _path_zone(path)
    if zone:
        label += " от " + (ZONE_SHORT[zone] if zone_style == "short" else ZONE_TITLE[zone].lower())
    return label


def segment_slug(seg: Segment) -> str:
    if seg.t == "letter":
        return f"b-{suffix_slug(seg.n)}{suffix_slug(seg.s)}"  # подбуква „гг“: b-gg
    if seg.t == "annex" and seg.n == 0:
        return "pril"  # the sole annex, "Приложение" without a number
    if seg.t in _LETTERED_HEADINGS and seg.n == 0 and seg.s:
        return f"{_SLUG_KW[seg.t]}-{suffix_slug(seg.s)}"  # раздел „Б“: razdel-b
    if seg.sup and not seg.s:
        return f"{_SLUG_KW[seg.t]}-{seg.n}_{seg.sup}"  # чл. 143¹¹ (no letter): chl-143_11
    return f"{_SLUG_KW[seg.t]}-{seg.n}{suffix_slug(seg.s)}{seg.sup or ''}"


def path_slug(path: Sequence[Segment]) -> str:
    """Path → URL slug. A zone becomes a prefix token before its § segment."""
    parts: list[str] = []
    for seg in path:
        if seg.t == "sec" and seg.zone:
            parts.append(seg.zone)
        parts.append(segment_slug(seg))
    return "/".join(parts)


_SLUG_TOKEN_RE = re.compile(r"^([a-z]+)-(\d+)?([a-z]*)(\d*)$")
_SLUG_BARE_SUP_RE = re.compile(r"^([a-z]+)-(\d+)_(\d+)$")


def parse_slug(slug: str) -> Path:
    """Inverse of :func:`path_slug`. '' → () (whole act)."""
    if slug == "":
        return ()
    out: list[Segment] = []
    zone: Zone | None = None
    for token in slug.split("/"):
        if token in ZONES:
            zone = token
            continue
        if token == "pril":
            out.append(Segment(t="annex", n=0))
            continue
        b = _SLUG_BARE_SUP_RE.match(token)
        if b and b.group(1) in _KW_SLUG and _KW_SLUG[b.group(1)] not in ("letter", "sec"):
            out.append(Segment(t=_KW_SLUG[b.group(1)], n=int(b.group(2)), sup=int(b.group(3))))
            continue
        m = _SLUG_TOKEN_RE.match(token)
        if not m or m.group(1) not in _KW_SLUG:
            raise ValueError(f"bad slug token {token!r} in {slug!r}")
        t = _KW_SLUG[m.group(1)]
        if t == "letter":
            if m.group(2) is not None or m.group(4):
                raise ValueError(f"bad letter token {token!r}")
            n, s = _letter_slug(m.group(3))
            out.append(Segment(t="letter", n=n, s=s))
            continue
        if m.group(2) is None and t in _LETTERED_HEADINGS and m.group(3) and not m.group(4):
            out.append(Segment(t=t, n=0, s=parse_suffix_slug(m.group(3))))  # razdel-b
            continue
        if m.group(2) is None:
            raise ValueError(f"missing number in {token!r}")
        n, s = int(m.group(2)), parse_suffix_slug(m.group(3))
        sup = int(m.group(4)) if m.group(4) and s else 0
        if m.group(4) and not s:
            raise ValueError(f"superscript without a suffix in {token!r}")
        if t == "sec":
            out.append(Segment(t="sec", n=n, s=s, sup=sup, zone=zone))
            zone = None
        else:
            out.append(Segment(t=t, n=n, s=s, sup=sup))
    if zone is not None:
        raise ValueError(f"dangling zone token in {slug!r}")
    return tuple(out)


def _letter_slug(fragment: str) -> tuple[int, int]:
    """'v' → (3, 0); 'gg' → (4, 4), a подбуква; 'shsh' → (25, 25)."""
    try:
        return parse_suffix_slug(fragment), 0
    except ValueError:
        pass
    splits = []
    for k in range(1, len(fragment)):
        try:
            splits.append((parse_suffix_slug(fragment[:k]), parse_suffix_slug(fragment[k:])))
        except ValueError:
            continue
    if len(splits) != 1:
        raise ValueError(f"not a letter slug: {fragment!r}")
    return splits[0]


# --------------------------------------------------------------------------- citations


@dataclass(frozen=True)
class Target:
    """A single path, or an inclusive range ``start``–``end`` of sibling units."""

    start: Path
    end: Path | None = None

    @property
    def is_range(self) -> bool:
        return self.end is not None

    def expand(self) -> list[Path]:
        """Expand a numeric range without suffixes (чл. 5–8 → 5, 6, 7, 8).

        Lettered units inside a range (чл. 6а) cannot be known without the target
        act's structure; resolve those against the act instead.
        """
        if self.end is None:
            return [self.start]
        a, b = self.start[-1], self.end[-1]
        prefix = self.start[:-1]
        if (
            is_subletter(a) and is_subletter(b) and a.n == a.s and b.n == b.s and a.n <= b.n
            and prefix == self.end[:-1]
        ):  # fmt: skip
            # подбукви „аа“ – „гг“: doubled letters, none with й, ъ or ь
            ks = [k for k in range(a.n, b.n + 1) if k not in _NO_POINT_LETTERS or k in (a.n, b.n)]
            return [(*prefix, Segment(t="letter", n=k, s=k)) for k in ks]
        if a.t != b.t or a.s or b.s or a.n > b.n or self.start[:-1] != self.end[:-1]:
            return [self.start, self.end]
        ks = [
            k
            for k in range(a.n, b.n + 1)
            # букви „д“ – „н“: points are lettered without й, ъ and ь
            if a.t != "letter" or k not in _NO_POINT_LETTERS or k in (a.n, b.n)
        ]
        return [(*prefix, Segment(t=a.t, n=k, zone=a.zone)) for k in ks]


#: й, ъ, ь (alphabet indices): never a point letter ("и) … к)").
_NO_POINT_LETTERS = frozenset({10, 27, 28})


@dataclass(frozen=True)
class CitationMatch:
    targets: tuple[Target, ...]
    start: int
    end: int
    zone: Zone | None


#: A citation level: a segment type, or "subletter" after the keyword "подбуква".
Level = str
_LEVEL_RANK: dict[Level, int] = {**dict(RANK.items()), "subletter": SUBLETTER_RANK}

_KW_RE: list[tuple[Level, re.Pattern[str]]] = [
    ("subletter", re.compile(r"(?:подб\.|подбуква\b|подбукви\b)\s*", re.IGNORECASE)),
    ("art", re.compile(r"(?:чл\.|член(?:ове|а)?\b)\s*", re.IGNORECASE)),
    ("para", re.compile(r"(?:ал\.|алинея\b|алинеи\b)\s*", re.IGNORECASE)),
    ("item", re.compile(r"(?:т\.|точка\b|точки\b)\s*", re.IGNORECASE)),
    ("letter", re.compile(r"(?:б\.|буква\b|букви\b)\s*", re.IGNORECASE)),
    ("sec", re.compile(r"(?:§§?|параграф(?:и|а)?\b)\s*", re.IGNORECASE)),
]
#: "143я1" = 143я¹ (stacked suffix): a superscript after a letter suffix is written as plain
#: digits. A superscript straight after the number („чл. 143¹¹“, a ДВ typo that drops the
#: letter) keeps its superscript digits (sources/dv.py).
_SUP_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_NUM_RE = re.compile(r"(\d+)(?:([а-я])(\d+)?)?([⁰¹²³⁴⁵⁶⁷⁸⁹]+)?(?![а-яА-Я\d])")
# An unquoted letter followed by ". 3" is the keyword "т. 3", not a буква ("„а“ и т. 3");
# one followed by ". „" is the keyword "б." ("б. „а“, б. „гг“").
_LETTER_RE = re.compile(r"[„\"“]?([а-я])[“\"”]?(?![а-яА-Я])(?!\.\s*\d)(?!\.\s*„)")
#: A подбуква is a doubled letter, always quoted: "подбуква „гг“", "букви „аа“ и „бб“".
_SUBLETTER_RE = re.compile(r"[„\"“]([а-я])\1[“\"”]")
_BARE_LETTER_END_RE = re.compile(r"\s*(?:[,;.:)\]–—-]|$|(?:и|или)\s+[„\"]?[а-я][“\"]?(?![а-я]))")
_ENUM_SEP_RE = re.compile(
    r"\s*,\s*|\s+(?:и|или)\s+"
    # "по реда на чл. 149 149а и149б от Закона за публично предлагане …" (ЗПСК чл. 32, ал. 1, т.
    # 5), "по чл. 72, ал. 1, т. 1 4 и 5 от Данъчно-осигурителния процесуален кодекс" (ЗПСК ДР §
    # 11в): a comma left out, or a conjunction run into the number, inside a list that goes on
    r"|\s+(?:и|или)(?=\d)|\s(?=\d+[а-я]?\s*(?:,\s*|\s(?:и|или)\s*)\d)"
)
_RANGE_SEP_RE = re.compile(r"\s*[–—‒-]\s*")
_WS_RE = re.compile(r"\s+")
_ZONE_TAIL_RE = re.compile(r"\s+(?:от|на)\s+" + ZONE_PHRASE, re.IGNORECASE)


def _match_kw(text: str, pos: int) -> tuple[Level, int] | None:
    for t, rx in _KW_RE:
        m = rx.match(text, pos)
        if m:
            return t, m.end()
    return None


def _match_designator(t: Level, text: str, pos: int) -> tuple[Segment, int] | None:
    if t in ("letter", "subletter") and (ms := _SUBLETTER_RE.match(text, pos)) is not None:
        k = letter_index(ms.group(1))
        return Segment(t="letter", n=k, s=k), ms.end()
    if t == "subletter":
        return None
    if t == "letter":
        m = _LETTER_RE.match(text, pos)
        if not m:
            return None
        quoted = text[pos] in '„"“'
        if not quoted and text[m.end() : m.end() + 1] == ")":
            # "по смисъла на букви е) и ж) от т. 4" (ЗЗДН ДР § 1, т. 5): letters written as
            # the list prints them, their bracket closing each
            return Segment(t="letter", n=letter_index(m.group(1))), m.end() + 1
        if not quoted and m.group(1) in "иавсоуке" and not _BARE_LETTER_END_RE.match(text, m.end()):
            # "буква „е“, и предоставящата …": a bare "и" (or "а", "в", "с") followed by
            # a word is the conjunction or preposition, not a буква; "съгласно буква „в“ и е
            # разкрил …" (ЗППЦК чл. 100к, ал. 2, т. 1, б. „а“): "е" is the verb
            return None
        if not quoted and re.search(r"[“\"”],?\s*$", text[max(0, pos - 4) : pos]):
            # "с изключение на тези по буква „з“, и" (ЗДДС, § 1, т. 83, б. „а“ от ДР): after a
            # quoted letter, a bare "и" is the conjunction that joins the next буква; and a
            # bare letter is a word: "по т. 1, букви „а“ и „б“, е по-малък" (ЗЕСМФИ, ПЗР § 4)
            return None
        return Segment(t="letter", n=letter_index(m.group(1))), m.end()
    m = _NUM_RE.match(text, pos)
    if not m:
        return None
    s = letter_index(m.group(2)) if m.group(2) else 0
    sup = int(m.group(3)) if m.group(3) else 0
    if m.group(4):
        sup = int("".join(str(_SUP_DIGITS.index(c)) for c in m.group(4)))
    return Segment(t=t, n=int(m.group(1)), s=s, sup=sup), m.end()


#: The highest алинея or точка of an article a list can name (ЗДДС чл. 168 has 18 ал.;
#: no article has 40): a higher bare number in such a list is an article.
_MAX_SUBUNIT = 40
_THEN_PARA_RE = re.compile(r"\s*,?\s*(?:ал\.|алинея|алинеи)\s*\d")


def _is_article_in_list(
    level: Level,
    prefix: tuple[Segment, ...],
    d: tuple[Segment, int],
    text: str,
    prev: Segment | None = None,
) -> bool:
    """A bare number in a list of алинеи or точки that is an article: followed by an
    алинея of its own ("чл. 17, ал. 3 и 18, ал. 3"), or, after a high article, higher
    than it ("чл. 372, ал. 1, 373"; "чл. 116, ал. 1, точка 2, 123, 126")."""
    if level not in ("para", "item") or not prefix or prefix[0].t != "art":
        return False
    art = prefix[0].n
    if d[0].n < art or (d[0].n == art and d[0].s <= prefix[0].s):
        # "чл. 118, ал. 7, 8, ал. 9, т. 1" (ЗДДС, § 15б): ал. 8; but "чл. 100п, ал. 2 и 3,
        # 100т, ал. 1 – 5, 100ф" (ЗППЦК чл. 221, ал. 1, т. 2): a later lettered article
        return False
    if level == "para" and _THEN_PARA_RE.match(text, d[1]):
        return True
    if d[0].n == art and prefix[0].s and d[0].s > prefix[0].s and art >= 10:
        # "чл. 38г, ал. 1, 38д, 38е и 38ж" (ЗЕ чл. 207б, ал. 1): a later lettered article of
        # the same number; no алинея is numbered "38д"
        return True
    if (
        level == "item"
        and prev is not None
        and prev.t == "item"
        and prev.n >= _MAX_SUBUNIT - 10
        and 0 < d[0].n - prev.n <= 20
    ):
        # "по чл. 35, ал. 1, т. 39, 48 – 52" (ЗЗВВХВС чл. 36, ал. 3, ДВ бр. 13/2026): a list
        # of points already in the high thirties goes on with points, not with articles
        return False
    # no алинея or точка of an article runs past 40; articles do
    return art >= 30 and d[0].n > _MAX_SUBUNIT


_PERCENT_RE = re.compile(r"\s*(?:на\s+сто|%|процента)")


def parse_citation(text: str, pos: int = 0) -> CitationMatch | None:
    """Parse a citation starting exactly at ``text[pos]`` (a level keyword).

    Returns the targets and the end offset, or ``None`` if no designator follows.
    Deeper levels continue the last designator of the previous group ("чл. 5, 6 и
    7, ал. 2" → чл. 5, чл. 6, чл. 7 ал. 2), which is how Bulgarian drafting reads.
    """
    kw = _match_kw(text, pos)
    if kw is None:
        return None
    targets: list[Target] = []
    prefix: list[Segment] = []  # path of the most recent designator
    pending: Target | None = None
    end = pos
    level, cur = kw

    while True:
        d = _match_designator(level, text, cur)
        if d is None:
            break
        rank = seg_rank(d[0])
        if is_subletter(d[0]):
            above = [p for p in prefix if seg_rank(p) < rank]
            if above and not (above[-1].t == "letter" and not is_subletter(above[-1])):
                # "чл. 1, ал. 1, буква „гг“ на FATCA споразумението" (ДОПК чл. 142в, ал. 4):
                # a double letter that follows no буква is no подбуква of ours
                break
        # A new group at the same or a shallower level closes the pending path.
        if pending is not None and prefix and seg_rank(prefix[-1]) >= rank:
            targets.append(pending)
            pending = None
        while prefix and seg_rank(prefix[-1]) >= rank:
            prefix.pop()
        seg, cur = d
        group_prefix = tuple(prefix)
        last: Target = Target((*group_prefix, seg))
        end = cur
        # Designators of the same level: enumerations and ranges.
        while True:
            m_range = _RANGE_SEP_RE.match(text, cur)
            if m_range:
                d2 = _match_designator(level, text, m_range.end())
                if d2 is not None and is_subletter(d2[0]) != is_subletter(seg):
                    d2 = None  # „а“ – „вв“: no range
                if d2 is not None and last.end is None:
                    last = Target(last.start, (*group_prefix, d2[0]))
                    cur = end = d2[1]
                    continue
            m_enum = _ENUM_SEP_RE.match(text, cur)
            if m_enum:
                d2 = _match_designator(level, text, m_enum.end())
                if d2 is not None and is_subletter(d2[0]) != is_subletter(seg):
                    d2 = None
                if d2 is not None and _PERCENT_RE.match(text, d2[1]):
                    d2 = None  # "т. 1, 2 и 3, 50 на сто": a share, not a точка
                if d2 is not None:
                    targets.append(last)
                    was = last.end if last.end is not None else last.start
                    if _is_article_in_list(level, group_prefix, d2, text, was[-1]):
                        # "чл. 17, ал. 3 и 18, ал. 3"; "чл. 372, ал. 1, 373, 374" (НК):
                        # the list goes back to articles
                        level, group_prefix = "art", ()
                        seg2 = Segment(t="art", n=d2[0].n, s=d2[0].s)
                        last = Target((seg2,))
                    else:
                        last = Target((*group_prefix, d2[0]))
                    cur = end = d2[1]
                    continue
            break
        pending = last
        prefix = list(last.end if last.end is not None else last.start)
        # Next group: ", ал. 2" (deeper), " и чл. 6" (new branch), " – чл. 8" (range).
        m_sep = _ENUM_SEP_RE.match(text, cur) or _RANGE_SEP_RE.match(text, cur)
        if not m_sep:
            # "в ал. 2 т. 21 се отменя" (ДВ бр. 48/2023, § 32): a deeper designator
            # without its comma still continues the path
            m_ws = _WS_RE.match(text, cur)
            deeper = _match_kw(text, m_ws.end()) if m_ws else None
            if deeper is None or _LEVEL_RANK[deeper[0]] <= seg_rank(last.start[-1]):
                break
            level, cur = deeper
            continue
        nxt = _match_kw(text, m_sep.end())
        if nxt is None:
            break
        if (
            pending.end is not None
            and re.fullmatch(r"\s+(?:и|или)\s+", m_sep.group(0))
            and _LEVEL_RANK[nxt[0]] > seg_rank(pending.end[-1])
        ):
            # "при спазване изискванията на т. 1 – 3 и буква „б“" (ЗДКИСДПКИ чл. 233, ал. 14,
            # т. 4, буква „а“): a deeper unit after a range is no part of its last member
            break
        is_range = _RANGE_SEP_RE.fullmatch(m_sep.group(0)) is not None
        if is_range and nxt[0] == level and pending.end is None:
            d2 = _match_designator(level, text, nxt[1])
            if d2 is None:
                break
            pending = Target(pending.start, (*group_prefix, d2[0]))
            prefix = list(pending.end or ())
            cur = end = d2[1]
            m_sep = _ENUM_SEP_RE.match(text, cur)
            nxt = _match_kw(text, m_sep.end()) if m_sep else None
            if nxt is None:
                break
        level, cur = nxt

    if pending is not None:
        targets.append(pending)
    if not targets:
        return None

    zone: Zone | None = None
    if all(t.start[0].t == "item" for t in targets):
        # "т. 146 от § 1 от допълнителните разпоредби" (ЗКПО чл. 260я14): the § follows
        if (ms := _OF_SEC_RE.match(text, end)) is not None:
            sec = Segment(
                t="sec", n=int(ms.group(1)), s=letter_index(ms.group(2)) if ms.group(2) else 0
            )
            targets = [_under(t, sec) for t in targets]
            end = ms.end()
        # "по т. 144 от допълнителните разпоредби" (ЗКПО чл. 260ш, ал. 3): a point of the
        # definitions, § 1 of the ДР
        elif (mz := _ZONE_TAIL_RE.match(text, end)) and zone_from_match(mz) == "dr":
            targets = [_under(t, Segment(t="sec", n=1)) for t in targets]
    if any(seg.t == "sec" for t in targets for seg in t.start):
        mz = _ZONE_TAIL_RE.match(text, end)
        if mz:
            zone = zone_from_match(mz)
            end = mz.end()
            targets = [_with_zone(t, zone) for t in targets]
    return CitationMatch(tuple(targets), pos, end, zone)


#: "т. 43в, буква „б“ от § 1 на допълнителните разпоредби" (ЗООС ПЗР § 19): „на“ as well
_OF_SEC_RE = re.compile(
    r"\s+от\s+§\s*(\d+)([а-я]?)\b(?=\s+(?:от|на)\s+" + ZONE_PHRASE + ")", re.IGNORECASE
)


def _under(t: Target, sec: Segment) -> Target:
    return Target((sec, *t.start), (sec, *t.end) if t.end is not None else None)


def _with_zone(t: Target, zone: Zone) -> Target:
    def z(p: Path) -> Path:
        return tuple(s.model_copy(update={"zone": zone}) if s.t == "sec" else s for s in p)

    return Target(z(t.start), z(t.end) if t.end is not None else None)


def format_targets(targets: Iterable[Target]) -> str:
    """Targets → citation text that :func:`parse_citation` reads back identically.

    Consecutive siblings share one keyword ("ал. 1, 2 и 3", "чл. 5–8");
    different parents are joined as full branches with " и ".
    """
    items = list(targets)
    if not items:
        return ""
    zone = next((z for t in items if (z := _path_zone(t.start))), None)
    groups: list[list[Target]] = []
    for t in items:
        parent, last_t = t.start[:-1], t.start[-1].t
        if groups:
            g0 = groups[-1][0]
            if g0.start[:-1] == parent and g0.start[-1].t == last_t:
                groups[-1].append(t)
                continue
        groups.append([t])

    def desig(seg: Segment) -> str:
        if seg.t == "letter":
            return f"„{letter_text(seg)}“"
        return f"{seg.n}{suffix_text(seg.s)}"

    def one(t: Target, first: bool) -> str:
        head = ", ".join(format_segment(s) for s in t.start) if first else desig(t.start[-1])
        if t.end is not None:
            head += "–" + desig(t.end[-1])
        return head

    chunks: list[str] = []
    for g in groups:
        parts = [one(t, i == 0) for i, t in enumerate(g)]
        chunks.append(parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " и " + parts[-1])
    text = " и ".join(chunks)
    if zone:
        text += " от " + ZONE_SHORT[zone]
    return text


# --------------------------------------------------------------------------- headings

_HEADING_RE = re.compile(r"^(част|дял|глава|раздел)\s+(.*)$", re.IGNORECASE | re.DOTALL)
#: "Глава седемнадесета „а“ПРЕДОСТАВЯНЕ …" (ДВ бр. 70/2016, ППЗДДС): a title in capitals may
#: follow the suffix without a space; a lower-case letter may not
_QUOTED_SUFFIX_RE = re.compile(r"^[„\"“]([а-я])[“\"”](?-i:(?![а-я]))\s*", re.IGNORECASE)
_DIGITS_RE = re.compile(r"^(\d+)([а-я])?(?![а-яА-Я\d])\s*", re.IGNORECASE)
#: "раздел Xa" (ДВ бр. 62/2024, § 25): a Latin "a" after a Latin numeral is the letter а
_ROMAN_RE = re.compile(r"^([IVXLCDMІХ]+)([а-яa])?(?![a-zA-Zа-яА-Я\d])\s*")


_UNSPACED_ORDINALS = {k.replace(" ", ""): k for k in _WORD_TO_INT}


def unspaced_ordinal(run: str) -> str | None:
    """An ordinal written without its word breaks ("двадесетипърва") → its words."""
    return _UNSPACED_ORDINALS.get(run)


_SPACED_RE = re.compile(r"^(?:[А-Яа-я] ){3,}[А-Яа-я](?=\s|$)")


def _unspace_heading(text: str) -> str:
    """'Г л а в а д в а д е с е т и с е д м а „а“' (ДВ бр. 105/2006, § 15: letter-spaced
    for print) → 'Глава двадесет и седма „а“'. The word breaks are lost; the ordinal is
    recovered from its vocabulary."""
    m = _SPACED_RE.match(text)
    if not m:
        return text
    run = m.group(0).replace(" ", "")
    kind = next((k for k in ("глава", "раздел", "дял", "част") if run.lower().startswith(k)), None)
    if kind is None:
        return text
    tail = run[len(kind) :].lower()
    phrase = _UNSPACED_ORDINALS.get(tail)
    if tail and phrase is None:
        return text
    return f"{run[: len(kind)]} {phrase or ''} {text[m.end() :].strip()}".replace("  ", " ").strip()


def parse_heading(text: str) -> tuple[Segment, str] | None:
    """'Глава тридесет и трета „б“ ПРОИЗВОДСТВО…' → (chapter 33/2, 'ПРОИЗВОДСТВО…').

    Accepts ordinal words, Arabic digits and Roman numerals for every heading kind.
    """
    m = _HEADING_RE.match(_unspace_heading(text.strip()))
    if not m:
        return None
    kind = {"част": "part", "дял": "division", "глава": "chapter", "раздел": "section"}[
        m.group(1).lower()
    ]
    rest = m.group(2)
    n: int | None = None
    s = 0
    if mr := _ROMAN_RE.match(rest):
        try:
            n = from_roman(mr.group(1))
            s = letter_index(mr.group(2).lower().replace("a", "а")) if mr.group(2) else 0
            rest = rest[mr.end() :]
            if not s and (ml := re.fullmatch(r"([а-яa])", rest.strip())) is not None:
                # "Раздел IV a" on a line of its own, its title below (ДВ бр. 24/2010, § 41
                # on ППЗАДС: „… се създават раздели ІVа, ІVб и ІVв“): the letter set apart
                s, rest = letter_index(ml[1].replace("a", "а")), ""
        except ValueError:
            n = None
    if n is None and (md := _DIGITS_RE.match(rest)):
        n, rest = int(md.group(1)), rest[md.end() :]
        s = letter_index(md.group(2).lower()) if md.group(2) else 0
    if n is None and kind in _LETTERED_HEADINGS and (mq := _QUOTED_SUFFIX_RE.match(rest)):
        # "В раздел „Б“ се създава буква „ц“" (ДВ бр. 88/2023, § 30, т. 1): a раздел of an
        # annex designated by its letter alone
        seg = Segment(t=kind, n=0, s=letter_index(mq.group(1).lower()))
        return seg, rest[mq.end() :].strip()
    if n is None:
        words = rest.split(" ")
        parsed = parse_ordinal_prefix(words)
        if parsed is None:
            return None
        n, k = parsed
        rest = " ".join(words[k:])
    if s == 0 and (mq := _QUOTED_SUFFIX_RE.match(rest)):
        s = letter_index(mq.group(1).lower())
        rest = rest[mq.end() :]
    return Segment(t=kind, n=n, s=s), rest.strip()


# --------------------------------------------------------------------------- annexes

#: "Приложение № 1", "приложение № 5а", "Приложението" (the sole annex): the designation of
#: an annex, without what it is attached to ("към чл. 3, ал. 1").
ANNEX_RE = re.compile(r"[Пп]риложение(?:то)?(?:\s*№\s*(?P<n>\d+)(?P<s>[а-я])?)?(?![а-яА-Я\d])")


def annex_segment(m: re.Match[str]) -> Segment:
    """The annex segment of a match of :data:`ANNEX_RE`: n = 0 for an unnumbered one."""
    n, s = m.group("n"), m.group("s")
    return Segment(t="annex", n=int(n) if n else 0, s=letter_index(s) if s else 0)


# --------------------------------------------------------------------------- labels


def parse_path(label: str) -> Path:
    """Parse one complete label (no enumerations or ranges) into a path.

    Accepts the output of :func:`format_path`, long zone names, and heading chains
    ("глава трета, раздел II"). Raises ValueError otherwise.
    """
    text = " ".join(label.split())
    if text == "":
        return ()
    heads: list[Segment] = []
    parts = text.split(", ")
    if parts and (ma := ANNEX_RE.fullmatch(parts[0])) is not None:
        heads.append(annex_segment(ma))
        parts.pop(0)
    while parts and (h := parse_heading(parts[0])) is not None:
        seg, rest = h
        if rest:
            raise ValueError(f"unexpected text after heading in {label!r}")
        heads.append(seg)
        parts.pop(0)
    if not parts:
        return tuple(heads)
    text = ", ".join(parts)
    cm = parse_citation(text)
    if cm is None or cm.end != len(text):
        raise ValueError(f"not a path label: {label!r}")
    if len(cm.targets) != 1 or cm.targets[0].is_range:
        raise ValueError(f"label is a multi-target citation: {label!r}")
    return (*heads, *cm.targets[0].start)


__all__ = [
    "ANNEX_RE",
    "RANK",
    "SUBLETTER_RANK",
    "ZONES",
    "ZONE_PHRASE",
    "ZONE_SHORT",
    "ZONE_TITLE",
    "CitationMatch",
    "Target",
    "annex_segment",
    "format_path",
    "format_segment",
    "format_targets",
    "in_annex",
    "is_subletter",
    "letter_text",
    "parse_citation",
    "parse_heading",
    "parse_path",
    "parse_slug",
    "parse_zone",
    "path_slug",
    "seg_rank",
    "segment_slug",
    "zone_from_match",
]
