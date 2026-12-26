# SPDX-FileCopyrightText: 2026 Borislav Borisov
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
* the closing formula ("Законът е приет …", signatures), kept aside;
* annexes ("Приложение № N към чл. X …"), each a top-level unit after the act's
  provisions with its части, раздели, точки and букви nested under it (an amending
  act's annexes are kept aside).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from murtvi.legal.alphabet import letter_index
from murtvi.legal.paths import (
    ANNEX_RE,
    RANK,
    annex_segment,
    format_path,
    parse_heading,
    parse_zone,
    path_slug,
    seg_rank,
)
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

_QUOTED_ART_RE = re.compile(r"^„?Чл\.\s*(\d+)([а-я]*)\.")


def _spills(owner: ParsedUnit, line: str, act: ParsedAct) -> bool:
    """Whether ``line`` is the next article of the quoted new articles of ``owner`` after a
    closing quote, in an amending act with no articles of its own (it is made of §§)."""
    if any(u.path and u.path[0].t == "art" for u in act.units):
        return False
    arts = [m for x in owner.quoted if (m := _QUOTED_ART_RE.match(x))]
    m = _QUOTED_ART_RE.match(line)
    if not arts or m is None:
        return False
    n0, l0 = int(arts[-1][1]), arts[-1][2]
    n, l1 = int(m[1]), m[2]
    return (n == n0 and l1 > l0) or (n == n0 + 1 and not l1)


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
    line: int = 0  # index of the title line in Material.lines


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
#: A law too, set so in the issue PDFs before 2003: „ВАЛУТЕН ЗАКОН“ (ДВ бр. 83/1999), and
#: „ЗАКОН ЗА ПАТЕНТИТЕ“, the heading's two lines in capitals read as one (бр. 27/1993)
_TITLE_RE = re.compile(
    r"^(?:(?P<pre>(?:[А-Я][А-Я-]+\s+){1,3})(?=КОДЕКС$|ЗАКОН$))?"
    r"(?P<w>" + "|".join(_TYPE_WORDS) + r"|УКАЗ)"
    r"(?P<rest>(?:\s+№.*)?|(?<=ЗАКОН)\s+ЗА\s+[А-Я„“\"-][А-Я0-9„“\"\s,-]*)$"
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
_PARA_RE = re.compile(r"^\(\s*(\d+)([а-я])?\s*\)\s*(.*)$")  # "(4 )" with a space (ДВ, ЗПУО чл. 283)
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
#: "Приложение № 1 Норми за данъчна оценка на недвижимите имоти" (ДВ бр. 117/1997, ЗМДТ, cut
#: from the issue PDF): an annex's designator and its title on one line, after the chair's
_ANNEX_TITLED_RE = re.compile(r"^Приложение\s*№\s*(\d+)[а-я]?\s+(?!към\s|по\s)[А-Я]")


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


#: The verb of an instruction that gives new text ("се изменя така:", "се създава т. 5:")
_NEW_TEXT_VERB_RE = re.compile(
    r"\bсе\s+(?:изменя|изменят|създава|създават|добавя|добавят|заменя|заменят|допълва|чете)\b"
    r"|\bтака\s*:|:\s*$"
)


def _opens_new_text(line: str) -> bool:
    """Whether a line's quote left open starts new text on the lines below: "… се изменя
    така: „Сметката включва:". Not a name whose inner and outer quote close with one “ in
    a provision's own words: "Главна дирекция „Национална служба „Гражданска защита“
    осъществява:" (ЗЗБ чл. 71, ДВ бр. 102/2006), which opened a block that swallowed the
    rest of the law."""
    opened: list[int] = []
    for k, ch in enumerate(line):
        if ch == "„":
            opened.append(k)
        elif ch == "“" and opened:
            opened.pop()
    if not opened:
        return False
    return _NEW_TEXT_VERB_RE.search(line[: opened[0]]) is not None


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
#: "§ 57. Членове 128 и 129 се отменят." after § 56's „Чл. 125а. …“ left open (ДВ бр. 65/2006,
#: ЗИД на ЗВ): an amending act's next §, inside a quote only when the source dropped the
#: closing one
#: „създават се § 12, 13, … 21 и 22:“: the last of the new §§ an instruction announces
_ANNOUNCED_SECS_RE = re.compile(
    r"[Сс]ъздават\s+се\s+(?:нови\s+)?(?:§|параграфи)\s*[\dа-я,\s–-]*?(?:и|–|-)\s*(\d+[а-я]?)\s*:\s*$"
)
_SEC_PLURAL_RE = re.compile(
    r"^§\s*\d+[а-я]?\.\s+(?:[Чч]ленове|[Аа]линеи|[Тт]очки)\s\d+[а-я]?"
    r"(?:\s*(?:,|и|–|-)\s*\d+[а-я]?)+\s+се\s(?:изменят|отменят)\b"
)


def _is_instruction(line: str) -> bool:
    return bool(_INSTRUCTION_RE.match(line) or _SEC_PLURAL_RE.match(line))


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
        if seg.t == "art" and rest.startswith("(Г) "):
            # "Чл. 41. (Г) Авторското право върху произведение …" (ЗАПСМП, ДВ бр. 56/1993, a
            # scan): the „1“ of the first алинея read as „Г“
            rest = "(1)" + rest[3:]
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
    if re.match(r"^\s+ЗА\s", rest):  # „ЗАКОН ЗА ПАТЕНТИТЕ“: its title in capitals
        rest = rest.lower()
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


#: "Ред за упражняване на правомощията на комисията и нейните органи Чл. 18. (1) …" (ДВ бр.
#: 8/2003, ЗКФН): an article heading the HTML runs into the article's line
_HEADING_RUN_IN_RE = re.compile(
    r"^(?P<head>[А-Я][^.;:!?()]{2,160}?[^\s.;:,])\s+(?P<art>Чл\.\s*\d+[а-я]?\.\s+\S.*)$"
)
#: "Чл. 27. (1) Комисията събира такси за: 1. издаване на …", the next line "2. …"
_FIRST_POINT_RUN_IN_RE = re.compile(r"^(?P<lead>.*\S:)\s+(?P<pt>1 ?\.\s*\S.*)$")
#: "1 . В чл. 257, ал. 1 се създава т. 5:" (ДВ бр. 31/2006, § 93 on ЗВД): a point's number
#: and its dot apart
_SPACED_POINT_RE = re.compile(r"^(\d+) \.(?=\s+\S)")
#: the split points before "а) " / "аа) " right after a colon
_FIRST_LETTER_RUN_IN_RE = re.compile(r"(?<=:)\s+(?=аа?\)\s)")


#: "Чл. 251г.1." (ДВ бр. 103/2016, ЗЕС): a stacked suffix printed with a dot, чл. 251г1
_STACKED_DOT_RE = re.compile(r"^(„?(?:Чл\.|Член)\s*\d+[а-я])\.(\d{1,2})(?=\.)")


_SPACED_LETTER_ART_RE = re.compile(r"^(„?(?:Чл\.|Член)\s*\d{1,3}) ([а-я])\.(?=\s)")


_POINT_RUN_ON_RE = re.compile(r"^(?P<n>\d+)\.\s.*?;\s*(?P<m>\d+)\.\s?[а-я]")


#: "(1) Енергийните предприятия … енергийната ефективност. (2) За разходи по ал. 1 се приемат:
#: 1. …" (ДВ бр. 107/2003, ЗЕ чл. 35): the next алинея run into the line of the one before
_PARA_RUN_ON_RE = re.compile(
    r"^(?P<head>(?:Чл\.\s*\d+[а-я]?\.\s*)?\((?P<n>\d+)\)\s.*?[.;])\s+(?P<rest>\((?P<m>\d+)\)\s+[А-Я].*)$"
)


def _split_paras_run_on(lines: list[str]) -> list[str]:
    out: list[str] = []
    for raw in lines:
        line = raw
        while (
            "„" not in line
            and "“" not in line
            and (m := _PARA_RUN_ON_RE.match(line)) is not None
            and int(m["m"]) == int(m["n"]) + 1
        ):
            out.append(m["head"])
            line = m["rest"]
        out.append(line)
    return out


def _split_run_ins(lines: list[str]) -> list[str]:
    """Put an article heading and a first point that the HTML runs into the line before
    on lines of their own."""
    lines = _split_paras_run_on(lines)
    out: list[str] = []
    for k, raw in enumerate(lines):
        line = _STACKED_DOT_RE.sub(r"\1\2", raw)
        # "Чл. 19 г. (1) …" (ДВ бр. 97/2012, § 16, ЗА): the article's letter set apart
        line = _SPACED_LETTER_ART_RE.sub(r"\1\2.", line)
        m = _HEADING_RUN_IN_RE.match(raw)
        if m and " – " not in m["head"] and " - " not in m["head"]:
            out.append(m["head"])
            line = m["art"]
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        p = _FIRST_POINT_RUN_IN_RE.match(line)
        if (
            p
            and "„" not in p["lead"]
            and (
                re.match(r"^2 ?\.\s*\S", nxt)
                # "… се правят следните изменения и допълнения: 1 . В чл. 257, ал. 1 се
                # създава т. 5:" + its new text (ДВ бр. 31/2006, § 93 on ЗВД)
                or re.search(r"се\s+правят\s+следните\s+\S+(?:\s+и\s+\S+)?:$", p["lead"])
            )
        ):
            out += [p["lead"], _SPACED_POINT_RE.sub(r"\1.", p["pt"])]
            continue
        line = _SPACED_POINT_RE.sub(r"\1.", line)
        # "2. за издаване на скица … – от 5000 до 10 000 лв.; 3.за презаверяване на скици …" +
        # "4. за определяне …" (ДВ бр. 117/1997, ЗМДТ чл. 107, cut from the issue PDF): the
        # next point run into the line of the one before
        if (
            (pm := _POINT_RUN_ON_RE.match(line)) is not None
            and "„" not in line
            and int(pm["m"]) == int(pm["n"]) + 1
            and re.match(rf"^{int(pm['m']) + 1}\.\s", nxt)
        ):
            out += [line[: pm.start("m")].rstrip(), line[pm.start("m") :]]
            continue
        # "3. В чл. 13: а) в ал. 1:" + "аа) в т.4 …" (ДВ бр. 67/2003, § 121): the first
        # буква, and its first подбуква, typed on the line of the точка above them
        if "„" not in line.split(":", 1)[0] and re.match(r"^(?:аа|бб|б)\)\s*\S", nxt):
            parts = _FIRST_LETTER_RUN_IN_RE.split(line)
            if len(parts) > 1 and all("„" not in x for x in parts[:-1]):
                out += [x.strip() for x in parts if x.strip()]
                continue
        out.append(line)
    return out


def _nest_restarted_chapters(act: ParsedAct) -> None:
    """ЗПБ (ДВ бр. 23/1999): „ЧАСТ ПЪРВА … Глава първа … Глава седма“, „ЧАСТ ВТОРА … Глава
    първа …“ — numbered parts that each number their chapters from „Глава първа“. Read flat,
    the chapters of later parts took the slugs of the earlier ones (their headings and the
    articles' places were wrong); such an act's chapters, and the sections in them, are the
    chapters of their part, as НК's are of its named parts (precision round 11)."""
    seen: set[tuple[int, int]] = set()
    part: ParsedUnit | None = None
    restart = False
    for u in act.units:
        if len(u.path) == 1 and u.path[0].t == "part":
            part = u
        elif len(u.path) == 1 and u.path[0].t == "chapter" and part is not None:
            key = (u.path[0].n, u.path[0].s)
            if key in seen:
                restart = True
                break
            seen.add(key)
    if not restart:
        return
    part = None
    latest: dict[str, str] = {}
    for u in act.units:
        old = u.slug
        if u.parent is not None and u.parent in latest:
            u.parent = latest[u.parent]
        if len(u.path) == 1 and u.path[0].t == "part":
            part = u
        elif u.path and u.path[0].t == "chapter" and part is not None:
            u.path = (*part.path, *u.path)
        latest[old] = u.slug


def parse_structure(lines: list[str]) -> list[ParsedAct]:
    """Split a material's lines into acts and units."""
    lines = _split_run_ins(lines)
    acts: list[ParsedAct] = []
    decree: list[str] = []
    b: _ActBuilder | None = None
    mode = "pre"  # pre | body | closing | annex
    quote_depth = 0
    quote_owner: ParsedUnit | None = None
    #: the unit whose quoted new text just closed: articles that continue it may follow
    spill: ParsedUnit | None = None
    spilled = False
    last_line_open = False  # previous body line ended with ":"
    awaited: str | None = None  # the last new § a quoted block announced, not yet seen
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        prev_line = lines[i - 1] if i else ""
        mt = _TITLE_RE.match(line)
        if (
            mt
            and b is not None
            and mt.group("w") == "ЗАКОН"
            and (mt.group("pre") or mt.group("rest").strip().startswith("ЗА"))
        ):
            mt = None  # „ПРИЛОЖИМ ЗАКОН“, a heading inside an act; such a title opens one only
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
        if quote_depth > 0 and (_CLOSING_RE.match(line) or _is_instruction(line)):
            quote_depth, quote_owner = 0, None
        if quote_depth > 0:
            if quote_owner is not None:
                quote_owner.quoted.append(line)
            quote_depth += _quote_balance(line)
            if awaited is not None and re.match(rf"^„?§\s*{awaited}\.", line):
                awaited = None
            if quote_depth <= 0 and awaited is not None:
                # „а) създават се § 12, 13, …, 21 и 22: „§ 12. …“ (ДВ бр. 67/1999, ЗГР § 5 on
                # ЗБДС): a stray closing quote OCR read inside the new §§ does not end them
                # before the last one the instruction announced
                quote_depth = 1
            if quote_depth <= 0 and quote_owner is not None:
                spill, spilled = quote_owner, False
            i += 1
            continue
        if spill is not None:
            if _spills(spill, line, act) or (
                spilled and not line.startswith("§") and not _CLOSING_RE.match(line)
                and not _is_instruction(line)
            ):  # fmt: skip
                # „Създават се чл. 63а - 63г:“ with ДВ's closing quote after чл. 63в and чл.
                # 63г set after it (ДВ бр. 70/2008, § 58, ЗПБ): the new articles run on
                # until the amending act's next §; the early closing quote goes, so that the
                # new text reads as one quote
                if not spilled and spill.quoted[-1].endswith(("“", "”")):
                    spill.quoted[-1] = spill.quoted[-1][:-1]
                spill.quoted.append(line)
                spilled = True
                i += 1
                continue
            spill, spilled = None, False

        if mode in ("closing", "annex"):
            if _ANNEX_RE.match(line) or (
                (mn := _ANNEX_TITLED_RE.match(line)) is not None
                and int(mn.group(1)) == len(act.annexes) + 1
            ):
                act.annexes.append(Annex(title=line, line=i))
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
            act.annexes.append(Annex(title=line, line=i))
            i += 1
            continue

        if line.startswith("„") and last_line_open:
            quote_owner = b.deepest()
            if quote_owner is not None:
                quote_owner.quoted.append(line)
            quote_depth = _quote_balance(line)
            ma = _ANNOUNCED_SECS_RE.search(prev_line)
            awaited = ma.group(1) if ma and line.startswith("„§") else None
            if awaited is not None and re.match(rf"^„?§\s*{awaited}\.", line):
                awaited = None
            last_line_open = line.endswith(":")
            i += 1
            continue

        if mode == "pre" and _HISTORY_RE.match(line) and not act.units:
            act.history_note = line
            i += 1
            continue

        zone = parse_zone(line)
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (
            zone is None
            and re.fullmatch(r"\s*РАЗПОРЕДБ[АИ]\s*", nxt)
            and (joined := parse_zone(f"{line.strip()} {nxt.strip()}")) is not None
        ):
            # "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ" / "РАЗПОРЕДБИ" on two lines (ДВ бр. 110/2004, Закон
            # за медиацията; бр. 37/2004, ЗГВРСНР): one heading
            zone = joined
            i += 1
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
            if (
                b.zone is None
                and re.match(
                    r"(?:\(1\)\s*)?По\s+смисъла\s+на\s+(?:този|настоящия)\s+закон", m.group(4)
                )
                and any(u.path and u.path[0].t == "art" for u in act.units)
            ):
                # „§ 1. По смисъла на този закон:“ after the articles of a law whose cut lost
                # the heading „Допълнителна разпоредба“ (ЗЗРН, ДВ бр. 50/1999): the
                # definitions of a law are its ДР
                b.zone = "dr"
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
        if bal > 0 and last_line_open and act.units and _opens_new_text(line):
            quote_depth, quote_owner = bal, b.deepest()
        i += 1
    for act in acts:
        last = act.annexes[-1].lines if act.annexes else []
        if last and re.fullmatch(r"\d{1,5}", last[-1]):
            # "… (ОВ, L 178, 28.6.2013 г., стр. 66). / 597" (ДВ бр. 11/2023, the end of
            # ЗЗЛПСПОИН): the number ДВ gives the material, printed after its last line, is
            # no annex text
            act.closing.append(last.pop())
        if act.amending:
            continue  # an amending act's annexes are not units of the act it amends
        _nest_restarted_chapters(act)
        taken = {u.slug for u in act.units}
        for x in act.annexes:
            units = annex_units(x)
            if units and units[0].slug not in taken:
                act.units.extend(units)
                taken.update(u.slug for u in units)
    return acts


# --------------------------------------------------------------------------- annexes

#: "Б. Член 3, ал. 1, т. 1, буква „б“ – финансови услуги …" (ЗЗЛПСПОИН, приложение, част I):
#: a раздел of an annex designated by a capital letter, which ДВ sometimes types in Latin
#: ("A. Член 3, ал. 1, т. 1, буква „а“ – обществени поръчки:")
_ANNEX_SECTION_RE = re.compile(r"^([А-ЯABEKMHOPCTX])\.\s+(\S.*)$")
_LATIN_CAPITALS = str.maketrans("ABEKMHOPCTX", "АВЕКМНОРСТХ")
#: "I. Информация, свързана с отбраната на страната" (ЗЗКИ, приложение № 1, ДВ бр. 45/2002):
#: a раздел of an annex designated by a Roman number, as the laws amending it name it („в
#: приложение № 1, раздел II, т. 5“)
_ANNEX_ROMAN_RE = re.compile(r"^([IVXІХ]{1,6})\.\s+(\S.*)$")
_PAREN_LETTER_RE = re.compile(r"^\(([а-я])\)\s*(\S.*)$")
_PAREN_IN_ITEM_RE = re.compile(r"^(\d+)\.\s*\(([а-я])\)\s*(\S.*)$")
#: "УКАЗАНИЯ ЗА ПОПЪЛВАНЕ НА ПРИЛОЖЕНИЕ № 2:" (ЗПК): a form's guide after the form
_ANNEX_GUIDE_RE = re.compile(r"^указания\s+(?:за|по)\s+попълване\b", re.IGNORECASE)


#: an annex made of articles: "Чл. 1." and "Чл. 2." among its lines (ЗМДТ, приложения № 1
#: and 2, „Норми за данъчна оценка на недвижимите имоти“)
_ANNEX_ARTS_RE = re.compile(r"(?s)(?=.*^Чл\.\s*1\.\s).*^Чл\.\s*2\.\s", re.M)
#: "I." / "II. Общи положения": a раздел of an annex made of articles, numbered in Roman
_ANNEX_ROMAN_HEAD_RE = re.compile(r"^([IVXІХ]{1,6})\.\s*(.*)$")


def article_units(root: ParsedUnit, annex: Annex) -> list[ParsedUnit]:
    """An annex written as a law is: раздели („I.“, its title on the next line), articles,
    алинеи, точки and букви (ЗМДТ, ДВ бр. 117/1997, приложение № 2: „Чл. 10. (1) …“, which
    ДВ бр. 153/1998, § 32 amends as „в приложение № 2 … в чл. 10, ал. 1 числото „10“ се
    заменя с „5““). Each unit's path is under the annex's (``pril-2/chl-10/al-1``); the
    articles go on numbering through the раздели, as a law's do."""
    act = ParsedAct(type_word="", title="", kind="other")
    b = _ActBuilder(act)
    lines = annex.lines
    k = 0
    while k < len(lines):
        line = lines[k]
        line_no = annex.line + 1 + k
        mr = _ANNEX_ROMAN_HEAD_RE.match(line)
        if mr is not None and (h := parse_heading(f"Раздел {mr.group(1)}")) is not None:
            title = mr.group(2).strip()
            if not title and k + 1 < len(lines) and not _is_unit_start(lines[k + 1]):
                title = lines[k + 1]
                k += 1
            b.heading(h[0], title, line_no)
        elif (h := parse_heading(line)) is not None and h[0].t in ("part", "section"):
            b.heading(h[0], h[1], line_no)
        elif m := _ART_RE.match(line):
            seg = Segment(t="art", n=int(m.group(1)), s=_suffix(m.group(2)), sup=_sup(m.group(3)))
            b.top_unit(seg, m.group(4), line_no)
        elif b.top is not None and (m := _PARA_RE.match(line)):
            b.para_unit(m, line_no)
        elif b.top is not None and (m := _ITEM_RE.match(line)):
            b.item_unit(m, line_no)
        elif b.top is not None and (m := _LETTER_RE.match(cyrillic_letter(line))):
            b.letter_unit(m, line_no)
        elif b.letter is not None and (m := SUBLETTER_RE.match(line)):
            b.subletter_unit(m, line_no)
        elif (target := b.deepest()) is not None:
            target.text_lines.append(line)
        else:
            root.text_lines.append(line)
        k += 1
    head = root.path
    out: list[ParsedUnit] = [root]
    seen: dict[str, ParsedUnit] = {}
    for u in act.units:
        u.path = (*head, *u.path)
        u.parent = f"{root.slug}/{u.parent}" if u.parent else root.slug
        if (first := seen.get(u.slug)) is not None:
            # "1. Първи етаж" in a table set out in lines (приложение № 2, таблица № 6): a
            # number the annex has had already is the table's, words of the unit before
            out[-1].text_lines.extend(u.text_lines)
            first.quoted.extend(u.quoted)
            continue
        seen[u.slug] = u
        out.append(u)
    return out


def annex_units(annex: Annex) -> list[ParsedUnit]:
    """An annex as units: the annex itself, then its части and раздели (headings, each
    with the lines under it as its text), точки "1." and букви "а)", nested by path
    (``pril/chast-1/razdel-b/b-kh``).

    Where that reading is not a list (a table, a form: points out of order, one designator
    twice), the annex is a single unit holding all its lines.
    """
    ma = ANNEX_RE.match(annex.title)
    if ma is None:
        return []
    root = ParsedUnit(path=(annex_segment(ma),), line=annex.line)
    root.heading = annex.title[ma.end() :].strip() or None
    if TABLE_OPEN in annex.lines:
        return table_units(root, annex)
    if _ANNEX_ARTS_RE.match("\n".join(annex.lines)) is not None:
        return article_units(root, annex)
    units = [root]
    heads: list[ParsedUnit] = []  # open части / раздели, outermost first
    item: ParsedUnit | None = None
    letter: ParsedUnit | None = None
    sub: ParsedUnit | None = None

    def add(seg: Segment, parent: ParsedUnit, text: str, k: int) -> ParsedUnit:
        u = ParsedUnit(path=(*parent.path, seg), parent=parent.slug, line=annex.line + 1 + k)
        if text:
            u.text_lines.append(text)
        units.append(u)
        return u

    #: a буква that leads points of its own ("а) по отношение на кредитора:" then "1. …",
    #: ЗПК, приложения № 2 и 3, част V; their указания cite "част V, буква „а“, т. 1")
    lead: ParsedUnit | None = None
    #: букви written "(а)", "(б)" … (ЗПИПИАОИ, приложение към чл. 3, an EU form: "(д) Акт
    #: за обезпечаване: 1. …"; ДВ бр. 16/2018 amends "букви „а“ и „б“", "в буква „е“"), when
    #: the annex writes its букви so and never "а)"
    paren = (
        any(x.startswith("(а) ") for x in annex.lines)
        and any(x.startswith("(б) ") for x in annex.lines)
        and not any(_LETTER_RE.match(cyrillic_letter(x)) for x in annex.lines)
    )

    def letter_parent(n: int) -> ParsedUnit:
        """Where a "(в)" goes: under the open point when it goes on that point's букви,
        else beside the буква that led the points (or under the heading)."""
        nonlocal item, lead
        under = [u for u in units if item is not None and u.parent == item.slug
                 and u.path[-1].t == "letter"]  # fmt: skip
        if item is not None and (
            (n == 1 and not under) or (under and under[-1].path[-1].n == n - 1)
        ):
            return item
        if lead is not None:
            up = next(x for x in units if x.slug == lead.parent)
            item, lead = None, None
            return up
        return item or (heads[-1] if heads else root)

    for k, line in enumerate(annex.lines):
        if paren and (mp := _PAREN_LETTER_RE.match(line)) is not None:
            seg = Segment(t="letter", n=letter_index(mp.group(1)))
            letter = add(seg, letter_parent(seg.n), mp.group(2), k)
            sub = None
            continue
        if paren and (mi := _PAREN_IN_ITEM_RE.match(line)) is not None:
            # "1. (а) Точно описание на имуществото …" then "(б) …": a point whose words are
            # its букви
            seg = Segment(t="item", n=int(mi.group(1)))
            if (
                lead is None
                and letter is not None
                and ((letter.text_lines or [""])[-1].rstrip().endswith(":"))
            ):
                lead = letter
            item = add(seg, lead or (heads[-1] if heads else root), "", k)
            letter = add(Segment(t="letter", n=letter_index(mi.group(2))), item, mi.group(3), k)
            sub = None
            continue
        if _ANNEX_GUIDE_RE.match(line):
            # "УКАЗАНИЯ ЗА ПОПЪЛВАНЕ НА ПРИЛОЖЕНИЕ № 2:" (ЗПК): the form's parts end; the
            # points of the указания are the annex's own ("В указанията за попълване на
            # приложение № 3: … Досегашните т. 14 … стават …", ДВ бр. 61/2014, § 86)
            heads, item, letter, sub, lead = [], None, None, None, None
            root.text_lines.append(line)
            continue
        h = parse_heading(line)
        ms = _ANNEX_SECTION_RE.match(line)
        if h is not None and h[0].t not in ("part", "section"):
            h = None
        roman_run = bool(heads) and heads[-1].path[-1].t == "section" and heads[-1].path[-1].n > 0
        if h is None and ms is not None and roman_run and _ANNEX_ROMAN_RE.match(line):
            # "Х. Министерство на финансите" after "IХ. Министерство на икономиката" (ЗПСК,
            # приложение № 1, ДВ бр. 28/2002): the tenth раздел, not раздел „Х“
            ms = None
        if h is None and ms is not None:
            ch = ms.group(1).translate(_LATIN_CAPITALS)
            h = (Segment(t="section", n=0, s=letter_index(ch.lower())), ms.group(2))
        if h is None and (mr := _ANNEX_ROMAN_RE.match(line)) is not None:
            hr = parse_heading(f"Раздел {mr.group(1)}")
            h = (hr[0], mr.group(2)) if hr is not None and hr[0].n else None
        if h is not None:
            seg, title = h
            while heads and seg_rank(heads[-1].path[-1]) >= seg_rank(seg):
                heads.pop()
            u = add(seg, heads[-1] if heads else root, "", k)
            u.heading = bare_title(title) or None
            heads.append(u)
            item = letter = sub = lead = None
        elif (
            (m := _ITEM_RE.match(line))
            and item is not None
            and int(m.group(1)) == item.path[-1].n
            and re.match(r"\d+\.\s", m.group(3))
        ):
            # "4. 3. Когато е приложимо …" after "4.1.", "4.2." (ЗПК, приложение № 2, част
            # III): a sub-point of т. 4 with a stray space, words of т. 4
            item.text_lines.append(line)
        elif m := _ITEM_RE.match(line):
            seg = Segment(t="item", n=int(m.group(1)), s=_suffix(m.group(2)))
            if (
                lead is None
                and letter is not None
                and seg.n == 1
                and not seg.s
                and ((letter.text_lines or [""])[-1].rstrip().endswith(":"))
                # its own words lead the points, not a line below it („ж) ред, начин …;“
                # then „Прилагам следните документи:“, a form's second list: ДВ бр. 25/2013,
                # § 113 on ППЗАДС, приложение № 7ж)
                and len(letter.text_lines) == 1
            ):
                lead = letter
            item = add(seg, lead or (heads[-1] if heads else root), m.group(3), k)
            letter = sub = None
        elif m := _LETTER_RE.match(cyrillic_letter(line)):
            seg = Segment(t="letter", n=letter_index(m.group(1)))
            if lead is not None:
                # the next буква of the same list, beside the one that led its points
                parent = next(x for x in units if x.slug == lead.parent)
                item, lead = None, None
            else:
                parent = item or (heads[-1] if heads else root)
            letter = add(seg, parent, m.group(2), k)
            sub = None
        elif letter is not None and (m := SUBLETTER_RE.match(line)):
            i = letter_index(m.group(1))
            sub = add(Segment(t="letter", n=i, s=i), letter, m.group(2), k)
        else:
            (sub or letter or item or (heads[-1] if heads else root)).text_lines.append(line)
    if _is_list(units):
        return units
    root.text_lines = list(annex.lines)
    form = _form_lists(root, annex)
    return _blank_lists(form) if form else [root]


#: "ЧАСТ Б", "Раздел I": a part of an annex, which a form's lists never are
_FORM_PART_RE = re.compile(r"^(?:ЧАСТ|Част|РАЗДЕЛ|Раздел)\s+\S{1,6}$")


def _form_lists(root: ParsedUnit, annex: Annex) -> list[ParsedUnit] | None:
    """A form with two or more numbered lists, each from „1.“ (ДВ бр. 25/2013, § 109 on
    ППЗАДС, приложение № 7в: „1. Точно местонахождение …“ … „6. Други промени …“, then
    „Прилагам следните документи …:“ and „1. свидетелство за съдимост …“ … „10. …“): each
    list is a row of the form without a number, its words the line that leads it, by which
    ДВ names it („В подразделението „Прилагам следните документи:“ т. 8 се отменя“, бр.
    25/2019, § 41), and its points are under it (``pril-7v/red-2/t-8``). An amendment that
    names a point alone („В т. 1 думите „свидетелство за съдимост …“ се заменят …“, бр.
    60/2018, § 34) is read in the list whose point holds its words (the engine's
    ``_form_point``). Lines before the first list are the form's own; the lines between
    the points are their words. None when the lines are not such lists in order."""
    whole = root.text_lines
    root.text_lines = []
    units: list[ParsedUnit] = [root]
    loose: list[str] = root.text_lines  # where a line that is no point goes
    row: ParsedUnit | None = None
    item: ParsedUnit | None = None
    letter: ParsedUnit | None = None
    rows = 0

    def add(seg: Segment, parent: ParsedUnit, text: str, k: int) -> ParsedUnit:
        u = ParsedUnit(path=(*parent.path, seg), parent=parent.slug, line=annex.line + 1 + k)
        if text:
            u.text_lines.append(text)
        units.append(u)
        return u

    for k, line in enumerate(annex.lines):
        m = _ITEM_RE.match(line)
        if m is not None and int(m.group(1)) == 1 and not m.group(2):
            # a new list: the line before it, when it is no point's own, leads it
            if rows and any(_FORM_PART_RE.match(x) for x in loose[-3:]):
                # a list from „1.“ again under a part of the annex the parser does not read
                # (ЗОП, приложение № 4: „ЧАСТ Б“ and its title): no form's list
                root.text_lines = whole
                return None
            lead = loose.pop() if loose and loose[-1].rstrip().endswith(":") else None
            rows += 1
            row = add(Segment(t="row", n=rows), root, lead or "", k)
            item = add(Segment(t="item", n=1), row, m.group(3), k)
            letter = None
            loose = item.text_lines
            continue
        if m is not None and item is not None and row is not None:
            seg = Segment(t="item", n=int(m.group(1)), s=_suffix(m.group(2)))
            last = item.path[-1]
            if not ((seg.n, seg.s) > (last.n, last.s) and seg.n <= last.n + 1):
                root.text_lines = whole
                return None
            item = add(seg, row, m.group(3), k)
            letter = None
            loose = item.text_lines
            continue
        if m is not None:
            root.text_lines = whole
            return None
        ml = _LETTER_RE.match(cyrillic_letter(line)) if item is not None else None
        if ml is not None and item is not None:
            n = letter_index(ml.group(1))
            if n == (letter.path[-1].n + 1 if letter is not None else 1):
                letter = add(Segment(t="letter", n=n), item, ml.group(2), k)
                loose = letter.text_lines
                continue
        loose.append(line)
    if rows < 2:
        root.text_lines = whole
        return None
    return units


#: "1. ......................." (ДВ бр. 25/2013, § 142 on ППЗАДС, приложение № 19а, under
#: „Доставчици:“): a numbered blank of a form, no point
_BLANK_POINT_RE = re.compile(r"^[\s.…_]*$")


def _blank_lists(units: list[ParsedUnit]) -> list[ParsedUnit]:
    """A form's lists without the lists of blanks (:data:`_BLANK_POINT_RE`), whose lines go
    back to the line before them; when one list is left, its points are the form's own
    (``pril-19a/t-1``)."""
    root = units[0]
    kids = {u.slug: [v for v in units if v.parent == u.slug] for u in units}
    rows = [u for u in units if u.parent == root.slug and u.path[-1].t == "row"]
    blank = [
        r
        for r in rows
        if all(_BLANK_POINT_RE.match(" ".join(i.text_lines[:1])) for i in kids[r.slug])
    ]
    if not blank:
        return units
    keep = [r for r in rows if r not in blank]
    out: list[ParsedUnit] = [root]
    prev: ParsedUnit = root  # the last unit kept: a blank list's lines are its words
    for r in rows:
        if r in blank:
            prev.text_lines.extend(r.text_lines)
            for i in kids[r.slug]:
                prev.text_lines.append(f"{i.path[-1].n}. " + " ".join(i.text_lines))
            continue
        sub = [u for u in units if u.slug.startswith(r.slug + "/")]
        if len(keep) == 1:
            # the one list left: its points are the form's own
            prev.text_lines.extend(r.text_lines)
            for u in sub:
                u.path = (*root.path, *u.path[len(r.path) :])
                u.parent = (
                    root.slug
                    if u.parent == r.slug or u.parent is None
                    else u.parent.replace(r.slug, root.slug, 1)
                )
            out.extend(sub)
        else:
            out.extend([r, *sub])
        prev = out[-1]
    return out


# --------------------------------------------------------------------------- annex tables

#: An annex's table, written out in lines (``data/dvpdf/annexes.yaml``: an annex ДВ's HTML
#: leaves to the issue's PDF, read from the page images): the markup opens with this line
#: and ends with :data:`TABLE_CLOSE`. Inside, a line ``⟦колона 6⟧ <name>`` names a column,
#: ``⟦колони 2 – 5⟧ <words>`` a heading over several, ``⟦ред 5⟧`` / ``⟦ред 11а⟧`` opens a row
#: the table numbers, ``⟦ред⟧`` a row without a number, ``⟦клетка 6⟧ <words>`` a cell of the
#: row; a plain line goes on in the cell (a paragraph, or a value of a lower sub-row), or, in
#: a row without cells, is the row's own words (a row across the table, its points a list).
TABLE_OPEN = "⟦таблица⟧"
TABLE_CLOSE = "⟦край на таблицата⟧"
_TABLE_MARK_RE = re.compile(r"^⟦(?P<k>колони|колона|ред|клетка)(?:\s+(?P<n>\d+)(?P<s>[а-я])?"
                            r"(?:\s*[–-]\s*(?P<m>\d+))?)?⟧\s*(?P<text>.*)$")  # fmt: skip


def table_units(root: ParsedUnit, annex: Annex) -> list[ParsedUnit]:
    """An annex that is a table, from its markup (:data:`TABLE_OPEN`): the annex, its
    columns (``pril/kol-6``, the column's name as text, a heading over several columns as
    heading), its rows and their cells. A row the table numbers is a точка, as ДВ names it
    („В т. 5, колона 6 …“): ``pril/t-5``; a row without a number is ``pril/red-2``, numbered
    by its place among such rows, its heading the words of its first cell („ред „Група
    жилищни устройствени зони““). A cell is ``pril/t-5/kol-6``, its lines kept apart.

    Rows go by their group: a numbered row's parent is the row without a number before it
    (the „ГРУПА …“ it is under), such a row's parent the one right before it (the category
    over the group); so a later row can be put in and the order kept. A row across the
    table without cells holds its own words; points in it (the notes after the last row,
    „Точки 1 – 9 след досегашната т. 68 …“, ДВ бр. 31/2018, § 21 on ЗУЗСО) are its points.
    Lines after the table's end are the annex's own words."""
    units = [root]
    spans: list[tuple[int, int, str]] = []
    row: ParsedUnit | None = None
    cell: ParsedUnit | None = None
    col: ParsedUnit | None = None
    group: ParsedUnit | None = None  # the last row without a number
    prev_bare = False  # the row before this one has no number
    bare = 0
    state = "before"
    for k, line in enumerate(annex.lines):
        at = annex.line + 1 + k
        if line == TABLE_OPEN:
            state = "table"
            continue
        if line == TABLE_CLOSE:
            state = "after"
            row = cell = col = None
            continue
        if state != "table":
            root.text_lines.append(line)
            continue
        m = _TABLE_MARK_RE.match(line)
        if m is None:
            target = cell or col or row
            if target is None:
                root.text_lines.append(line)
            else:
                target.text_lines.append(line)
            continue
        kind, text = m["k"], m["text"].strip()
        if kind == "колони":
            spans.append((int(m["n"]), int(m["m"] or m["n"]), text))
            continue
        if kind == "колона":
            n = int(m["n"])
            col = ParsedUnit(path=(*root.path, Segment(t="col", n=n, s=_suffix(m["s"]))),
                             parent=root.slug, line=at)  # fmt: skip
            col.heading = next((w for a, b, w in spans if a <= n <= b), None)
            if text:
                col.text_lines.append(text)
            units.append(col)
            row = cell = None
            continue
        if kind == "ред":
            col = cell = None
            if m["n"] is None:
                bare += 1
                parent = group.slug if prev_bare and group is not None else root.slug
                row = ParsedUnit(path=(*root.path, Segment(t="row", n=bare)),
                                 parent=parent, line=at)  # fmt: skip
                group, prev_bare = row, True
            else:
                seg = Segment(t="item", n=int(m["n"]), s=_suffix(m["s"]))
                row = ParsedUnit(path=(*root.path, seg),
                                 parent=group.slug if group else root.slug, line=at)  # fmt: skip
                prev_bare = False
            if text:
                row.text_lines.append(text)
            units.append(row)
            continue
        # a cell
        if row is None:
            raise ValueError(f"{annex.title}: a cell outside a row: {line}")
        cell = ParsedUnit(path=(*row.path, Segment(t="col", n=int(m["n"]), s=_suffix(m["s"]))),
                          parent=row.slug, line=at)  # fmt: skip
        if text:
            cell.text_lines.append(text)
        units.append(cell)
        if row.path[-1].t == "row" and cell.path[-1].n == 1 and row.heading is None:
            row.heading = " ".join(cell.text_lines) or None
    out: list[ParsedUnit] = []
    for u in units:
        out.append(u)
        if u.path[-1].t == "row" and u.text_lines and not any(x.parent == u.slug for x in units):
            out.extend(_row_points(u))
    if len({u.slug for u in out}) != len(out):
        raise ValueError(f"{annex.title}: a row or a column twice in the table")
    return out


def _row_points(row: ParsedUnit) -> list[ParsedUnit]:
    """The points of a row across the table („1. За териториите …“ … „9. …“), each under
    the row, when its lines are such a list from 1 in order; else none (the row keeps its
    words)."""
    pts: list[ParsedUnit] = []
    for k, line in enumerate(row.text_lines):
        m = _ITEM_RE.match(line)
        if m is None:
            if not pts:
                return []
            pts[-1].text_lines.append(line)
            continue
        n = int(m.group(1))
        if n != len(pts) + 1 or m.group(2):
            return []
        u = ParsedUnit(path=(*row.path, Segment(t="item", n=n)), parent=row.slug,
                       line=row.line + 1 + k)  # fmt: skip
        u.text_lines.append(m.group(3))
        pts.append(u)
    if pts:
        row.text_lines = []
    return pts


def _is_list(units: list[ParsedUnit]) -> bool:
    """Every designator once, and the points and letters under each unit in order from
    the first ("1.", "2." …; "а)", "б)" …)."""
    if len({u.slug for u in units}) != len(units):
        return False
    last: dict[tuple[str | None, str], Segment] = {}
    for u in units[1:]:
        seg = u.path[-1]
        if seg.t not in ("item", "letter"):
            continue
        key = (u.parent, "sub" if seg.s and seg.t == "letter" else seg.t)
        prev = last.get(key)
        if seg.t == "item":
            ok = (
                (seg.n == 1 and not seg.s)
                if prev is None
                else ((seg.n, seg.s) > (prev.n, prev.s) and seg.n <= prev.n + 1)
            )
        else:  # a буква or подбуква: а, б, … (аа, бб, …) in order
            ok = (seg.n == 1) if prev is None else seg.n > prev.n
        if not ok:
            return False
        last[key] = seg
    return True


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
