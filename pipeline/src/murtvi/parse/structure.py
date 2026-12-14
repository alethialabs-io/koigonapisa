# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Structural parser: normalized ДВ lines → acts → units with Segment paths.

One ДВ material can hold several acts (an МС постановление followed by the
наредба it adopts) and is preceded by a promulgation decree (УКАЗ). The parser
recognizes:

* act titles ("ЗАКОН" / "НАРЕДБА" / "ПОСТАНОВЛЕНИЕ № …" + "за …" line) and the
  "(обн., ДВ, бр. …)" note of an amending act;
* headings Част / Дял / Глава / Раздел with ordinal words, Roman or Arabic
  numerals and letter suffixes ("Глава тридесет и трета „б“");
* "Чл. N[а]." articles (with an optional preceding article heading line),
  "(N)" алинеи, "N." точки, "а)" букви, "аа)" подбукви (under their буква);
* supplementary zones (ДР / ПР / ЗР / ПЗР / ПДР headings) with "§ N[а]." units;
* quoted blocks („…“ spanning lines after a line that ends with ":"), which in
  an amending act are the *new text* and must not become units of the ЗИД;
* the closing formula ("Законът е приет …", signatures) and annexes
  ("Приложение № N …"), which are kept aside, not parsed into units.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from murtvi.legal.alphabet import letter_index
from murtvi.legal.paths import RANK, format_path, parse_heading, parse_zone, path_slug
from murtvi.model import (
    ActKind,
    Cause,
    DvIssue,
    Interval,
    Path,
    Segment,
    Unit,
    Version,
    Zone,
)


@dataclass
class ParsedUnit:
    path: Path
    heading: str | None = None
    text_lines: list[str] = field(default_factory=list)
    #: Quoted block lines that follow this unit (new text in an amending act).
    quoted: list[str] = field(default_factory=list)
    parent: str | None = None
    line: int = 0  # index of the first line in Material.lines

    @property
    def slug(self) -> str:
        return path_slug(self.path)

    @property
    def label(self) -> str:
        return format_path(self.path)

    @property
    def text(self) -> str:
        return "\n".join(self.text_lines)

    @property
    def is_heading(self) -> bool:
        return bool(self.path) and RANK[self.path[-1].t] < 0


@dataclass
class Annex:
    title: str
    lines: list[str] = field(default_factory=list)


@dataclass
class ParsedAct:
    type_word: str
    title: str
    kind: ActKind
    amending: bool = False
    #: Genitive name of the amended act, e.g. "Гражданския процесуален кодекс".
    amends: str | None = None
    #: "(обн., ДВ, бр. 59 от 2007 г.; изм., …)" history note of the amended act.
    history_note: str | None = None
    decree: list[str] = field(default_factory=list)
    preamble: list[str] = field(default_factory=list)
    units: list[ParsedUnit] = field(default_factory=list)
    closing: list[str] = field(default_factory=list)
    annexes: list[Annex] = field(default_factory=list)

    def unit(self, slug: str) -> ParsedUnit:
        for u in self.units:
            if u.slug == slug:
                return u
        raise KeyError(slug)


# --------------------------------------------------------------------------- patterns

_TYPE_WORDS = {
    "ЗАКОН": "zakon",
    "КОДЕКС": "kodeks",
    "КОНСТИТУЦИЯ": "konstitutsiya",
    "НАРЕДБА": "naredba",
    "ПРАВИЛНИК": "pravilnik",
    "ПОСТАНОВЛЕНИЕ": "postanovlenie",
    "ПРАВИЛА": "other",
    "ИНСТРУКЦИЯ": "other",
    "ТАРИФА": "other",
    "УСТАВ": "other",
    "РЕШЕНИЕ": "other",
}
#: Codes are titled by adjectives before the type word: "АДМИНИСТРАТИВНОПРОЦЕСУАЛЕН КОДЕКС",
#: "ГРАЖДАНСКИ ПРОЦЕСУАЛЕН КОДЕКС".
_TITLE_RE = re.compile(
    r"^(?:(?P<pre>(?:[А-Я][А-Я-]+\s+){1,3})(?=КОДЕКС$))?"
    r"(?P<w>" + "|".join(_TYPE_WORDS) + r"|УКАЗ)(?P<rest>(?:\s+№.*)?)$"
)
_TITLE_CONT_RE = re.compile(r"^(за|на|относно)\s")
_HISTORY_RE = re.compile(r"^\((обн\.|обнародван)")
_AMENDING_RE = re.compile(
    r"^(?:Закон|Наредба|Правилник|Кодекс|Постановление)\s+за\s+"
    r"(?:изменение|допълнение|изменение\s+и\s+допълнение|отмяна)"
    r"(?:\s+и\s+(?:допълнение|отмяна))?\s+(?:на|в)\s+(?P<target>.+)$"
)

#: "Чл. 143я1." (stacked suffix, plain digits) or "Чл. 166¹." (a superscript on bare digits)
_ART_RE = re.compile(
    r"^(?:Чл\.|Член)\s*(\d+)(?:\s?([а-я]))?((?<=[а-я])\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?"
    r"(?:\.\s*|\s+(?=\(1\)))(.*)$"
)
_ART_SOLE_RE = re.compile(r"^Член\s+единствен\.\s*(.*)$")
#: "Параграф единствен. …" (ЗЗД, заключителна разпоредба of ДВ бр. 50/2008): § 1 of its zone
_SEC_SOLE_RE = re.compile(r"^Параграф\s+единствен\.\s*(.*)$")
_SEC_RE = re.compile(r"^§\s*(\d+)([а-я])?((?<=[а-я])\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.\s*(.*)$")
_PARA_RE = re.compile(r"^\((\d+)([а-я])?\)\s*(.*)$")
# The space after "1." / "а)" is sometimes missing in ДВ HTML ("1.пълнотата …").
_ITEM_RE = re.compile(r"^(\d+)([а-я])?\.(?!\d)\s*(\S.*)$")
_LETTER_RE = re.compile(r"^([а-я])\)\s*(\S.*)$")
#: A подбуква of a буква: "аа) за Федерална република Германия: …" (ЗДДС, § 1, т. 2 ДР)
SUBLETTER_RE = re.compile(r"^([а-я])\1\)\s*(\S.*)$")
# "a) непреодолима сила;" with a Latin "a" (ДВ бр. 106/2023, § 5, чл. 80, ал. 2, т. 1 and 3)
_LATIN_LOOKALIKE = str.maketrans("aeopcxyk", "аеорсхук")


def cyrillic_letter(line: str) -> str:
    """The line with a Latin look-alike letter designator ("a)") spelled in Cyrillic."""
    if len(line) > 2 and line[1] == ")" and line[0] in "aeopcxyk":
        return line[0].translate(_LATIN_LOOKALIKE) + line[1:]
    return line


_CLOSING_RE = re.compile(
    r"^(?:(?:Законът|Кодексът|Наредбата|Правилникът|Постановлението|Правилата)\s+(?:е|са)\s+"
    r"(?:приет|приета|прието|приети)\b|Председател на Народното събрание|Министър-председател\s*:)"
)
_ANNEX_RE = re.compile(r"^Приложение(?:\s*№\s*\d+[а-я]?)?(?:\s+(?:към|по)\s.*)?$")


def _suffix(ch: str | None) -> int:
    return letter_index(ch) if ch else 0


_FROM_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _sup(digits: str | None) -> int:
    """Stacked-suffix digits (чл. 143я1) or a superscript on bare digits (чл. 166¹)."""
    return int(digits.translate(_FROM_SUP)) if digits else 0


def _is_unit_start(line: str) -> bool:
    return bool(
        _ART_RE.match(line)
        or _ART_SOLE_RE.match(line)
        or _SEC_SOLE_RE.match(line)
        or _SEC_RE.match(line)
        or _PARA_RE.match(line)
        or _ITEM_RE.match(line)
        or _LETTER_RE.match(cyrillic_letter(line))
        or SUBLETTER_RE.match(line)
        or parse_heading(line)
        or _NAMED_PART_RE.match(line)
        or parse_zone(line)
    )


#: The heading of a subsection, with its title on the same line
_SUBSECTION_RE = re.compile(r"^Подраздел\s+[IVXLCІ]+[а-я]?(?:\.|\s|$)")

#: A part named by a word, not numbered: "ОБЩА ЧАСТ", "Особена част" (НК)
_NAMED_PART_RE = re.compile(r"^\s*(Обща|Особена)\s+част\s*$", re.IGNORECASE)


def _quote_balance(line: str) -> int:
    return line.count("„") - line.count("“")


# A numbered amending instruction ("2. В чл. 127 се създават ал. 3 и 4:"). Inside a quoted
# block this can only mean the source dropped a closing quote (ДВ бр. 65/2023 does), so the
# block ends here rather than swallowing the rest of the act.
_INSTRUCTION_RE = re.compile(
    r"^(?:§\s*\d+[а-я]?\.|\d+[а-я]?\.|[а-я]{1,2}\))\s+"
    r"(?:[Вв]\s.*\sсе\s(?:правят|създава|създават|изменя|изменят|заменя|заменят|отменя"
    r"|отменят|заличава|заличават|добавя|добавят|поставя)\b"
    r"|(?:[Сс]ъздава|[Сс]ъздават)\sсе\s|(?:[Чч]лен|[Аа]линея|[Тт]очка)\s\S+\sсе\s(?:изменя|отменя)"
    # "з) досегашната т. 6 става т. 8 и се изменя така:" after an unclosed quote (бр. 102/2019)
    r"|[Дд]осегашн\w+\s+(?:чл\.|ал\.|т\.|б\.|буква|алинея|точка)\s*\S+(?:\s+и\s+\S+)?\s+стават?\s)"
)


# --------------------------------------------------------------------------- parser


def bare_title(title: str) -> str:
    """ "Раздел ІІа „Конкурс за повишаване …“" (ДВ бр. 1/2011, § 59): a heading's title set
    in quotes of its own is not quoted."""
    if title.startswith("„") and title.count("„") == 1:
        return title[1:].removesuffix("“").strip()
    return title


class _ActBuilder:
    def __init__(self, act: ParsedAct) -> None:
        self.act = act
        self.zone: Zone | None = None
        self.heads: dict[str, ParsedUnit] = {}  # part/division/chapter/section
        self.top: ParsedUnit | None = None  # art or sec
        self.para: ParsedUnit | None = None
        self.item: ParsedUnit | None = None
        self.letter: ParsedUnit | None = None
        self.subletter: ParsedUnit | None = None
        self.pending_heading: str | None = None
        self.named: set[str] = set()  # parts named by a word ("Обща част"), not numbered

    # -- helpers -------------------------------------------------------------------

    def deepest(self) -> ParsedUnit | None:
        return self.subletter or self.letter or self.item or self.para or self.top

    def heading_parent(self) -> ParsedUnit | None:
        for k in ("section", "chapter", "division", "part"):
            if k in self.heads:
                return self.heads[k]
        return None

    def add(self, path: Path, text: str, parent: ParsedUnit | None, line: int) -> ParsedUnit:
        u = ParsedUnit(
            path=path,
            text_lines=[text] if text else [],
            parent=parent.slug if parent else None,
            line=line,
        )
        self.act.units.append(u)
        return u

    # -- handlers ------------------------------------------------------------------

    def heading(self, seg: Segment, title: str, line: int) -> None:
        t = seg.t
        if t == "part":
            self.heads = {}
            path: Path = (seg,)
        elif t == "division":
            self.heads = {k: v for k, v in self.heads.items() if k == "part"}
            path = (*(self.heads["part"].path if "part" in self.heads else ()), seg)
        elif t == "chapter":
            self.heads = {k: v for k, v in self.heads.items() if k in ("part", "division")}
            part = self.heads.get("part")
            # НК: "Обща част" and "Особена част" each number their chapters from "Глава
            # първа"; a chapter is a chapter of its part
            path = (*part.path, seg) if part is not None and part.slug in self.named else (seg,)
        else:  # section restarts per chapter
            self.heads = {k: v for k, v in self.heads.items() if k != "section"}
            path = (*(self.heads["chapter"].path if "chapter" in self.heads else ()), seg)
        parent = self.heading_parent()
        u = self.add(path, "", parent, line)
        u.heading = bare_title(title) or None
        self.heads[t] = u
        self.zone = None
        self.top = self.para = self.item = self.letter = self.subletter = None

    def top_unit(self, seg: Segment, rest: str, line: int) -> None:
        parent = None if seg.t == "sec" else self.heading_parent()
        u = self.add((seg,), "", parent, line)
        if self.pending_heading and seg.t == "art":
            u.heading = self.pending_heading
        self.pending_heading = None
        self.top, self.para, self.item, self.letter, self.subletter = u, None, None, None, None
        m = _PARA_RE.match(rest)
        if m:
            self.para_unit(m, line)
        elif rest:
            u.text_lines.append(rest)

    def para_unit(self, m: re.Match[str], line: int) -> None:
        assert self.top is not None
        seg = Segment(t="para", n=int(m.group(1)), s=_suffix(m.group(2)))
        self.para = self.add((*self.top.path, seg), m.group(3), self.top, line)
        self.item = self.letter = self.subletter = None

    def item_unit(self, m: re.Match[str], line: int) -> None:
        parent = self.para or self.top
        assert parent is not None
        seg = Segment(t="item", n=int(m.group(1)), s=_suffix(m.group(2)))
        self.item = self.add((*parent.path, seg), m.group(3), parent, line)
        self.letter = self.subletter = None

    def letter_unit(self, m: re.Match[str], line: int) -> None:
        parent = self.item or self.para or self.top
        assert parent is not None
        seg = Segment(t="letter", n=letter_index(m.group(1)))
        self.letter = self.add((*parent.path, seg), m.group(2), parent, line)
        self.subletter = None

    def subletter_unit(self, m: re.Match[str], line: int) -> None:
        """ "аа) …" under the буква before it; the буква keeps its lead-in text."""
        assert self.letter is not None
        k = letter_index(m.group(1))
        seg = Segment(t="letter", n=k, s=k)
        self.subletter = self.add((*self.letter.path, seg), m.group(2), self.letter, line)


def _act_from_title(word: str, rest: str, cont: str | None, pre: str = "") -> ParsedAct:
    head = (pre + word).capitalize() + rest
    title = f"{head} {cont}" if cont else head
    kind: ActKind = _TYPE_WORDS.get(word, "other")  # type: ignore[assignment]
    act = ParsedAct(type_word=word, title=title, kind=kind)
    m = _AMENDING_RE.match(title)
    if m:
        act.amending = True
        act.amends = m.group("target").strip()
        if kind in ("zakon", "kodeks"):
            act.kind = "zid"
    return act


def parse_structure(lines: list[str]) -> list[ParsedAct]:
    """Split a material's lines into acts and units."""
    acts: list[ParsedAct] = []
    decree: list[str] = []
    b: _ActBuilder | None = None
    mode = "pre"  # pre | body | closing | annex
    quote_depth = 0
    quote_owner: ParsedUnit | None = None
    last_line_open = False  # previous body line ended with ":"
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        mt = _TITLE_RE.match(line)
        if mt and quote_depth <= 0:
            word, rest = mt.group("w"), mt.group("rest")
            cont = None
            if i + 1 < n and _TITLE_CONT_RE.match(lines[i + 1]):
                cont = lines[i + 1]
                i += 1
            if word == "УКАЗ":
                decree = [f"Указ{rest}"]
                b, mode = None, "decree"
                i += 1
                continue
            act = _act_from_title(word, rest, cont, mt.group("pre") or "")
            act.decree, decree = decree, []
            acts.append(act)
            b, mode = _ActBuilder(act), "pre"
            quote_depth, quote_owner, last_line_open = 0, None, False
            i += 1
            continue
        if b is None:
            if mode == "decree":
                decree.append(line)
            i += 1
            continue
        act = b.act

        # Quoted block continuation (new text inside an amending act). An unbalanced
        # quote must not swallow the closing formula of the act.
        if quote_depth > 0 and (_CLOSING_RE.match(line) or _INSTRUCTION_RE.match(line)):
            quote_depth, quote_owner = 0, None
        if quote_depth > 0:
            if quote_owner is not None:
                quote_owner.quoted.append(line)
            quote_depth += _quote_balance(line)
            i += 1
            continue

        if mode in ("closing", "annex"):
            if _ANNEX_RE.match(line):
                act.annexes.append(Annex(title=line))
                mode = "annex"
            elif mode == "annex" and act.annexes:
                act.annexes[-1].lines.append(line)
            else:
                act.closing.append(line)
            i += 1
            continue

        if _CLOSING_RE.match(line):
            mode = "closing"
            act.closing.append(line)
            i += 1
            continue
        if _ANNEX_RE.match(line):
            mode = "annex"
            act.annexes.append(Annex(title=line))
            i += 1
            continue

        if line.startswith("„") and last_line_open:
            quote_owner = b.deepest()
            if quote_owner is not None:
                quote_owner.quoted.append(line)
            quote_depth = _quote_balance(line)
            last_line_open = line.endswith(":")
            i += 1
            continue

        if mode == "pre" and _HISTORY_RE.match(line) and not act.units:
            act.history_note = line
            i += 1
            continue

        zone = parse_zone(line)
        if zone is not None:
            b.zone = zone
            b.top = b.para = b.item = b.letter = b.subletter = None
            mode = "body"
            last_line_open = False
            i += 1
            continue

        if (mp := _NAMED_PART_RE.match(line)) is not None:
            # "ОБЩА ЧАСТ" / "ОСОБЕНА ЧАСТ" (Наказателен кодекс, ДВ бр. 26/1968)
            seg = Segment(t="part", n=1 if mp.group(1).lower() == "обща" else 2)
            b.heading(seg, line.strip().capitalize(), i)
            b.named.add(path_slug((seg,)))
            mode = "body"
            last_line_open = False
            i += 1
            continue

        if _SUBSECTION_RE.match(line):
            # "Подраздел I Общо събрание на акционерите" (ТЗ), "Подраздел I. Общи положения"
            # (ДОПК): a subsection is not a unit of the schema; its heading is no article text.
            # A bare designator ("Подраздел II.") has its title on the next line.
            bare = _SUBSECTION_RE.fullmatch(line.strip()) is not None or re.fullmatch(
                r"Подраздел\s+[IVXLCІ]+[а-я]?\.?", line.strip()
            )
            i += 1
            titled = bare and i < n and not _is_unit_start(lines[i])
            if titled and not (i + 1 < n and _ART_RE.match(lines[i + 1])):
                i += 1  # its title, not an article heading
            continue

        h = parse_heading(line)
        if h is not None:
            seg, title = h
            if not title and i + 1 < n and not _is_unit_start(lines[i + 1]):
                title = lines[i + 1]
                i += 1
            b.heading(seg, title, i)
            mode = "body"
            last_line_open = False
            i += 1
            continue

        if m := _ART_RE.match(line):
            seg = Segment(t="art", n=int(m.group(1)), s=_suffix(m.group(2)), sup=_sup(m.group(3)))
            b.top_unit(seg, m.group(4), i)
        elif m := _ART_SOLE_RE.match(line):
            b.top_unit(Segment(t="art", n=1), m.group(1), i)
        elif m := _SEC_SOLE_RE.match(line):
            b.top_unit(Segment(t="sec", n=1, zone=b.zone), m.group(1), i)
        elif m := _SEC_RE.match(line):
            seg = Segment(t="sec", n=int(m.group(1)), s=_suffix(m.group(2)), sup=_sup(m.group(3)),
                          zone=b.zone)  # fmt: skip
            b.top_unit(seg, m.group(4), i)
        elif b.top is not None and (m := _PARA_RE.match(line)):
            b.para_unit(m, i)
        elif b.top is not None and (m := _ITEM_RE.match(line)):
            b.item_unit(m, i)
        elif b.top is not None and (m := _LETTER_RE.match(cyrillic_letter(line))):
            b.letter_unit(m, i)
        elif b.letter is not None and (m := SUBLETTER_RE.match(line)):
            b.subletter_unit(m, i)
        elif (
            i + 1 < n
            and _ART_RE.match(lines[i + 1])
            and len(line) < 250
            and not line.endswith((".", ";", ":", ","))
        ):
            b.pending_heading = line
        elif (target := b.deepest()) is not None:
            target.text_lines.append(line)
        else:
            act.preamble.append(line)
        mode = "body" if act.units else mode
        last_line_open = line.endswith(":")
        # A quote opened mid-line and left open ("… се изменя така: „Сметката включва:")
        # continues as quoted new text on the following lines.
        bal = _quote_balance(line)
        if bal > 0 and last_line_open and act.units:
            quote_depth, quote_owner = bal, b.deepest()
        i += 1
    return acts


# --------------------------------------------------------------------------- export


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def to_schema_units(
    act: ParsedAct,
    *,
    published: str,
    in_force: str,
    dv: DvIssue | None = None,
) -> list[Unit]:
    """Export parsed units as schema ``Unit``s with one verbatim ``enacted`` version.

    ``in_force`` is supplied by the caller (ЗНА чл. 40, ал. 1 default or a ЗР
    override); the timeline stage refines it per provision.
    """
    out: list[Unit] = []
    for u in act.units:
        text = u.text
        version = Version(
            span=Interval(**{"from": in_force}),
            published=published,
            status="live",
            cause=Cause(type="enacted", dv=dv),
            text=text or None,
            textSha256=text_sha256(text) if text else None,
            consolidation="verbatim",
        )
        out.append(
            Unit(
                slug=u.slug,
                path=list(u.path),
                label=u.label,
                heading=u.heading,
                parent=u.parent,
                versions=[version],
            )
        )
    return out


__all__ = [
    "Annex",
    "ParsedAct",
    "ParsedUnit",
    "parse_structure",
    "text_sha256",
    "to_schema_units",
]
