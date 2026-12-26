# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Consolidation engine: apply typed amendment ops to an act's unit tree.

Discipline (docs/METHODOLOGY.md §3): every op checks that what it changes is
actually there *before* it changes anything: the old words, the anchor, the unit
to replace, repeal or renumber, a free slot for an insertion. If the check fails
the op is **not** applied. The affected unit is marked ``partial`` instead, and
the failure is logged with its reason. Nothing is applied silently or by
guesswork.

Lineage: every unit carries an integer content identity. Text amendments
(words, wholesale "се изменя така") keep it. Renumbering („досегашната ал. 3
става ал. 4“) moves it with the unit to the new path. Inserted units get a fresh
one. The kernel's ``misdirected`` check compares lineages.
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, Literal, Protocol

from murtvi.legal.alphabet import index_letter, letter_index
from murtvi.legal.ordinals import ordinal_word, to_roman
from murtvi.legal.paths import (
    RANK,
    ZONES,
    in_annex,
    parse_citation,
    parse_heading,
    parse_slug,
    parse_zone,
    path_slug,
)
from murtvi.model import DvIssue, Path, Segment, Zone
from murtvi.parse.amending import EXCEPTED_NOTE, NAMED_ROW, AmendOp
from murtvi.parse.dvpdf import denominate_leva
from murtvi.parse.structure import (
    _SUBSECTION_RE,
    SUBLETTER_RE,
    ParsedAct,
    bare_title,
    cyrillic_letter,
)

Status = Literal["live", "repealed", "voided"]
#: "ai": the unit's words come from a step a model proposed and the deterministic gate
#: accepted (docs/AI-STEPS.md); a later step that replaces the unit whole ends it
Consolidation = Literal["verbatim", "derived", "partial", "ai"]
ChangeType = Literal[
    "enacted", "amended", "inserted", "renumbered", "repealed", "ks-voided", "seed"
]


@dataclass(frozen=True)
class Change:
    """Why a unit looks the way it does: which source, which instruction."""

    type: ChangeType
    source: str  # source id (see timeline.Source)
    by: Path = ()  # instruction path inside the amending act
    by_label: str = ""
    raw: str = ""  # the instruction text, for anchors
    prev: Path | None = None  # previous path, for renumbering
    #: The ДВ issue of the change when it is not the source's own (a seed's "Отм." note).
    dv: DvIssue | None = None


@dataclass
class Node:
    path: Path
    text: str
    heading: str | None = None
    lineage: int = 0
    status: Status = "live"
    consolidation: Consolidation = "verbatim"
    change: Change | None = None
    parent: str | None = None
    #: Bumped whenever the unit's words are (re-)enacted as a whole; references
    #: in it are then new acts of the legislator (for ``Reference.intended``).
    enactment: int = 0
    #: The day an amending law put the unit under its number, by creating or renumbering
    #: it ("" for the base text's units where they stand).
    since: str = ""
    #: The unit's own words are not known: an act whose earliest text is not available
    #: (:attr:`ActState.unknown_base`) has the unit, but no source we hold prints it.
    unknown: bool = False

    @property
    def slug(self) -> str:
        return path_slug(self.path)


@dataclass
class Step:
    """The outcome of one op."""

    op: AmendOp
    source: str
    ok: bool
    reason: str | None = None
    touched: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    #: The AI step applier's record, when the engine failed the op and asked it
    #: (docs/AI-STEPS.md): the proposal, the gate's verdict, the outcome
    ai: dict[str, Any] | None = None


@dataclass
class Held:
    """Units a law created under a number another law had just given to a unit of its own
    (ДВ бр. 84 and 85/2023 both create ЗКФН чл. 13, ал. 1, т. 44, in force the same day):
    ДВ has two units of one number. The later one is kept aside, out of the act's tree, until
    a later law numbers it again ("Досегашната т. 44 „44. по предложение … Регламент (ЕС)
    2020/852“ става т. 47", бр. 54/2025), naming it by its words."""

    root: Path
    nodes: list[Node]
    step: Step
    clash: str
    #: moved aside by a renumbering cascade (:func:`_cascade_aside`): it takes its number
    #: as soon as the unit that holds it leaves
    aside: bool = False


#: "създава се нова т. 11", "създават се нови ал. 3 и 4": the law calls the unit new
_NEW_UNIT_RE = re.compile(r"\bсъздав\w*\s+(?:се\s+)?нов[аои]?\b", re.IGNORECASE)

#: How long after a law created a unit another law may still number a unit of its own the
#: same: the two bills went through the Assembly side by side
CLASH_DAYS = 400


class StepError(Exception):
    """An op's precondition failed; the op is not applied."""


class StepRescuer(Protocol):
    """Asked about an op the engine could not apply (``ActState.ai``): True when it applied
    the step itself (``murtvi.amend.ai.applier.AiApplier``)."""

    def rescue(
        self,
        state: ActState,
        op: AmendOp,
        *,
        resolved: AmendOp | None,
        change: Change,
        step: Step,
        reason: str,
    ) -> bool: ...


# --------------------------------------------------------------------------- helpers


def is_prefix(prefix: Path, path: Path) -> bool:
    return len(prefix) <= len(path) and tuple(path[: len(prefix)]) == tuple(prefix)


_ZONE_ORDER: dict[Zone | None, int] = {None: 0, **{z: i + 1 for i, z in enumerate(ZONES)}}
#: Annexes follow the act's last zone.
_ANNEX_ORDER = len(ZONES) + 1


def order_key(path: Path) -> tuple[tuple[int, int, int, int, int], ...]:
    """Document order: body, then ДР/ПР/ЗР/ПЗР/ПДР, then the annexes; within a level by
    number."""
    out = []
    for i, s in enumerate(path):
        z = _ZONE_ORDER.get(s.zone, 0) if s.t == "sec" else _ANNEX_ORDER if s.t == "annex" else 0
        out.append((z if i == 0 else 0, RANK[s.t], s.n, s.s, s.sup))
    return tuple(out)


#: "1000 до 10 000 лв.", "500 лева": an amount in leva, a range or one sum
_LEVA_AMOUNT_RE = re.compile(r"(?:\d[\d ]*(?:,\d+)?\s+до\s+)?\d[\d ]*(?:,\d+)?\s*(?:лв\.|лева\b)")
#: Words that open a sentence and go on in lower case after words put before them
_OPENING_PREPOSITIONS = frozenset(
    [
        "При",
        "В",
        "Във",
        "За",
        "По",
        "С",
        "Със",
        "От",
        "На",
        "До",
        "След",
        "Без",
        "Чрез",
        "Срещу",
        "Съгласно",
        "Когато",
        "Ако",
    ]
)
_PARA_RE = re.compile(r"^\((\d+)([а-я])?\)\s*(.*)$")
_ITEM_RE = re.compile(r"^(\d+)([а-я])?\.(?!\d)\s*(\S.*)$")
_LETTER_RE = re.compile(r"^([а-я])\)\s*(\S.*)$")
#: "Чл. 143я1." (stacked suffix, plain digits) or "Чл. 166¹." (a superscript on bare digits)
_ART_RE = re.compile(
    r"^(?:Чл\.|Член)\s*(\d+)(?:\s?([а-я]))?((?<=[а-я])\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?"
    r"(?:\.\s*|\s+(?=\(1\)))(.*)$"
)
_SEC_RE = re.compile(r"^§\s*(\d+)([а-я])?((?<=[а-я])\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.\s*(.*)$")
#: "общински/те", "ръководителя/ят": a word with an alternative ending after a slash
#: (an ending, not a word: "и/или" is no such form)
_SLASH_FORM_RE = re.compile(r"(?P<a>[А-Яа-я]{4,})/(?P<s>те|та|то|ят|ът|я|а)(?![а-я])")


def _balanced(x: str) -> bool:
    """Whether every „ in a quoted text is closed before the next opens past it: a quote
    the parser cut wrongly („A“, „B…) is not taken for words the act does not hold."""
    depth = 0
    for ch in x:
        if ch == "„":
            depth += 1
        elif ch == "“":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


#: The word a slash form stands for, and a verb after it that makes it the subject
_SUBJECT_AFTER_RE = re.compile(
    r"\x01(?P<v>\s+(?:се|е|бъде|бива|може|не|трябва|съдържа|включва|подлежи|важи|има|дава|"
    r"отнема|издава|прекратява|влиза|уведомява|одобрява|отказва|разрешава|определя|приема|"
    r"извършва|упражнява|утвърждава|изпраща|вписва|разглежда|налага|взема|потвърждава|"
    r"поддържа|води|публикува|оповестява|задължава|поставя|изисква|прилага|назначава)\b)?"
)


def _slash_form(text: str, k: int) -> str:
    """The short (k=0) or the alternative (k=1) form of every "word/suffix" in ``text``:
    "общински/те" → "общински" / "общинските", "ръководителя/ят" → "ръководителя" /
    "ръководителят" (a suffix that starts with the word's last letter replaces it)."""

    def one(m: re.Match[str]) -> str:
        a, s = m.group("a"), m.group("s")
        if k == 0:
            return a
        if a[-1:] == s[:1] or (a[-1:] == "а" and s == "ът"):
            # "лиценза/ът" → "лицензът" (ДВ бр. 39/2005, § 137): the full article for the short
            return a[:-1] + s
        return a + s

    return _SLASH_FORM_RE.sub(one, text)


#: An article heading (no full stop, no designator) run into the article: "Правомощия на
#: председателя … Чл. 17а. Председателят …"
_HEAD_RUN_IN_RE = re.compile(
    r"^(?P<head>[А-Я][^.„“()§:;]{2,200}?)\s+(?P<art>Чл\.\s*\d+[а-я]?\.\s+\S.*)$"
)


def _sfx(ch: str | None) -> int:
    return letter_index(ch) if ch else 0


_FROM_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _sup(digits: str | None) -> int:
    """Stacked-suffix digits (чл. 143я1) or a superscript on bare digits (чл. 166¹)."""
    return int(digits.translate(_FROM_SUP)) if digits else 0


@dataclass
class PNode:
    path: Path
    text: str
    heading: str | None = None


def strip_outer_quotes(lines: list[str]) -> list[str]:
    """Remove the „ that opens and the “ that closes a quoted block."""
    if not lines:
        return []
    out = list(lines)
    if out[0].startswith("„"):
        out[0] = out[0][1:]
    last = out[-1]
    m = re.search(r"“\s*[.;,]?\s*$", last)
    if m:
        out[-1] = last[: m.start()]
        if out[-1].count("„") > out[-1].count("“"):
            # "„(1) … се вписва „режим на облагане на маржа – туристически услуги.“" (ДВ бр.
            # 94/2012, § 34, ЗДДС чл. 142, ал. 1): one “ closed the inner and the outer quote
            mp = re.search(r"[.;,]?$", out[-1])
            k = mp.start() if mp else len(out[-1])
            out[-1] = out[-1][:k] + "“" + out[-1][k:]
    return [x.strip() for x in out if x.strip()]


def _drop_bare_parent(pnodes: list[PNode], anchor: Path, targets: list[Path]) -> list[PNode]:
    """ "2. Алинеи 1 – 13 се изменят така: „Чл. 79а. (1) В случаите по чл. 113, ал. 11 …“"
    (ДВ бр. 20/2013, § 9, ППЗДДС); "1. Създава се нова ал. 1: „Чл. 28. (1) За доказване …“"
    (ДВ бр. 16/2007, § 3): the article's designator printed before the paragraphs the op
    names, with no text of its own. The paragraphs are the new text; the article stays."""
    if (
        len(pnodes) > 1
        and anchor
        and pnodes[0].path == anchor
        and not pnodes[0].text.strip()
        and pnodes[0].heading is None
        and targets
        and all(t[:-1] == anchor for t in targets)
    ):
        return pnodes[1:]
    return pnodes


def _drop_subsections(body: list[str]) -> list[str]:
    """ "В глава трета, раздел III се създава подраздел II с чл. 28е – 28л: „Подраздел II /
    Придобиване или прехвърляне на съществено дялово участие / Чл. 28е. …“" (ДВ бр. 67/2026,
    § 21, ЗКИ): a subsection is not a unit of the schema (``parse.structure``); its designator
    and its title are no text of the articles that follow."""
    out: list[str] = []
    i = 0
    while i < len(body):
        line = body[i].strip()
        if _SUBSECTION_RE.match(line):
            i += 1
            bare = re.fullmatch(r"Подраздел\s+[IVXLCІ]+[а-я]?\.?", line) is not None
            if bare and i < len(body) and not _ART_RE.match(body[i]):
                i += 1  # its title
            continue
        out.append(body[i])
        i += 1
    return out


def _dotless_points(body: list[str]) -> list[str]:
    """„… както следва:“ / „1 незамърсени почви, …;“ / „2 неопасни неинертни отпадъци;“ /
    „3. опасни отпадъци.“ (ДВ бр. 70/2008, ЗПБ чл. 22б, ал. 1; AI review round 4): points
    printed without their dot, each the next of a list a colon opens."""
    out: list[str] = []
    want = 0  # the point a dotless number may be: 1 after a colon, the next after a point
    for raw in body:
        m = re.match(r"^(\d{1,2})\s+(?=[а-я])", raw)
        line = f"{m.group(1)}. {raw[m.end() :]}" if m and want and int(m.group(1)) == want else raw
        p = re.match(r"^(\d{1,2})\.\s", line)
        if line.rstrip().endswith(":"):
            want = 1
        elif p and line.rstrip().endswith(";"):
            want = int(p.group(1)) + 1
        else:
            want = 0
        out.append(line)
    return out


_PARA_OPENS_RE = re.compile(r"^(?:(?:Чл\.|§)\s*\d+[а-я]?\.\s*)?\((\d+)\)\s")
_PARA_NEXT_RE = re.compile(r"(?<=[.;])\s+\((\d+)\)\s+(?=[А-Я„])")


def _paras_run_on(body: list[str]) -> list[str]:
    """„§ 4в. (1) Ремонтите … определено от Министерския съвет. (2) Министерският съвет …
    (3) … (4) …“ (ДВ бр. 55/2018, § 26 on ЗВ): the new text's алинеи run on in one line;
    each goes on a line of its own, at a place outside any quote (precision round 11)."""
    out: list[str] = []
    for line in body:
        m = _PARA_OPENS_RE.match(line)
        if m is None:
            out.append(line)
            continue
        want, pos = int(m.group(1)) + 1, 0
        for x in _PARA_NEXT_RE.finditer(line):
            if int(x.group(1)) != want:
                continue
            head = line[pos : x.start()]
            if line[: x.start()].count("„") != line[: x.start()].count("“"):
                continue
            out.append(head.strip())
            pos = x.start()
            want += 1
        out.append(line[pos:].strip())
    return out


def parse_payload(lines: list[str], anchor: Path, zone: Zone | None = None) -> list[PNode]:
    """Parse quoted new text into units placed under ``anchor``.

    ``anchor`` is the parent of the first unit (``чл. 20, ал. 1`` for a new т. 2).
    Text without a leading designator becomes a node with an empty path: the new
    wording of the target itself.
    """
    body = _paras_run_on(_dotless_points(_drop_subsections(strip_outer_quotes(lines))))
    # "„Правомощия на председателя на Държавната агенция за закрила на детето Чл. 17а. …"
    # (ДВ бр. 36/2003, § 12, ЗЗДет): the new article's heading and its first line run into
    # one paragraph in the material; the heading goes on a line of its own
    if body and (mh := _HEAD_RUN_IN_RE.match(body[0])) is not None:
        body = [mh.group("head"), mh.group("art"), *body[1:]]
    nodes: list[PNode] = []
    art: Path | None = None
    para: Path | None = None
    item: Path | None = None
    letter: Path | None = None
    pending: str | None = None
    chap: Path = ()
    #: the last number of a list nested in a т. ("64. „Юрисдикции …“ са: / 1. … / 2. …",
    #: ЗКПО ДР § 1, ДВ бр. 94/2010, § 22): its lines are the point's own text
    nested = 0
    for i, line in enumerate(body):
        nxt = body[i + 1] if i + 1 < len(body) else ""
        if m := _ART_RE.match(line):
            art = (Segment(t="art", n=int(m.group(1)), s=_sfx(m.group(2)), sup=_sup(m.group(3))),)
            para = item = letter = None
            rest = m.group(4)
            nodes.append(PNode(art, "", pending))
            pending = None
            if mp := _PARA_RE.match(rest):
                para = (*art, Segment(t="para", n=int(mp.group(1)), s=_sfx(mp.group(2))))
                nodes.append(PNode(para, mp.group(3)))
            else:
                nodes[-1].text = rest
        elif m := _SEC_RE.match(line):
            art = (
                Segment(t="sec", n=int(m.group(1)), s=_sfx(m.group(2)), sup=_sup(m.group(3)),
                        zone=zone),
            )  # fmt: skip
            para = item = letter = None
            rest = m.group(4)
            nodes.append(PNode(art, rest))
            if mp := _PARA_RE.match(rest):
                # "§ 12б. (1) Прехвърлителят …" (ДВ бр. 18/2021, § 1): its first алинея
                nodes[-1].text = ""
                para = (*art, Segment(t="para", n=int(mp.group(1)), s=_sfx(mp.group(2))))
                nodes.append(PNode(para, mp.group(3)))
        elif m := _PARA_RE.match(line):
            parent = art if art is not None else anchor
            para = (*parent, Segment(t="para", n=int(m.group(1)), s=_sfx(m.group(2))))
            item = letter = None
            nodes.append(PNode(para, m.group(3)))
        elif (m := _ITEM_RE.match(line)) and item is not None and nodes and (
            int(m.group(1)) == nested + 1
            and (nested or (item[-1].n > 1 and nodes[-1].path == item
                            and nodes[-1].text.rstrip().endswith(":")))
        ):  # fmt: skip
            nested = int(m.group(1))
            nodes[-1].text = f"{nodes[-1].text} {line}".strip()
        elif m := _ITEM_RE.match(line):
            nested = 0
            parent = para or art or anchor
            letter = None
            item = (*parent, Segment(t="item", n=int(m.group(1)), s=_sfx(m.group(2))))
            nodes.append(PNode(item, m.group(3)))
        elif m := _LETTER_RE.match(cyrillic_letter(line)):
            parent = item or para or art or anchor
            letter = (*parent, Segment(t="letter", n=letter_index(m.group(1))))
            nodes.append(PNode(letter, m.group(2)))
        elif (m := SUBLETTER_RE.match(line)) and (
            letter is not None or (anchor and anchor[-1].t == "letter" and not anchor[-1].s)
        ):
            # "„жж) за Обединеното кралство …: Англо-нормандски острови;“" (ДВ бр. 108/2007,
            # § 30, т. 1, б. „б“ on ЗДДС, § 1, т. 2, б. „а“ ДР): a подбуква of the буква
            # before it, or of the буква the new text goes into
            k = letter_index(m.group(1))
            nodes.append(PNode((*(letter or anchor), Segment(t="letter", n=k, s=k)), m.group(2)))
        elif (h := parse_heading(line)) is not None and RANK[h[0].t] < 0:
            # a раздел sits inside its глава (base slugs "glava-56/razdel-1"): nest it
            # under the глава this payload opened, or under the anchor's глава
            hp: Path = (h[0],)
            if in_annex(anchor):
                # "„Част трета / 1. Зърно …“" for an annex (ДВ бр. 18/2020, § 63, т. 2): a
                # part of the annex, and the points after it are its own
                up = art if art is not None and in_annex(art) else anchor
                hp = (*[s for s in up if RANK[s.t] < RANK[h[0].t]], h[0])
                art, para, item, letter = hp, None, None, None
            elif h[0].t == "section":
                ch = chap or tuple(s for s in anchor[:1] if s.t == "chapter")
                hp = (*ch, h[0])
            elif h[0].t == "chapter":
                chap = (h[0],)
            else:
                chap = ()
            nodes.append(PNode(hp, "", bare_title(h[1]) or None))
        elif (
            nodes
            and nodes[-1].heading is None
            and nodes[-1].path
            and RANK[nodes[-1].path[-1].t] < 0
            and not nodes[-1].text
        ):
            # "„Раздел Xa / Определяне и участие на наблюдатели … / Чл. 67а. …" (ДВ бр.
            # 62/2024, § 25): the line after a bare heading designator is its title
            nodes[-1].heading = line
        elif _ART_RE.match(nxt) and not line.endswith((".", ";", ":", ",")):
            pending = line  # article heading ("Временни мерки")
        elif nodes:
            nodes[-1].text = f"{nodes[-1].text} {line}".strip()
        else:
            nodes.append(PNode((), line))
    return nodes


#: The words an instruction replaces or deletes: "думите „X“ се заменят …", "думата „X“ се
#: заличава".
_EDITED_WORDS_RE = re.compile(
    r"(?:думите|думата)\s+„((?:[^„“]|„[^„“]*“)*)“\s+(?:се\s+)?(?:заменя|заличава)"
)

#: "ал. 1 т. 1": a designator followed by a deeper one without the comma between.
_COMMALESS_RE = re.compile(r"(\b(?:чл|ал|т)\.\s*\d+[а-я]?)\s+(?=(?:ал|т|б)\.\s*[\dа-я„])")

_SENTENCE_ORD = {"първо": 1, "второ": 2, "трето": 3, "четвърто": 4, "пето": 5, "шесто": 6}
#: Where a sentence ends: a full stop before a capital, not the stop of a place's
#: abbreviation („… и гр. Банкя, за които …“, ЗУЗСО, приложение, т. 6, колона 6; „ж.к.
#: Младост“, „бул. Цар Борис III“)
_SPLIT_RE = re.compile(
    r"(?<![\s(]гр\.)(?<![\s(]ж\.к\.)(?<![\s(]бул\.)(?<![\s(]ул\.)(?<=[.!?])\s+(?=[А-Я„(])"
)


def _last_clause(text: str, which: str) -> tuple[int, int, str] | None:
    """The last sentence of ``text`` as ДВ may count it, the part after a semicolon („…
    животните; в случаите, когато … .“), when ``which`` is one past the sentences the text
    has: (where the semicolon is, where the text ends, its final mark)."""
    starts = [0, *(m.end() for m in _SPLIT_RE.finditer(text))]
    k = _SENTENCE_ORD.get(which, 0)
    if k != len(starts) + 1:
        return None
    semis = [m.start() for m in re.finditer(r";\s+(?=\S)", text) if m.start() > starts[-1]]
    if len(semis) != 1:
        return None
    mark = re.search(r"[.;:]\s*$", text)
    return semis[0], len(text), mark.group(0).strip() if mark else ""


def _sentence_span(text: str, which: str) -> tuple[int, int] | None:
    starts = [0, *(m.end() for m in _SPLIT_RE.finditer(text))]
    spans = [
        (a, (starts[i + 1] if i + 1 < len(starts) else len(text))) for i, a in enumerate(starts)
    ]
    k = len(spans) if which == "последно" else _SENTENCE_ORD[which]
    return spans[k - 1] if 0 < k <= len(spans) else None


_NUMBER_RE = re.compile(r"\d+[а-я]?(?:\s*(?:[–-]|и)\s*\d+[а-я]?)?")
_DESIGNATOR = r"(?<![\w.])(?:чл\.|ал\.|т\.|§|алинея|алинеи|точка|точки|член|параграф)"
_CITES_RE = re.compile(r"(?<![\w.])(?:чл\.|ал\.|т\.|§|б\.|букв|точк|алине|член|параграф)", re.I)


#: Per-character folds for matching quoted old words against the text, so indices hold:
#: Latin/Cyrillic look-alikes; the dashes (ДВ until about 2010 prints "т. 4 и 5 - в"
#: where later amending acts quote "т. 4 и 5 – в"); the pronoun ѝ, printed й before the
#: 2012 orthography and ù in some later ДВ texts ("разрешаването ù").
#: (Latin "I" for the Cyrillic "І" of a Roman numeral: "раздел Iа" in ЗКИ чл. 56, ал. 3, т. 8,
#: "раздел Іа" in ДВ бр. 11/2020, § 74)
_HOMOGLYPHS = str.maketrans("ABCEHIKMOPTXaceopxy-—ùѝ", "АВСЕНІКМОРТХасеорху––йй")


def _capitals(text: str) -> bool:
    """A heading set in capitals, though the source may print a word or two of it in small
    letters ("УДЪРЖАН В друга държава - членка на ЕВРОПЕЙСКАТА ОБЩНОСТ")."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) >= 0.6 * len(letters)


def _fold(text: str) -> str:
    return text.translate(_HOMOGLYPHS)


_RANGE_ON_RE = re.compile(r"\d|\s*[–-]\s*\d")


def _cuts_number(text: str, end: int, needle: str) -> bool:
    """A needle ending in a number does not match inside a longer number or a range:
    „чл. 182а, ал. 1“ is not found in "ал. 12" nor in "ал. 1 – 4". A bare number ("числото
    „278“" in "278 - 278в", ДВ бр. 27/2009, § 64) may open a range."""
    if re.fullmatch(r"\d+", needle):
        return end < len(text) and text[end].isdigit()
    return needle[-1:].isdigit() and _RANGE_ON_RE.match(text, end) is not None


def _cuts_word(text: str, i: int, needle: str) -> bool:
    """Quoted words are whole words: „тълковник“ is not found in "тълковникът"; a quoted
    number is a whole number: „7“ is not found in "чл. 37" (ДВ бр. 11/2020, § 25), nor
    „278“ in "278в" (ДВ бр. 27/2009, § 64 on НПК чл. 35, ал. 2: "278 - 278в")."""
    j = i + len(needle)
    after = needle[-1:].isalpha() and j < len(text) and text[j].isalpha()
    if needle[-1:].isdigit() and j < len(text):
        lettered = re.match(r"[а-я](?![а-яА-Я])", text[j : j + 2]) is not None
        after = text[j].isdigit() or lettered
    before = i > 0 and (
        (needle[:1].isalpha() and text[i - 1].isalpha())
        or (needle[:1].isdigit() and text[i - 1].isdigit())
    )
    return after or before


def _tidy(text: str) -> str:
    t = re.sub(r"\s{2,}", " ", text)
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    t = re.sub(r",\s*,", ",", t)
    # deleting the last words of a sentence leaves the comma before them ("… направили,
    # а разноските … се заплащат …" with those words struck, ДВ бр. 55/2025)
    t = re.sub(r",(?=[.;])", "", t)
    t = re.sub(r"([;,:])\1+", r"\1", t)
    # new words that open a list replace the last words of a sentence: "… всяка заинтересовано
    # лице, като обхваща:" keeps no full stop after its colon (ДВ бр. 30/2018, § 31, ЗРАСРБ)
    t = re.sub(r":\s*[.;]$", ":", t)
    # the first item of a list struck: "по чл. 95 – 110, 115" with „95 – 110“ deleted (ДВ
    # бр. 74/2015, § 10) reads "по чл. 115"
    t = re.sub(r"\b(чл|ал)\.,\s*", r"\1. ", t)
    # the first words of a unit struck: "думите „член 68а, ал. 1 и 2, …“ се заличават" (ДВ
    # бр. 52/2007, § 7, т. 98, ЗППЦК чл. 221, ал. 1, т. 4) leaves the comma after them
    t = re.sub(r"^\s*,\s*", "", t)
    # new words that end on an abbreviation put before the full stop: „50 до 100 лв. за всяка
    # невнесена вноска“ replaced with „500 до 1000 лв.“ (ДВ бр. 110/1999, § 18, т. 19, ЗЗО
    # чл. 104) reads "… от 500 до 1000 лв.", one dot
    t = re.sub(r"\b(лв|г|хил|млн|млрд|бр|т|ал|чл)\.\.(?!\.)", r"\1.", t)
    return t.strip()


# --------------------------------------------------------------------------- state


@dataclass
class ActState:
    nodes: dict[str, Node] = field(default_factory=dict)
    next_lineage: int = 1
    enactments: int = 0
    #: Words just put in by an instruction (its raw text → (unit, new words)): a later
    #: edit in the same instruction reads the text as it stood before it.
    _put: dict[str, list[tuple[str, int, str]]] = field(default_factory=dict)
    #: The in-force day of the ops being applied (set by the timeline).
    today: str = ""
    #: Units kept aside because their number was taken (see :class:`Held`).
    held: list[Held] = field(default_factory=list)
    #: The act's earliest text is not available (ЗАНН: ДВ бр. 92/1969 and its amendments to
    #: 1987 are not online). A unit an op names that is not in the state, under a parent
    #: whose words are not known either, stood in the act before its first amendment we
    #: hold: it is put in, its words unknown (:meth:`_assume`). A number an amendment has
    #: already given a unit of its own (``created``) is never put in this way.
    unknown_base: bool = False
    #: Whether :meth:`_assume` puts units in (off for a trial run that only finds what the
    #: amendments create).
    assume: bool = True
    unknown_source: str = ""
    #: The act starts from a consolidated text (a seed), not its promulgated one: a unit's
    #: number there is no evidence that the act was promulgated with it.
    seeded: bool = False
    #: An annex, or a раздел of one, replaced or created whole (off where the recipe does not
    #: consolidate the act's annexes)
    whole_annexes: bool = True
    #: Zones retitled to another kind (ДЗР → ПЗР): a § named in the old zone is in the new one
    zone_alias: dict[str, str] = field(default_factory=dict)
    created: set[str] = field(default_factory=set)
    #: The list of a form (its row) an op of an amending § last named a point of, by the
    #: form and the §: its next point named alone is of the same list (:meth:`_form_point`)
    _form_list: dict[tuple[str, str, str], Path] = field(default_factory=dict)
    #: Words a replacement without „навсякъде“ changed at the first of several occurrences
    #: in a unit (slug -> [(old, new)]), for a later „навсякъде“ that reads them as changed
    first_only: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    #: The paths put in by :meth:`_assume`, in order.
    assumed: list[Path] = field(default_factory=list)
    #: Asked about every op that fails (the AI step applier, docs/AI-STEPS.md); None: off
    ai: StepRescuer | None = None
    #: A renumbering into a number its § leaves taken is a numbering clash in ДВ: the unit
    #: moved is kept aside there (set by :func:`apply_group` for that one op)
    aside: bool = False
    #: Sentences a law put in: (unit, the law's source id, the sentence's number), so that
    #: „досегашните изречения трето, четвърто и пето“ of the same law are the ones after it
    new_sentences: list[tuple[str, str, int]] = field(default_factory=list)

    # -- construction ---------------------------------------------------------------

    @classmethod
    def from_parsed(cls, act: ParsedAct, source: str) -> ActState:
        st = cls()
        for u in act.units:
            st.nodes[u.slug] = Node(
                path=u.path,
                # a cell of an annex's table keeps its lines (paragraphs, the values of its
                # sub-rows) apart
                text=("\n" if u.path and u.path[-1].t == "col" else " ").join(u.text_lines),
                heading=u.heading,
                lineage=st._fresh(),
                change=Change("enacted", source),
                parent=u.parent,
            )
        return st

    def _clashes(self, occ: Node, source: str, new: bool = False) -> bool:
        """``occ`` holds a number another law (``source``) now gives a unit of its own, and
        ``occ`` was itself created by a law shortly before: a numbering clash in ДВ. A unit
        the law calls new ("В чл. 30, ал. 1 се създава нова т. 11", ДВ бр. 63/2025, § 98,
        ЗКФН, where т. 11 has stood since 2016 and the § renumbers nothing) clashes with any
        unit an earlier law put at that number."""
        if not (occ.since and self.today and occ.change and occ.change.source != source):
            return False
        if new:
            return True
        days = (_dt.date.fromisoformat(self.today) - _dt.date.fromisoformat(occ.since)).days
        return 0 <= days <= CLASH_DAYS

    def _hold(self, root: Path, nodes: list[Node], step: Step, occ: Node) -> None:
        src = occ.change.source if occ.change else "?"
        clash = f"{path_slug(root)} is also {src}'s {occ.slug} (from {occ.since})"
        self.held.append(Held(root, nodes, step, clash))
        step.warnings.append(f"numbering clash: {clash}; kept aside until a later law numbers it")

    def unplaced(self) -> None:
        """Units kept aside that no later law numbered: their steps did not take effect."""
        for h in self.held:
            h.step.ok = False
            h.step.reason = f"numbering clash never resolved: {h.clash}"
        self.held = []

    def _fresh(self) -> int:
        n = self.next_lineage
        self.next_lineage += 1
        return n

    def _enact(self) -> int:
        self.enactments += 1
        return self.enactments

    # -- queries ----------------------------------------------------------------------

    def get(self, path: Path) -> Node | None:
        return self.nodes.get(path_slug(path))

    def live(self, path: Path) -> Node | None:
        n = self.get(path)
        return n if n is not None and n.status == "live" else None

    def subtree(self, path: Path) -> list[Node]:
        return sorted(
            (n for n in self.nodes.values() if is_prefix(path, n.path)),
            key=lambda n: order_key(n.path),
        )

    def _members(self, path: Path) -> list[Node]:
        """The units under a heading by parent ("Глава двадесет и шеста с чл. 368 и 369 се
        отменя", ДВ бр. 32/2010): its articles and sections, with their own units."""
        if not path or RANK[path[-1].t] >= 0:
            return []
        head = path_slug(path)
        under = {head}
        changed = True
        while changed:
            changed = False
            for n in self.nodes.values():
                if n.parent in under and n.slug not in under:
                    under.add(n.slug)
                    changed = True
        tops = [n for n in self.nodes.values() if n.slug in under and n.slug != head]
        return [m for n in tops for m in self.subtree(n.path)]

    def ordered(self) -> list[Node]:
        """Units in document order; headings sit just before their first article."""
        arts = sorted(
            (n for n in self.nodes.values() if not _is_heading(n)), key=lambda n: order_key(n.path)
        )
        out: list[Node] = []
        heads = [n for n in self.nodes.values() if _is_heading(n)]
        placed: set[str] = set()
        for a in arts:
            if len(a.path) == 1 and a.parent:
                chain = _heading_chain(self, a.parent)
                for h in chain:
                    if h.slug not in placed:
                        out.append(h)
                        placed.add(h.slug)
            out.append(a)
        out += [h for h in heads if h.slug not in placed]
        return _table_order(out)

    # -- annex tables -------------------------------------------------------------------

    def _former_sentence(self, op: AmendOp, change: Change, step: Step) -> AmendOp:
        """ "а) след изречение второ се създава ново изречение трето: „…“; б) досегашните
        изречения трето, четвърто и пето се заличават." (ДВ бр. 31/2018, § 21, т. 3 on
        ЗУЗСО): „досегашните“ are numbered as before the law; a sentence the same law put in
        before them moves them down one. (A sentence named by the number it takes, „…
        става изречение пето и в него …“, is not moved.)"""
        if (
            op.sentence not in _SENTENCE_ORD
            or len(op.targets) != 1
            or not re.search(r"\bдосегашн\w+\s+изречени", op.raw, re.I)
            or re.search(r"\bстава\s+изречение", op.raw)
        ):
            return op
        slug = path_slug(op.targets[0])
        k = _SENTENCE_ORD[op.sentence or ""]
        for i in sorted(
            i for s, src, i in self.new_sentences if s == slug and src == change.source
        ):
            if i <= k:
                k += 1
        word = next((w for w, n in _SENTENCE_ORD.items() if n == k), None)
        if word is None or word == op.sentence:
            return op
        step.warnings.append(f"изречение {op.sentence} before this law is изречение {word} now")
        return replace(op, sentence=word)

    def _has_table(self, annex: Path) -> bool:
        return any(
            n.path[: len(annex)] == annex and any(s.t == "col" for s in n.path)
            for n in self.nodes.values()
        )

    def table_rows(self, annex: Path) -> list[Node]:
        """The rows of an annex's table in its order (numbered rows and rows without a
        number, as :meth:`ordered` places them)."""
        k = len(annex) + 1
        return [n for n in self.ordered() if len(n.path) == k and n.path[: len(annex)] == annex
                and n.path[-1].t in ("item", "row")]  # fmt: skip

    def _tabled(self, op: AmendOp, change: Change) -> AmendOp:
        """An op on an annex's table (ДВ бр. 31/2018, § 21 on ЗУЗСО): the row named by its
        words („на ред „Група …““) or by the row before it („Точки 1 – 9 след досегашната т.
        68“) put in its place. On an annex the act does not have as a table, a cell named is
        read as before tables were modelled: an edit not read (``unparsed``), on the row."""
        cols = any(s.t == "col" for x in op.targets for s in x)
        named = any(NAMED_ROW in x for x in op.targets)
        if not cols and not named:
            return op
        annex = op.targets[0][:1]
        if named and not cols and op.row_after is None and not self._has_table(annex):
            # "в секция „Прилагам следните документи:“ … 2. Точка 4 се отменя." (ДВ бр.
            # 80/2017, § 7 on ППЗАДС): a list of a form, named by the line that leads it; a
            # section of a form that is no list („В секция „Идентификационен номер“ след
            # думите …“, бр. 2/2016, § 83) is a place in the form's words
            try:
                row: Segment | None = self._form_row(annex, op)
            except StepError:
                if op.kind in ("replace", "insert", "repeal", "renumber") and all(
                    x[-1] == NAMED_ROW for x in op.targets
                ):
                    # "Текстът след секция „Моля да бъда регистриран …:“ се изменя така:"
                    # (ДВ бр. 2/2016, § 62 on ППЗАДС): a part of the form's words, not the form
                    raise
                row = None
            return replace(
                op,
                targets=[tuple(s for s in (row if s == NAMED_ROW else s for s in x) if s)
                         for x in op.targets],
            )  # fmt: skip
        if not self._has_table(annex):
            if named:
                raise StepError(f"{path_slug(annex)} has no table with a row named so")
            cut = [x[: next(i for i, s in enumerate(x) if s.t == "col")]
                   if any(s.t == "col" for s in x) else x for x in op.targets]  # fmt: skip
            if op.kind == "unparsed":
                return replace(op, targets=cut)
            cut = [x for x in cut if len(x) > 1]
            if op.kind in ("replace", "insert", "repeal") or not cut:
                return replace(op, kind="unparsed", targets=cut, note="annex column")
            # "част IV, т. 4, колона първа думите „…“ се заличават" (ДВ бр. 61/2014 on ЗПК):
            # words, in the row's text
            return replace(op, targets=cut)
        if not named:
            return op
        row = self._named_row(annex, op, change)
        return replace(
            op,
            targets=[tuple(row if s == NAMED_ROW else s for s in x) for x in op.targets],
        )

    def _form_rows(self, annex: Path) -> list[Node]:
        """The lists of a form (:func:`murtvi.parse.structure._form_lists`): its rows
        without a number, in order."""
        return sorted((n for n in self.nodes.values() if n.status == "live"
                       and len(n.path) == len(annex) + 1 and n.path[: len(annex)] == annex
                       and n.path[-1].t == "row"), key=lambda n: n.path[-1].n)  # fmt: skip

    def _form_row(self, annex: Path, op: AmendOp) -> Segment:
        """The list of a form named by the line that leads it: that line as ДВ quotes it,
        or one it begins („секция „Прилагам следните документи:““ for „Прилагам следните
        документи съгласно чл. 57б, ал. 6 ЗАДС:“), or that begins it."""
        want = _row_key(op.row or "")
        rows = self._form_rows(annex)
        keys = [(_row_key(n.text), n) for n in rows]
        hits = [n for k, n in keys if k == want]
        if not hits and want:
            # the name as ДВ quotes it may hold the line before the list's own („На основание
            # чл. 57в, ал. 1 ЗАДС моля да бъда регистриран … Предоставям Ви следната
            # информация:“, ДВ бр. 25/2019, § 41), or the start of it
            hits = [n for k, n in keys if k and (k in want or want in k)]
        if not hits and want:
            # "Прилагам следните документи:" for "Прилагам съгласно чл. 58г, ал. 2 следните
            # документи:" (ДВ бр. 25/2019, § 44): every word of the name, in order
            words = want.split()
            hits = [n for k, n in keys
                    if k and regex_words(words).search(k) is not None]  # fmt: skip
        if not hits and want:
            # the name as it stood before an edit of the same § („думите „съгласно чл. 58а,
            # ал. 1“ се заменят със „съгласно чл. 58а, ал. 2“ и …“, ДВ бр. 25/2019, § 43): the
            # list whose words are most of the name's, by far
            w = set(want.split())
            score = sorted(((len(w & set(k.split())) / len(w), n) for k, n in keys),
                           key=lambda x: -x[0])  # fmt: skip
            if score and score[0][0] >= 0.8 and (len(score) < 2 or score[1][0] < 0.5):
                hits = [score[0][1]]
        if len(hits) != 1:
            raise StepError(f"list „{op.row}“ found {len(hits)}× in {path_slug(annex)}")
        return hits[0].path[-1]

    def _named_row(self, annex: Path, op: AmendOp, change: Change) -> Segment:
        rows = self.table_rows(annex)
        if op.row_after is not None:
            at = self.get(op.row_after)
            # "след досегашната т. 68": the row under the number it had when the law began
            moved = [n for n in rows if n.change is not None and n.change.prev == op.row_after
                     and n.change.source == change.source]  # fmt: skip
            anchor = moved[0] if moved else at
            if anchor is None or anchor not in rows:
                raise StepError(f"{path_slug(op.row_after)} does not exist")
            after = rows[rows.index(anchor) + 1 :]
            nxt = next((n for n in after if n.path[-1].t == "row"), None)
            if nxt is None:
                raise StepError(f"no row without a number after {path_slug(op.row_after)}")
            return nxt.path[-1]
        want = _row_key(op.row or "")
        if not want:
            raise StepError(f"a row of {path_slug(annex)} named, its name not read")
        hits = [n for n in rows if _row_key(self._row_name(n)) == want]
        if len(hits) != 1:
            raise StepError(f"row „{op.row}“ found {len(hits)}× in {path_slug(annex)}")
        return hits[0].path[-1]

    def _row_name(self, row: Node) -> str:
        first = self.get((*row.path, Segment(t="col", n=1)))
        return row.heading or (first.text if first is not None else "")

    def _table_row(self, op: AmendOp, change: Change, step: Step) -> None:
        """ "Създава се нов ред т. 11а: „…“, като в нея в колона 6 се вписва текстът „…“, …"
        (ДВ бр. 31/2018, § 21, т. 15 on ЗУЗСО): the row and its cells; in its group, after
        the row before it."""
        (path,) = op.targets
        if (n := self.get(path)) is not None and n.status == "live":
            raise StepError(f"{n.slug} already exists")
        annex = path[:-1]
        before = [r for r in self.table_rows(annex)
                  if r.path[-1].t == "item" and order_key(r.path) < order_key(path)]  # fmt: skip
        parent = before[-1].parent if before else path_slug(annex)
        enact = self._enact()

        def put(p: Path, text: str, parent: str | None) -> None:
            node = Node(path=p, text=text, lineage=self._fresh(), consolidation="derived",
                        change=replace(change, type="inserted"), parent=parent,
                        enactment=enact, since=self.today)  # fmt: skip
            self.nodes[node.slug] = node
            step.touched.append(node.slug)

        put(path, "", parent)
        for line in op.payload:
            m = re.match(r"^⟦клетка\s+(\d+)⟧\s*(.*)$", line)
            if m is None:
                raise StepError(f"a row's cell not understood: {line[:60]}")
            put((*path, Segment(t="col", n=int(m[1]))), m[2].strip(), path_slug(path))

    def _cell_text(self, op: AmendOp, change: Change, step: Step) -> None:
        """A cell's words, new or replaced whole: „В колона 6 на ред „Урбанизирани
        територии“ се създава нов текст: „1. …““, „В т. 44, колона 6 текстът се изменя така:
        „…““ (ДВ бр. 31/2018, § 21 on ЗУЗСО). A cell's words are its lines as written, points
        and all: a cell holds no units."""
        (path,) = op.targets
        lines = strip_outer_quotes(self._payload(op))
        if not lines and op.new is not None:
            lines = [op.new]
        if not lines:
            raise StepError("no new text")
        row = self.live(path[:-1])
        if row is None:
            raise StepError(f"parent {path_slug(path[:-1])} does not exist")
        text = "\n".join(lines)
        n = self.get(path)
        if n is None or n.status != "live":
            if op.kind == "replace" and n is None:
                raise StepError(f"{path_slug(path)} does not exist")
            node = Node(path=path, text=text, lineage=self._fresh(), consolidation="derived",
                        change=replace(change, type="inserted"), parent=row.slug,
                        enactment=self._enact(), since=self.today)  # fmt: skip
            self.nodes[node.slug] = node
            step.touched.append(node.slug)
            return
        if op.kind == "insert" and n.text.strip():
            raise StepError(f"{n.slug} has words already")
        n.text = text
        n.enactment = self._enact()
        self._touch(n, change, step)

    def nearest(self, path: Path) -> Node | None:
        for k in range(len(path), 0, -1):
            if (n := self.get(path[:k])) is not None:
                return n
        return None

    # -- apply ------------------------------------------------------------------------

    def apply(self, op: AmendOp, change: Change) -> Step:
        step = Step(op=op, source=change.source, ok=True)
        resolved: AmendOp | None = None
        if op.note and "redundant" in op.note.split("; "):
            # the recipe records that an earlier law already did this (#120)
            step.warnings.append("expected no-op: an earlier law already made this change")
            return step
        if (
            not op.targets
            and not op.everywhere
            and op.kind in ("replace", "replace-words", "append-words", "insert-words",
                            "delete-words")
            and _ACT_TITLE_RE.search(op.raw)
        ):  # fmt: skip
            # "Наименованието на закона се изменя така: „Закон за …“" (ДВ бр. 82/2009, § 1,
            # ЗБЛД), "В наименованието на закона думата „препарати“ се заменя със „смеси“"
            # (ДВ бр. 63/2010, § 1, ЗЗВВХВС): the act's title is no unit; the act is published
            # under the title it has now (bulk.census), and the step names the change
            step.warnings.append("the act's title changed: not a unit, nothing to apply")
            return step
        if op.kind == "provision" and op.note == "graphic image":
            # ДВ бр. 33/1999, § 2 (ЗДПНЗРБ): an annex's image to be redrawn, no words changed
            step.warnings.append("an image of an annex to be redrawn: no words change")
            return step
        tabled = op
        try:
            tabled = self._tabled(op, change)
            zoned = self._former_sentence(tabled, change, step)
            handler = _HANDLERS.get(zoned.kind)
            if handler is None:
                raise StepError(f"op kind '{zoned.kind}' cannot be applied")
            if _is_cell_text(zoned):
                handler = ActState._cell_text
            elif zoned.kind == "insert" and zoned.note == "table row":
                handler = ActState._table_row
            zoned = self._zoned(zoned, change)
            zoned = self._parted(zoned)
            zoned = self._sectioned(zoned)
            zoned = self._form_point(zoned, change)
            if self.unknown_base:
                if self.assume:
                    self._assume(zoned)
                self._needs_words(zoned)
            resolved = self._resolved(zoned, step)
            handler(self, resolved, change, step)
            if self.held and resolved.kind in ("replace", "repeal") and not resolved.sentence:
                self.drop_held_under(list(resolved.targets), step)
            if any(h.aside for h in self.held):
                self._settle_aside(step)
        except StepError as e:
            if self.ai is None or not self.ai.rescue(
                self, op, resolved=resolved, change=change, step=step, reason=str(e)
            ):
                step.ok = False
                step.reason = str(e)
                # the op as its table resolved it (an annex's column read as before tables
                # were modelled is marked as then)
                self.mark_partial(tabled, change, step)
        if self.unknown_base:
            self.created.update(
                s for s in step.touched
                if (n := self.nodes.get(s)) is not None and n.change is not None
                and n.change.type in ("inserted", "renumbered")
            )  # fmt: skip
        return step

    def _form_point(self, op: AmendOp, change: Change) -> AmendOp:
        """„В т. 1 думите „свидетелство за съдимост …“ се заменят …“ in a form with two
        numbered lists, each a row named by the line that leads it
        (:func:`murtvi.parse.structure._form_lists`; ДВ бр. 60/2018, § 34 on ППЗАДС,
        приложение № 7в): the point of the list that has it, or, when both have it, of the
        one whose point holds the words; a new point goes after the last of the list that
        has the point before it and not this one. Else the op is left as it is."""
        if not op.targets or (op.kind == "renumber" and not op.to):
            return op

        def rows(annex: Segment) -> list[Path]:
            # a form's lists, or the раздели of an annex whose points they hold („В
            # приложение № 9д, т. 2 след думите …“, ДВ бр. 13/2017, § 31 on ППЗАДС, where т.
            # 2 is in раздел I „Задължение на поръчителя“)
            return [n.path for n in self.nodes.values()
                    if n.status == "live" and len(n.path) == 2 and n.path[0] == annex
                    and n.path[1].t in ("row", "section")]  # fmt: skip

        def text(path: Path) -> str:
            return " ".join(n.text for n in self.subtree(path) if n.status == "live")

        def pick(t: Path) -> Path | None:
            if (
                len(t) < 2
                or t[0].t != "annex"
                or t[1].t != "item"
                or self.live(t) is not None
                or self._has_table(t[:1])
            ):
                return None
            rs = rows(t[0])
            if not rs:
                return None
            if op.kind == "insert" and len(t) == 2:
                prev = (t[1].n, t[1].s - 1) if t[1].s else (t[1].n - 1, 0)
                cands = [
                    r
                    for r in rs
                    if self.live((*r, *t[1:])) is None
                    and any(
                        (n.path[-1].n, n.path[-1].s) == prev
                        for n in self.nodes.values()
                        if n.status == "live" and n.path[:-1] == r and n.path[-1].t == "item"
                    )
                ]
            else:
                cands = [r for r in rs if self.live((*r, *t[1:])) is not None]
            words = [w for w in (op.old, op.anchor) if w]
            if len(cands) > 1 and words:
                cands = [r for r in cands if all(w in text((*r, *t[1:])) for w in words)]
            last = self._form_list.get((change.source, change.by_label, path_slug(t[:1])))
            if len(cands) > 1 and last in cands:
                # "1. В т. 1 думите „свидетелство за съдимост …“ се заменят … 2. Точка 9 се
                # отменя." (ДВ бр. 60/2018, § 30 on ППЗАДС, приложение № 5): the list the §
                # has just named a point of
                cands = [last]
            if len(cands) != 1:
                return None
            self._form_list[(change.source, change.by_label, path_slug(t[:1]))] = cands[0]
            return (*cands[0], *t[1:])

        for t in op.targets:
            if len(t) >= 3 and t[0].t == "annex" and t[1].t == "row" and t[1] != NAMED_ROW:
                # a list named by its words: the next point named alone is of it too
                self._form_list[(change.source, change.by_label, path_slug(t[:1]))] = t[:2]
        got = [pick(t) for t in op.targets]
        if not any(got):
            return op
        targets = [g or t for g, t in zip(got, op.targets, strict=True)]
        to = op.to
        if op.kind == "renumber" and len(op.to) == len(op.targets):
            # "Досегашните т. 4 – 6 стават съответно т. 3 – 5" in the list of the old ones
            to = [(*g[:2], *d[1:]) if g and len(d) >= 2 and d[0] == g[0] else d
                  for g, d in zip(got, op.to, strict=True)]  # fmt: skip
        return replace(op, targets=targets, to=to)

    def _sectioned(self, op: AmendOp) -> AmendOp:
        """„Досегашният раздел IV … става раздел V.“ with no глава named (ДВ бр. 24/2004, § 44
        on ЗМПВВППРБ): the раздел of the one глава that has it (precision round 11)."""
        if (
            op.kind not in ("renumber", "replace", "repeal")
            or not op.targets
            or len(op.targets[0]) != 1
            or op.targets[0][0].t != "section"
            or self.get(op.targets[0]) is not None
        ):
            return op
        seg = op.targets[0][0]
        cands = {n.path[:-1] for n in self.nodes.values()
                 if n.status == "live" and len(n.path) >= 2 and n.path[-1] == seg
                 and n.path[-2].t == "chapter"}  # fmt: skip
        if len(cands) > 1:
            # „Наименованието на раздел V се изменя така: „Държавен надзор върху дейността по
            # доброволно здравно осигуряване““ (ДВ бр. 8/2003, § 12 on ЗЗО): of the глави with a
            # раздел V, the one an amending law created (бр. 107/2002, § 77, in глава трета);
            # main renamed глава втора's раздел V „Здравноосигурителни вноски“ instead
            made = {n.path[:-1] for n in self.nodes.values()
                    if n.status == "live" and len(n.path) >= 2 and n.path[-1] == seg
                    and n.path[:-1] in cands and n.change is not None
                    and n.change.type == "inserted"}  # fmt: skip
            cands = made if len(made) == 1 else cands
        if len(cands) != 1:
            return op
        pre = cands.pop()

        def put(ts: list[Path]) -> list[Path]:
            return [(*pre, *t) if len(t) == 1 and t[0].t == "section" else t for t in ts]

        return replace(op, targets=put(list(op.targets)), to=put(list(op.to)))

    def _parted(self, op: AmendOp) -> AmendOp:
        """An act whose parts each number their chapters from „Глава първа“ (ЗПБ): a chapter
        or a раздел named without its part („Наименованието на раздел II от глава втора на
        Част втора“, ДВ бр. 70/2008, § 37; „В част втора, глава първа наименованието на раздел
        II“, бр. 100/2010, § 33) is read in the part and chapter the instruction names
        (precision round 11)."""
        if not op.targets:
            return op
        # only an act whose parts number their chapters anew: one chapter number under two
        # parts (not КЗ, whose chapters run on through its parts, some of them nested)
        seen: dict[tuple[int, int], set[int]] = {}
        for n in self.nodes.values():
            if len(n.path) == 2 and n.path[0].t == "part" and n.path[1].t == "chapter":
                seen.setdefault((n.path[1].n, n.path[1].s), set()).add(n.path[0].n)
        if not any(len(v) > 1 for v in seen.values()):
            return op
        part = chap = None
        if (mp := _PART_NAMED_RE.search(op.raw)) is not None:
            part = parse_heading(f"част {mp.group(1)}")
        for mc in _CHAPTER_NAMED_RE.finditer(op.raw):
            chap = parse_heading(f"глава {mc.group(1)}")
            break
        out: list[Path] = []
        for t in op.targets:
            if not t or t[0].t not in ("part", "chapter", "section") or self.get(t) is not None:
                out.append(t)
                continue
            segs = [x for x in t if x.t not in ("part", "chapter", "section")]
            heads = [x for x in t if x.t in ("part", "chapter", "section")]
            p_ = next((x for x in heads if x.t == "part"), part[0] if part else None)
            c_ = next((x for x in heads if x.t == "chapter"), None)
            r_ = next((x for x in heads if x.t == "section"), None)
            if c_ is None and r_ is not None and chap is not None:
                c_ = chap[0]
            if p_ is None or c_ is None:
                out.append(t)
                continue
            cand = (p_, c_, *((r_,) if r_ is not None else ()), *segs)
            parent_ok = self.get(cand[:-1]) is not None if op.kind == "insert" else True
            out.append(cand if (self.get(cand) is not None or (op.kind == "insert" and
                                                                parent_ok)) else t)  # fmt: skip
        return replace(op, targets=out) if out != list(op.targets) else op

    def _zoned(self, op: AmendOp, change: Change | None = None) -> AmendOp:
        """ "В § 1 се правят …" in an amending правилник (ДВ бр. 3/2007, § 11, ППЗДДС): a §
        named without its zone is that of the one zone that has it."""

        def zones_of(n: int, s: int) -> set[str]:
            return {
                x.path[0].zone
                for x in self.nodes.values()
                if len(x.path) == 1 and x.path[0].t == "sec" and x.path[0].zone
                and (x.path[0].n, x.path[0].s) == (n, s)
            }  # fmt: skip

        def fill(p: Path, zone: str | None = None) -> Path:
            if not p or p[0].t != "sec" or p[0].zone is not None:
                return p
            if zone is None and self.get(p[:1]) is not None:
                # a § of the act's body, outside any zone ("§ 1" of ЗАНН's глава
                # „Изменение на други закони“, beside the ДР's § 1 of 2011)
                return p
            if zone is None:
                zones = zones_of(p[0].n, p[0].s)
                if not zones and op.kind == "insert" and len(p) == 1:
                    # "Създават се параграфи 13 – 21" (ДВ бр. 101/2006, § 50, ППЗДДС): new §§
                    # follow the § before them, in its zone
                    zones = zones_of(p[0].n - 1, 0) if p[0].s == 0 else zones_of(p[0].n, 0)
                if len(zones) > 1 and op.kind == "renumber" and change is not None:
                    # "Досегашните §1 и 2 стават съответно §2а и 2б." (ДВ бр. 71/2003, § 6,
                    # ЗСКИ) the § before it created a ДР with a § 1 and 2: "досегашните" are
                    # the §§ the law found, not the ones it just made
                    zones = {
                        x.path[0].zone
                        for x in self.nodes.values()
                        if len(x.path) == 1 and x.path[0].t == "sec" and x.path[0].zone in zones
                        and (x.path[0].n, x.path[0].s) == (p[0].n, p[0].s)
                        and not (x.change and x.change.source == change.source
                                 and x.change.type == "inserted")
                    }  # fmt: skip
                if not zones and self.unknown_base:
                    # an act whose earliest text is not available: a § we hold nothing of
                    # is read in the ДР, the one zone such an act has in the corpus (ЗАНН's
                    # §§ of 1969 under „Изменение на други закони“; the kernel knows a §
                    # only in a zone)
                    zones = {"dr"}
                if len(zones) != 1:
                    return p
                zone = zones.pop()
            return (p[0].model_copy(update={"zone": zone}), *p[1:])

        if self.zone_alias:
            # "В раздела „Заключителна разпоредба“ … 1. Заглавието … „Преходни и заключителни
            # разпоредби“ … 3. Досегашният § 1 става § 4" (ДВ бр. 87/1995): the zone retitled
            def alias(p: Path) -> Path:
                if (p and p[0].t == "sec" and p[0].zone in self.zone_alias
                        and not any(n.path[0].zone == p[0].zone for n in self.nodes.values()
                                    if n.path and n.path[0].t == "sec")):  # fmt: skip
                    return (p[0].model_copy(update={"zone": self.zone_alias[p[0].zone]}), *p[1:])
                return p

            op = replace(op, targets=[alias(t) for t in op.targets], to=[alias(t) for t in op.to])
        made: str | None = None
        if op.kind == "insert" and (
            zr := re.search(
                r"(?:се\s+създава(?:т)?|[Сс]ъздава(?:т)?\s+се)\b[^„:]*?„([^“]*разпоредб[аи])“",
                op.raw,
            )
        ):
            # "След чл. 14 се създават „Допълнителни разпоредби“ с нови § 1 и 2:" (ДВ бр.
            # 71/2003, § 5, ЗСКИ), in an act whose ПЗР has a § 1 too: the zone created; "Създава
            # се нов § 1 като „Допълнителна разпоредба“:" (ДВ бр. 33/2000, § 40, ЗТТИ)
            made = parse_zone(zr.group(1))
        targets: list[Path] = []
        for t in op.targets:
            got = fill(t, made)
            if (
                got is t
                and op.kind == "insert"
                and targets
                and t
                and t[0].t == "sec"
                and targets[-1]
                and targets[-1][0].t == "sec"
                and targets[-1][0].zone
            ):
                got = fill(t, targets[-1][0].zone)  # the next of the new §§, the same zone
            targets.append(got)
        z = next((t[0].zone for t in targets if t and t[0].t == "sec"), None)
        to = [fill(t, z) for t in op.to]
        if targets == list(op.targets) and to == list(op.to):
            return op
        return replace(op, targets=targets, to=to)

    def _no_para(self, t: Path) -> Path:
        """ "В чл. 1, ал. 1 … се създава нова т. 7" (ДВ бр. 8/2023, § 1, ЗПФИ), where чл. 1
        has no алинеи: its points are the article's own."""
        if (
            len(t) >= 3
            and t[0].t == "art"
            and t[1].t == "para"
            and t[1].n == 1
            and t[1].s == 0
            and self.get(t[:2]) is None
            and self.live(t[:1]) is not None
            and not any(
                len(n.path) > 1 and n.path[0] == t[0] and n.path[1].t == "para"
                for n in self.nodes.values()
            )
        ):
            return (t[0], *t[2:])
        return t

    def _resolved(self, op: AmendOp, step: Step) -> AmendOp:
        """Targets as they exist: an elided ал. ("В чл. 6, т. 1" where only ал. 1 has
        points) is filled in when exactly one reading names a unit; "в текста преди
        т. 1" becomes the lead-in of т. 1's parent."""
        if any(len(t) >= 3 and t[1].t == "para" for t in [*op.targets, *op.to]):
            op = replace(op, targets=[self._no_para(t) for t in op.targets],
                         to=[self._no_para(t) for t in op.to])  # fmt: skip
        if op.kind in ("insert", "renumber"):
            return op
        if op.ranges:
            op = replace(op, targets=self._range_members(op), ranges=[])
        lead = bool(op.note and "lead text" in op.note)
        out: list[Path] = []
        for t in op.targets:
            r = self._resolve(t, step)
            out.append(r[:-1] if lead and len(r) > 1 else r)
        return replace(op, targets=out)

    def _paraless(self, targets: list[Path]) -> Node | None:
        """The article that new алинеи from ал. 2 on go into, if it has none yet but has
        text or points of its own: "Създава се ал. 2" there makes its text ал. 1."""
        t0 = targets[0]
        if len(t0) < 2 or t0[-1].t != "para" or t0[-1].n < 2 or t0[-1].s:
            return None
        if not all(len(t) == len(t0) and t[:-1] == t0[:-1] and t[-1].t == "para" for t in targets):
            return None
        art = self.live(t0[:-1])
        if art is None or art.path[-1].t not in ("art", "sec"):
            return None
        kids = [n for n in self.nodes.values() if n.status == "live" and n.parent == art.slug]
        if any(k.path[-1].t == "para" for k in kids):
            return None
        if any(self.get((*art.path, Segment(t="para", n=k))) is not None for k in (1, 2)):
            return None  # it had алинеи once: they were repealed, not never there
        return art if (art.text or any(k.path[-1].t == "item" for k in kids)) else None

    def _elided_para(self, targets: list[Path]) -> list[Path] | None:
        """ "В § 1 … се създават т. 95 – 98" (ДВ бр. 51/2022, § 21, ЗПФИ ДР) after бр. 25/2022
        made § 1's text its ал. 1: the points go on the list they continue, the one алинея
        whose last point is the one before them."""
        t0 = targets[0]
        if len(t0) < 2 or t0[-1].t != "item" or self.live(t0[:-1]) is None:
            return None
        parent = t0[:-1]
        if any(n.status == "live" and n.path[:-1] == parent and n.path[-1].t == "item"
               for n in self.nodes.values()):  # fmt: skip
            return None
        prev = t0[-1].n - 1
        paras = {
            n.path[: len(parent) + 1]
            for n in self.nodes.values()
            if n.status == "live" and len(n.path) == len(parent) + 2
            and n.path[: len(parent)] == parent and n.path[len(parent)].t == "para"
            and n.path[-1].t == "item" and n.path[-1].n == prev and n.path[-1].s == 0
        }  # fmt: skip
        if len(paras) != 1 or not all(len(t) == len(t0) and t[:-1] == parent for t in targets):
            return None
        (para,) = paras
        return [(*para, t[-1]) for t in targets]

    def _moved_today(self, targets: list[Path]) -> list[Path] | None:
        """ "В чл. 1, ал. 2 се създават т. 8 и 9" (ДВ бр. 54/2025, § 7, ЗКИ), in force on
        1.01.2026, the day бр. 70/2024 makes ал. 2 ал. 3 and creates a new ал. 2 with no
        points: the points continue the list of the unit renumbered that day, whose last
        point is the one before them."""
        t0 = targets[0]
        if len(t0) < 2 or t0[-1].t != "item" or t0[-1].n < 2 or t0[-1].s != 0:
            return None
        parent = t0[:-1]
        if self.live(parent) is None or not all(t[:-1] == parent for t in targets):
            return None
        prev = (*parent, t0[-1].model_copy(update={"n": t0[-1].n - 1}))
        if self.live(prev) is not None or self.get(t0) is not None:
            return None
        moved = [
            n for n in self.nodes.values()
            if n.status == "live" and n.since == self.today and n.change is not None
            and n.change.type == "renumbered" and n.change.prev == parent
        ]  # fmt: skip
        if len(moved) != 1:
            return None
        dst = moved[0].path
        if self.live((*dst, prev[-1])) is None or self.get((*dst, t0[-1])) is not None:
            return None
        return [(*dst, t[-1]) for t in targets]

    def _nested_heading(self, t: Path) -> Path | None:
        """ "Досегашният дял четвърти … се отменя" (ДВ бр. 25/2022, § 38, ЗПФИ), with no част
        named: the one дял четвърти of the act, wherever it nests ("chast-2/dyal-4")."""
        if len(t) != 1 or RANK[t[0].t] >= 0 or t[0].t == "part":
            return None
        hits = [n.path for n in self.nodes.values()
                if len(n.path) > 1 and n.path[-1] == t[0]
                and all(RANK[x.t] < 0 for x in n.path)]  # fmt: skip
        return hits[0] if len(hits) == 1 else None

    def _range_members(self, op: AmendOp) -> list[Path]:
        """The targets, each lettered range („чл. 388с – 388ч“) filled with the units the
        act has between its ends, in order (#33)."""
        out = list(op.targets)
        for a, b in op.ranges:
            lo, hi = (a[-1].n, a[-1].s), (b[-1].n, b[-1].s)
            inner = sorted(
                (n.path for n in self.nodes.values()
                 if len(n.path) == len(a) and n.path[:-1] == a[:-1] and n.path[-1].t == a[-1].t
                 and lo < (n.path[-1].n, n.path[-1].s) < hi
                 # a unit already repealed is not among the members ("глава 31а с чл. 411а –
                 # 411е се отменя" after чл. 411г went in 2015, НПК)
                 and n.status == "live"),
                key=lambda p: (p[-1].n, p[-1].s),
            )  # fmt: skip
            if a in out:
                k = out.index(a) + 1
                out[k:k] = [p for p in inner if p not in out]
            if op.kind == "repeal":
                # "Членове 45а – 45в се отменят." (ДВ бр. 22/2010, § 39, ЗКВНВП), where чл. 45в
                # went in 2007: an end already repealed is no member, as one inside is not
                ends = [e for e in (a, b) if (n := self.get(e)) is not None and n.status == "live"]
                if ends or inner:
                    out = [
                        p for p in out
                        if p not in (a, b) or p in ends
                    ]  # fmt: skip
        return out

    def _resolve(self, t: Path, step: Step) -> Path:
        if self.get(t) is not None:
            return t
        if (h := self._nested_heading(t)) is not None:
            return h
        if (
            len(t) == 2
            and t[0].t == "art"
            and (t[1].t, t[1].n, t[1].s) == ("para", 1, 0)
            and self.live(t[:1]) is not None
            and not any(
                len(n.path) > 1 and n.path[0] == t[0] and n.path[1].t == "para"
                for n in self.nodes.values()
            )
        ):
            # "В чл. 89, ал. 1 изречение първо се изменя така: …" (ДВ бр. 33/2016, § 26, ЗБН),
            # where чл. 89 has no алинеи: its text is the one алинея the law means
            step.warnings.append(f"{path_slug(t)} read as {path_slug(t[:1])} (no алинеи)")
            return t[:1]
        for i in range(1, len(t)):
            if t[i].t == "item" and t[i - 1].t in ("art", "sec"):
                head = t[:i]
                cands = [
                    (*head, n.path[i], *t[i:])
                    for n in self.nodes.values()
                    if len(n.path) == i + 1 and is_prefix(head, n.path) and n.path[i].t == "para"
                ]
                cands = [c for c in cands if self.get(c) is not None]
                if len(cands) == 1:
                    step.warnings.append(
                        f"{path_slug(t)} read as {path_slug(cands[0])} (elided ал.)"
                    )
                    return cands[0]
            # "В чл. 51, ал. 2 буква „б“ се изменя така:" (ДВ бр. 12/2021, § 19, ЗКИ), where
            # only т. 2 of ал. 2 has letters: the point is elided
            if t[i].t == "letter" and t[i - 1].t in ("art", "para", "sec"):
                head = t[:i]
                cands = [
                    (*head, n.path[i], *t[i:])
                    for n in self.nodes.values()
                    if n.status == "live" and len(n.path) == i + 1 and is_prefix(head, n.path)
                    and n.path[i].t == "item"
                ]  # fmt: skip
                cands = [c for c in cands if (x := self.get(c)) is not None and x.status == "live"]
                if len(cands) == 1:
                    step.warnings.append(
                        f"{path_slug(t)} read as {path_slug(cands[0])} (elided т.)"
                    )
                    return cands[0]
        return t

    def _assume(self, op: AmendOp) -> None:
        """Put in the units ``op`` names that the act had before its first text we hold
        (see :attr:`unknown_base`): an insertion's parent, any other op's targets. A unit is
        put in only where its nearest unit in the state has unknown words (or it is an
        article, a § or a heading of the act itself), so a unit a known text left out stays
        missing and the op fails as it should."""
        if op.kind == "insert" and not op.sentence:
            paths = [t[:-1] for t in op.targets if len(t) > 1]
        else:
            paths = list(op.targets)
        for p in paths:
            if not p or self.get(p) is not None or path_slug(p) in self.created:
                continue
            k = len(p) - 1
            while k > 0 and self.get(p[:k]) is None:
                k -= 1
            top = self.get(p[:k]) if k else None
            if top is not None and not (top.unknown and top.status == "live"):
                continue
            for j in range(max(k, 0) + 1, len(p) + 1):
                q = p[:j]
                if path_slug(q) in self.created:
                    break
                self.put_unknown(q)
                self.assumed.append(q)

    def put_unknown(self, q: Path) -> None:
        """Put in a unit of the act whose words are unknown (see :attr:`unknown_base`)."""
        self.nodes[path_slug(q)] = Node(
            path=q,
            text="",
            lineage=self._fresh(),
            consolidation="partial",
            change=Change("seed", self.unknown_source),
            parent=path_slug(q[:-1]) if len(q) > 1 else None,
            unknown=True,
        )

    def _needs_words(self, op: AmendOp) -> None:
        """An op on words cannot be checked or applied in a unit whose words are unknown."""
        if not (op.kind.endswith("-words") or op.sentence):
            return
        for t in op.targets:
            n = self.get(t)
            if n is not None and n.unknown:
                raise StepError(f"the words of {n.slug} before the earliest text held are unknown")

    def mark_partial(self, op: AmendOp, change: Change, step: Step) -> None:
        """The op could not be applied: what we hold for its target is now stale."""
        seen: set[str] = set()
        for t in [*op.targets, *op.to]:
            n = self.nearest(t)
            if n is None or n.slug in seen:
                continue
            seen.add(n.slug)
            n.consolidation = "partial"
            n.change = replace(change, type="amended")
            step.touched.append(n.slug)

    # -- op implementations -----------------------------------------------------------

    def _scope(self, op: AmendOp, change: Change | None = None) -> list[Node]:
        if op.everywhere and not op.targets:
            left = {n.slug for e in op.exclude for n in [*self.subtree(e), *self._members(e)]}
            return [n for n in self.ordered() if n.status == "live" and n.slug not in left
                    and not _written_by(n, change)]  # fmt: skip
        if not op.targets:
            raise StepError("no target unit")
        out: list[Node] = []
        targets = op.targets
        if op.everywhere and op.note and EXCEPTED_NOTE in op.note:
            targets = [t for t in op.targets if self.live(t) is not None] or op.targets
        for t in targets:
            if self.live(t) is None:
                raise StepError(f"target {path_slug(t)} does not exist")
            out += [n for n in self.subtree(t) if n.status == "live"]
            if op.everywhere:
                # "в глава втора навсякъде думата …": the units under the heading too
                out += [n for n in self._members(t) if n.status == "live"]
        if op.everywhere:
            out = [n for n in out if not _written_by(n, change)]
        return out

    def _occurrences(self, nodes: list[Node], needle: str, op: AmendOp) -> list[tuple[Node, int]]:
        """(node, index) of every occurrence of ``needle`` in scope, honouring
        "изречение второ"."""
        which = op.sentence
        hits: list[tuple[Node, int]] = []
        if op.note and "lead text" in op.note:
            nodes = [n for n in nodes if any(n.path == t for t in op.targets)]
            which = None
        if op.heading:
            nodes = [n for n in nodes if any(n.path == t for t in op.targets)]
            for n in nodes:
                h = n.heading or ""
                want = needle
                if _capitals(h) and not needle.isupper():
                    # "след думата „лица“" in the heading "ВЕЩИ ЛИЦА" (ДВ бр. 21/2014, § 6):
                    # a heading set in capitals matches the words in any case; so does
                    # "думата „Размер“" in "РАЗМЕР НА ОКОНЧАТЕЛНИЯ ДАНЪК ПО ГЛАВА шеста" (ДВ
                    # бр. 113/2007, § 33, ЗДДФЛ), set in capitals but for a word or two
                    h, want = h.lower(), needle.lower()
                if op.kind == "insert-words" and h.startswith(needle.capitalize()):
                    # "след думата „прекратяване“" in "Прекратяване на изпълнението" (бр. 86/2017)
                    h = needle[:1] + h[1:]
                if (
                    h.find(want) == -1
                    and _capitals(h.upper())
                    and h.lower().find(want.lower()) != -1
                ):
                    # "ВНОС НА ВЕЩЕСТВА и ПРЕПАРАТИ" after "запетаята … се заменя със съюза
                    # „и“" (ДВ бр. 114/2003, § 22, ЗЗВВХВС): a heading in capitals, a word of
                    # it put in lower case by the step before
                    h, want = h.lower(), want.lower()
                i = h.find(want)
                while i != -1:
                    hits.append((n, i))
                    i = h.find(want, i + len(want))
            return hits
        for n in nodes:
            lo, hi = 0, len(n.text)
            if which and nodes and n is nodes[0]:
                span = _sentence_span(n.text, which)
                if span is None:
                    continue
                lo, hi = span
            elif which:
                continue
            # Latin and Cyrillic look-alikes compare equal ("OB, L 139/1" in ДВ against
            # "ОВ, L 139/1" in the text); the fold is per character, so indices hold
            text, ndl = _fold(n.text), _fold(needle)
            i = text.find(ndl, lo)
            unit = bool(op.note and "unit symbol" in op.note)
            while i != -1 and i + len(ndl) <= hi:
                if (
                    not _cuts_number(text, i + len(ndl), ndl)
                    and not _cuts_word(text, i, ndl)
                    and (not unit or re.search(r"\d\s?$", text[max(0, i - 2) : i]))
                ):
                    hits.append((n, i))
                i = text.find(ndl, i + len(ndl))
        return hits

    @staticmethod
    def _other_quotes(scope: list[Node], needle: str) -> str | None:
        """The words with their „ and “ wherever the text puts them, if exactly one place
        matches; a quote left open at its end takes the “ that follows. Failing that, an
        inner quote may also close after any word: „Фонд „Републиканска пътна
        инфраструктура към министъра на финансите“ for "Фонд „Републиканска пътна
        инфраструктура“ към министъра на финансите" (ДВ бр. 69/2008, § 5, ЗП чл. 19)."""
        split = re.split(r"[„“]", needle)
        for loose in (False, True):
            parts = [re.escape(x) for x in split]
            if loose:
                parts = [re.sub(r"(?:\\ )+", "“?\\\\s+", p) for p in parts]
            rx = re.compile(r"[„“]?".join(parts))
            found: set[str] = set()
            for n in scope:
                for m in rx.finditer(n.text):
                    got = m.group(0)
                    if got.count("„") > got.count("“") and n.text[m.end() : m.end() + 1] == "“":
                        got += "“"
                    found.add(got)
            if found:
                return found.pop() if len(found) == 1 else None
        return None

    def _other_ending(self, scope: list[Node], needle: str, op: AmendOp) -> str | None:
        """The words with one of them (of 6+ letters) ending otherwise, if the unit has
        exactly one such place; else None."""
        words = needle.split()
        found: set[str] = set()
        for k, w in enumerate(words):
            if len(w) < 6 or not w.isalpha():
                continue
            parts = [re.escape(x) for x in words]
            parts[k] = re.escape(w[:-3]) + r"[а-яА-Я]{0,6}"
            rx = re.compile(r"(?<![а-яА-Я])" + r"\s+".join(parts) + r"(?![а-яА-Я])")
            for n in scope:
                found |= {m.group(0) for m in rx.finditer(n.text) if m.group(0) != needle}
        if len(found) != 1:
            return None
        (got,) = found
        return got if len(self._occurrences(scope, got, op)) == 1 else None

    def _first_only_meant_all(self, op: AmendOp, step: Step) -> None:
        """A later law changes "навсякъде" in a unit words that hold what an earlier change
        put in, and the earlier change, written without „навсякъде“, was applied to the
        first of several occurrences: the later law reads it as made everywhere. ЗГ чл. 56,
        ал. 1: ДВ бр. 13/2017 „думите „т. 4, 5 и 6“ се заменят с „т. 4 – 7““ (twice in the
        text before т. 1), then ДВ бр. 83/2018 „навсякъде думите „чл. 54, ал. 1, т. 1 и 2,
        т. 3, буква „ж“, т. 4 – 7“ се заменят …“. The earlier change is made at the other
        occurrences too, with a warning."""
        assert op.old is not None
        for n in self._scope(op):
            for was, put in self.first_only.get(n.slug, []):
                if put not in op.old:
                    continue
                alt = op.old.replace(put, was)
                if alt != op.old and alt in n.text:
                    n.text = n.text.replace(alt, op.old)
                    step.warnings.append(
                        f"„{was}“ → „{put}“ made at its other occurrences in {n.slug}: the "
                        "later law changes them everywhere as changed"
                    )

    def _words(self, op: AmendOp, change: Change, step: Step) -> None:
        try:
            self._words_scoped(op, change, step)
        except StepError:
            if (
                op.kind == "replace-words"
                and op.old
                and op.new
                and (pre := re.match(r"(?:по|на|в|от)\s+", op.old)) is not None
                and op.new.startswith(pre.group(0))
            ):
                # "думите „по чл. 25, ал. 8“ се заменят с „по чл. 25, ал. 9“" in "по реда на чл.
                # 25, ал. 8" (ДВ бр. 6/2010, § 6, т. 3, ППЗДДС чл. 12, ал. 8): the words after
                # the shared preposition
                k = pre.end()
                self._words_scoped(replace(op, old=op.old[k:], new=op.new[k:]), change, step)
                step.warnings.append(f"„{op.old}“ read as „{op.old[k:]}“")
                return
            if op.kind == "delete-words" and op.old and self._struck_from_list(op, change, step):
                return
            if (
                op.note == "ks-voided-words"
                and op.kind == "delete-words"
                and op.old
                and self._voided_span(op, change, step)
            ):
                return
            if (
                op.kind == "replace-words"
                and op.old
                and op.new
                and (mo := re.fullmatch(r"(ал|т|чл)\.\s*(\d+[а-я]?)", op.old.strip()))
                and (mn := re.fullmatch(r"(ал|т|чл)\.\s*(\d+[а-я]?)", op.new.strip()))
                and mo.group(1) == mn.group(1)
            ):
                # "думите „ал. 19“ се заменят с „ал. 21“" in "по ал. 10, 13 и 19" (ДВ бр.
                # 102/2018, ЗЛПХМ чл. 259): the number in a list after one "ал."
                rx = re.compile(
                    rf"(?<![\w.]){mo.group(1)}\.\s*(?:\d+[а-я]?\s*(?:,|\bи\b|\bили\b)\s*)+"
                    rf"{re.escape(mo.group(2))}(?![\dа-я])"
                )
                hits = {m.group(0) for n in self._scope(op) for m in rx.finditer(n.text)}
                if len(hits) == 1:
                    (was,) = hits
                    now = was[: -len(mo.group(2))] + mn.group(2)
                    self._words_scoped(replace(op, old=was, new=now), change, step)
                    step.warnings.append(f"„{op.old}“ read in „{was}“")
                    return
            if not (
                op.sentence
                and op.kind == "replace-words"
                and op.old
                and op.targets
                and any(len(n.path) > len(t) for t in op.targets for n in self.subtree(t))
            ):
                raise
            # "В т. 68а, изречение второ навсякъде думите „чл. 80, т. 1“ се заменят с …" (ДВ
            # бр. 17/2020, § 124, ЗТ (2013)), where т. 68а's second sentence is in its букви:
            # the words in the unit and the units under it
            self._words_scoped(replace(op, sentence=None), change, step)
            step.warnings.append(f"изречение {op.sentence}: the words are under the unit")

    def _voided_span(self, op: AmendOp, change: Change, step: Step) -> bool:
        """Words a КС ruling voids, quoted loosely: „по Закона за конфискуване … по чл. 56 от
        Наредба-закон за снабдяване … бр. 62 от 1988 г.)“ for the text's „… от
        Наредбата-закон …“ (КС Решение № 4/1998 on the words ЗОСОИ added to ЗВСВОНИ чл. 2, ал.
        1). The words from the quote's first five to its last four, once in the unit, about
        as long as the quote; an „и“ left before a comma goes with them."""
        assert op.old is not None
        words = op.old.split()
        if len(words) < 12:
            return False
        head, tail = " ".join(words[:5]), " ".join(words[-4:])
        hits = []
        for n in self._scope(op):
            i = n.text.find(head)
            while i >= 0:
                j = n.text.find(tail, i)
                if j >= 0:
                    hits.append((n, i, j + len(tail)))
                i = n.text.find(head, i + 1)
        if len(hits) != 1:
            return False
        n, i, j = hits[0]
        if not 0.8 <= (j - i) / len(op.old) <= 1.25:
            return False
        if n.text[:i].endswith(" и ") and n.text[j:].lstrip().startswith(","):
            i -= 2
        n.text = _tidy(n.text[:i] + n.text[j:])
        self._touch(n, change, step)
        step.warnings.append("the voided words quoted loosely: the span from their first words "
                             "to their last")  # fmt: skip
        return True

    def _struck_from_list(self, op: AmendOp, change: Change, step: Step) -> bool:
        """„думите „чл. 115, ал. 1, т. 2, чл. 116, ал. 2 и чл. 249, ал. 5, т. 3“ се заличават“
        from „чл. 14, ал. 1, т. 2, чл. 115, …, чл. 116, ал. 2, чл. 183, ал. 2, т. 3 и чл. 249,
        ал. 5, т. 3, които …“ (ДВ бр. 60/2015, § 45, ЗГ ПЗР § 42, т. 2; AI review round 5):
        a later law put a citation among them; each is struck from the list, which keeps its
        „и“ before its last member."""
        assert op.old is not None
        members = re.split(r",\s+(?=чл\.)|\s+и\s+(?=чл\.)", op.old.strip())
        if len(members) < 2 or not all(m.startswith("чл.") for m in members):
            return False
        nodes = [n for n in self._scope(op) if all(n.text.count(m) == 1 for m in members)]
        if len(nodes) != 1:
            return False
        (n,) = nodes
        t = n.text
        spots = sorted(((t.index(m), m) for m in members), reverse=True)
        and_at: int | None = None
        for at, m in spots:
            end = at + len(m)
            if t[max(0, at - 2) : at] == ", ":
                t = t[: at - 2] + t[end:]
            elif t[max(0, at - 3) : at] == " и ":
                t = t[: at - 3] + t[end:]
                and_at = at - 3 if and_at is None else and_at - (end - at + 3)
            elif t[end : end + 2] == ", ":
                t = t[:at] + t[end + 2 :]
            else:
                return False
        if and_at is not None:
            head = t[:and_at]
            k = head.rfind(", чл.")
            if k >= 0 and " и чл." not in head[k:]:
                t = head[:k] + " и" + head[k + 1 :] + t[and_at:]
        n.text = t
        self._touch(n, change, step)
        step.warnings.append(f"„{op.old}“ struck from a list another law added to")
        return True

    def _words_scoped(self, op: AmendOp, change: Change, step: Step) -> None:
        if (
            op.everywhere
            and not op.targets
            and op.kind in ("replace-words", "delete-words")
            and op.old
            and _balanced(op.old)
        ):
            # "Навсякъде в закона думите „Министерството на земеделието, храните и горите“ се
            # заменят с „Министерството на земеделието“" (ДВ бр. 102/2022, § 104, ЗЦОРХВ) in an
            # act whose text never got the name the words quote (a renaming made by a general
            # rule, or one form of several the instruction lists): there is nothing to change.
            # The step is applied as nothing and says so; it touches no unit.
            try:
                self._words_any(op, change, step)
            except StepError as e:
                if not str(e).startswith("text not found"):
                    raise
                step.warnings.append(f"no occurrence in the act, nothing changed: {e}")
            return
        self._words_any(op, change, step)

    def _words_any(self, op: AmendOp, change: Change, step: Step) -> None:
        if (
            op.kind == "replace-words"
            and op.old
            and op.new is not None
            and len(_SLASH_FORM_RE.findall(op.old)) == 1
            and not _SLASH_FORM_RE.search(op.new)
        ):
            # "навсякъде думите „и консумативи/те“ се заменят с „медицински изделия и …“" (ДВ
            # бр. 111/2004, § 7, ЗЗО чл. 55, ал. 2, т. 7): both forms of the words, one new text
            done = False
            for k in (1, 0):
                try:
                    self._words_any(replace(op, old=_slash_form(op.old, k)), change, step)
                    done = True
                except StepError:
                    pass
            if not done:
                raise StepError(f"text not found: „{op.old}“ (neither form)")
            return
        if (
            op.kind == "replace-words"
            and op.old
            and op.new is not None
            and _SLASH_FORM_RE.search(op.old)
            and len(_SLASH_FORM_RE.findall(op.old)) == len(_SLASH_FORM_RE.findall(op.new))
        ):
            # "навсякъде думите „общински/те служби за социално подпомагане“ се заменят с
            # „дирекции/те „Социално подпомагане“" (ДВ бр. 120/2002, § 39, ЗЗДет): two forms
            # in one quote, the short and the articled; each replaces its own
            done = False
            for k in (0, 1):
                variant = replace(op, old=_slash_form(op.old, k), new=_slash_form(op.new, k))
                try:
                    self._words_any(variant, change, step)
                    done = True
                except StepError:
                    pass
            if not done:
                raise StepError(f"text not found: „{op.old}“ (neither form)")
            return
        if (
            op.kind == "replace-words"
            and op.old
            and op.new
            and not _SLASH_FORM_RE.search(op.old)
            and len(_SLASH_FORM_RE.findall(op.new)) == 1
        ):
            # "думите „разрешение“ и „разрешението“ се заменят съответно с „лиценз“ и
            # „лиценза/ът“" (ДВ бр. 39/2005, § 137, ЗИД на ЗППЦК): one word for two forms;
            # the full article where the word is the subject (a verb follows it), else the short
            new = op.new
            marked = new.replace("/", "\x00")
            self._words(replace(op, new=marked), change, step)
            for mk in {marked, marked[:1].upper() + marked[1:]}:
                plain = mk.replace("\x00", "/")
                forms = (_slash_form(plain, 0), _slash_form(plain, 1))

                def pick(m: re.Match[str], forms: tuple[str, str] = forms) -> str:
                    return forms[1 if m.group("v") else 0] + (m.group("v") or "")

                for n in self.nodes.values():
                    if mk in n.text:
                        n.text = _SUBJECT_AFTER_RE.sub(pick, n.text.replace(mk, "\x01"))
            return
        if op.everywhere and op.kind == "replace-words" and op.old and op.old[:1].islower():
            # "Навсякъде в закона думите „министърът на …“ се заменят с „министърът на …“"
            # also reaches a sentence that starts with them: "Министърът на …"
            found = False
            full = _full_article(op.old, op.new or "")
            # "Навсякъде … думите „районния център по здравеопазване“ се заменят с
            # „регионалния център по здравеопазване“" (ДВ бр. 70/2004, § 22, т. 5, ЗЛЗ) also
            # reaches "районният център …", the full article of the same words where they are
            # the subject (чл. 42): ДВ бр. 98/2010 (§ 107, т. 8, б. „г“) quotes the result
            variants = [op] + ([replace(op, old=full[0], new=full[1])] if full else [])
            for k, v in enumerate(variants):
                cap = replace(v, old=(v.old or "")[:1].upper() + (v.old or "")[1:],
                              new=(v.new or "")[:1].upper() + (v.new or "")[1:])  # fmt: skip
                for w in (cap, v) if k else (cap,):
                    try:
                        self._words_once(w, change, step)
                        found = True
                    except StepError:
                        pass
            try:
                self._words_once(op, change, step)
            except StepError:
                if not found:
                    raise
            return
        self._words_once(op, change, step)

    def _words_once(self, op: AmendOp, change: Change, step: Step) -> None:
        if op.everywhere and op.kind == "replace-words" and op.old and op.targets:
            self._first_only_meant_all(op, step)
        if any(x and re.search(r"\s,", x) for x in (op.old, op.new, op.anchor)):
            # "букви „в“, „к“, „л“ , „м“ и „н“" (ДВ бр. 9/2017, § 17; бр. 60/2020, § 58): the
            # text never keeps a space before a comma (_tidy)
            def unspace(x: str | None) -> str | None:
                return re.sub(r"\s+,", ",", x) if x else x

            op = replace(op, old=unspace(op.old), new=unspace(op.new), anchor=unspace(op.anchor))
        scope = self._scope(op, change)
        if op.note == "amount" and op.old is None:
            # the change of a fine's amount alone, ahead of the rest of the new text
            # (export.build.split_partial): the one amount in leva the unit names
            found = {m.group(0) for n in scope for m in _LEVA_AMOUNT_RE.finditer(n.text)}
            if len(found) != 1:
                raise StepError(f"not one amount in leva to change: {sorted(found)}")
            op = replace(op, old=found.pop())
        to_end = op.kind == "delete-words" and op.note == "to end"
        needle = op.anchor if op.kind == "insert-words" or to_end else op.old
        if op.kind in ("append-words", "prepend-words"):
            self._edge_words(op, change, step, scope)
            return
        if op.note == "final mark":
            # "В т. 4 накрая точката и запетаята се заменя с точка" (ДВ бр. 106/2023, § 14)
            targets = [n for n in scope if any(n.path == t for t in op.targets)] or scope[:1]
            for n in targets:
                body = n.text.rstrip()
                if not body.endswith(op.old or "\0"):
                    raise StepError(f"{n.slug} does not end with „{op.old}“")
                n.text = body[: len(body) - len(op.old or "")] + (op.new or "")
                self._touch(n, change, step)
            return
        if op.kind == "delete-words" and needle is None and op.sentence:
            self._delete_sentence(op, change, step)
            return
        assert needle is not None
        # one occurrence once, though two targets reach it (ЗВЕРБ § 37, т. 16 named ЗДДС чл.
        # 152, ал. 5, т. 1 twice: its lead-in and the point)
        hits = list({(n.slug, i): (n, i) for n, i in self._occurrences(scope, needle, op)}.values())
        if op.note and "decimal point" in op.note.split("; ") and len(hits) > 1:
            # words of a point „2.5.“ read in its т. 2: only where т. 2 has them once
            raise StepError(f"„{needle}“ found {len(hits)}× in the point")
        if (
            not hits
            and not op.heading
            and op.targets
            and all(len(t) == 1 and t[0].t == "annex" for t in op.targets)
        ):
            # "В приложение № 10 думите „чл. 115“ се заменят с „чл. 72, ал. 4“" (ДВ бр.
            # 86/2018, § 128 on ЗОП): the words are in what the annex is attached to, its
            # title "Приложение № 10 към чл. 115"
            titled = replace(op, heading=True)
            if hits := self._occurrences(scope, needle, titled):
                step.warnings.append(f"„{needle}“ is in the title of the annex")
                op = titled
        if not hits and needle[:1].islower() and (op.kind in ("insert-words", "replace-words")
                                                  or to_end):  # fmt: skip
            # "В ал. 5 след думата „разрешението“ се добавя „по ал. 3“" in "Разрешението се
            # издава …" (ДВ бр. 106/2023, § 10): the words open a sentence
            cap = needle[:1].upper() + needle[1:]
            hits = [(n, i) for n, i in self._occurrences(scope, cap, op)
                    if _opens_sentence(n.heading or "" if op.heading else n.text, i)]  # fmt: skip
            if hits:
                step.warnings.append(f"„{needle}“ read as „{cap}“ (opens a sentence)")
                needle = cap
                if op.kind == "replace-words" and op.new:
                    op = replace(op, old=cap, new=op.new[:1].upper() + op.new[1:])
        if op.kind == "replace-words" and op.new and op.old and op.new.startswith(op.old):
            # "министъра на транспорта" → "министъра на транспорта, информационните …":
            # an occurrence that already reads the new words was changed by name earlier
            # in the same act ("В останалите текстове на закона …", ДВ бр. 93/2009)
            new = _fold(op.new)
            hits = [(n, i) for n, i in hits if not _fold(n.text).startswith(new, i)]
        # "думите „възложителите …“ се заменят с „органите по приложение № 3“ и думите
        # „приложение № 3“ се заменят с „приложението“" (ДВ бр. 35/2021, § 33): the second
        # edit does not touch the words the first one put in
        key = f"{change.source}|{change.by_label}|{op.raw}"
        put = self._put.setdefault(key, [])
        if put:
            hits = [(n, i) for n, i in hits if not _inside_put(n, i, needle, put)]
        if not hits and op.sentence and not op.heading:
            # "В ал. 1, т. 1, буква „в“, изречение второ думите „…“" where ДВ counts the
            # part after ";" as a sentence (бр. 90/2017, § 10), or a sentence named for the
            # previous clause only (бр. 62/2016, § 43): the words, if the unit has them once
            whole = self._occurrences(scope, needle, replace(op, sentence=None))
            if len(whole) == 1:
                step.warnings.append(f"„{needle}“ not in sentence {op.sentence}; found once")
                hits = whole
        if not hits and (spaced := _COMMALESS_RE.sub(r"\1, ", needle)) != needle:
            # "лицата по ал. 1 т. 1" for "лицата по ал. 1, т. 1" (ДВ бр. 1/2011, § 68)
            hits = self._occurrences(scope, spaced, op)
            if hits:
                step.warnings.append(f"„{needle}“ read as „{spaced}“")
                needle = spaced
                if op.kind in ("insert-words",):
                    op = replace(op, anchor=spaced)
                elif op.kind in ("replace-words", "delete-words"):
                    op = replace(op, old=spaced)
        if not hits:
            for alt, new_text, why in _respelled(needle, op):
                if hits := self._occurrences(scope, alt, op):
                    step.warnings.append(f"„{needle}“ read as „{alt}“ ({why})")
                    needle = alt
                    if op.kind == "insert-words":
                        op = replace(op, anchor=alt)
                    elif op.kind in ("replace-words", "delete-words"):
                        op = replace(op, old=alt, new=new_text)
                    break
        if not hits and op.kind == "replace-words" and op.new and "“" not in needle:
            # "след думата „полицай“ запетаята се заменя с „и“" in "„разследващ полицай“,
            # …" (ДВ бр. 16/2026, § 40): a quotation closes after the word; the quote stays
            for k in (m.start() for m in re.finditer(r"(?<=\w)(?=[ ,;])", needle)):
                if op.new[:k] != needle[:k]:
                    continue
                quoted = needle[:k] + "“" + needle[k:]
                if hits := self._occurrences(scope, quoted, op):
                    step.warnings.append(f"„{needle}“ read as „{quoted}“")
                    op = replace(op, old=quoted, new=op.new[:k] + "“" + op.new[k:])
                    needle = quoted
                    break
        # not for "навсякъде": "министъра на икономиката" there is a form of its own, which
        # the same act changes in another op ("министърът на …", ДВ бр. 41/2024, § 58)
        if (
            not hits
            and op.kind in ("replace-words", "delete-words")
            and op.old
            and not op.everywhere
        ):
            # "правомощията си по чл. 369, ал. 4" in "правомощието си по чл. 369, ал. 4" (ДВ
            # бр. 32/2010, § 51), "затворническо заведение" in "затворническото заведение"
            # (бр. 63/2017, § 4): one word of the quote with another ending, once in the unit
            got = self._other_ending(scope, needle, op)
            if got is not None:
                step.warnings.append(f"„{needle}“ read as „{got}“ (another word ending)")
                hits = self._occurrences(scope, got, op)
                needle = got
                op = replace(op, old=got)
        if not hits and op.kind == "insert-words" and op.anchor and not op.everywhere:
            # "след думите „наказателно постановление“ се поставя запетая …" in "… на
            # наказателното постановление …" (ДВ бр. 101/2016, § 38, ЗДвП чл. 190, ал. 3)
            got = self._other_ending(scope, needle, op)
            if got is not None:
                step.warnings.append(f"„{needle}“ read as „{got}“ (another word ending)")
                hits = self._occurrences(scope, got, op)
                needle = got
                op = replace(op, anchor=got)
        if (
            not hits
            and ("„" in needle or "“" in needle)
            and op.kind in ("delete-words", "replace-words")
        ):
            # "думите „документ за сключена задължителна застраховка „Гражданска отговорност“
            # на автомобилистите“ се заличават" in "… „Гражданска отговорност на
            # автомобилистите“" (ДВ бр. 51/2007, § 56, ЗДвП чл. 183, ал. 1, т. 1): the inner
            # quote closes elsewhere in the text
            got = self._other_quotes(scope, needle)
            if got is not None:
                step.warnings.append(f"„{needle}“ read as „{got}“ (quotes placed otherwise)")
                hits = self._occurrences(scope, got, op)
                needle = got
                op = replace(op, old=got)
        if not hits and re.search(r"\S–|–\S", needle):
            # "„неплащане на членския внос за повече от три месеца –когато …“" (ДВ бр.
            # 49/2010, § 1, ЗНО чл. 11, ал. 1, т. 7): a dash the quote sets without its space;
            # the text has " – "
            spaced = re.sub(r"\s*–\s*", " – ", needle).strip()
            if spaced != needle and (got_hits := self._occurrences(scope, spaced, op)):
                step.warnings.append(f"„{needle}“ read as „{spaced}“ (a dash spaced)")
                hits, needle = got_hits, spaced
                if op.kind in ("delete-words", "replace-words"):
                    op = replace(op, old=spaced)
                else:
                    op = replace(op, anchor=spaced)
        if not hits and not op.heading and (got := _spaced_otherwise(scope, needle, op)):
            # "в занаятчийско предприятие" in "… изучават занаят взанаятчийско предприятие"
            # (ЗЗ (2001) чл. 45, ал. 1, a scan, ДВ бр. 28/2011, § 34), "Резолюция A.974(24)"
            # in "Резолюция A.974 (24)" (КТК, бр. 108/2020, § 17): the words with their
            # spaces set otherwise, once in the unit
            step.warnings.append(f"„{needle}“ read as „{got}“ (spaced otherwise)")
            hits = self._occurrences(scope, got, op)
            needle = got
            if op.kind == "insert-words" or to_end:
                op = replace(op, anchor=got)
            else:
                op = replace(op, old=got)
        if not hits and not op.everywhere and (got := _case_otherwise(scope, needle, op)):
            hits = self._occurrences(scope, got, op)
            if hits:
                step.warnings.append(f"„{needle}“ read as „{got}“ (case otherwise)")
                if op.kind == "insert-words" or to_end:
                    op = replace(op, anchor=got)
                else:
                    cased = op.new
                    if cased and got[:1].isupper() and needle[:1].islower() and cased[:1].islower():
                        # the words open a sentence there: so do the new ones
                        cased = cased[:1].upper() + cased[1:]
                    op = replace(op, old=got, new=cased)
                needle = got
        if not hits and (got := _preposition_repeated(scope, needle, op)):
            # "думите „игралните зали и игралните казина“" in "В игралните зали и в
            # игралните казина …" (ДВ бр. 115/2026, § 31, т. 1, ЗХ чл. 45, ал. 2): the
            # preposition the text repeats after "и", once in the unit
            hits = self._occurrences(scope, got, op)
            if hits:
                step.warnings.append(f"„{needle}“ read as „{got}“ (a preposition repeated)")
                if op.kind == "insert-words" or to_end:
                    op = replace(op, anchor=got)
                else:
                    op = replace(op, old=got)
                needle = got
        if not hits:
            raise StepError(f"text not found: „{needle}“")
        if op.kind == "insert-words" and len(hits) > 1:
            # "пред думите „Висшия съдебен съвет“ се добавя „…“, а думите „една пета от
            # членовете на Висшия съдебен съвет“ се заменят с …" (ДВ бр. 28/2016, § 59): the
            # words the same instruction replaces or deletes are not the anchor
            others = [w for w in _EDITED_WORDS_RE.findall(op.raw) if needle in w and w != needle]
            spans = [(n.slug, m.start(), m.end()) for n, _ in hits for w in others
                     for m in re.finditer(re.escape(w), n.text)]  # fmt: skip
            keep = [(n, i) for n, i in hits
                    if not any(sl == n.slug and a <= i < b for sl, a, b in spans)]  # fmt: skip
            if keep and len(keep) < len(hits):
                step.warnings.append(f"„{needle}“ inside words edited by the same instruction kept")
                hits = keep
        if op.kind == "insert-words" and len(hits) > 1:
            # "В чл. 76, ал. 1 след думите „финансов одит“ се добавя „или ангажимент …“" in
            # "… независим финансов одит … по реда на Закона за независимия финансов одит"
            # (ДВ бр. 72/2024, § 27, ЗСч): words inside the title of a cited act are not the
            # anchor; бр. 79/2024, § 124, т. 3 quotes that title in ал. 1 unchanged
            bare = [
                (n, i) for n, i in hits if not _IN_ACT_TITLE_RE.search(n.text[max(0, i - 90) : i])
            ]
            if bare and len(bare) < len(hits):
                step.warnings.append(f"„{needle}“ inside the title of a cited act left unchanged")
                hits = bare
        if op.kind == "insert-words" and op.new == "," and len(hits) > 1:
            # "след думата „договаряне“ се поставя запетая, а думите „или процедура на
            # договаряне …“ се заменят с …" (ДВ бр. 86/2018, § 48): one comma, after the
            # first occurrence
            step.warnings.append(f"{len(hits)} occurrences of „{needle}“; comma after the first")
            hits = hits[:1]
        if _BARE_DESIGNATOR_RE.match(needle) and not op.everywhere:
            # (with „навсякъде“, every one: "В чл. 34в навсякъде думите „ал. 8“ се заменят с
            # „ал. 10“" in "по чл. 34б, ал. 8, т. 3", ДВ бр. 21/2024, § 19, ЗФ; sample 9)
            # "в нея думите „ал. 2“ се заменят с „ал. 3“" in "документите по чл. 39, ал. 2 и
            # 3, като в случаите по ал. 2 …" (ДВ бр. 35/2021, § 12): the words name an алинея
            # of this article, not the "ал. 2" of a citation of another article
            bare = [(n, i) for n, i in hits if not _QUALIFIED_RE.search(n.text[max(0, i - 24) : i])]
            if bare and len(bare) < len(hits):
                step.warnings.append(f"„{needle}“ inside a citation of another unit left unchanged")
                hits = bare
        if op.note and "ambiguous" in op.note:
            how = "приложена към всички срещания" if op.everywhere else "приложена както е посочено"
            step.warnings.append(
                f"двусмислена разпоредба в ДВ; „{needle}“ {how} – виж бележката в рецептата"
            )
        if not op.everywhere:
            # "В чл. 132а, ал. 1 думите „този закон“ се заменят с „чл. 100, ал. 1“" with the
            # words three times in ал. 1 (ДВ бр. 115/2025, § 39, ЗДДС): without „навсякъде“
            # a replacement changes the first occurrence in the cited unit; ДВ бр. 110/2026,
            # § 48 quotes the others unchanged, and so does НАП's text
            chosen: list[tuple[Node, int]] = []
            for t in op.targets:
                mine = [(n, i) for n, i in hits if is_prefix(t, n.path)]
                if (
                    len(mine) > 1
                    and op.kind == "delete-words"
                    and op.near is None
                    and re.fullmatch(r"(?:и|или|на|в|във|за|с|със|от|по|а|но)", needle)
                ):
                    # "В т. 4 преди думите „чл. 51б“ съюзът „и“ се заличава …" (ДВ бр.
                    # 101/2016, § 5 on ЗТТСТИ чл. 52, ал. 1, т. 4) read without its place: a
                    # bare conjunction or preposition, there several times, is never struck
                    # out everywhere (precision round 12)
                    raise StepError(
                        f"{len(mine)} occurrences of „{needle}“ in {path_slug(t)}; which is meant"
                        " is not said"
                    )
                if len(mine) > 1:
                    # "след думите „X“ съюзът „или“ се заличава": the one after X
                    first = op.kind == "replace-words" or (
                        op.kind == "delete-words" and op.near is not None
                    )
                    step.warnings.append(
                        f"{len(mine)} occurrences of „{needle}“ in {path_slug(t)}; "
                        + ("the first changed" if first else "all changed")
                    )
                    if first and op.kind == "replace-words" and op.old and op.new:
                        for n, _ in mine[:1]:
                            self.first_only.setdefault(n.slug, []).append((op.old, op.new))
                    if first:
                        past = [
                            (n, i) for n, i in mine
                            if op.near and 0 <= _fold(n.text).find(_fold(op.near)) <= i
                        ]  # fmt: skip
                        mine = (past or mine)[:1]
                chosen += [h for h in mine if h not in chosen]
            if op.targets:
                hits = chosen
        by_node: dict[str, list[int]] = {}
        for n, i in hits:
            by_node.setdefault(n.slug, []).append(i)
        for slug, idxs in by_node.items():
            n = self.nodes[slug]
            text = (n.heading or "") if op.heading else n.text
            # words put into a heading set in capitals are set in capitals too
            eop = (replace(op, new=op.new.upper())
                   if op.heading and op.new and _capitals(text) else op)  # fmt: skip
            for i in sorted(idxs, reverse=True):
                before = len(text)
                if _comma_to_conj(text, i, needle, eop):
                    step.warnings.append(f"{slug}: the comma before „{needle}“ gives way to "
                                         "the conjunction")  # fmt: skip
                text = self._edit(text, i, needle, eop)
                # words put in earlier by this instruction move with the edit
                d = len(text) - before
                put[:] = [(sl, st + d if sl == slug and st > i else st, w) for sl, st, w in put]
                if op.kind == "replace-words" and op.new and not op.heading:
                    put.append((slug, i, op.new))
            after = _tidy(text)
            if op.kind == "replace-words" and eop.new and eop.new not in after:
                raise StepError("after-check failed: new words absent")
            if op.heading:
                n.heading = after
            else:
                n.text = after
                self._reenact_if_cites(n, op)
            self._touch(n, change, step)

    @staticmethod
    def _edit(text: str, i: int, needle: str, op: AmendOp) -> str:
        j = i + len(needle)
        quoted = text[i - 1 : i] == "„" and text[j : j + 1] == "“"
        if quoted and (
            (op.kind == "delete-words" and op.note != "to end")
            or (
                op.kind == "replace-words"
                and op.new
                and re.search("„" + re.escape(op.new) + r"“(?:,\s*|\s+и\s+)$", text[: i - 1])
            )
        ):
            # "думите „свободен склад“ и „режим с отложено плащане“ се заличават" in
            # "„Свободна зона“, „свободен склад“, …" (ДВ бр. 58/2016, § 97, ЗДДС § 1, т. 36
            # ДР): a term of a quoted list goes with its quotes and its comma; "думите
            # „Турист“, „хотелиер“, „туроператор“ се заменят с „Туроператор“" (ДВ бр.
            # 99/2011, § 21, т. 37): the list becomes one term, not three
            before = re.search(r"(?:,\s*|\s+и\s+)$", text[: i - 1])
            after = re.match(r"\s*,\s*", text[j + 1 :])
            if before is not None:
                return text[: before.start()] + text[j + 1 :]
            if after is not None:
                return text[: i - 1] + text[j + 1 + after.end() :]
        if op.kind == "replace-words":
            new = _balance_quotes(op.new or "")
            if _comma_to_conj(text, i, needle, op):
                return text[: i - 2] + " " + new + text[j:]
            if re.search(r"и\s+запетаята\s+пред\s+(?:тях|нея|него)\s+се\s+заменя", op.raw) and (
                mc := re.search(r",\s*$", text[:i])
            ):
                # "думите „когато …“ и запетаята пред тях се заменят със „само когато …“"
                # (ДВ бр. 96/2019, § 30): the comma goes with the words
                return text[: mc.start()] + " " + new + text[j:]
            return text[:i] + new + text[j:]
        if op.kind == "delete-words" and op.note == "to end":
            # "след думите „X“ се поставя точка и текстът докрая се заличава": the text ends
            # after X, with the mark put, or else with the unit's own final mark
            if text[i - 1 : i] == "„" and text[j : j + 1] == "“":
                j += 1  # "след думите „Гражданска отговорност“" in "застраховка „Гражданска
                # отговорност“ или …" (ДВ бр. 43/2002, § 71): the quoted name stays whole
            if (
                op.sentence
                and (sp := _sentence_span(text, op.sentence)) is not None
                and sp[0] <= i < sp[1] < len(text)
            ):
                # "в изречение първо след думата „рецепта“ се поставя точка и текстът до
                # края се заличава, а изречение второ се изменя така" (ДВ бр. 40/2007, § 1,
                # ЗВВ (1998) чл. 4, т. 1): the end of that sentence, the next ones stay
                own = re.search(r"[.;:,!?]\s*$", text[j : sp[1]])
                mark = op.new or (own.group(0).strip() if own else ".")
                return text[:j] + mark + " " + text[sp[1] :].lstrip()
            if re.search(r"(?:докрая|до\s+края)\s+на\s+изречението", op.raw) and (
                nxt := re.search(r"[.;!?](?=\s+[А-ЯA-Z„(])", text[j:])
            ):
                # "след думите „ал. 1“ се поставя точка, а думите до края на изречението се
                # заличават" (ДВ бр. 9/2011 on ЗЛОД): the sentence the words are in ends;
                # the next ones stay
                end = j + nxt.end()
                return text[:j] + (op.new or nxt.group(0)) + text[end:]
            own = re.search(r"[.;:,]\s*$", text[j:])
            return text[:j] + (op.new or (own.group(0).strip() if own else ""))
        if op.kind == "delete-words" and text[i - 1 : i] == "/" and text[j : j + 1] == "/":
            # "съкращението „ДЕЛК“ се заличава" in "ТЕЛК/ДЕЛК/НЕЛК" (ДВ бр. 40/2012, § 20,
            # ЗДДФЛ): one of the slashes goes with it
            return text[: i - 1] + text[j:]
        if (
            op.kind == "delete-words"
            and re.search(r"запетаята\s+пред\s+и\s+след\s+(?:тях|нея|него)", op.raw)
            and (mb := re.search(r",\s*$", text[:i])) is not None
            and (ma := re.match(r"\s*,", text[j:])) is not None
        ):
            # "думите „които не са български граждани“ и запетаята пред и след тях се
            # заличават" (ДВ бр. 34/2019 on ЗДПУ чл. 20, т. 8): both commas go (precision
            # round 11)
            return text[: mb.start()] + text[j + ma.end() :]
        if op.kind == "delete-words":
            start = i
            pron = re.search(r"запетаята\s+пред\s+(?:тях|нея|него)\b", op.raw)
            if (
                pron is None
                or re.search(re.escape(needle) + r"“{0,2},?\s+(?:и\s+)?запетаята\s+пред", op.raw)
            ) and re.search(r"запетаята\s+(?:пред|и\s+(?:думите|думата)|след\s+(?:думите|думата)\s+"
                         r"„[^„“]+“\s+и\s+(?:думите|думата))", op.raw):  # fmt: skip
                # "думите „т. 1 – 3“, запетаята пред тях и думите „и препоръката на ЕБО“ се
                # заличават" (ДВ бр. 67/2026, § 65): the comma before "тях" goes with the
                # words it follows in the instruction, not with the others
                # "след думата „мостри“ запетаята и думата „снимки“ се заличават" (ДВ бр.
                # 29/2020, § 34): the comma before the words goes with them
                start = text.rfind(",", 0, i)
                start = i if start == -1 else start
            elif re.search(r"запетаята\s+след", op.raw) and (mc := re.match(r"\s*,", text[j:])):
                # "думите „по образци“ и запетаята след тях се заличават" (ДВ бр. 29/2020)
                j += mc.end()
            elif _comma_to_conj(text, i, needle, op):
                start = i - 2
            return text[:start] + " " + text[j:]
        # insert-words
        new = _balance_quotes(op.new or "")
        if needle.count("„") > needle.count("“") and text[j : j + 1] == "“":
            # "след думите „букви „б“ се поставя запетая и се добавя „д“" (ДВ бр. 105/2018,
            # § 13): the anchor's own closing quote was dropped; insert after the letter's
            j += 1
            if re.fullmatch(r"[а-я]", new):
                new = f"„{new}“"  # a letter designator, quoted like its neighbours
        listed = _DESIG_RE.match(new) is not None and (
            text[j : j + 1] == "," or text[max(0, i - 2) : i] == ", "
        )
        if op.note and op.note.startswith("пред"):
            if listed and _DESIG_RE.match(text, i):
                # "преди думите „глава пета“ се добавя „глава трета, раздел III“" in "…, глава
                # пета, …" (ДВ бр. 39/2016, § 146): an item of the list
                return text[:i] + new + ", " + text[i:]
            return text[:i] + new + " " + text[i:]
        if re.search(r"\s(?:и|или)$", new) and re.match(r",\s", text[j:]):
            # "след думите „свидетелство за управление“ се добавя „контролен талон и“" in
            # "свидетелство за управление, свидетелство за регистрация …" (ДВ бр. 51/2007,
            # § 56, ЗДвП чл. 183, ал. 1, т. 1): words ending with a conjunction join the next
            # item of the list, after the comma
            return text[:j] + ", " + new + " " + text[j:].lstrip(", ")
        comma = _comma_put(op.raw, op.anchor or needle, op.new or "")
        if comma == "after" and not re.match(r"\s*(?:[,.;:]|$)", text[j:]):
            # "след думата „категории“ се добавя „М2, М3“ и се поставя запетая" in
            # "категории N2, N3" (ДВ бр. 64/2025, § 45): the comma follows the added words;
            # where the text already has one there ("за заеми, независимо …", ДВ бр. 86/2018,
            # § 3), or the text ends there ("изявления от органите на съдебната власт.", ДВ
            # бр. 63/2025, § 15), the comma put goes before them
            new, comma = new + ",", None
        sep = ", " if comma else " "
        if listed and _DESIG_RE.match(needle) and not comma:
            # "след думите „глава осма“ се добавя „глава осма „а“" in "…, глава осма, глава
            # девета „а“, …" (ДВ бр. 60/2011, § 4)
            sep = ", "
        if (
            re.fullmatch(r"\d+[а-я]?", new)
            and re.search(r"\d[а-я]?$", needle)
            and text[j : j + 1] == ","
        ):
            # "след думите „чл. 219“ се добавя „220“" in "чл. 219, 224" (ДВ бр. 42/2015, § 2):
            # a number put in a list of numbers
            sep = ", "
        if (
            text[j : j + 1] == "“"
            and (text[i - 1 : i] == "„" or text.rfind("„", 0, i) > text.rfind("“", 0, i))
            # a name of its own in quotes is never a continuation of the name: "след думите
            # „Вътрешна сигурност“ се добавя „дирекция „Международно оперативно
            # сътрудничество“" (ДВ бр. 56/2015, § 30, ЗМВР чл. 57, ал. 1)
            and (comma or re.match(r"(?:или|и|както|а|но)\s", new) or "„" in new)
        ):
            # "след думите „Електронен подател“ се поставя запетая" in "услугата „Електронен
            # подател“ при …" (ДВ бр. 29/2020, § 16): the comma follows the quoted name; so
            # do words that join another member ("след думите „Социално подпомагане“ се
            # добавя „или …“" in "дирекция „Социално подпомагане“.", ДВ бр. 100/2010, § 4).
            # Other words continue the name: „Гражданска отговорност на автомобилистите“
            # (ДВ бр. 103/2005). The anchor may be the name's last words: "след думата
            # „сигурност“ се добавя „или на Министерството …“" in "Агенция „Национална
            # сигурност“" (ДВ бр. 14/2015, § 107)
            j += 1
        return text[:j] + sep + new + text[j:]

    def _edge_words(self, op: AmendOp, change: Change, step: Step, scope: list[Node]) -> None:
        targets = [n for n in scope if any(n.path == t for t in op.targets)] or scope[:1]
        new = op.new or ""
        for n in targets:
            if op.heading:
                if not n.heading:
                    raise StepError(f"{n.slug} has no heading")
                h = n.heading.rstrip()
                # "В наименованието на раздел I … накрая се поставя точка и се добавя
                # „Профил на купувача“" (ДВ бр. 29/2020, § 10)
                sep = (". " if re.search(r"поставя\s+точка\s+и\s+се", op.raw)
                       else ", " if re.search(r"поставя\s+запетая", op.raw) else " ")  # fmt: skip
                h = h.rstrip(".") if sep == ". " else h
                # words added to a heading set in capitals are set in capitals too ("НЕЗАВИСИМ
                # ФИНАНСОВ ОДИТ" + „и ангажименти …“, ДВ бр. 72/2024, § 7, ЗСч глава пета)
                add = new.upper() if _capitals(h) else new
                n.heading = _tidy(add + " " + h if op.kind == "prepend-words" else h + sep + add)
                self._touch(n, change, step)
                continue
            text = n.text
            lo, hi = 0, len(text)
            if op.sentence:
                span = _sentence_span(text, op.sentence)
                if span is None:
                    raise StepError(f"sentence '{op.sentence}' not found")
                lo, hi = span
            seg = text[lo:hi].rstrip()
            if not seg:
                raise StepError("target has no text to extend")
            if op.kind == "prepend-words":
                if (
                    re.match(r"[А-Я][а-я]", seg)
                    and new[:1].isupper()
                    and "," in new
                    and not re.search(r"[.;:,]$", new)
                ):
                    # "в началото се добавят думите „Съставът, финансирането“" before
                    # "Функциите, задачите и редът …" (ДВ бр. 43/2002, § 75, ЗДвП ДР § 1, ал. 3):
                    # the words open a list that the old first word joins, in lower case (a
                    # phrase put before a comma, "Във връзка с …, Българската народна банка …",
                    # ЗКИ чл. 134, ал. 1, keeps the word as it is)
                    sep = ", "
                    seg = seg[:1].lower() + seg[1:]
                    out = new + sep + seg
                elif (
                    not re.search(r"[.;:,]$", new)
                    and (w := re.match(r"(\w+)\s", seg)) is not None
                    and w.group(1) in _OPENING_PREPOSITIONS
                ):
                    # „В съответствие с чл. 5 от Регламент (ЕС) № 1024/2013“ before „При
                    # упражняване на макропруденциалния надзор …“ (ДВ бр. 70/2024 on ЗКИ чл. 79,
                    # ал. 3): the old opening preposition goes on in lower case
                    out = new + " " + seg[:1].lower() + seg[1:]
                else:
                    out = new + " " + seg
            else:
                m = re.search(r"[.;:,]$", seg)
                trail = m.group(0) if m else ""
                core = seg[: -len(trail)] if trail else seg
                sep = ", " if re.search(r"поставя\s+запетая", op.raw) else " "
                if sep == ", " and re.fullmatch(r"и|или|както\s+и", new):
                    # "В т. 3 накрая се поставя запетая и се добавя съюзът „или“" (ДВ бр.
                    # 105/2014 on ЗКПО чл. 182, ал. 1): the list goes on after the
                    # conjunction; the point's final mark goes (precision round 11)
                    trail = ""
                out = core + sep + new + ("" if re.search(r"[.;:,]$", new) else trail)
                if (
                    re.search(r"добавя\s+следният\s+текст", op.raw)
                    and trail == "."
                    and re.match(r"[А-Я]", new)
                    and re.search(r"[.!?]$", new)
                ):
                    # "в т. 1 се добавя следният текст: „Текстът е разположен … .“" (ДВ бр.
                    # 33/1999, § 1, ЗДПНЗРБ): sentences of their own, after the unit's last
                    out = seg + " " + new
            n.text = _tidy(text[:lo] + out + " " + text[hi:])
            self._reenact_if_cites(n, op)
            self._touch(n, change, step)

    def _reenact_if_cites(self, n: Node, op: AmendOp) -> None:
        """New words that cite ("думите „т. 1 – 3“ се заменят с „т. 1 – 4“") are a new act
        of the legislator: the citation's intent dates from this amendment, not from the
        unit's first enactment (``Reference.intended``). So is a bare number put into a
        citation ("в нея числото „11“ се заменя с „12“" in "Алинея 11 не се прилага")."""
        if not op.new:
            return
        new = op.new.strip()
        bare = re.sub(r"^(?:,\s*|и\s+|или\s+)", "", new)
        if (
            op.kind == "insert-words"
            and op.anchor
            and (_CITES_RE.search(op.anchor) or _NUMBER_RE.fullmatch(op.anchor.strip()))
            and _NUMBER_RE.fullmatch(bare)
        ):
            # "след думите „ал. 3“ се добавя „или 4“" (ДВ бр. 86/2018, чл. 179 ЗОП)
            n.enactment = self._enact()
            return
        if (
            op.kind in ("append-words", "replace-words")
            and bare != new
            and _NUMBER_RE.fullmatch(bare)
            and re.search(_DESIGNATOR + r"\s*\d+[а-я]?\s*" + re.escape(new) + r"(?!\d)", n.text)
        ):
            # "В чл. 100, ал. 2, т. 3 накрая се добавя „и 3“" in "в случая по чл. 93, ал. 2."
            # (ДВ бр. 100/2010, § 13, with a new ал. 3 of чл. 93 in § 9); "в т. 1 думите „и 2“
            # се заменят с „и 3“" in "по чл. 320, ал. 1 и 2" (ДВ бр. 63/2017, § 64)
            n.enactment = self._enact()
            return
        if _CITES_RE.search(new) or (
            _NUMBER_RE.fullmatch(new)
            and re.search(_DESIGNATOR + r"\s*" + re.escape(new) + r"(?![\d])", n.text, re.I)
        ):
            n.enactment = self._enact()

    def _touch(self, n: Node, change: Change, step: Step, typ: ChangeType = "amended") -> None:
        if n.consolidation not in ("partial", "ai"):
            n.consolidation = "derived"
        n.change = replace(change, type=typ)
        if n.slug not in step.touched:
            step.touched.append(n.slug)

    def _payload(self, op: AmendOp) -> list[str]:
        if op.payload:
            return op.payload
        m = re.search(r"(?:така|следния текст)\s*:\s*(„.*)$", op.raw)
        # "след чл. 479 се създава наименование „Раздел V Решение по …“." (ДВ бр. 63/2017)
        m = m or re.search(r"се\s+създава\s+наименование\s*:?\s*(„(?:Раздел|Глава)\s.*“)", op.raw)
        # "В § 1 „Допълнителна разпоредба“ се създава т. 15: „15. „Членове на семействата“ са
        # …“" (ДВ бр. 103/2004, § 2, ЗБДС): the new unit on the instruction's own line
        m = m or (
            re.search(r"(?:се\s+създава(?:т)?|[Сс]ъздава(?:т)?\s+се)\s[^„“:]*:\s*(„.*)$", op.raw)
            if op.kind == "insert"
            else None
        )
        return [m.group(1)] if m else []

    def _replace_lead(self, op: AmendOp, change: Change, step: Step, payload: list[str]) -> None:
        """ "В ал. 1 текстът преди т. 1 се изменя така: „(1) Възложителят … начини:“": the
        text of the unit that holds т. 1, its points kept."""
        n = self.live(op.targets[0])  # _resolved: already the unit that holds т. 1
        if n is None:
            raise StepError("lead text: no enclosing unit")
        line = " ".join(strip_outer_quotes([" ".join(payload)]))
        pn = parse_payload([line], n.path[:-1], n.path[0].zone if n.path else None)
        if pn and n.path and n.path[-1].t == "art" and [s.t for s in pn[0].path] == ["para"]:
            # "§ 12. В чл. 14 … основният текст се изменя така: „(1) Всяка обществена
            # поръчка …:“" (ДВ бр. 29/2020): the lead-in of an article with paragraphs is
            # that of the алинея the new text names
            n = self.live((*n.path, *pn[0].path)) or n
            pn = [PNode(n.path, pn[0].text, pn[0].heading), *pn[1:]]
        if pn and pn[0].path and pn[0].path != n.path:
            raise StepError(f"new text is for {path_slug(pn[0].path)}, not {n.slug}")
        n.text = _tidy(pn[0].text if pn else line)
        n.enactment = self._enact()
        if n.unknown:
            n.unknown = False
            n.consolidation = "derived"
        self._touch(n, change, step)

    def _next_sibling(self, t: Path) -> bool:
        """``t`` would be the next unit of its kind in a parent that exists: ал. 5 of an
        article whose last алинея is ал. 4, which never had an ал. 5."""
        if not t or self.get(t) is not None or (len(t) > 1 and self.live(t[:-1]) is None):
            return False
        last = t[-1]
        if last.t not in ("para", "item", "letter") or last.s or last.n < 2:
            return False
        sibs = [
            n.path[-1]
            for n in self.nodes.values()
            if len(n.path) == len(t) and n.path[:-1] == t[:-1] and n.path[-1].t == last.t
        ]
        return bool(sibs) and max((p.n, p.s) for p in sibs) == (last.n - 1, 0)

    def _replace(self, op: AmendOp, change: Change, step: Step) -> None:
        if op.heading and not op.targets and op.note == "zone heading":
            # a zone renamed within its kind ("Допълнителна разпоредба" → "Допълнителни
            # разпоредби"): zones are no units, nothing to change
            step.warnings.append("a zone's heading renamed within its kind: nothing to apply")
            return
        if not op.targets:
            raise StepError("no target unit")
        if (
            op.note is None
            and len(op.targets) > 2
            and len(op.targets[0]) >= 1
            and op.targets[0][-1].t in ("chapter", "section")
            and self.live(op.targets[0]) is not None
            and all(len(t) == 1 and t[0].t == "art" for t in op.targets[1:])
            and any(self.live(t) is None for t in op.targets[1:])
        ):
            # "Глава трета „Финансиране …“ с чл. 11 – 26 се изменя така:" (ДВ бр. 74/2024, §
            # 14 on ППЗЗДН), where чл. 25 and 26 were never made: the heading with the
            # articles from the first to the last that exist, as "Глава втора се изменя така"
            arts = sorted(op.targets[1:], key=order_key)
            step.warnings.append(
                "articles named with the heading that do not exist: "
                + ", ".join(path_slug(t) for t in arts if self.live(t) is None)
            )
            op = replace(op, targets=[op.targets[0], arts[0], arts[-1]], note="whole heading")
            self._replace_whole_heading(op, change, step, self._payload(op))
            return
        for t in op.targets:
            if (
                (n := self.get(t)) is not None
                and n.status == "voided"
                and not (op.heading or op.sentence or op.note)
            ):
                # "В чл. 351 ал. 2 се изменя така:" (ДВ бр. 96/2018), a month after КС
                # Решение № 14/2018 voided it: the legislator enacts it anew
                step.warnings.append(f"{n.slug} enacted anew after the КС voided it")
            elif (
                n is not None
                and n.status == "repealed"
                and len(op.targets) > 1
                and t not in (op.targets[0], op.targets[-1])
                and not (op.heading or op.sentence or op.note)
            ):
                # "Алинеи 3 – 7 се изменят така: „(3) … (7) …“" (ДВ бр. 64/2020, § 21, т. 2,
                # ЗППЦК чл. 110), where ал. 5 went in 2007: a range's new text enacts anew
                # the repealed unit inside it
                step.warnings.append(f"{n.slug} enacted anew within the range")
            elif self.live(t) is None:
                if (
                    len(op.targets) == 1
                    and self._next_sibling(t)
                    and not (op.heading or op.sentence or op.note)
                ):
                    # "В чл. 17 ал. 5 се изменя така: „(5) …“" where чл. 17 ends with ал. 4
                    # (ДВ бр. 104/2020, § 5, ЗДДС; also § 35 on чл. 135, ал. 4): a slip for
                    # "се създава", which НАП's consolidated text applies as "Нова"
                    step.warnings.append(f"{path_slug(t)} created: „се изменя“ of a unit "
                                         "that does not exist yet")  # fmt: skip
                    self._insert(replace(op, kind="insert"), change, step)
                    return
                if not (op.note == "whole annex" and self._never_had_annex(t)):
                    raise StepError(f"target {path_slug(t)} does not exist")
        payload = self._payload(op)
        if not payload:
            raise StepError("no new text")
        if op.note == "whole annex":
            self._whole_annex(op, change, step, payload)
            return
        if op.note == "whole heading":
            self._replace_whole_heading(op, change, step, payload)
            return
        if op.heading:
            self._replace_heading(op, change, step, payload)
            return
        if op.sentence:
            self._replace_sentence(op, change, step, payload)
            return
        if op.note and ("lead text" in op.note or "main text" in op.note):
            self._replace_lead(op, change, step, payload)
            return
        anchor = op.targets[0][:-1]
        zone = op.targets[0][0].zone if op.targets[0] else None
        pnodes = parse_payload(payload, anchor, zone)
        if len(pnodes) >= 1 and pnodes[0].path == () and len(op.targets) == 1:
            # bare wording: the whole text of the target, its children dropped
            pnodes = [PNode(op.targets[0], " ".join(p.text for p in pnodes), None)]
        pnodes = _drop_bare_parent(pnodes, anchor, op.targets)
        if (
            len(op.targets) == 1
            and len(pnodes) == 1
            and pnodes[0].path == op.targets[0]
            and pnodes[0].text.rstrip(' “”"').endswith(":")
            and (cur := self.live(op.targets[0])) is not None
            and any(
                m.status == "live" and m.parent == cur.slug and m.path[-1].t in ("item", "letter")
                for m in self.nodes.values()
            )
        ):
            # "Алинея 1 се изменя така: „(1) Продажба … при наличие на следните условия:“" (ДВ
            # бр. 80/2025, § 14 on ППЗНИ чл. 28): a new lead-in alone, ending on a colon; the
            # points under it stay
            step.warnings.append(f"{cur.slug}: the new text is a lead-in; its points kept")
            self._replace_lead(op, change, step, payload)
            return
        tset = {path_slug(t) for t in op.targets}
        roots = [
            p for p in pnodes if not any(is_prefix(t, p.path) and t != p.path for t in op.targets)
        ]
        extra = self._extra_siblings(op.targets, roots)
        if extra:
            # "Точки 5 и 6 се изменят така: „5. … 6. … 6а. … 6б. … 6в. … 6г. …“" (ДВ бр.
            # 24/2009, § 33, ЗКИ ДР § 1, ал. 1): the new text also holds points after the
            # last one it names; they are created with it
            step.warnings.append(
                "the new text also creates " + ", ".join(path_slug(t) for t in extra)
            )
            op = replace(op, targets=[*op.targets, *extra])
            tset |= {path_slug(t) for t in extra}
            roots = [
                p
                for p in pnodes
                if not any(is_prefix(t, p.path) and t != p.path for t in op.targets)
            ]
        if {path_slug(p.path) for p in roots} != tset:
            got = ", ".join(path_slug(p.path) for p in roots) or "nothing"
            raise StepError(f"new text is for {got}, not {', '.join(sorted(tset))}")
        enact = self._enact()
        for t in op.targets:
            old = {n.slug: n for n in self.subtree(t)}
            root_parent = old[path_slug(t)].parent if path_slug(t) in old else self._parent_for(t)
            again = {path_slug(p.path) for p in pnodes if is_prefix(t, p.path)}
            for slug, n in old.items():
                if slug == path_slug(t):
                    continue
                if slug in again:
                    del self.nodes[slug]
                elif n.status == "live":
                    # "Алинея 1 се изменя така: „(1) Пълно осиновяване се допуска, когато
                    # …“" (СК чл. 82, ДВ бр. 106/2023, § 6): the points the new text leaves
                    # out are gone with the old text. They were not repealed ("… се
                    # отменя"): the unit is absent from that day, its last version closed by
                    # this step, and the rewrite of its parent says why (#115, review r1)
                    del self.nodes[slug]
                    if slug not in step.touched:
                        step.touched.append(slug)
            for p in pnodes:
                if not is_prefix(t, p.path):
                    continue
                prev = old.get(path_slug(p.path))
                node = Node(
                    path=p.path,
                    text=p.text,
                    heading=p.heading
                    if p.heading is not None
                    else (prev.heading if prev else None),
                    lineage=prev.lineage if prev else self._fresh(),
                    consolidation="derived",
                    change=replace(change, type="amended" if prev else "inserted"),
                    parent=root_parent if p.path == t else path_slug(p.path[:-1]),
                    enactment=enact,
                )
                self.nodes[node.slug] = node
                step.touched.append(node.slug)

    def _never_had_annex(self, t: Path) -> bool:
        """An annex of which the act's text has no unit at all, live or not, and which is not
        the sole annex under another name („Приложение № 1“ for „Приложението“)."""
        if len(t) != 1 or t[0].t != "annex" or self.unknown_base:
            return False
        if any(n.path[:1] == t for n in self.nodes.values()):
            return False
        sole = path_slug((Segment(t="annex", n=0),))
        return not (t[0].n == 1 and not t[0].s and sole in self.nodes)

    def _whole_annex(self, op: AmendOp, change: Change, step: Step, payload: list[str]) -> None:
        """ "Приложение № 2 към чл. 6, ал. 1, т. 2 и 3 се изменя така: „…“", "Създава се
        приложение № 2а към чл. 35а: „…“" (ДВ бр. 94/2007, §§ 61 – 65, ЗБР): the annex with
        all its units gives way to the new text, read as the base act's annexes are read
        (:func:`murtvi.parse.structure.annex_units`: a list by its units, a table as one)."""
        from murtvi.legal.paths import ANNEX_RE  # noqa: PLC0415
        from murtvi.parse.structure import Annex, annex_units  # noqa: PLC0415

        if not self.whole_annexes:
            raise StepError("annex replaced whole: the recipe does not consolidate its annexes")
        t = op.targets[0]
        old = self.live(t)
        if op.kind == "replace" and old is None:
            if not self._never_had_annex(t):
                raise StepError(f"target {path_slug(t)} does not exist")
            # "Приложение № 1 към чл. 74ж, ал. 1 се изменя така: …" (ДВ бр. 101/2015, § 47 on
            # ЗНЗ), an annex the act's text never had (ДВ's HTML of the base left it to the
            # PDF): its new text is whole, so the annex reads it from this day (engine round 6)
            step.warnings.append(f"{path_slug(t)} not in the text before; replaced whole")
        if op.kind == "insert" and old is not None:
            raise StepError(f"{old.slug} already exists")
        lines = [x.strip() for x in strip_outer_quotes(payload) if x.strip()]
        label = f"Приложение № {t[0].n}{index_letter(t[0].s) if t[0].s else ''}"
        if lines and (m := ANNEX_RE.match(lines[0])) is not None and m.start() == 0:
            title, lines = lines[0], lines[1:]
        else:
            title = label
        units = annex_units(Annex(title=title, lines=lines))
        if not units or units[0].path != t:
            got = path_slug(units[0].path) if units else "nothing"
            raise StepError(f"new text is for {got}, not {path_slug(t)}")
        before = {n.slug: n for n in self.subtree(t)} if old is not None else {}
        for slug in before:
            del self.nodes[slug]
        new = {u.slug for u in units}
        step.touched += [s for s in before if s not in new]
        enact = self._enact()
        anew = op.kind == "replace" and old is None  # an annex the text never had
        for u in units:
            prev = before.get(u.slug)
            node = Node(
                path=u.path,
                text=" ".join(u.text_lines),
                heading=u.heading,
                lineage=prev.lineage if prev else self._fresh(),
                consolidation="derived",
                change=replace(change, type="amended" if prev or anew else "inserted"),
                parent=u.parent,
                enactment=enact,
                since=prev.since if prev else self.today,
            )
            self.nodes[node.slug] = node
            step.touched.append(node.slug)

    def _replace_whole_heading(
        self, op: AmendOp, change: Change, step: Step, payload: list[str]
    ) -> None:
        """ "Глава втора се изменя така: „Глава втора … Раздел I … Чл. 8. … Чл. 10з. …“" (ДВ бр.
        95/2005, § 2, ЗИ): the heading with every unit under it gives way to the new text.
        A unit the new text keeps keeps its lineage; one it leaves out is gone from that day,
        as the points an „Алинея 1 се изменя така“ leaves out (``_replace``)."""
        t = op.targets[0]
        head = self.live(t)
        if head is None or len(op.targets) not in (1, 3):
            raise StepError(f"target {path_slug(t)} does not exist")
        # "Досегашната глава пета … става глава седма … и се изменя така" (ДВ бр. 102/2022, §
        # 29, ЗПЗП): the new text is under the new number
        want = (*t[:-1], *op.to[0][-1:]) if len(op.to) == 1 else t
        if want != t and (occ := self.live(want)) is not None:
            raise StepError(f"{occ.slug} is occupied")
        if t[0].t == "annex" and not self.whole_annexes:
            raise StepError(
                "an annex's раздел replaced whole: the recipe does not consolidate its annexes"
            )
        if t[0].t == "annex":
            pnodes = self._annex_part(t[0], payload, want[-1] if len(want) == 2 else None)
        else:
            pnodes = parse_payload(payload, t[:-1], None)
        if not pnodes or pnodes[0].path != want:
            got = path_slug(pnodes[0].path) if pnodes and pnodes[0].path else "nothing"
            raise StepError(f"new text is for {got}, not {path_slug(want)}")
        old = {n.slug: n for n in [head, *self._members(t)]}
        if len(op.targets) == 3:
            # the articles the instruction names with the heading, from the first to the last
            lo, hi = order_key(op.targets[1]), order_key(op.targets[2])
            for nd in list(self.nodes.values()):
                if (
                    nd.status == "live"
                    and len(nd.path) == 1
                    and nd.path[0].t == "art"
                    and (lo <= order_key(nd.path) <= hi)
                ):
                    old |= {m.slug: m for m in self.subtree(nd.path)}
        if len(op.to) == 1:
            # not the units this law has just put in (its new глава пета, created by the § before)
            old = {k: n for k, n in old.items()
                   if k == head.slug or not (n.change and n.change.source == change.source
                                             and n.change.type == "inserted")}  # fmt: skip
        for p in pnodes:
            if (n := self.get(p.path)) is not None and n.status == "live" and n.slug not in old:
                raise StepError(f"{n.slug} already exists outside {path_slug(t)}")
        new = {path_slug(p.path) for p in pnodes}
        for slug, n in old.items():
            if slug in new:
                del self.nodes[slug]
            elif n.status == "live":
                del self.nodes[slug]
                step.touched.append(slug)
        enact = self._enact()
        under = head.parent
        for p in pnodes:
            prev = old.get(path_slug(p.path))
            if p.path == want:
                parent = head.parent
            elif len(p.path) == 1:
                parent = under
            else:
                parent = path_slug(p.path[:-1])
            node = Node(
                path=p.path,
                text=p.text,
                heading=p.heading if p.heading is not None else (prev.heading if prev else None),
                lineage=prev.lineage if prev else self._fresh(),
                consolidation="derived",
                change=replace(change, type="amended" if prev else "inserted"),
                parent=parent,
                enactment=enact,
                since=prev.since if prev else self.today,
            )
            self.nodes[node.slug] = node
            if _is_heading(node):
                under = node.slug
            step.touched.append(node.slug)
        self._release_held(change.source, step)

    def _annex_part(
        self, annex: Segment, payload: list[str], want: Segment | None = None
    ) -> list[PNode]:
        """A part of an annex (its раздел with the points under it) set out as new text: read
        as the annex's own lines are (:func:`murtvi.parse.structure.annex_units`), "II. …" a
        раздел by its Roman number."""
        from murtvi.parse.structure import Annex, annex_units  # noqa: PLC0415

        label = f"Приложение № {annex.n}{index_letter(annex.s) if annex.s else ''}"
        lines = [x.strip() for x in strip_outer_quotes(payload) if x.strip()]
        units = annex_units(Annex(title=label, lines=lines))[1:]
        out = [PNode(u.path, " ".join(u.text_lines), u.heading) for u in units]
        if (
            want is not None
            and want.t == "section"
            and want.n
            and out
            and len(out[0].path) == 2
            and out[0].path[1].t == "section"
            and not out[0].path[1].n
            and lines
            and re.match(r"^[IVXХІ]{1,6}\.\s", lines[0])
        ):
            # „Х. Министерство на финансите …“ alone: раздел X, as the law names it, not раздел
            # „Х“ (the letter; :func:`annex_units` reads it so with no раздел IX before it)
            first = out[0].path[1]
            out = [
                replace(q, path=(q.path[0], want, *q.path[2:])) if q.path[1:2] == (first,) else q
                for q in out
            ]
        return out

    def _release_held(self, source: str, step: Step) -> None:
        """Units this law created and kept aside in a numbering clash take their numbers once
        the law itself has moved the occupants away: ДВ бр. 102/2022, § 28 creates a new
        глава пета with чл. 48 – 83 while the old one stands; § 29 then makes the old глава
        пета с чл. 49а – 53 глава седма с чл. 85 – 87 (ЗПЗП)."""
        for h in list(self.held):
            src = h.nodes[0].change.source if h.nodes and h.nodes[0].change else None
            if src != source or any(self.live(m.path) is not None for m in h.nodes):
                continue
            self.held.remove(h)
            for m in h.nodes:
                self.nodes[m.slug] = m
                step.touched.append(m.slug)
            h.step.warnings.append(f"{path_slug(h.root)} placed once the law moved the other "
                                   "unit of that number")  # fmt: skip

    def _extra_siblings(self, targets: list[Path], roots: list[PNode]) -> list[Path]:
        """Roots of a new text past the last target, siblings of it, that do not exist yet."""
        if not targets or len({t[:-1] for t in targets}) != 1:
            return []
        last = max(targets, key=order_key)
        seen = {path_slug(t) for t in targets}
        rest = [p.path for p in roots if path_slug(p.path) not in seen]
        extra = [r for r in rest if len(r) == len(last)]
        if any(not any(is_prefix(e, r) for e in extra) for r in rest):
            return []
        if not extra or not all(
            e[:-1] == last[:-1] and e[-1].t == last[-1].t and order_key(e) > order_key(last)
            and self.get(e) is None
            for e in extra
        ):  # fmt: skip
            return []
        return extra

    def _replace_heading(self, op: AmendOp, change: Change, step: Step, payload: list[str]) -> None:
        """ "Наименованието на глава трета се изменя така: „…“" / "Заглавието на чл. 5 …"."""
        if (
            len(op.targets) == 1
            and len(payload) == 2
            and op.targets[0]
            and op.targets[0][-1].t in ("chapter", "section", "part", "division")
            and re.match(
                r"^„\s*(?:Глава|Раздел|Част|Дял)\s+\S+(?:\s+„[а-я]“)?\s*$", payload[0].strip()
            )
            and "„" not in payload[1].strip()[:1]
            and "“" in payload[1]
        ):
            # "Наименованието на раздел I от глава втора се изменя така: / „Раздел I /
            # Взаимодействие за защита, …“." (ДВ бр. 74/2024, § 6 on ППЗЗДН): the heading's
            # designator on a line of its own, then its title
            payload = ["„" + payload[1].strip()]
        if len(op.targets) != 1 or len(payload) != 1:
            raise StepError("heading replacement needs one unit and one line of new text")
        n = self.live(op.targets[0])
        assert n is not None
        line = payload[0].strip()
        if not line.startswith("„") or "“" not in line:
            raise StepError("new heading is not quoted")
        # the whole quote, first „ to last “: ДВ collapses an inner and the outer closing
        # quote ("…, наричан по-нататък „Регламент (ЕС) 2020/1784“.")
        n.heading = line[1 : line.rindex("“")].strip()
        self._touch(n, change, step)

    def _delete_sentence(self, op: AmendOp, change: Change, step: Step) -> None:
        """ "В ал. 1 изречение второ се заличава"."""
        if len(op.targets) != 1:
            raise StepError("sentence deletion needs exactly one unit")
        n = self.live(op.targets[0])
        if n is None:
            raise StepError(f"target {path_slug(op.targets[0])} does not exist")
        assert op.sentence is not None
        span = _sentence_span(n.text, op.sentence)
        if span is None and (cl := _last_clause(n.text, op.sentence)) is not None:
            # "В чл. 55е, т. 6 изречение второ се заличава." (ДВ бр. 17/2018 on ЗФ) in "…
            # животните; в случаите, когато …": ДВ counts the part after the semicolon as a
            # sentence; the unit keeps its own final mark (precision round 11)
            step.warnings.append(f"sentence {op.sentence} read as the part after „;“")
            n.text = _tidy(n.text[: cl[0]] + cl[2])
            self._touch(n, change, step)
            return
        if span is None:
            raise StepError(f"sentence '{op.sentence}' not found in {n.slug}")
        lo, hi = span
        n.text = _tidy(n.text[:lo] + n.text[hi:])
        self._touch(n, change, step)

    def _replace_sentence(
        self, op: AmendOp, change: Change, step: Step, payload: list[str]
    ) -> None:
        """ "В ал. 6 изречение първо се изменя така: „…“": only that sentence changes."""
        if len(op.targets) != 1:
            raise StepError("sentence replacement needs exactly one unit")
        n = self.live(op.targets[0])
        assert n is not None and op.sentence is not None
        span = _sentence_span(n.text, op.sentence)
        if span is None:
            raise StepError(f"sentence '{op.sentence}' not found in {n.slug}")
        if len(payload) > 1:
            self._replace_last_sentence_with_points(n, span, payload, change, step)
            return
        q = re.match(r"„(?:[^„“]|„[^„“]*“)*“", payload[0].strip())
        if q is None:
            raise StepError("new sentence is not quoted")
        # inline payload: only the first quote is the sentence ("…“, а в изречение второ …")
        new = q.group(0)[1:-1].strip()
        rest = payload[0].strip()[q.end() :]
        if (
            not re.search(r"[.;!?]\s*“$", q.group(0))  # a quoted term, not a whole sentence
            and re.match(r"\s+[а-я]", rest)
            and not re.search(r"\bсе\s+(?:създава|изменя|заменя|добавя|заличава|отменя)", rest)
            and (end := rest.rfind("“")) > 0
        ):
            # "изречение първо се изменя така: „Лице, установено на територията на
            # страната“ е лице, което …“;" (ДВ бр. 115/2025, § 61, ЗДДС § 1, т. 11 ДР): the
            # sentence opens with a quoted term, and the ДВ dropped the outer quote
            new = (q.group(0) + rest[:end]).strip()
        lo, hi = span
        n.text = _tidy(n.text[:lo] + new + " " + n.text[hi:])
        # "Досегашната ал. 3 става ал. 4 и в нея изречение първо се изменя така: „… по ал. 2
        # или 3 …“" (ДВ бр. 62/2016, § 79, with a new ал. 3): a citation in the new
        # sentence is the legislator's as of this amendment
        self._reenact_if_cites(n, replace(op, new=new))
        self._touch(n, change, step)

    def _replace_last_sentence_with_points(
        self, n: Node, span: tuple[int, int], payload: list[str], change: Change, step: Step
    ) -> None:
        """ "В ал. 1 изречение второ се изменя така: „Искането се уважава, освен ако: / 1. … /
        2. …“" (ДВ бр. 59/2026, § 18 on НПК чл. 423): the last sentence now leads into
        points, which become the unit's own."""
        lo, hi = span
        zone = n.path[0].zone if n.path else None
        pnodes = parse_payload(payload, n.path, zone)
        kids = [p for p in pnodes if p.path[: len(n.path)] == n.path and len(p.path) > len(n.path)]
        if (
            n.text[hi:].strip()
            or not pnodes
            or pnodes[0].path != ()
            or not pnodes[0].text.rstrip().endswith(":")
            or len(kids) != len(pnodes) - 1
            or any(is_prefix(n.path, m.path) and m.path != n.path for m in self.nodes.values())
        ):
            raise StepError("the new sentence spans several lines (with sub-units)")
        n.text = _tidy(n.text[:lo] + pnodes[0].text.strip())
        self._touch(n, change, step)
        enact = self._enact()
        for p in kids:
            node = Node(path=p.path, text=p.text, heading=p.heading, lineage=self._fresh(),
                        consolidation="derived", change=replace(change, type="inserted"),
                        parent=path_slug(p.path[:-1]), enactment=enact)  # fmt: skip
            self.nodes[node.slug] = node
            step.touched.append(node.slug)

    def _append_sentence_with_points(
        self, n: Node, op: AmendOp, change: Change, step: Step
    ) -> None:
        """ "В т. 5 се създава изречение трето: „При определяне на допълнителното капиталово
        изискване се вземат предвид: / а) … / в) ….“" (ДВ бр. 105/2011, § 32, ЗКИ чл. 103,
        ал. 2, т. 5): the new last sentence leads into points, which become the unit's own."""
        k = _SENTENCE_ORD.get(op.sentence or "", 0)
        starts = [0, *(x.end() for x in _SPLIT_RE.finditer(n.text))]
        zone = n.path[0].zone if n.path else None
        pnodes = parse_payload(op.payload, n.path, zone)
        kids = [p for p in pnodes if p.path[: len(n.path)] == n.path and len(p.path) > len(n.path)]
        if (
            not (op.sentence == "последно" or k in (len(starts) + 1, len(starts) + 2))
            or not pnodes
            or pnodes[0].path != ()
            or not pnodes[0].text.rstrip().endswith(":")
            or not kids
            or len(kids) != len(pnodes) - 1
            or any(
                is_prefix(n.path, m.path) and m.path != n.path and m.status == "live"
                for m in self.nodes.values()
            )
        ):
            raise StepError("the new sentence spans several lines (with sub-units)")
        if k == len(starts) + 2:
            # (the т. 5 of ДВ бр. 105/2011 runs its two sentences together with "; ")
            step.warnings.append(f"{n.slug} has {len(starts)} sentences; sentence {k} added last")
        n.text = _tidy(n.text + " " + pnodes[0].text.strip())
        self._touch(n, change, step)
        enact = self._enact()
        for p in kids:
            prev = self.nodes.get(path_slug(p.path))
            node = Node(path=p.path, text=p.text, heading=p.heading,
                        lineage=prev.lineage if prev else self._fresh(),
                        consolidation="derived", change=replace(change, type="inserted"),
                        parent=path_slug(p.path[:-1]), enactment=enact)  # fmt: skip
            self.nodes[node.slug] = node
            step.touched.append(node.slug)

    def _insert_sentence(self, op: AmendOp, change: Change, step: Step) -> None:
        """ "В ал. 3 се създава (ново) изречение трето: „…“" (the sentences after it move
        down, which the act then states as "досегашното изречение трето става …")."""
        if len(op.targets) != 1:
            raise StepError("sentence insertion needs exactly one unit")
        n = self.live(op.targets[0])
        if n is None:
            raise StepError(f"target {path_slug(op.targets[0])} does not exist")
        # "изречение второ се изменя така: „…“ и се създава изречение трето: „…“" (ДВ бр.
        # 62/2016, § 148, ЗСВ чл. 258, ал. 1): the quote after "се създава", not the first
        m = re.search(
            # "В ал. 2 накрая се създава изречение: „…“" (ДВ бр. 106/2023, § 9, ЗКПО чл. 209):
            # no ordinal
            r"създава(?:т)?\s+(?:ново\s+|нови\s+)?изречени[ея](?:\s+[\w\s,]+?)?\s*:\s*"
            r"(„(?:[^„“]|„[^„“]*“)*“)",
            op.raw,
        ) or re.search(r"изречени[ея]\s+[\w\s,]+?:\s*(„(?:[^„“]|„[^„“]*“)*“)", op.raw)
        m2 = re.search(r"изречени[ея]\s+[\w\s,]+?:\s*„(.*)“\W*$", op.raw) if m is None else None
        if m is not None:
            new = m.group(1)[1:-1].strip()
        elif m2 is not None and m2.group(1).count("„") == m2.group(1).count("“") + 1:
            # "… на Национална агенция „Пътна инфраструктура.“" (ДВ бр. 69/2008, § 35, ЗДвП
            # чл. 167, ал. 3): the inner quote closes after the final mark; it closes before
            new = re.sub(r"([.;])$", r"“\1", m2.group(1).strip())
            if new.count("„") != new.count("“"):
                new += "“"
        elif len(op.payload) == 1 and re.match(r"„.*“\W*$", op.payload[0].strip()):
            line = op.payload[0].strip()
            new = line[1 : line.rindex("“")].strip()
        elif len(op.payload) > 1 and op.payload[0].strip().endswith(":"):
            self._append_sentence_with_points(n, op, change, step)
            return
        else:
            raise StepError("new sentence text not found")
        k = _SENTENCE_ORD.get(op.sentence or "", 0)
        starts = [0, *(x.end() for x in _SPLIT_RE.finditer(n.text))]
        if op.sentence == "последно" or k == len(starts) + 1:
            n.text = _tidy(n.text + " " + new)
        elif k == len(starts) + 2 and not n.text.rstrip().endswith(":"):
            # "В ал. 9 се създава изречение четвърто" (ДВ бр. 63/2025, § 2, ЗП чл. 10), in
            # force before the law that creates изречение трето (бр. 64/2025, § 110, in force
            # later): the sentence goes last; the later one is put before it in its turn.
            # Not after a lead-in ("… на две от следните условия:", ЗКПО ДР § 1, т. 64):
            # there the sentence follows the points, which the text cannot place
            step.warnings.append(f"{n.slug} has {len(starts)} sentences; sentence {k} added last")
            n.text = _tidy(n.text + " " + new)
        elif 1 <= k <= len(starts):
            i = starts[k - 1]
            n.text = _tidy(n.text[:i] + new + " " + n.text[i:])
        else:
            raise StepError(f"{n.slug} has {len(starts)} sentences; cannot create sentence {k}")
        if k:
            self.new_sentences.append((n.slug, change.source, k))
        self._reenact_if_cites(n, replace(op, new=new))
        self._touch(n, change, step)

    def _letters_into_the_point_that_has_them(self, op: AmendOp) -> AmendOp:
        """„1. В ал. 2: … б) в т. 2: … зз) буква „р“ се изменя така: … в) създават се букви
        „с – я“:“ (ДВ бр. 65/2006, § 70, ЗВ чл. 151): new letters named under an алинея that
        has points and no letters go on the one point whose letters end just before them."""
        ts = op.targets
        if not ts or any(not t or t[-1].t != "letter" or len(t) < 2 for t in ts):
            return op
        parent = ts[0][:-1]
        if any(t[:-1] != parent for t in ts) or self.get(parent) is None:
            return op
        live = [n for n in self.nodes.values() if n.status == "live"]
        if any(n.path[:-1] == parent and n.path[-1].t == "letter" for n in live):
            return op
        first = min(t[-1].n for t in ts)
        hosts = {
            n.path[:-1]
            for n in live
            if len(n.path) == len(parent) + 2
            and n.path[: len(parent)] == parent
            and n.path[-2].t == "item"
            and n.path[-1].t == "letter"
            and not n.path[-1].s
        }
        fits = [
            h for h in hosts
            if max(n.path[-1].n for n in live if n.path[:-1] == h and n.path[-1].t == "letter")
            == first - 1 - (1 if first - 1 in (10, 27, 28) else 0)
        ]  # fmt: skip
        if len(fits) != 1:
            return op
        return replace(op, targets=[(*fits[0], t[-1]) for t in ts])

    def _insert(self, op: AmendOp, change: Change, step: Step) -> None:
        if op.note == "whole annex":
            payload = self._payload(op)
            if not payload:
                raise StepError("no new text")
            self._whole_annex(op, change, step, payload)
            return
        if op.sentence and op.targets:
            self._insert_sentence(op, change, step)
            return
        op = self._letters_into_the_point_that_has_them(op)
        payload = self._payload(op)
        if (
            not op.targets
            and len(payload) == 1
            and _SUBSECTION_RE.match(" ".join(strip_outer_quotes(payload)).strip())
        ):
            # "В глава трета, раздел III преди чл. 28 се създава наименование: „Подраздел I
            # Придобиване и увеличаване на квалифицирано дялово участие“" (ДВ бр. 67/2026, § 15,
            # ЗКИ): a subsection is not a unit of the schema; nothing of the text changes
            step.warnings.append("подраздел: not a unit of the schema, its heading is not kept")
            return
        # "Създава се нов дял четвърти с нови чл. 205 – 209" (ДВ бр. 25/2022, § 37, ЗПФИ)
        # after the old one went: in the old one's place, inside its част
        if (
            op.targets
            and self.get(op.targets[0]) is None
            and (h := self._nested_heading(op.targets[0])) is not None
            and (old := self.get(h)) is not None
            and old.status != "live"
        ):
            op = replace(op, targets=[h, *op.targets[1:]])
        if op.targets and (el := self._elided_para(op.targets)) is not None:
            op = replace(op, targets=el)
        if op.targets and (art := self._paraless(op.targets)) is not None:
            # "Създава се ал. 2" in чл. 25 of the ЗЧРБ, an article of points with no алинеи
            # (ДВ бр. 36/2009, § 2): the law reads its text as ал. 1, though it does not say
            # "досегашният текст става ал. 1"; it moves there first
            step.warnings.append(f"{art.slug}: its text becomes ал. 1 before the new алинеи")
            self._text_to_para(
                replace(op, kind="renumber", targets=[], to=[(*art.path, Segment(t="para", n=1))]),
                change,
                step,
            )
        if op.targets and (mv := self._moved_today(op.targets)) is not None:
            step.warnings.append(
                f"{path_slug(op.targets[0][:-1])} was renumbered {path_slug(mv[0][:-1])} the "
                "same day: the points continue its list"
            )
            op = replace(op, targets=mv)
        if op.targets and op.anchor and [x.t for x in op.targets[0]] == ["section"]:
            op = replace(op, targets=[self._in_chapter_of(op.anchor, t) for t in op.targets])
        if not op.targets:
            if op.note and op.note.lower().startswith("изречени") and payload:
                raise StepError("sentence insertion without a resolvable unit")
            raise StepError(f"insertion point not understood: {op.note or op.raw[:60]}")
        if not payload:
            raise StepError("no new text")
        if (
            not op.targets[0][:-1]
            and RANK[op.targets[0][0].t] > 0
            and (zm := re.search(r"\b[Вв]\s+(\w+\s+разпоредб[аи])\s+се\s+създава", op.raw))
        ):
            # "В допълнителната разпоредба се създава т. 13" (ДВ бр. 108/2023, § 10): the
            # one § of that zone
            z = parse_zone(re.sub(r"ата\b", "ите", zm.group(1)).replace("разпоредба", "разпоредби"))
            secs = [n.path for n in self.nodes.values()
                    if len(n.path) == 1 and n.path[0].t == "sec" and n.path[0].zone == z
                    and n.status == "live"]  # fmt: skip
            if z is not None and len(secs) > 1 and op.targets[0][0].t == "item":
                # "В допълнителните разпоредби се създава т. 28:" (ДВ бр. 54/2012, § 203, ЗЕВИ;
                # бр. 22/2009, § 9, ЗЗХТ): the § whose points end just before it (precision
                # round 11)
                first = op.targets[0][0]
                secs = [x for x in secs
                        if self.live((*x, first.model_copy(update={"n": first.n - 1, "s": 0})))
                        is not None
                        and self.live((*x, first)) is None]  # fmt: skip
            if z is not None and len(secs) == 1:
                op = replace(op, targets=[(*secs[0], *t) for t in op.targets])
        if (
            op.targets[0]
            and op.targets[0][0].t == "sec"
            and op.targets[0][0].zone is None
            and (
                (pz := parse_zone(payload[0].lstrip("„").strip()) if payload else None)
                or (
                    (zr := re.search(r"се\s+създава(?:т)?\s+„([^“]*разпоредб[аи])“", op.raw))
                    and (pz := parse_zone(zr.group(1)))
                )
            )
        ):
            # "След чл. 87 се създава „Допълнителна разпоредба“ с § 1:" (ДВ бр. 10/2011, § 10,
            # ЗАНН): the new § is in the zone its text opens, not beside the act's own §§
            op = replace(op, targets=[
                (t[0].model_copy(update={"zone": pz}), *t[1:]) if t and t[0].t == "sec" else t
                for t in op.targets
            ])  # fmt: skip
        anchor = op.targets[0][:-1]
        if anchor and self.live(anchor) is None:
            raise StepError(f"parent {path_slug(anchor)} does not exist")
        if not anchor and RANK[op.targets[0][0].t] > 0:
            raise StepError(
                f"no parent unit for {path_slug(op.targets[0])} (annex or unresolved context)"
            )
        zone = op.targets[0][0].zone if op.targets[0] else None
        if zone is not None and payload and parse_zone(payload[0].lstrip("„").strip()):
            payload = ["„" + payload[1].lstrip("„"), *payload[2:]] if len(payload) > 1 else []
        last = op.targets[0][-1] if op.targets and op.targets[0] else None
        if (
            last is not None
            and last.t in ("chapter", "section")
            and len(payload) == 1
            and re.search(
                r"[Сс]ъздава\s+се\s+(?:нов[аи]?\s+)?(?:глава|раздел)\s+\S+\s+с\s+"
                r"наименование\s*:?\s*$",
                op.raw,
            )
        ):
            # "Създава се глава единадесета с наименование:" / „ПРАВО НА ЕДНОКРАТНА ЦЕЛЕВА
            # ПОМОЩ …“ (ДВ бр. 53/2012, ПМС № 142/2012, § 3 on the ППЗВВ): the heading's
            # designator is the instruction's, its title the new text
            head = (f"Глава {ordinal_word(last.n, 'f')}" if last.t == "chapter"
                    else f"Раздел {to_roman(last.n)}")  # fmt: skip
            payload = ["„" + head, payload[0].lstrip("„")]
        pnodes = _drop_bare_parent(parse_payload(payload, anchor, zone), anchor, op.targets)
        nest = op.targets[0] if op.targets else ()
        if len(nest) > 1 and all(RANK[x.t] < 0 for x in nest):
            # "В част втора се създава дял шести …" (ДВ бр. 64/2020, § 46, ЗПФИ): the new
            # text's "Дял шести" heading goes in its част, as the act's other дялове do
            pnodes = [replace(q, path=nest) if q.path == nest[-1:] else q for q in pnodes]
        if any(p.path == () for p in pnodes):
            raise StepError("new text has no designator")
        roots = [
            p for p in pnodes if not any(is_prefix(q.path, p.path) and q is not p for q in pnodes)
        ]
        want = {path_slug(t) for t in op.targets if RANK[t[-1].t] >= 0}
        got = {path_slug(p.path) for p in roots if RANK[p.path[-1].t] >= 0}
        if not want <= got and not got <= want:
            raise StepError(
                f"new text is for {', '.join(sorted(got))}, not {', '.join(sorted(want))}"
            )
        if (
            len(roots) == 1
            and roots[0].path[-1].t in ("para", "item")
            and roots[0].path[-1].s == 0
            and _NEW_UNIT_RE.search(op.raw)
            and not self.seeded
            and not self.unknown_base
            and (occ := self.live(roots[0].path)) is not None
            and not occ.since
            and not occ.unknown
        ):
            # "В чл. 11 … се създава нова ал. 3: „(3) Бюджетът …“" (ДВ бр. 123/1997, § 50,
            # ЗБАН), where ал. 3 has stood since the act was promulgated and the § renumbers
            # nothing: the new ал. 3 goes in before it, and the act's ал. 3 and those after
            # it move down one (бр. 103/2018: „Досегашната ал. 3 става ал. 7, а досегашната
            # ал. 4 става ал. 6“). Not when a law put the unit there (a numbering clash)
            self._shift_down(roots[0].path, change, step)
        clash: dict[Path, Node] = {}
        for p in pnodes:
            if (n := self.get(p.path)) is not None and n.status == "live":
                if any(r.path == p.path for r in roots) and self._clashes(
                    n, change.source, new=_NEW_UNIT_RE.search(op.raw) is not None
                ):
                    # "В чл. 13, ал. 1 се създават т. 44 – 46" (ДВ бр. 85/2023) the day бр.
                    # 84/2023 creates т. 44: т. 45 and 46 go in; the second т. 44 waits
                    clash[p.path] = n
                    continue
                if not any(is_prefix(c, p.path) for c in clash):
                    raise StepError(f"{n.slug} already exists")
        for r in roots:
            seg = r.path[-1]
            if seg.t in ("para", "item") and seg.n > 1 and seg.s == 0:
                sib = (*r.path[:-1], seg.model_copy(update={"n": seg.n - 1}))
                if self.get(sib) is None and all(q.path != sib for q in pnodes):
                    step.warnings.append(
                        f"{r.path and path_slug(r.path)} created, but "
                        f"{path_slug(sib)} does not exist"
                    )
        enact = self._enact()
        prev_parent = self._parent_for(pnodes[0].path)
        if (
            len(pnodes[0].path) == 1
            and pnodes[0].path[0].t == "art"
            and (mh := re.match(r"^[Вв]\s+(глава\s+\S+(?:\s+„[а-я]“)?)\s+се\s+създава", op.raw))
            and (hh := parse_heading(mh[1])) is not None
            and not hh[1]
            and (named_ch := self.live((hh[0],))) is not None
            and prev_parent != named_ch.slug
        ):
            # "В глава седма се създават чл. 33а – 33г:" (ДВ бр. 6/2009, § 15, ЗЧАВ), where чл. 33
            # ends глава шеста: the new articles open глава седма, as the law says
            prev_parent = named_ch.slug
        if pnodes[0].path and len(pnodes[0].path) == 1 and pnodes[0].path[0].t == "section":
            # "След чл. 69 се създават раздел IIа с чл. 69а – 69в и раздел IIб …" (ДВ бр.
            # 39/2005, § 34, ЗППЦК): a раздел among articles of a глава is that глава's, as
            # its other раздели are ("В глава пета в заглавието на раздел IIа …", бр. 86/2006)
            first_art = next((q.path for q in pnodes if len(q.path) == 1 and q.path[0].t == "art"),
                             None)  # fmt: skip
            chap = self._chapter_of(self._parent_for(first_art)) if first_art else None
            if chap is not None:
                pnodes = [replace(q, path=(*chap, *q.path))
                          if len(q.path) == 1 and q.path[0].t == "section" else q
                          for q in pnodes]  # fmt: skip
                if any((n := self.get(q.path)) is not None and n.status == "live"
                       for q in pnodes if len(q.path) == 2):  # fmt: skip
                    raise StepError(f"{path_slug(pnodes[0].path)} already exists")
        aside: dict[Path, list[Node]] = {r: [] for r in clash}
        for p in pnodes:
            node = Node(
                path=p.path,
                text=p.text,
                heading=p.heading,
                lineage=self._fresh(),
                consolidation="derived",
                change=replace(change, type="inserted"),
                parent=prev_parent if len(p.path) == 1 else path_slug(p.path[:-1]),
                enactment=enact,
                since=self.today,
            )
            if (hr := next((c for c in clash if is_prefix(c, p.path)), None)) is not None:
                aside[hr].append(node)
                continue
            self.nodes[node.slug] = node
            if _is_heading(node):
                # "В глава втора се създава раздел Iа с чл. 29а – 29р" (ДВ бр. 28/2016, § 12):
                # the articles after a new heading belong to it
                prev_parent = node.slug
            step.touched.append(node.slug)
        for hr, ns in aside.items():
            self._hold(hr, ns, step, clash[hr])
            # the act's text at that number is not all there while the clash lasts
            self.mark_partial(replace(op, targets=[hr], to=[]), change, step)
        if all(RANK[p.path[-1].t] < 0 for p in pnodes):
            self._adopt_following(pnodes[-1].path, op.raw, step)

    def _adopt_following(self, heading: Path, raw: str, step: Step) -> None:
        """A heading put between articles ("След чл. 187 се създава наименование раздел
        ІІа", ДВ бр. 1/2011, § 59; "преди чл. 307 се създава наименование: „Раздел І …“",
        ДВ бр. 62/2016, § 166) takes the articles from there to the next heading."""
        m = re.search(r"\b(след|преди)\s+чл\.\s*(\d+)([а-я]?)\b", raw, re.I)
        if m is None:
            return
        at = (Segment(t="art", n=int(m.group(2)), s=_sfx(m.group(3) or None)),)
        anchor = self.live(at)
        if anchor is None:
            return
        arts = sorted(
            (n for n in self.nodes.values()
             if len(n.path) == 1 and n.path[0].t == "art" and n.status == "live"
             and n.parent == anchor.parent),
            key=lambda n: order_key(n.path),
        )  # fmt: skip
        after = m.group(1).lower() == "след"
        moved = [n for n in arts
                 if order_key(n.path) > order_key(at) or (not after and n.path == at)]  # fmt: skip
        slug = path_slug(heading)
        for n in moved:
            n.parent = slug
        if moved:
            step.warnings.append(f"{len(moved)} articles from {moved[0].slug} now under {slug}")

    def _in_chapter_of(self, article: str, section: Path) -> Path:
        """A new раздел placed by an article ("След чл. 187 се създава наименование раздел
        ІІа", ДВ бр. 1/2011, § 59) belongs to that article's глава."""
        m = re.match(r"чл\.\s*(\d+)([а-я]?)$", article)
        if m is None:
            raise StepError(f"раздел placed by {article}: not an article")
        art = (Segment(t="art", n=int(m.group(1)), s=_sfx(m.group(2) or None)),)
        n = self.live(art)
        head = parse_slug(n.parent) if n is not None and n.parent else ()
        if not head or head[0].t != "chapter":
            if n is not None and not head:
                return section  # an act of раздели with no глави: the раздел stands alone
            raise StepError(f"раздел placed by {article}: its глава is not known")
        return (head[0], *section)

    def _chapter_with_section(self, section: Path) -> Path:
        """A раздел named with no глава ("Раздели VI, VII и VIII се отменят.", ДВ бр. 18/2006,
        § 31 on the ППЗП): the раздел as it stands, or in the one live глава that has it."""
        if len(section) != 1 or section[0].t != "section" or self.live(section) is not None:
            return section
        hosts = [n.path for n in self.nodes.values()
                 if n.status == "live" and len(n.path) == 2 and n.path[0].t == "chapter"
                 and n.path[1] == section[0]]  # fmt: skip
        if len(hosts) != 1:
            raise StepError(f"{path_slug(section)}: {len(hosts)} глави have it")
        return hosts[0]

    def _chapter_of(self, slug: str | None) -> Path | None:
        """The глава a heading (or a unit under it) sits in, if any."""
        seen: set[str] = set()
        while slug and slug not in seen:
            seen.add(slug)
            n = self.nodes.get(slug)
            if n is None or not n.path:
                return None
            for k in range(len(n.path), 0, -1):
                if n.path[k - 1].t == "chapter":
                    return n.path[:k]
            slug = n.parent
        return None

    def _parent_for(self, path: Path) -> str | None:
        """Heading parent of a new top-level unit: that of its predecessor."""
        if len(path) != 1:
            return path_slug(path[:-1]) if path[:-1] else None
        before = [
            n
            for n in self.nodes.values()
            if len(n.path) == 1 and not _is_heading(n) and order_key(n.path) < order_key(path)
        ]
        if not before:
            return None
        parent = max(before, key=lambda n: order_key(n.path)).parent
        # "§ 34 относно … глава тридесет и четвърта „н“, раздели I и II" (ЗИД на ЗКПО, ДВ
        # бр. 110/2026, § 56): раздел III stands from the clause's day with no articles; its
        # чл. 260я40 – 260я55 come a year later and go into it, not into раздел II
        p = self.nodes.get(parent or "")
        if p is not None and _is_heading(p) and p.path:
            last = p.path[-1]
            empty = [
                h for h in self.nodes.values()
                if _is_heading(h) and h.status == "live" and h.parent == p.parent and h.path
                and h.path[-1].t == last.t and order_key(h.path) > order_key(p.path)
                and not any(n.parent == h.slug for n in self.nodes.values())
            ]  # fmt: skip
            if empty:
                return min(empty, key=lambda h: order_key(h.path)).slug
        return parent

    def _shift_down(self, at: Path, change: Change, step: Step) -> None:
        """The units of ``at``'s kind beside it from ``at`` on move down one number: an
        implicit renumbering before a new unit put at ``at`` (see :meth:`_insert`)."""
        seg = at[-1]
        sibs = sorted(
            (n.path for n in self.nodes.values()
             if len(n.path) == len(at) and n.path[:-1] == at[:-1] and n.path[-1].t == seg.t
             and n.path[-1].zone == seg.zone and n.path[-1].n >= seg.n),
            key=lambda p: (p[-1].n, p[-1].s),
        )  # fmt: skip
        if any(p[-1].s for p in sibs):
            raise StepError(f"{path_slug(at)} already exists (lettered units after it)")
        to = [(*p[:-1], p[-1].model_copy(update={"n": p[-1].n + 1})) for p in sibs]
        shift = AmendOp(kind="renumber", unit="", raw="", targets=sibs, to=to)
        self._renumber(shift, change, step)
        step.warnings.append(
            f"{path_slug(at)} taken by a new unit: {path_slug(sibs[0])} – "
            f"{path_slug(sibs[-1])} move down one"
        )

    def _rezone(self, op: AmendOp, change: Change, step: Step) -> None:
        """A zone's §§ become another zone's (its heading changed: „Допълнителни и
        заключителни разпоредби“ → „Преходни и заключителни разпоредби“, ДВ бр. 33/2000)."""
        za, zb = op.targets[0][0].zone, op.to[0][0].zone
        moving = [n for n in self.nodes.values() if n.path and n.path[0].t == "sec"
                  and n.path[0].zone == za]  # fmt: skip
        if not moving:
            raise StepError(f"no § in zone {za}")
        tops = {n.path[0].model_copy(update={"zone": zb}) for n in moving}
        if any(self.get((t,)) is not None for t in tops):
            raise StepError(f"zone {zb} already has a § of zone {za}'s numbers")
        for n in moving:
            del self.nodes[n.slug]
        for n in moving:
            new_path = (n.path[0].model_copy(update={"zone": zb}), *n.path[1:])
            parent = None if len(new_path) == 1 else path_slug(new_path[:-1])
            moved = replace(n, path=new_path, parent=parent)
            self.nodes[moved.slug] = moved
            step.touched.append(moved.slug)
        if za is not None and zb is not None:
            self.zone_alias[za] = zb
        step.warnings.append(f"zone {za} became zone {zb}: {len(tops)} §§")

    def _renumber(self, op: AmendOp, change: Change, step: Step) -> None:
        if op.note == "zone" and len(op.targets) == 1 and len(op.to) == 1:
            self._rezone(op, change, step)
            return
        if not op.targets and len(op.to) == 1 and re.search(r"текст", op.raw):
            self._text_to_para(op, change, step)
            return
        if (
            len(op.targets) == 1
            and len(op.to) == 1
            and op.to[0][-1].t == "para"
            and (op.to[0][:-1] == op.targets[0] or len(op.to[0]) == 1)
            and op.targets[0][-1].t in ("art", "sec")
            and re.search(r"[Дд]осегашни(?:ят|я)\s+текст", op.raw)
        ):
            # "Досегашният текст на чл. 26 става ал. 1" (ДВ бр. 39/2008, § 6, ППЗДДС): the
            # article names itself; its text, not the article, becomes ал. 1
            dst = op.to[0] if len(op.to[0]) > 1 else (*op.targets[0], *op.to[0])
            self._text_to_para(replace(op, targets=[], to=[dst]), change, step)
            return
        if not op.targets or len(op.targets) != len(op.to):
            raise StepError(f"cannot pair {len(op.targets)} old with {len(op.to)} new numbers")
        if (
            len(op.targets) == 1
            and re.search(r"[Дд]осегашн\w+\s+(?:ал|т)\.\s*\d+[а-я]?\s+„\(отм\.", op.raw)
            and self.live(op.targets[0]) is not None
        ):
            # "в чл. 4 досегашната ал. 4 „(отм., ДВ, бр. 112 от 2003 г.)“ става ал. 6: „…“" (ДВ
            # бр. 103/2017, § 37, ЗКФН), where a law in force the same day (бр. 95/2017, § 3)
            # had put a live алинея in ал. 4: the repealed one it names is gone; the live one
            # does not move. The new text it gives goes in under the new number.
            if not op.payload:
                raise StepError(
                    f"{path_slug(op.targets[0])} is live; the repealed one named is gone"
                )
            step.warnings.append(
                f"{path_slug(op.targets[0])} is live; the repealed one named is gone: "
                f"its new text goes in as {path_slug(op.to[0])}"
            )
            self._insert(replace(op, kind="insert", targets=list(op.to), to=[]), change, step)
            return
        named = re.search(
            # (the quote may hold the words alone: "Досегашната т. 6 „съдебните изпълнители при
            # образувано изпълнително дело;“ става т. 9", ДВ бр. 98/2016, § 17)
            r"[Дд]осегашн\w+\s+(?:ал|т)\.\s*\d+[а-я]?\s+„(?:(?:\(\d+[а-я]?\)|\d+[а-я]?\.)\s*)?"
            r"(?P<q>[^„“]{12,})",
            op.raw,
        )
        if len(op.targets) == 1 and named:
            # "Досегашната т. 13 „13. пред министъра на финансите, относно …“ става т. 14"
            # (ДВ бр. 8/2023, § 12, ЗКФН чл. 25, ал. 1), where two laws of 2022 each created a
            # т. 13: the words quoted say which; another т. 13 does not move, and one kept
            # aside in a numbering clash (:class:`Held`) gets its place
            def fits(text: str) -> bool:
                # many points open alike ("по предложение на ресорния заместник-председател
                # упражнява правомощията …"): compare as much as both have, up to 100 letters
                want = re.sub(r"\s+", " ", _fold(named["q"])).strip().rstrip(".;:,“ ")
                have = re.sub(r"\s+", " ", _fold(text or "")).strip().rstrip(".;:,“ ")
                k = min(len(want), len(have), 100)
                return k < 12 or want[:k] == have[:k]

            n = self.live(op.targets[0])
            if n is None or not fits(n.text):
                h = next(
                    (h for h in self.held if h.root == op.targets[0] and fits(h.nodes[0].text)),
                    None,
                )
                if h is not None:
                    self._move_held(h, op.to[0], change, step)
                    return
                if n is not None:
                    raise StepError(f"{path_slug(op.targets[0])} is not the unit quoted")
        moving: list[tuple[Path, Path, list[Node]]] = []
        for src, dst in zip(op.targets, op.to, strict=True):
            if self.live(src) is None:
                gone = self.get(src) is not None
                if not (gone and len(op.targets) > 1):
                    raise StepError(
                        f"{path_slug(src)} {'is repealed' if gone else 'does not exist'}"
                    )
                # "Досегашните т. 2, 3, 4 и 5 стават съответно т. 7, 8, 9 и 10" where т. 4 was
                # repealed (ДВ бр. 14/2009, § 40, ЗЗДет ДР § 1): the repealed point moves with
                # the list, so the new т. 2 – 6 find their places free
                step.warnings.append(f"{path_slug(src)} is repealed; moved with the list")
            moving.append((src, dst, self.subtree(src)))
        leaving = {n.slug for _, _, ns in moving for n in ns}
        for _, dst, _ in moving:
            occ = self.get(dst)
            if occ is not None and occ.status == "live" and occ.slug not in leaving:
                if self.aside and len(moving) == 1:
                    self._renumber_aside(moving[0], occ, change, step)
                    return
                raise StepError(f"{occ.slug} is occupied")
        for _, _, ns in moving:
            for n in ns:
                del self.nodes[n.slug]
        renamed: dict[str, str] = {}
        for src, dst, ns in moving:
            for n in ns:
                new_path = (*dst, *n.path[len(src) :])
                renamed[n.slug] = path_slug(new_path)
                moved = replace(
                    n,
                    path=new_path,
                    since=self.today or n.since,
                    change=replace(change, type="renumbered", prev=n.path),
                    consolidation=n.consolidation
                    if n.consolidation in ("partial", "ai")
                    else "derived",
                    parent=n.parent if n.path == src else path_slug(new_path[:-1]),
                )
                self.nodes[moved.slug] = moved
                step.touched.append(moved.slug)
        if any(RANK[src[-1].t] < 0 for src, _, _ in moving):
            # "Досегашната глава деветнадесета става глава двадесет и трета" (ДВ бр.
            # 109/2013, § 60, ЗДКИСДПКИ): the articles under a heading name it as their parent
            for m in self.nodes.values():
                if m.parent in renamed and m.slug not in renamed.values():
                    m.parent = renamed[m.parent]
        if named and len(op.targets) == 1 and self.live(op.targets[0]) is None:
            # "Досегашната т. 6 „съдебните изпълнители …“ става т. 9" (ДВ бр. 98/2016, § 17,
            # ЗКИ чл. 56а, ал. 3), where бр. 59 and 62/2016 each created a т. 6 the same day:
            # the law names the one it moves by its words; the one kept aside stays т. 6
            h = next((h for h in self.held if h.root == op.targets[0]), None)
            if h is not None:
                self.held.remove(h)
                for m in h.nodes:
                    self.nodes[m.slug] = m
                    step.touched.append(m.slug)
                h.step.warnings.append(
                    f"{path_slug(h.root)} once {change.source} moved the other unit of that "
                    "number, named by its words"
                )
                step.warnings.append(f"the unit kept aside ({h.clash}) keeps its number")

    def _renumber_aside(
        self, moving: tuple[Path, Path, list[Node]], occ: Node, change: Change, step: Step
    ) -> None:
        """ "б) създава се нова т. 9 … в) досегашната т. 9 става т. 10; г) досегашната т. 10
        става т. 11 и в нея: …" (ДВ бр. 23/2021, § 8, т. 13, ЗЗП чл. 186, ал. 2), where ДВ бр.
        57/2015 had created a т. 11 the § does not name: ДВ has two units of т. 11. The unit
        moved is kept aside under its new number (:class:`Held`), and the § goes on."""
        src, dst, ns = moving
        for n in ns:
            del self.nodes[n.slug]
        moved = [
            replace(
                n,
                path=(*dst, *n.path[len(src) :]),
                since=self.today or n.since,
                change=replace(change, type="renumbered", prev=n.path),
                consolidation=n.consolidation
                if n.consolidation in ("partial", "ai")
                else "derived",
                parent=n.parent if n.path == src else path_slug((*dst, *n.path[len(src) : -1])),
            )
            for n in ns
        ]
        by = occ.change.source if occ.change else "?"
        clash = f"{path_slug(dst)} is also {by}'s {occ.slug} (from {occ.since})"
        self.held.append(Held(dst, moved, step, clash, aside=True))
        step.warnings.append(
            f"numbering clash: {clash}, which the § leaves in place; "
            f"{path_slug(src)} kept aside as {path_slug(dst)}"
        )

    def apply_aside(self, h: Held, op: AmendOp, change: Change) -> Step:
        """Apply ``op`` to a unit kept aside, with the unit that holds its number set apart
        meanwhile: "… става т. 11 и в нея буква „к“ се изменя така" is the moved т. 11's."""
        root = path_slug(h.root)

        def under(slug: str) -> bool:
            return slug == root or slug.startswith(root + "/")

        there = {k: n for k, n in self.nodes.items() if under(k)}
        for k in there:
            del self.nodes[k]
        for n in h.nodes:
            self.nodes[n.slug] = n
        try:
            st = self.apply(op, change)
        finally:
            h.nodes = sorted((n for k, n in self.nodes.items() if under(k)),
                             key=lambda n: order_key(n.path))  # fmt: skip
            for n in h.nodes:
                del self.nodes[n.slug]
            self.nodes.update(there)
        st.warnings.append(f"applied to the unit kept aside as {root}")
        return st

    def _settle_aside(self, step: Step) -> None:
        """A unit a cascade moved aside takes its number once the unit that held it is gone
        (repealed or moved on), and goes with its parent ("В глава девета раздел IV … с чл.
        186, 186а, 187, 188, 189, 190 се отменя", ДВ бр. 13/2026, § 14, ЗЗП): the clash is
        over."""
        for h in list(self.held):
            if not h.aside:
                continue
            if len(h.root) > 1 and self.live(h.root[:-1]) is None:
                self.held.remove(h)
                h.step.warnings.append(f"kept aside until {step.source} took its parent away")
                continue
            if self.live(h.root) is not None:
                continue
            self.held.remove(h)
            for n in h.nodes:
                self.nodes[n.slug] = n
                step.touched.append(n.slug)
            h.step.warnings.append(f"{path_slug(h.root)} free again: the unit kept aside takes it")
            step.warnings.append(f"the unit kept aside ({h.clash}) takes {path_slug(h.root)}")

    def drop_held_under(self, paths: list[Path], step: Step) -> None:
        """A unit kept aside goes with the unit that holds it, restated or repealed whole ("В
        чл. 186 ал. 2 се изменя така: …", ДВ бр. 13/2026, ЗЗП): the clash is over."""
        for h in list(self.held):
            if any(is_prefix(p, h.root) and p != h.root for p in paths):
                self.held.remove(h)
                h.step.warnings.append(f"kept aside until {step.source} restated its parent")
                step.warnings.append(f"the unit kept aside as {path_slug(h.root)} goes with it")

    def _move_held(self, h: Held, dst: Path, change: Change, step: Step) -> None:
        """A unit kept aside in a numbering clash gets a new number: its place if free, else
        it waits there, a clash again ("става т. 47" where бр. 31/2025 had just created a т.
        47 of its own, ДВ бр. 54/2025, ЗКФН чл. 13, ал. 1)."""
        moved = [
            replace(
                n,
                path=(*dst, *n.path[len(h.root) :]),
                since=self.today or n.since,
                change=replace(change, type="renumbered", prev=n.path),
                parent=n.parent
                if n.path == h.root
                else path_slug((*dst, *n.path[len(h.root) : -1])),
            )
            for n in h.nodes
        ]
        self.held.remove(h)
        occ = self.live(dst)
        if occ is not None:
            first = h.nodes[0].change.source if h.nodes[0].change else change.source
            if not self._clashes(occ, first) and not self._clashes(occ, change.source):
                self.held.append(h)
                raise StepError(f"{occ.slug} is occupied")
            src = occ.change.source if occ.change else "?"
            clash = f"{path_slug(dst)} is also {src}'s {occ.slug} (from {occ.since})"
            self.held.append(Held(dst, moved, h.step, clash))
            self.mark_partial(replace(step.op, targets=[dst], to=[]), change, step)
            step.warnings.append(
                f"numbering clash: {clash}; kept aside until a later law numbers it"
            )
            return
        for m in moved:
            self.nodes[m.slug] = m
            step.touched.append(m.slug)
        h.step.warnings.append(f"numbered {path_slug(dst)} by {change.source}")
        step.warnings.append(f"the unit kept aside ({h.clash}) takes {path_slug(dst)}")

    def _text_to_para(self, op: AmendOp, change: Change, step: Step) -> None:
        """ "Досегашният текст става ал. 1": the article's text and its points move
        under a new ал. 1."""
        dst = op.to[0]
        art = self.live(dst[:-1])
        if art is None:
            raise StepError(f"{path_slug(dst[:-1])} does not exist")
        if (
            (made := self.live(dst)) is not None
            and made.change is not None
            and made.change.source == change.source
            and made.change.type == "renumbered"
        ):
            # "Създава се ал. 2" before "Досегашният текст става ал. 1" in one §: the text
            # already went to ал. 1 (:meth:`_paraless`)
            step.touched.append(made.slug)
            return
        # "Член 56 се изменя така: „Чл. 56. Декларацията …“" (ДВ бр. 94/2012) repealed its
        # алинеи; "Досегашният текст става ал. 1" (бр. 97/2017, § 45) moves the live text
        # only, and the new ал. 1 takes the slot of the repealed one
        kids = [n for n in self.subtree(art.path) if n is not art and n.status == "live"]
        # "1. Създава се ал. 1: … 2. Досегашният текст става ал. 2." (ДВ бр. 86/2017,
        # чл. 434 ГПК): a paragraph the same § just created stays where it is
        fresh = {
            k.slug
            for k in kids
            if k.change is not None
            and k.change.source == change.source
            and k.path[len(art.path)].t == "para"
            and k.path[len(art.path)] != dst[-1]
        }
        kids = [k for k in kids if k.slug not in fresh]
        if any(len(k.path) == len(art.path) + 1 and k.path[-1].t == "para" for k in kids):
            raise StepError(f"{art.slug} already has paragraphs")
        if not art.text and not kids and not art.unknown:
            raise StepError(f"{art.slug} has no text")
        al = Node(
            path=dst,
            text=art.text,
            lineage=self._fresh(),
            consolidation="partial" if art.unknown else "derived",
            change=replace(change, type="renumbered"),
            parent=art.slug,
            enactment=art.enactment,
            unknown=art.unknown,
        )
        art.text = ""
        art.unknown = False
        self._touch(art, change, step)
        for k in kids:
            del self.nodes[k.slug]
        self.nodes[al.slug] = al
        step.touched.append(al.slug)
        for k in kids:
            np = (*dst, *k.path[len(art.path) :])
            moved = replace(
                k,
                path=np,
                parent=path_slug(np[:-1]),
                change=replace(change, type="renumbered", prev=k.path),
                consolidation=k.consolidation
                if k.consolidation in ("partial", "ai")
                else "derived",
            )
            self.nodes[moved.slug] = moved
            step.touched.append(moved.slug)

    def _heading_of_named_articles(self, op: AmendOp) -> AmendOp:
        """„Глава седма „Фонд „Тютюн“ с чл. 19 и 19а се отменя.“ (ДВ бр. 50/2012, § 10, ЗТТСТИ)
        where the rebuild numbers that chapter otherwise (its глава шеста, a step before it
        missed): the chapter that holds the articles the instruction names, when the chapter
        of that number holds none of them and one other chapter holds them all."""
        heads = [t for t in op.targets if len(t) == 1 and RANK[t[0].t] < 0]
        arts: list[Path] = [t for t in op.targets if len(t) == 1 and t[0].t == "art"]
        if len(heads) != 1 or len(heads) + len(arts) != len(op.targets):
            return op
        if not arts and (mc := re.search(r"\bс\s+(чл\.\s*\d[^:;„]*?)\s+се\s+отменя", op.raw)):
            # the articles named in words the parse left out („… „Фонд „Тютюн“ с чл. 19 и 19а
            # се отменя“: the quotes inside the heading)
            cm = parse_citation(mc.group(1), 0)
            arts = [p for t in cm.targets for p in t.expand()] if cm is not None else []
        h = self.get(heads[0])
        nodes = [n for t in arts if (n := self.get(t)) is not None]
        if h is None or not nodes:
            return op
        arts = [n.path for n in nodes]
        parents = {n.parent for n in nodes if n is not None}
        if len(parents) != 1 or (parent := parents.pop()) is None or parent == h.slug:
            return op
        held = self.nodes.get(parent)
        if held is None or len(held.path) != 1 or held.path[0].t != heads[0][0].t:
            return op
        return replace(op, targets=[held.path, *arts])

    def _repeal(self, op: AmendOp, change: Change, step: Step) -> None:
        if not op.targets and op.note == "zone heading":
            step.warnings.append("a zone's heading struck: a zone is no unit, nothing to apply")
            return
        if not op.targets:
            raise StepError("no target unit")
        op = self._heading_of_named_articles(op)
        if op.note == "section of no chapter named":
            op = replace(op, targets=[self._chapter_with_section(t) for t in op.targets])
        if re.match(r"\s*(?:Приложени(?:е|я|ето)\b|Отменя(?:т)?\s+се\s+приложени)", op.raw) and (
            never := [t for t in op.targets if self._never_had_annex(t)]
        ):
            # "Приложение № 1 към чл. 6, ал. 1, т. 3, буква „а“ се отменя." (ДВ бр. 80/2007, §
            # 33 on ЗАП), an annex the act's text never had: it is gone, as the law says, and
            # there was nothing of it to close. Only when the instruction names the annex
            # itself: "В приложението … Метод 3 се отменя" is a part of it (engine round 6)
            step.warnings.append(", ".join(path_slug(t) for t in never)
                                 + " not in the text before; nothing to repeal")  # fmt: skip
            op = replace(op, targets=[t for t in op.targets if t not in never])
            if not op.targets:
                return
        for t in op.targets:
            n = self.get(t)
            if n is None:
                raise StepError(f"{path_slug(t)} does not exist")
            with_heading = any(x and RANK[x[-1].t] < 0 for x in op.targets) and len(t) == 1
            if (
                n.status != "live"
                and not (n.change and n.change.source == change.source)
                and not with_heading
            ):
                raise StepError(f"{n.slug} is already {n.status}")
            if n.status != "live" and with_heading:
                # "В глава шеста раздел II с чл. 81 – 89 се отменя." (ДВ бр. 64/2020, § 5,
                # ЗППЦК), where чл. 88 went in 2017: the раздел's articles, as the law counts
                step.warnings.append(f"{n.slug} already {n.status}")
                continue
            if n.status != "live":
                # "Глава двадесет и шеста с чл. 368 и 369 се отменя" (§ 54), then "Член 369а
                # се отменя" (§ 55, ДВ бр. 32/2010): the chapter took the article with it
                step.warnings.append(f"{n.slug} already {n.status} by this act")
        if op.note == "heading only":
            # "наименованието „Раздел І …“ се заличава" (ДВ бр. 63/2017, § 37): the heading
            # goes; its articles belong to the chapter
            for t in op.targets:
                h = self.nodes[path_slug(t)]
                into = h.parent or (path_slug(t[:-1]) if len(t) > 1 else None)
                if into is None and len(t) == 1 and t[0].t == "chapter":
                    # a глава's heading struck (ДВ бр. 112/2001, § 5, ЗЕЗ): its articles go
                    # on in the глава before it
                    order = [n for n in self.ordered() if n.status == "live"]
                    k = order.index(h) if h in order else -1
                    prev = next((n for n in reversed(order[:k]) if len(n.path) == 1
                                 and n.path[0].t == "chapter"), None)  # fmt: skip
                    into = prev.slug if prev is not None else None
                for n in self.nodes.values():
                    if n.parent == h.slug:
                        n.parent = into
                h.status = "repealed"
                self._touch(h, change, step, "repealed")
            return
        # A Constitutional Court ruling voids a provision (parse.ks); the legislator repeals.
        voided = op.note == "ks-voided"
        for t in op.targets:
            for n in self.subtree(t) + self._members(t):
                if n.status == "live":
                    n.status = "voided" if voided else "repealed"
                    self._touch(n, change, step, "ks-voided" if voided else "repealed")


#: "Наименованието на закона …", "В наименованието на кодекса накрая се добавя …"
#: "Заглавието на закона се изменя така: …" (ДВ бр. 123/1997, § 1, ЗННД)
_ACT_TITLE_RE = re.compile(r"\b(?:[Нн]аименованието|[Зз]аглавието)\s+на\s+(?:закона|кодекса)\b")
#: A quoted needle that is one designator ("ал. 2", "т. 3") …
_BARE_DESIGNATOR_RE = re.compile(r"^(?:ал|т)\.\s*\d+[а-я]?$")
#: … and the citation it can sit in ("чл. 39, ал. 2", "ал. 1, т. 3").
_QUALIFIED_RE = re.compile(r"(?:чл|§|ал)\.\s*\d+[а-я]?\d*,\s*$")
#: The words just before an anchor open the title of a cited act: "… Закона за независимия ".
_IN_ACT_TITLE_RE = re.compile(
    r"\b(?:Закона?|Законът|Кодекса?|Кодексът|Наредбата|Правилника)\s+за\s+(?:[а-я]+\s+){0,8}$"
)


#: A designator that opens an item of a list ("глава осма", "раздел III", "чл. 220").
_DESIG_RE = re.compile(r"(?:глава|глави|раздел|раздели|чл\.|ал\.|т\.|§)\s")


_ORD_WORD = r"([а-я]+(?:\s+и\s+[а-я]+)?(?:\s+„[а-я]“)?|[IVXLІ]+[а-я]?)"
#: "от част първа", "на Част втора", "в част трета": the part an instruction names
_PART_NAMED_RE = re.compile(r"\b[Чч]аст\s+" + _ORD_WORD)
_CHAPTER_NAMED_RE = re.compile(r"\b[Гг]лава\s+" + _ORD_WORD)


def _spaced_otherwise(scope: list[Node], needle: str, op: AmendOp) -> str | None:
    """The words of ``needle`` where the text sets its spaces otherwise: a scan that ran two
    words together ("взанаятчийско предприятие") or a text that spaces what the quote does
    not ("A.974 (24)", "125/ 255"). Only a quote of some length, found once in the unit, and
    not cut out of a longer word or number; the text's own spelling is returned."""
    bare = re.sub(r"\s+", "", _fold(needle))
    if op.sentence or op.everywhere or len(bare) < 8:
        return None
    pat = re.compile(r"\s*".join(re.escape(c) for c in bare))
    found: list[str] = []
    for n in scope:
        text = _fold(n.text)
        for m in pat.finditer(text):
            if (m.start() > 0 and text[m.start() - 1].isalnum() and bare[0].isalnum()) or (
                m.end() < len(text) and text[m.end()].isalnum() and bare[-1].isalnum()
            ):
                continue
            found.append(n.text[m.start() : m.end()])
    if len(found) != 1 or found[0] == needle:
        return None
    return found[0]


#: Prepositions a text repeats after "и"/"или" that a quote may leave out
_REPEATED_PREP = r"(?:в|във|на|за|от|с|със|по|към|при|до|без|между|срещу)"


def _preposition_repeated(scope: list[Node], needle: str, op: AmendOp) -> str | None:
    """The words of ``needle`` where the text repeats a preposition after "и"/"или" that the
    quote leaves out: „игралните зали и игралните казина“ in "В игралните зали и в
    игралните казина не се допуска …" (ДВ бр. 115/2026, § 31, т. 1, ЗХ чл. 45, ал. 2). Only
    found once in scope, at word boundaries; the text's own words are returned."""
    if op.everywhere or op.heading or not re.search(r"\s(?:и|или)\s", needle):
        return None
    parts = re.split(r"(\s(?:и|или)\s)", needle)
    pat = re.compile(
        "".join(
            re.escape(p) + rf"(?:{_REPEATED_PREP}\s+)?" if i % 2 else re.escape(p)
            for i, p in enumerate(parts)
        )
    )
    nodes = scope
    if op.note and "lead text" in op.note:
        nodes = [n for n in scope if any(n.path == t for t in op.targets)]
    found: list[str] = []
    for n in nodes:
        for m in pat.finditer(n.text):
            if (m.start() > 0 and n.text[m.start() - 1].isalnum()) or (
                m.end() < len(n.text) and n.text[m.end()].isalnum()
            ):
                continue
            found.append(m.group(0))
    if len(found) != 1 or found[0] == needle:
        return None
    return found[0]


def _comma_to_conj(text: str, i: int, needle: str, op: AmendOp) -> bool:
    """A list keeps no comma before its conjunction. "думите „младшият прокурор и младшият
    следовател“ се заменят с „и младшият прокурор“" in "Младшият съдия, младшият прокурор
    и …" (ДВ бр. 33/2009, § 65) reads "Младшият съдия и младшият прокурор"; "думата „факс“
    … се заличава" in "телефон, факс и електронен адрес" (ДВ бр. 80/2023, АПК) reads
    "телефон и електронен адрес"."""
    if not text[:i].endswith(", ") or re.match(r"(?:и|или)\s", needle):
        return False
    if op.kind == "replace-words":
        return re.match(r"(?:и|или)\s", op.new or "") is not None
    if op.kind == "delete-words" and op.note != "to end" and op.old and "запетая" not in op.raw:
        # a list item ("факс", "чл. 211"), not a clause: "наричано по-нататък „акредитирана
        # организация“, вписано в Централния регистър …, и получило" (СК, ДВ бр. 74/2016)
        # keeps the comma that closes "наричано …"
        # The names of acts in a list are items however long: "думите „Закона за
        # допълнително доброволно пенсионно осигуряване и Закона за … заетостта“ се
        # заличават" in "…, Закона за здравното осигуряване, Закона за допълнително … и на
        # подзаконовите …" (ДВ бр. 67/2003, § 121, ЗКФН чл. 19, ал. 2, т. 1); ДВ later
        # quotes the list's end without the comma: „… с финансови инструменти и“ (бр.
        # 43/2010, § 15)
        named = re.match(r"(?:Закона|Кодекса|Регламент)\s", needle) is not None
        item = "," not in needle and (len(needle.split()) <= 4 or named)
        return item and re.match(r"\s+(?:и|или)\s", text[i + len(needle) :]) is not None
    return False


def _balance_quotes(new: str) -> str:
    """ "„председателят … на Държавна агенция „Национална сигурност“" (ДВ бр. 52/2013, §
    25): one “ closed the inner and the outer quote in ДВ; the inner one is put back."""
    return new + "“" * max(0, new.count("„") - new.count("“"))


def _inside_put(n: Node, i: int, needle: str, put: list[tuple[str, int, str]]) -> bool:
    """Is the occurrence of ``needle`` at ``i`` part of words put in earlier (``put``:
    unit, position, words)? Positions are kept within 2 characters (tidying)."""
    nd = _fold(needle)
    for slug, start, words in put:
        if slug != n.slug:
            continue
        w = _fold(words)
        k = w.find(nd)
        while k != -1:
            if abs(i - (start + k)) <= 2:
                return True
            k = w.find(nd, k + 1)
    return False


def _is_cell_text(op: AmendOp) -> bool:
    """A cell's words new or replaced whole (not a sentence of them)."""
    return (
        len(op.targets) == 1
        and bool(op.targets[0])
        and op.targets[0][-1].t == "col"
        and not op.sentence
        and ((op.kind == "insert" and op.note == "cell text") or op.kind == "replace")
    )


def regex_words(words: list[str]) -> re.Pattern[str]:
    """Every word, in order, with any words between."""
    return re.compile(r"\b" + r"\b.*\b".join(re.escape(w) for w in words) + r"(?!\w)")


def _row_key(name: str) -> str:
    """A row's name as compared: case, spaces and dashes aside („ГРУПА ЦЕНТРАЛНИ
    УСТРОЙСТВЕНИ ЗОНИ“ is the row „Група централни устройствени зони“)."""
    return " ".join(_fold(name).lower().replace("ё", "е").split()).strip(" .:")


def _table_order(nodes: list[Node]) -> list[Node]:
    """Units in document order with every annex that is a table in the table's order: the
    annex, its columns, then its rows, each followed by its cells and points. Numbered rows
    go by number; a row without a number goes right before the first row under it (its
    group, ``parent``: „ГРУПА …“ before т. 1, the category before its group); one with no
    row under it (the notes after the last row) goes last."""
    tables = {
        n.path[:1]
        for n in nodes
        if n.path and n.path[0].t == "annex" and any(s.t == "col" for s in n.path)
    }
    if not tables:
        return nodes
    out: list[Node] = []
    i = 0
    while i < len(nodes):
        n = nodes[i]
        key = n.path[:1]
        if key not in tables:
            out.append(n)
            i += 1
            continue
        j = i
        while j < len(nodes) and nodes[j].path[:1] == key:
            j += 1
        block = nodes[i:j]
        i = j
        by_slug = {b.slug: b for b in block}
        heads = [b for b in block if len(b.path) == 1]
        cols = [b for b in block if len(b.path) == 2 and b.path[1].t == "col"]
        rows = [b for b in block if len(b.path) == 2 and b.path[1].t in ("item", "row")]
        bare = sorted((r for r in rows if r.path[1].t == "row"), key=lambda r: r.path[1].n)
        seq: list[Node] = []
        placed: set[str] = set()
        for r in sorted(
            (r for r in rows if r.path[1].t == "item"), key=lambda r: order_key(r.path)
        ):
            chain: list[Node] = []
            p = r.parent
            while p in by_slug and by_slug[p].path[-1].t == "row" and p not in placed:
                chain.append(by_slug[p])
                placed.add(p)
                p = by_slug[p].parent
            seq += reversed(chain)
            seq.append(r)
        seq += [r for r in bare if r.slug not in placed]
        done = {b.slug for b in heads} | {b.slug for b in cols}
        out += heads + cols
        for r in seq:
            under = sorted((b for b in block if len(b.path) > 2 and b.path[:2] == r.path),
                           key=lambda b: order_key(b.path))  # fmt: skip
            out += [r, *under]
            done |= {r.slug} | {b.slug for b in under}
        out += [b for b in block if b.slug not in done]
    return out


def _is_heading(n: Node) -> bool:
    """A heading of the act's body (част … раздел), placed before its first article. An
    annex and the части and раздели inside it nest by path and sort as units."""
    return bool(n.path) and RANK[n.path[-1].t] < 0 and n.path[0].t != "annex"


def _heading_chain(st: ActState, slug: str) -> list[Node]:
    chain: list[Node] = []
    cur: str | None = slug
    while cur and (h := st.nodes.get(cur)) is not None and _is_heading(h):
        chain.append(h)
        cur = h.parent
    return list(reversed(chain))


_HANDLERS = {
    "replace-words": ActState._words,
    "delete-words": ActState._words,
    "insert-words": ActState._words,
    "append-words": ActState._words,
    "prepend-words": ActState._words,
    "replace": ActState._replace,
    "insert": ActState._insert,
    "renumber": ActState._renumber,
    "repeal": ActState._repeal,
}


def _respelled(needle: str, op: AmendOp) -> list[tuple[str, str | None, str]]:
    """Other spellings of quoted words the text does not have as written, each with the
    new words that go with it and why: ДВ types a space wrong, the text does not."""
    out: list[tuple[str, str | None, str]] = []
    # "думите „по чл.12, ал. 2“" for "по чл. 12, ал. 2" (ДВ бр. 108/2006, § 101, т. 16)
    spaced = re.sub(r"\b(чл|ал|т|б)\.(?=\d)", r"\1. ", needle)
    if spaced != needle:
        out.append((spaced, op.new, "a space after the abbreviation"))
    # "думите „200лв.“ се заменят с „1000 лв.“" for "от 100 до 200 лв." (ДВ бр. 36/2003,
    # § 29, ЗЗДет чл. 45, ал. 2): the amount and the currency typed together
    unit = re.sub(r"(?<=\d)(?=(?:лв|евро|ст)\b)", " ", needle)
    if unit != needle:
        out.append((unit, op.new, "a space before the currency"))
    # "думите „2000 лв.“ се заменят с „1000 евро“" for "не надвишава 2 000 лв." (ДВ бр.
    # 70/2024, § 28, ЗМИП чл. 30, ал. 1, т. 1): the thousands set apart in the text, or not
    grouped = re.sub(r"(?<![\d ])[1-9]\d{3,}(?!\d)",
                     lambda m: re.sub(r"(?<=\d)(?=(?:\d{3})+$)", " ", m.group(0)),
                     needle)  # fmt: skip
    if grouped != needle:
        out.append((grouped, op.new, "the thousands set apart"))
    joined = re.sub(r"(?<!\d)\d{1,3}(?: \d{3})+(?!\d)", lambda m: m.group(0).replace(" ", ""),
                    needle)  # fmt: skip
    if joined != needle:
        out.append((joined, op.new, "the thousands not set apart"))
    # "„по чл. 4, т. 2, 4 – 6“" in "по чл. 4, т.2, 4 - 6" (ДВ бр. 24/2019, § 4, ЗЗДет чл. 30а):
    # the text, typed in 2003, lacks the space and has a hyphen for the dash
    spots = [m.end() - 1 for m in re.finditer(r"\b(?:чл|ал|т|б)\. (?=\d)", needle)][:4]
    alts: set[str] = set()
    for mask in range(1 << len(spots)):
        s = needle
        for j in sorted((p for k, p in enumerate(spots) if mask >> k & 1), reverse=True):
            s = s[:j] + s[j + 1 :]
        alts |= {s, s.replace(" – ", " - ")}
    for alt in sorted(alts - {needle}):
        out.append((alt, op.new, "the text's own spacing"))
    # "„… площ на УПИ е 500 кв. м и …“" for "500 кв.м" (ДВ бр. 31/2018, § 21 on the annex of
    # ЗУЗСО, typeset 2006): a unit of area written without its space
    # "„от 5 до 12,50 лв.“" for the denominated "от 5 до 12,5 лв." (ДВ бр. 119/2002 on ЗМДТ
    # чл. 85, ал. 1, whose amounts of 1997 are read in new leva): стотинки with or without a
    # trailing zero
    # "числото „50 000“ се заменя със „100 000“" (ДВ бр. 153/1998, § 32 on ЗМДТ чл. 56, ал.
    # 3: "данък 50 000 лв.", read in new leva as "данък 50 лв."): a bare number of old leva
    # in a text read as denominated is the amount in new leva, and so is the new number
    num = r"[1-9]\d{0,2}(?: \d{3})+|[1-9]\d{3,}"
    if (
        op.kind == "replace-words"
        and op.new
        and re.fullmatch(num, needle)
        and re.fullmatch(num, op.new)
        and (old_n := int(needle.replace(" ", ""))) % 1000 == 0
        and (new_n := int(op.new.replace(" ", ""))) % 1000 == 0
    ):
        d, nd = old_n // 1000, new_n // 1000
        why = "an amount of old leva, denominated (ДВ бр. 20/1999)"
        out.append((f" {d} лв.", f" {nd} лв.", why))
        out.append((f"от {d} до ", f"от {nd} до ", why))
    # "думите „16 членове - представители на: …“ се заменят с …" (ДВ бр. 81/2005, § 11, ЗС чл.
    # 14, ал. 2) in "16 членове – представители на: …" (ДВ бр. 57/1999): a dash the quote
    # types as a hyphen
    if " - " in needle:
        out.append((needle.replace(" - ", " – "), op.new, "a dash typed as a hyphen"))
    # "думите „глоба от 250 000 до 500 000 лв.“ се заменят с „глоба от 250 до 500 лв.“" (ДВ бр.
    # 68/1999, § 15 on ЗСПЗЗ чл. 38, a law of July 1999 that quotes the old leva of 1991) in a
    # text read as denominated ("глоба от 250 до 500 лв."): the quoted amounts in new leva;
    # the new words are the law's own (precision round 11)
    if (
        re.search(r"\d(?:\s?\d{3})+\s+(?:лв\.|лева)", needle)
        and (den := denominate_leva(needle)) != needle
    ):
        out.append((den, op.new, "an amount of old leva, denominated (ДВ бр. 20/1999)"))
    # "думите „от 50 до 300 лв.“ се заменят с „от 100 до 500 лв.“" (ДВ бр. 39/2011, § 73 on
    # ЗГР чл. 116, ал. 1) in "глоба от 50 000 до 300 000 лв." (ДВ бр. 67/1999, typeset in old
    # leva, promulgated after 5 July 1999): the quoted amounts of new leva, in the old leva
    # the text still prints (ДВ бр. 20/1999, чл. 2); the new words are the law's own
    # (precision round 12)
    if (
        m_old := re.fullmatch(
            r"(от\s+)?([1-9]\d{0,2})(\s+до\s+)([1-9]\d{0,2})(\s+лв\.)|([1-9]\d{0,2})(\s+лв\.)",
            needle.strip(),
        )
    ) is not None:
        if m_old[2]:
            old_lv = f"{m_old[1] or ''}{m_old[2]} 000{m_old[3]}{m_old[4]} 000{m_old[5]}"
        else:
            old_lv = f"{m_old[6]} 000{m_old[7]}"
        out.append((old_lv, op.new, "an amount of new leva in a text of old leva (ДВ бр. 20/1999)"))
    # "думите „100 000 лв.“ се заменят с „400 000 лв.“" (ДВ бр. 108/2023, § 18 on ЗХ чл. 30,
    # ал. 4) in "… 100 хил. лв.": thousands written as „хил.“ in the text, or the other way
    # (precision round 11)
    for rx, repl in (
        (r"(?<![\d ])(\d{1,3}) 000 000(?= (?:лв|евро)\b)", r"\1 млн."),
        (r"(?<![\d ])(\d{1,3}) 000(?= (?:лв|евро)\b)", r"\1 хил."),
        (r"(?<![\d ])(\d{1,3}) млн\.(?= (?:лв|евро)\b)", r"\1 000 000"),
        (r"(?<![\d ])(\d{1,3}) хил\.(?= (?:лв|евро)\b)", r"\1 000"),
    ):
        if (alt := re.sub(rx, repl, needle)) != needle:
            out.append((alt, op.new, "thousands written in words or in figures"))
    cents = re.sub(r"(?<=\d,\d)0(?=\s+лв\.)", "", needle)
    if cents != needle:
        out.append((cents, op.new, "стотинки written without the trailing zero"))
    area = re.sub(r"\b(кв|куб)\. (?=м\b)", r"\1.", needle)
    if area != needle:
        out.append((area, op.new, "the unit of area written together"))
    # "думите „от 0,1 до 0,2 лв. на 1 куб.м“ се заличават" (ДВ бр. 119/2002, § 33 on ЗМДТ чл.
    # 101, т. 1) in "… на 1 куб. м;" (ДВ бр. 117/1997): the unit written apart in the text
    apart = re.sub(r"\b(кв|куб)\.(?=м\b)", r"\1. ", needle)
    if apart != needle:
        out.append((apart, op.new, "the unit of area written apart"))
    if needle.startswith(",") and needle[1:2].isalpha():
        if re.search(r"запетаята\s+след\s+(?:тях|него|нея)", op.raw):
            # "думите „,идентификационен номер … кодекс“ и запетаята след тях се заличават"
            # (бр. 102/2022, § 30): the comma after them goes; the one before is a stray
            out.append((needle[1:], op.new, "a stray comma"))
        else:
            # "думите „,ал. 1 за облагаемия оборот …“ се заличават" in "по реда на чл. 96,
            # ал. 1 за …" (бр. 115/2025, § 25); "„,декларацията по чл. 125, ал. 2, …“ се
            # заменят с „или декларацията …“" (бр. 106/2023, § 16): the comma before them
            new = " " + op.new if op.new and op.new[:1].isalnum() else op.new
            out.append((", " + needle[1:], new, "the comma before them"))
    # "„… чл. 100, ал. 1 и 2, чл. 151а и …“" (ДВ бр. 115/2025, § 54) in "… ал. 1 и 2 чл.
    # 151а …", which бр. 14/2022, § 41 left without the comma: one comma the text lacks
    for m in re.finditer(r",(?= )", needle):
        out.append((needle[: m.start()] + needle[m.end() :], op.new, "a comma the text lacks"))
    # "думите „чл. 190, ал. 1, чл. 191 и“ се заменят с „чл. 190, ал. 1 и“" (ДВ бр. 83/2019,
    # § 55, ЗПФИ чл. 290, ал. 1, т. 2) in "… чл. 190, ал. 1, чл. 191, и чл. 230 …": a
    # serial comma before "и" the quote lacks
    for m in re.finditer(r"(?:(?<=\d)|(?<=\d[а-я])) и(?= |$)", needle):
        out.append((needle[: m.start()] + "," + needle[m.start() :], op.new,
                    "a comma the quote lacks"))  # fmt: skip
    # "думите „Регламент (ЕС) 2017/1129 и Регламент (ЕС) 2017/2402“ се заменят …" (ДВ бр.
    # 16/2022, § 39, ЗКФН чл. 15, ал. 1, т. 6) in "Регламент (ЕС) 2017/1129 Регламент (ЕС)
    # 2017/2402", which бр. 21/2021, § 14 put in with neither comma nor "и": the conjunction
    # between two named acts the text lacks
    for m in re.finditer(r"(?<=\d) и (?=(?:Регламент|Директива|Закона|Кодекса)\b)", needle):
        out.append((needle[: m.start()] + " " + needle[m.end() :], op.new,
                    "a conjunction the text lacks"))  # fmt: skip
    # "думите „както и на Регламент 1060/2009, съгласно чл. 23 от него,“ се заменят с …" (ДВ
    # бр. 103/2012, § 82, ЗКФН чл. 19, ал. 2, т. 1), where the words end the point: "… чл. 23
    # от него;" — the comma the quote ends with is not in the text
    if needle.endswith(",") and len(needle) > 1 and "запетая" not in op.raw:
        out.append((needle[:-1], op.new, "a trailing comma the text lacks"))
    # "думите „чл. 53, ал. 6“ се заменят с „чл. 53, ал. 5“" (ДВ бр. 24/2018, § 16, ЗПФИ чл.
    # 290, ал. 1, т. 14), whose point opens "член 53, ал. 6, се наказва …": the article named
    # in full, as the points of the penalty list write it
    if (sw := re.sub(r"^чл\.\s*(?=\d)", "член ", needle)) != needle:
        full = (
            re.sub(r"^чл\.\s*(?=\d)", "член ", op.new)
            if op.kind == "replace-words" and op.new
            else op.new
        )
        out.append((sw, full, "the article named in full"))
    elif (sw := re.sub(r"^член\s+(?=\d)", "чл. ", needle)) != needle:
        out.append((sw, op.new, "the article abbreviated"))
    # "след думата „(поправка)“ съюзът „и“ се заменя със запетая" (ДВ бр. 105/2011, § 41, ЗКИ ДР
    # § 4) in "(поправка), и на Директива …": the comma is there already; the "и" goes
    if op.kind == "replace-words" and needle.endswith(" и") and op.new == needle[:-2] + ",":
        out.append((needle[:-2] + ", и", op.new, "a comma before the conjunction"))
    # "думите „директорите на главна дирекция „Борба с организираната престъпност“ и“" (ДВ бр.
    # 52/2013, § 21, ЗКИ чл. 62) in "… на Главна дирекция „Борба …“": the name's capital
    named = re.sub(
        r"\b(главна|национална|държавна)(?= (?:дирекция|агенция|служба) „)",
        lambda m: m.group(1).capitalize(),
        needle,
    )
    if named != needle:
        out.append((named, op.new, "the capital of a name"))
    # "„държавата членка-домакин“" in "държавата членка – домакин" (бр. 102/2022, § 4)
    dashed = re.sub(r"(?<=[а-я])-(?=[а-я])", " – ", needle)
    if dashed != needle and needle.count("-") == 1:
        out.append((dashed, op.new, "a dash"))
    # "„… оперативно интересни лица …“" in "оперативно-интересни лица" (ДВ бр. 60/2020, §
    # 32, ЗМВР чл. 142, ал. 3, т. 3): a compound the text writes with a hyphen
    for m in re.finditer(r"(?<=[а-я]{4}) (?=[а-я]{4})", needle):
        out.append((needle[: m.start()] + "-" + needle[m.end() :], op.new, "a hyphen"))
    # "думите „чл. 26, т. 1, 2 и 5 от ЗНЗ“ се заменят с …" (ДВ бр. 26/2024, § 14 on ППЗНЗ чл.
    # 20, ал. 1) in "по чл. 26, т. 1, 2 и 5 ЗНЗ": the law's initials after the number, with
    # or without „от“ (engine round 6)
    abbr = r"(?=[А-Я]{2,}[а-я]?[А-Я]*\b)"
    if (bare := re.sub(r"(?:(?<=\d)|(?<=\d[а-я])) от " + abbr, " ", needle)) != needle:
        out.append((bare, op.new, "the law's initials without „от“"))
    elif (with_ot := re.sub(r"(?:(?<=\d)|(?<=\d[а-я])) " + abbr, " от ", needle)) != needle:
        out.append((with_ot, op.new, "the law's initials with „от“"))
    # "„Регламент (ЕС) № 702/2014 на Комисията от 25 юни 2014 година относно …“" (ДВ бр.
    # 106/2023, § 18 on ЗДДФЛ ДР § 1, т. 60) in "… от 25 юни 2014 г. относно …": the year
    # written short in the text, or the other way
    if (short_y := re.sub(r"(?<=\d{4}) година\b", " г.", needle)) != needle:
        out.append((short_y, op.new, "„г.“ for „година“"))
    elif (long_y := re.sub(r"(?<=\d{4}) г\.(?=\s|,|;|$)", " година", needle)) != needle:
        out.append((long_y, op.new, "„година“ for „г.“"))
    return out


def _case_otherwise(scope: list[Node], needle: str, op: AmendOp) -> str | None:
    """The quoted words in the unit with their letters' case otherwise, once: "думите „Закона
    за управление на средствата на Европейските структурни и инвестиционни фондове“" in "…
    на европейските структурни …" (ДВ бр. 26/2024, § 6 on ППЗНЗ чл. 12а, ал. 2), „Социално
    подпомагане“ in "Агенцията за социално подпомагане" (ДВ бр. 34/2009, § 4 on ППЗСПД). Only
    letters differ, in two words or more (engine round 6)."""
    if len(needle.split()) < 2 or not re.search(r"\w{3}", needle):
        # one word may be a name of its own in capitals: „Комисията“ is not „комисията“
        return None
    low = needle.lower()
    found: list[str] = []
    for n in scope:
        text = (n.heading or "") if op.heading else n.text
        k = text.lower().find(low)
        while k >= 0:
            found.append(text[k : k + len(needle)])
            k = text.lower().find(low, k + 1)
    if len(found) != 1 or found[0] == needle or len(found[0]) != len(needle):
        return None
    return found[0]


def _opens_sentence(text: str, i: int) -> bool:
    """Index ``i`` starts the text or a sentence of it."""
    return not text[:i].strip() or re.search(r"[.!?]“?\s+$", text[:i]) is not None


def _comma_put(raw: str, anchor: str, new: str) -> Literal["before", "after"] | None:
    """Where a comma is put with the words added after these: "след думите „X“ се поставя
    запетая и се добавя „Y“" (before Y), "след думите „X“ се добавя „Y“ и се поставя
    запетая" (after Y). Only this op's clause counts: in "след
    думите „приемно семейство“ се поставя запетая, …, а след думите „Социално подпомагане“
    се добавя „…“" (ДВ бр. 100/2010, § 4, т. 2) the second words follow without one. When
    the clause is not found as written, the anchor alone decides, then the instruction."""
    clause = (
        re.escape(anchor) + r"[“\s]*(?P<a>се\s+поставя\s+запетая,?\s+(?:и\s+)?)?(?:се\s+)?"
        r"добавя(?:т)?\s+(?:се\s+)?(?:думите\s+|думата\s+)?„"
        + re.escape(new[:40])
        + r"[^„“]*(?:„[^„“]*“[^„“]*)*“(?P<b>\s+и\s+се\s+поставя\s+запетая)?"
    )
    hits = list(re.finditer(clause, raw))
    if hits:
        if any(m.group("a") for m in hits):
            return "before"
        return "after" if any(m.group("b") for m in hits) else None
    put = r"[“\s]*се\s+поставя\s+запетая"
    ends = [m.end() for m in re.finditer(re.escape(anchor), raw)]
    if not ends:
        return "before" if re.search(r"поставя\s+запетая", raw) else None
    return "before" if any(re.match(put, raw[e:]) for e in ends) else None


_NEW_TEXT_RAW_RE = re.compile(r"\b(?:изменя(?:т)?(?:\s+и\s+допълва(?:т)?)?\s+така|създава(?:т)?)\b")


_FULL_ARTICLE_RE = re.compile(r"^(?P<w>[а-я]+ия)(?=\s)")


def _full_article(old: str, new: str) -> tuple[str, str] | None:
    """The words with the full article for the short one of their first word, a masculine
    adjective: "районния център" → "районният център"; the new words take it too
    ("регионалния" → "регионалният"), or keep theirs when it is not masculine
    ("регионалната здравна инспекция"). ``None`` when the first word is not such a form."""
    mo = _FULL_ARTICLE_RE.match(old)
    if mo is None:
        return None
    mn = re.match(r"^(?P<w>[а-яА-Я]+)(?=\s|$)", new)
    if mn is None:
        return None
    if mn["w"].endswith("ия"):
        new_full = mn["w"] + "т" + new[mn.end() :]
    elif mn["w"].endswith(("та", "то", "те")):
        new_full = new
    else:
        return None
    return mo["w"] + "т" + old[mo.end() :], new_full


def _written_by(n: Node, change: Change | None) -> bool:
    """``n``'s text is new text of the § that makes ``change``: "Навсякъде в закона думата
    „комисията“ се заменя …" (ДВ бр. 8/2003, § 8, т. 3, ЗКФН) does not reach the „комисията“
    of чл. 8, ал. 1 as т. 1 of the same § wrote it. A § of its own does ("§ 137. Навсякъде в
    глава трета, … думите „разрешение“ … се заменят …", ДВ бр. 39/2005, ЗИД на ЗППЦК, on the
    texts its §§ 100 – 110 wrote)."""
    c = n.change
    return (
        change is not None
        and c is not None
        and c.source == change.source
        and c.raw != change.raw
        and bool(change.by)
        and c.by[:1] == change.by[:1]
        and (c.type == "inserted" or _NEW_TEXT_RAW_RE.search(c.raw) is not None)
    )


def _blocked(state: ActState, op: AmendOp) -> bool:
    """The op's destination is still taken by a unit that the same § moves away later."""
    if state.unknown_base or state.zone_alias:
        with contextlib.suppress(StepError):
            # "§ 1" is the ДР's: the § it names is there; a § of a zone just retitled
            op = state._zoned(op)
    if op.kind == "insert" and not op.sentence:
        if any(t and RANK[t[-1].t] < 0 for t in op.targets) and op.payload:
            # "Създава се глава единадесета:" with new чл. 36 – 43 (ДВ бр. 33/2000, § 27, ЗТТИ)
            # while the old чл. 36 – 44 wait for §§ 28 – 39 to move them: the articles of the
            # new text are its destinations too
            for x in op.payload:
                if (ma := re.match(r"^„?Чл\.\s*(\d+)([а-я]?)\.", x)) is not None:
                    art = (Segment(t="art", n=int(ma[1]), s=_sfx(ma[2] or None)),)
                    if state.live(art) is not None:
                        return True
        return any(state.live(state._no_para(t)) is not None for t in op.targets)
    if op.kind == "renumber" and op.targets and len(op.targets) == len(op.to):
        leaving = {n.slug for t in op.targets for n in state.subtree(state._no_para(t))}
        return any(
            (occ := state.live(state._no_para(d))) is not None and occ.slug not in leaving
            for d in op.to
        )
    return False


def _swap(state: ActState, waiting: list[tuple[AmendOp, Change]]) -> list[Step] | None:
    """ "1. Досегашната ал. 2 става ал. 1 … 2. Досегашната ал. 1 става ал. 2 и се изменя
    така: …" (ДВ бр. 39/2005, § 70, ЗППЦК чл. 129): two units trade numbers. Each waits for
    the other; both move at once, each with its own instruction."""
    for i, (w1, ch1) in enumerate(waiting):
        for j, (w2, ch2) in enumerate(waiting):
            if (
                j <= i
                or w1.kind != "renumber"
                or w2.kind != "renumber"
                or len(w1.targets) != 1
                or len(w2.targets) != 1
                or len(w1.to) != 1
                or len(w2.to) != 1
                or w1.targets != w2.to
                or w2.targets != w1.to
            ):
                continue
            both = replace(w1, targets=[*w1.targets, *w2.targets], to=[*w1.to, *w2.to])
            st = state.apply(both, ch1)
            if not st.ok:
                return None
            for n in state.subtree(w2.to[0]):
                if n.change is not None:
                    n.change = replace(n.change, by=ch2.by, by_label=ch2.by_label, raw=ch2.raw)
            del waiting[j]
            del waiting[i]
            mine = [x for x in st.touched if is_prefix(w1.to[0], parse_slug(x))]
            note = f"{path_slug(w1.targets[0])} and {path_slug(w2.targets[0])} trade numbers"
            return [
                Step(w1, st.source, True, touched=mine, warnings=[*st.warnings, note]),
                Step(w2, st.source, True, touched=[x for x in st.touched if x not in mine],
                     warnings=[note]),
            ]  # fmt: skip
    return None


def apply_group(state: ActState, ops: Iterable[tuple[AmendOp, Change]]) -> list[Step]:
    """Apply the ops of one amending § in order. Drafters do not always order a § so that
    every slot is free when it is used ("досегашните ал. 3 – 6 стават ал. 5 – 8" before
    "досегашната ал. 8 става ал. 10"; "създава се нова ал. 3" before "досегашната ал. 3
    става ал. 4"). An insertion or renumbering whose destination is still taken waits,
    together with every later op that names the same units, and is retried after the
    rest; the waiting ops run in their original order once nothing else can move. Each op
    still checks its own precondition."""

    def needs(op: AmendOp, w: AmendOp) -> bool:
        """``op`` must run after the waiting renumbering ``w``: it follows it in one
        instruction ("… става ал. 6 и се изменя така"), or it names a unit by the number
        ``w`` gives it. A renumbering's own sources are old numbers ("досегашната ал. 7")."""
        if w.kind != "renumber":
            return False
        if op.kind == "renumber":
            # "в) Досегашната т. 2 става т. 3 и в нея: … вв) Досегашните букви „в“ и „г“
            # стават съответно букви „г“ и „д“" (ДВ бр. 103/2012, § 28, ЗППЦК чл. 100ж): the
            # letters of the new т. 3, moved after it
            return (
                bool(op.targets)
                and all(any(len(t) > len(d) and is_prefix(d, t) for d in w.to) for t in op.targets)
                and op.raw != w.raw
            )
        if op.raw and op.raw == w.raw:
            return True
        if "досегашн" in op.raw.lower():
            return False  # "досегашната ал. 2 … се отменя" names the old number
        # a unit under the new number counts too ("ал. 7, т. 1" after "ал. 6 става ал. 7")
        return any(is_prefix(d, t) for t in op.targets for d in w.to)

    ops = list(ops)
    if any(op.kind == "insert" and op.targets and all(RANK[t[-1].t] < 0 for t in op.targets)
           for op, _ in ops):  # fmt: skip
        # "§ 43. … се създават раздели VIа – VIв" with new чл. 74 – 76, "§ 44. В раздел VI
        # досегашните чл. 74, 75 и 76 се отменят" (ДВ бр. 95/2009, ЗАДС): the units named
        # by their old numbers go first, before the new ones take the numbers
        old = [(o, c) for o, c in ops if o.kind == "repeal" and "досегашн" in o.raw.lower()]
        ops = old + [(o, c) for o, c in ops if not any(o is x for x, _ in old)]
    if state.unknown_base and state.assume:
        # the units the § names that the act had before its first text we hold are there
        # before any op of the § runs, so its insertions wait for its renumberings
        made = [
            d
            for op, _ in ops
            for d in (op.to if op.kind == "renumber" else op.targets if op.kind == "insert" else [])
        ]
        for op, _ in ops:
            try:
                zoned = state._zoned(op)
            except StepError:
                continue
            # never a number the § itself gives (a later op may name a unit by it)
            if op.kind == "renumber" or not any(
                is_prefix(d, t) for t in zoned.targets for d in made
            ):
                state._assume(zoned)
    steps: list[Step] = []
    waiting: list[tuple[AmendOp, Change]] = []
    for op, ch in ops:
        if _blocked(state, op) or any(needs(op, w) for w, _ in waiting):
            waiting.append((op, ch))
            continue
        steps.append(state.apply(op, ch))
    progress = True
    while waiting and progress:
        progress = False
        for i, (op, ch) in enumerate(waiting):
            earlier = any(needs(op, w) for w, _ in waiting[:i])
            if not earlier and not _blocked(state, op):
                steps.append(state.apply(op, ch))
                del waiting[i]
                progress = True
                break
        else:
            if (sw := _swap(state, waiting)) is not None:
                steps += sw
                progress = True
                continue
            # "4. Досегашната ал. 4 става ал. 5 … 5. Алинея 5 се отменя." (ДВ бр. 61/2002,
            # § 88, ЗППЦК чл. 221): the renumbering cannot run while the old ал. 5 is
            # there, so the ал. 5 repealed is the old one, in the way
            for i, (op, ch) in enumerate(waiting):
                if (
                    op.kind == "repeal"
                    and not _blocked(state, op)
                    and any(
                        w.kind == "renumber"
                        and _blocked(state, w)
                        and set(map(path_slug, w.to)) & set(map(path_slug, op.targets))
                        for w, _ in waiting[:i]
                    )
                ):
                    steps.append(state.apply(op, ch))
                    del waiting[i]
                    progress = True
                    break
            else:
                progress = _cascade_aside(state, waiting, steps, needs)
    steps += [state.apply(op, ch) for op, ch in waiting]
    return steps


def _cascade_aside(
    state: ActState,
    waiting: list[tuple[AmendOp, Change]],
    steps: list[Step],
    needs: Callable[[AmendOp, AmendOp], bool],
) -> bool:
    """A renumbering cascade that ends on a number the § leaves taken ("създава се нова т.
    9; досегашната т. 9 става т. 10; досегашната т. 10 става т. 11", where ДВ бр. 57/2015 had
    put a т. 11 of its own: ДВ бр. 23/2021, § 8, т. 13, ЗЗП чл. 186, ал. 2): ДВ then has two
    units of that number. The last renumbering moves its unit aside (:class:`Held`), the ops
    of its own instruction apply to it there, and the cascade goes on. Only when another
    waiting op wants the number it frees, and no waiting renumbering moves the unit that
    holds the number it takes."""
    moved_away = {
        path_slug(state._no_para(t)) for w, _ in waiting if w.kind == "renumber" for t in w.targets
    }

    def wanted(slug: str, me: AmendOp) -> bool:
        for o, _ in waiting:
            if o is me:
                continue
            dests = o.to if o.kind == "renumber" else o.targets if o.kind == "insert" else []
            if any(path_slug(state._no_para(d)) == slug for d in dests):
                return True
        return False

    for i, (op, ch) in enumerate(waiting):
        if (
            op.kind != "renumber"
            or len(op.targets) != 1
            or len(op.to) != 1
            or any(needs(op, w) for w, _ in waiting[:i])
        ):
            continue
        dst = state._no_para(op.to[0])
        occ = state.live(dst)
        if (
            occ is None
            or occ.slug in moved_away
            or not wanted(path_slug(state._no_para(op.targets[0])), op)
        ):
            continue
        state.aside = True
        try:
            st = state.apply(op, ch)
        finally:
            state.aside = False
        steps.append(st)
        del waiting[i]
        h = next((h for h in state.held if h.step is st), None) if st.ok else None
        if h is not None:
            mine = [
                w
                for w in waiting
                if needs(w[0], op)
                and all(is_prefix(h.root, state._no_para(t)) for t in w[0].targets)
            ]
            waiting[:] = [w for w in waiting if not any(w is m for m in mine)]
            for o, c in mine:
                steps.append(state.apply_aside(h, o, c))
        return True
    return False


__all__ = [
    "ActState",
    "Change",
    "Node",
    "PNode",
    "Step",
    "apply_group",
    "is_prefix",
    "order_key",
    "parse_payload",
    "strip_outer_quotes",
]
