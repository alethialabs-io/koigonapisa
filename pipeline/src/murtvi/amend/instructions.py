# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Split an amending material into its instruction tree, then into typed ops.

The structural parser (``parse.structure``) is built for *base* acts. Amending
texts need something stricter: every instruction (§ → точка → буква → подбуква
"аа)") keeps the quoted new text that follows *it*, in document order, so that
"аа) точка 2 се изменя така: „…“  бб) точка 11 се изменя така: „…“" pairs each
payload with its own instruction. Context ("В чл. 20:" → "а) в ал. 1:" →
"аа) точка 2 …") is inherited down the tree through ``parse.amending.classify_text``.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace

from murtvi.legal.alphabet import index_letter, letter_index
from murtvi.legal.paths import parse_heading, parse_zone
from murtvi.model import Path, Segment, Zone
from murtvi.parse.amending import AmendOp, _Ctx, classify_text, follow_new_unit
from murtvi.parse.structure import (
    _CLOSING_RE,
    _INSTRUCTION_RE,
    _SEC_PLURAL_RE,
    _quote_balance,
    _split_run_ins,
)

_SEC_RE = re.compile(r"^§\s*(\d+)([а-я])?((?<=[а-я])\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.\s*(.*)$")
#: "Параграф единствен. В чл. 13, ал. 1 …" (a one-§ law, ДВ бр. 34/2016): § 1.
_FROM_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_SOLE_SEC_RE = re.compile(r"^Параграф\s+единствен\.\s*(.*)$")
_ITEM_RE = re.compile(r"^(\d+)([а-я])?\.(?!\d)\s*(\S.*)$")
#: "в ) точка 17 се отменя;" (ДВ бр. 101/2015, § 17, ЗНЗ чл. 30а): a space before the paren
_LATIN_TO_CYR = str.maketrans("aceopxy", "асеорху")
_LATIN_LETTER_RE = re.compile(r"^([aceopxy]{1,2})(?=\s?\)\s)")
_LATIN_B_RE = re.compile(
    r"^((?:§\s*\d+[а-я]?\.\s*|\d+[а-я]?\.\s*|[а-я]{1,2}\)\s*)?)B(?=\s+(?:§|[а-яА-Я]))"
)
_LATIN_SUFFIX_RE = re.compile(r"^(„?(?:\(\d+|\d+|Чл\.\s*\d+))([aceopxy])(\)\s|\.\s)")
_LETTER_RE = re.compile(r"^([а-я])\s?\)\s*(\S.*)$")
_SUBLETTER_RE = re.compile(r"^([а-я])\1\)\s*(\S.*)$")
_ART_RE = re.compile(r"^(?:Чл\.|Член)\s*\d+(?:[а-я]\d*|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.")
_PARA_START_RE = re.compile(r"^\(\d+[а-я]?\)\s")
#: "Създават се ал. 8 – 11:", "Създава се нова ал. 3:"
_NEW_PARAS_RE = re.compile(r"[Сс]ъздава(?:т)?\s+(?:се\s+)?(?:нова\s+|нови\s+)?ал\.\s*[^:]*:$")
#: "и) създават се т. 35 - 53:", "Създава се т. 8:", "се създават т. 8 и 9:"
_NEW_POINTS_RE = re.compile(
    r"[Сс]ъздава(?:т)?\s+се\s+(?:нова\s+|нови\s+)?т\.\s*(\d+)(?:\s*(?:[-–—]|и)\s*(\d+))?:$"
)
_BARE_POINT_RE = re.compile(r"^(\d+)\.\s+\S")


def _suffix(ch: str | None) -> int:
    return letter_index(ch) if ch else 0


@dataclass
class Instruction:
    """One § / точка / буква / подбуква of an amending act, with its own new text."""

    path: Path  # inside the amending act
    text: str
    line: int
    zone: Zone | None = None
    sub: bool = False  # a подбуква ("аа)")
    payload: list[str] = field(default_factory=list)
    children: list[Instruction] = field(default_factory=list)

    @property
    def label(self) -> str:
        parts: list[str] = []
        for s in self.path:
            if s.t == "sec":
                parts.append(f"§ {s.n}")
            elif s.t == "item":
                parts.append(f"т. {s.n}")
            elif parts and parts[-1].startswith("б."):
                parts.append(f"{index_letter(s.n) * 2})")  # подбуква "аа)"
            else:
                parts.append(f"б. „{index_letter(s.n)}“")
        return ", ".join(parts)

    def walk(self) -> Iterator[Instruction]:
        yield self
        for c in self.children:
            yield from c.walk()


def _next_sec(line: str, prev: str, stack: list[Instruction]) -> bool:
    """„§ 9. (1) …“ right after a quoted text that ends with a closing quote, numbered next
    after the § open: the amending act's next §, the quoted text having opened one quote
    more than it closed (ДВ бр. 96/2015, § 8, ЗЗРН раздел Iа: „„Раздел Іа“ / „„Финансиране
    …“ without its own closing quote); „… с траен надпис „природен газ за битови нужди“."
    (ДВ бр. 25/2013, § 82 on ППЗАДС): the inner quote closed, the outer one left out."""
    if not stack or not (m := _SEC_RE.match(line)):
        return False
    if not prev.rstrip(".;").endswith(("“", "”")) and not (
        # "§ 39. Член 88 се изменя така: „Чл. 88. … д) количеството … за друга цел.“ left
        # unclosed, then "§ 40. В чл. 89:" (ДВ бр. 2/2016 on ППЗАДС): an article's new text
        # holds no §, so the next § that reads as an instruction ends it
        stack[-1].payload
        and stack[-1].payload[0].lstrip("„").startswith("Чл.")
        and re.match(r"^§\s*\d+[а-я]?\.\s+(?:В\s+|Създава|Член\s+\d|Чл\.\s*\d|Досегашн)",
                     line)
    ):
        return False
    top = stack[0].path[0] if stack[0].path else None
    return (
        top is not None
        and top.t == "sec"
        and top.zone == stack[0].zone
        and int(m.group(1)) == top.n + 1
    )


def _point_of_new_text(line: str, prev: str) -> bool:
    """ "(4) Когато при извършването на проверките се установи, че:" / "1. в животновъдния
    обект … договорите се изменят, като …;" (ДВ бр. 61/2015, § 10, ЗСПЗЗ чл. 37м): a point of
    the new text in lower case after its lead-in or the point before, never an instruction."""
    return bool(re.match(r"^\d+[а-я]?\.\s+[а-я]", line)) and prev.rstrip().endswith((":", ";"))


def _stray_close(lines: list[str], i: int, stack: list[Instruction], depth: int) -> int:
    """ "Алинеи 3 – 6 се изменят така: „(3) … (4) … класирани.“ (5) … (6) … 6. мотивите за
    предложенията по т. 4 и 5.“" (ДВ бр. 29/2020, § 46): a stray closing quote. An алинея
    is never an instruction, so the new text goes on."""
    line = lines[i]
    nxt = lines[i + 1] if i + 1 < len(lines) else ""
    if depth <= 0 and stack and line.endswith("“") and _PARA_START_RE.match(nxt):
        stack[-1].payload[-1] = line[:-1].rstrip()
        return 1
    # "§ 22. Член 103 се изменя така: „… 4. …ал. 5, т. 1.“ / 5. …ал. 5, т. 1.“" (ДВ бр.
    # 115/2025): the next point of the new text, closed again; a § with no points of its
    # own would start them at "1."
    if (
        depth <= 0
        and stack
        and len(stack) == 1
        and not stack[0].children
        and line.endswith("“")
        and nxt.endswith("“")
        and (pm := re.match(r"(\d+)\.\s", line.lstrip("„"))) is not None
        and nxt.startswith(f"{int(pm.group(1)) + 1}. ")
    ):
        stack[-1].payload[-1] = line[:-1].rstrip()
        return 1
    # "§ 10. Член 9 се изменя така: „Чл. 9. … 6. изготвя … за съответната година“; / 7.
    # определя …" (ДВ бр. 98/2008, ЗС): a quote closed in the middle of a list of points, the
    # point after it in lower case, numbered on
    if (
        depth <= 0
        and stack
        and line.endswith("“;")
        and (pm := re.match(r"„?(\d+)\.\s+[а-я]", line)) is not None
        and re.match(rf"{int(pm.group(1)) + 1}\.\s+[а-я]", nxt)
    ):
        stack[-1].payload[-1] = line[:-2].rstrip() + ";"
        return 1
    # "3. Създават се т. 8 – 11: „8. Данни за проверка на подписа“ са … 9. „Устройство …“ е …
    # 11. … сам на себе си.“" (ДВ бр. 100/2010, § 39 on ЗЕДЕУУ ДР § 1): the term's opening
    # quote left out, so the first point seemed to close the new text; the points named go on
    if (
        depth <= 0
        and stack
        and (np := _NEW_POINTS_RE.search(stack[-1].text)) is not None
        and np[2]
        and (bm := _BARE_POINT_RE.match(nxt)) is not None
    ):
        nums = [int(x[1]) for p in stack[-1].payload if (x := re.match(r"„?(\d+)\.\s", p))]
        if nums and int(bm[1]) == nums[-1] + 1 <= int(np[2]):
            return 1
    # "§ 58. Създават се чл. 63а - 63г: „Чл. 63а. … Чл. 63в. … ал. 1.“ / Чл. 63г. (1) …"
    # (ДВ бр. 70/2008, ЗПБ): the quote closed one article early; the next article of the
    # new ones follows it
    if depth <= 0 and stack and line.endswith(("“", "”")) and (nm := _QART_RE.match(nxt)):
        arts = [m for p in stack[-1].payload if (m := _QART_RE.match(p))]
        if arts and re.search(r"[Сс]ъздават\s+се\s+чл\.", stack[-1].text):
            n0, l0, n, l1 = int(arts[-1][1]), arts[-1][2], int(nm[1]), nm[2]
            if (n == n0 and l1 > l0) or (n == n0 + 1 and not l1):
                stack[-1].payload[-1] = line[:-1].rstrip()
                return 1
    return depth


#: "Параграф 3 се изменя така:" with no quote after it
_CHANGED_THUS_RE = re.compile(
    r"^((?:Член|Параграф|Алинея|Точка|Чл\.|§|Ал\.|Т\.)\s*\S+?)"
    r"\s+се\s+изменя\s+така\s*:$"
)
_QART_RE = re.compile(r"^„?Чл\.\s*(\d+)([а-я]*)\.")
_VERB_RE = re.compile(
    r"\bсе\s+(?:отменя|отменят|изменя|изменят|създава|създават|добавя|добавят|заличава|"
    r"заличават|заменя|заменят)\b"
)


def _bare_point(line: str, prev: str, st: list[int]) -> list[int] | None:
    """The state of new points set without an opening quote after ``line``, or None when
    ``line`` is no longer one of them: the next number up to the last named, or the next
    буква after a lead-in ending in a colon."""
    if _SEC_RE.match(line) or _CLOSING_RE.match(line) or parse_zone(line) is not None:
        return None
    last, hi, letter, bal = st
    if (pm := _BARE_POINT_RE.match(line)) is not None:
        n = int(pm[1])
        return [n, hi, 0, bal] if n == last + 1 and n <= hi else None
    if (lm := _LETTER_RE.match(line)) is not None and len(lm[1]) == 1:
        k = letter_index(lm[1])
        if (letter == 0 and k == 1 and prev.rstrip().endswith(":")) or (letter and k == letter + 1):
            return [last, hi, k, bal]
    return None


def _next_item(line: str, stack: list[Instruction]) -> bool:
    """ "1. Точки 11 – 14 се изменят така: „11. … 14. „Застраховки „Живот“ са … услуги.“ /
    2. Точки 22 и 23 се отменят." (ДВ бр. 106/2008, § 18 of the ЗИД на ЗДДФЛ): the new text
    closes one quote too few, and the next item of the same § is an instruction. It is the
    item after the open one, and the new text's own points have run past that number."""
    if len(stack) < 2 or stack[1].path[-1].t != "item" or line.startswith("„"):
        return False
    m = _ITEM_RE.match(line)
    if m is None or m.group(2) or int(m.group(1)) != stack[1].path[-1].n + 1:
        return False
    nums = [int(x.group(1)) for p in stack[-1].payload if (x := re.match(r"„?(\d+)\.\s", p))]
    # "2. В § 2:" after "и) създават се т. 69 – 86: „69. … 86. … контрол.“" whose term
    # „… „Брент“ left a quote open (ДВ бр. 81/2025, § 64 on ЗОИК ДР): a context of its own
    return (
        bool(nums)
        and nums[-1] + 1 != int(m.group(1))
        and (
            _VERB_RE.search(line) is not None
            or re.match(r"^\d+\.\s+В\s+(?:§|чл\.|ал\.|т\.)\s*\d+[а-я]?(?:,\s*ал\.\s*\d+)?:$", line)
            is not None
        )
    )


#: "§ 39. Създава се глава шеста „а“. „Г л а в а ш е с т а „а “" (ДВ бр. 66/2002, ЗПРПМ) and "§
#: 35. Създава се глава десета „а“: “ Г л а в а" / "десета" / "„а “" (бр. 28/2000, ЗАПСМП):
#: the new heading, letter-spaced, its opening quote misread, on the instruction's line
_NEW_HEAD_ON_LINE_RE = re.compile(
    r"^(?P<head>.*?(?:(?:[Сс]ъздава(?:т)?\s+се|се\s+създава(?:т)?)\s+(?:нов[аи]?\s+)?"
    # "… се създава глава пета „а“ с чл. 37б – 37д: “ Г л а в а" (ДВ бр. 99/2002, § 23, ЗСПЗЗ)
    r"(?:глава|раздел|част|дял)\b[^„“]*(?:„[^“„]*“[^„“]*)?"
    # "§ 1. Глава първа се изменя така: “ Г л а в а п ъ р в а" (ДВ бр. 119/2002, ЗМДТ)
    r"|(?:Глава|Раздел|Част|Дял)\s+[^„“:.]*?\s+се\s+изменя\s+така))\s*[.:]\s+[„“\"]\s*"
    r"(?P<spaced>(?:[А-Яа-я] ){4,}[А-Яа-я])(?P<rest>(?:\s*„\s*[а-я]\s*“)?)\s*$"
)
_LETTER_LINE_RE = re.compile(r"^„\s*([а-я])\s*“$")


def _new_head_on_line(lines: list[str]) -> list[str]:
    from murtvi.legal.paths import parse_heading  # noqa: PLC0415
    from murtvi.parse.dvpdf import _closed_up  # noqa: PLC0415

    out: list[str] = []
    k = 0
    while k < len(lines):
        x = lines[k]
        m = _NEW_HEAD_ON_LINE_RE.match(x)
        if m is None:
            out.append(x)
            k += 1
            continue
        head = _closed_up(m["spaced"])
        rest = re.sub(r"\s+", "", m["rest"])
        k += 1
        if parse_heading(head) is None and k < len(lines):
            # "Г л а в а" / "десета" / "„а “": the ordinal and its letter on lines below
            nxt = lines[k].strip()
            word = _closed_up(nxt) if " " in nxt else nxt
            if parse_heading(f"{head} {word}") is not None:
                head = f"{head} {word}"
                k += 1
                if not rest and k < len(lines) and (lm := _LETTER_LINE_RE.match(lines[k].strip())):
                    rest = f"„{lm[1]}“"
                    k += 1
        if parse_heading(head) is None:
            out += [x]
            continue
        out += [m["head"] + ":", "„" + head + (f" {rest}" if rest else "")]
    return out


_SEC_RUN_IN_RE = re.compile(r"(?<=[.;“])\s+(?=§\s*(\d+)\.\s+[А-Я„])")


#: "4. Създават се ал. 5, 6, 7, 8, 9, 10, 11 и 12: „(5) Специализираната комисия …" (ДВ бр.
#: 26/2003, § 34, ЗПУ чл. 59), „(6) …“ on the lines below: new алинеи opened on the line of
#: the instruction that creates them
_PARAS_ON_LINE_RE = re.compile(
    r"^(?P<head>(?:§\s*\d+[а-я]?\.\s*|\d+\.\s*|[а-я]{1,2}\)\s*)?[^„“]*?"
    r"(?:(?:[Сс]ъздава(?:т)?\s+се|се\s+създава(?:т)?)\s+(?:нови\s+|нова\s+)?ал\.\s*[^„“:]*"
    # "§ 11. Създават се чл. 7а, 7б, 7в, 7г, 7д и 7е: „Чл. 7а. При договори …" (ДВ бр.
    # 114/2003, ЗЗВВХВС), чл. 7б – 7е below: they were lost (precision round 11)
    r"|(?:[Сс]ъздава(?:т)?\s+се|се\s+създава(?:т)?)\s+(?:нови\s+|нов\s+)?(?:чл\.|членове)\s*"
    r"\d[^„“:]*"
    # "§ 5. Член 9 се изменя така: „Чл. 9. (1) …" (ДВ бр. 65/1995, ЗМСМА), its ал. 2 – 4 below
    r"|(?:Член|Чл\.)\s*\d+[а-я]?\s+се\s+изменя\s+така\s*):)"
    r"\s+(?P<new>„(?:\(\d+[а-я]?\)|Чл\.\s*\d+[а-я]?\.\s+\(\d+\)|Чл\.\s*\d+[а-я]?\.)\s.*)$"
)


def _sec_run_in(lines: list[str]) -> list[str]:
    """ "§ 34. В чл. 74 ал. 2 се отменя. § 35. Член 75 се изменя така:" (ДВ бр. 18/2003, ЗННД):
    the act's next § run into the line of the one before, outside quotes; also into the last
    line of new text („„7. … хората.“ § 11. В чл. 23 …“, ДВ бр. 26/2003, ЗПУ). New алинеи
    opened on their instruction's line, continued below, get a line of their own."""
    out: list[str] = []
    last = 0
    for x in lines:
        m = _SEC_RE.match(x)
        if m:
            last = int(m[1])
        if m or (last and x.startswith("„")):
            parts, pos = [], 0
            for r in _SEC_RUN_IN_RE.finditer(x):
                if int(r[1]) == last + 1 and _quote_balance(x[: r.start()]) == 0:
                    parts.append(x[pos : r.start()])
                    pos = r.end()
                    last += 1
            out += [*parts, x[pos:]]
        else:
            out.append(x)
    res: list[str] = []
    for x in out:
        p = _PARAS_ON_LINE_RE.match(x)
        if p is not None and _quote_balance(p["new"]) > 0:
            res += [p["head"], p["new"]]
        else:
            res.append(x)
    return res


def _under_letter(ins: Instruction) -> bool:
    """A точка of a list under a буква (:func:`_sublist_parent`)."""
    return len(ins.path) >= 2 and ins.path[-1].t == "item" and ins.path[-2].t == "letter"


def _sublist_parent(stack: list[Instruction], n: int, s: int) -> Instruction | None:
    """The буква a точка ``n`` goes under, when it is one of a list the буква opens: "6. В чл.
    24 се правят следните изменения и допълнения: / а) в ал. 1: / 1. в т. 1 накрая … / … /
    8. Създава се т. 17: „17. …“ / б) алинея 2 се изменя така: … / 7. В чл. 26 …" (ДВ бр.
    153/1998, § 32 on ЗМДТ). The list opens at 1 after a буква that ends with a colon, and
    runs on while its numbers do."""
    if s or not stack:
        return None
    last = stack[-1]
    if _under_letter(last) and n == last.path[-1].n + 1:
        return stack[-2]
    if (
        n == 1
        and last.path[-1].t == "letter"
        and not last.sub
        and not last.payload
        and last.text.rstrip().endswith(":")
        and any(x.path[-1].t == "item" for x in stack[:-1])
    ):
        return last
    return None


def split_instructions(lines: list[str]) -> list[Instruction]:
    """Top-level § instructions of every act in a material, in document order.

    Article bodies of non-amending acts (a new law whose ПЗР amends ours) are skipped:
    only § units carry amendments.
    """
    lines = _sec_run_in(_new_head_on_line(_split_run_ins(lines)))
    # "Поправка. В Закона за пазарите на финансови инструменти (ДВ, бр. 15 от 2018 г.) в §
    # 42 се правят следните поправки: 1. …" (ДВ бр. 16/2018): an erratum has no §; its one
    # paragraph is its one instruction
    lines = [re.sub(r"^Поправка\.\s+(?=В\s)", "§ 1. ", x) for x in lines]
    # "a) в ал. 1:" with a Latin „a“ (ДВ бр. 16/2013, § 30, т. 3 on the ЗЧРБ): a letter that
    # only looks Cyrillic is the Cyrillic one
    lines = [_LATIN_LETTER_RE.sub(lambda m: m[1].translate(_LATIN_TO_CYR), x) for x in lines]
    # "§ 24. B § 1 от допълнителните разпоредби …" (ДВ бр. 54/2025 on ЗТТСТИ), "B чл. 47, ал. 1
    # се създава т. 12:" (ДВ бр. 100/2019 on ЗАДС): a Latin „B“ for the preposition „В“
    lines = [_LATIN_B_RE.sub(r"\1В", x) for x in lines]
    # "1. Алинея 1 се изменя така:" / "“(1) Пътуването на ветераните …”" (ДВ бр. 37/2008, ПМС
    # № 62/2008, § 7 on the ППЗВВ): new text opened with “ as the HTML of 2008 sets it
    lines = [
        re.sub(r"^“(?=\(\d+[а-я]?\)\s|\d+[а-я]?\.\s|Чл\.\s*\d|§\s*\d|(?:Допълнителн|Преходн|"
               r"Заключителн)\w+\s+разпоредб)", "„", x)
        for x in lines
    ]  # fmt: skip
    # "В чл. 18, ал. 3т. 2 и 3 се изменят така:" (ДВ бр. 24/2018, § 53 on ЗНЗ): „ал. 3, т. 2“
    lines = [re.sub(r"^([^„]*?\bал\.\s*\d+)т\.(?=\s*\d)", r"\1, т.", x) for x in lines]
    # „(1a) Разрешение …“ after "Създава се ал. 1а:" (ДВ бр. 22/2024, ЗОБВВПИ чл. 54): a
    # designator's Latin look-alike letter is the Cyrillic one
    lines = [
        _LATIN_SUFFIX_RE.sub(lambda m: m[1] + m[2].translate(_LATIN_TO_CYR) + m[3], x)
        for x in lines
    ]
    tops: list[Instruction] = []
    stack: list[Instruction] = []  # sec, item, letter, subletter
    zone: Zone | None = None
    depth = 0
    bare = False  # an article set as new text without its opening quote (ДВ бр. 43/2002)
    bare_paras = False  # алинеи set as new text without their opening quote
    # new points set without their opening quote: [last point, last point named, last letter,
    # quote balance] (precision round 12)
    bare_pts: list[int] | None = None
    for i, line in enumerate(lines):
        if bare_pts is not None:
            bare_pts = _bare_point(line, lines[i - 1], bare_pts)
            if bare_pts is not None:
                stack[-1].payload.append(line)
                bare_pts[3] += _quote_balance(line)
                if bare_pts[3] <= 0:
                    bare_pts = None
                continue
        if (
            stack
            and not stack[-1].payload
            and depth <= 0
            and (np := _NEW_POINTS_RE.search(stack[-1].text)) is not None
            and (bp := _BARE_POINT_RE.match(line)) is not None
            and int(bp[1]) == int(np[1])
        ):
            # "и) създават се т. 35 - 53:" + "35. „повторно нарушение“ е …" … "53. … запаси.“"
            # (ДВ бр. 70/2008, § 83 on ЗПБ ДР § 1): the new points with no opening quote,
            # numbered on from the one named, their буквы after a lead-in, until the quote
            # closes or the numbers stop
            stack[-1].payload.append("„" + line)
            bare_pts = [int(bp[1]), int(np[2] or np[1]), 0, 1 + _quote_balance(line)]
            if bare_pts[3] <= 0:
                bare_pts = None
            continue
        if bare:
            if (
                _SEC_RE.match(line)
                or _CLOSING_RE.match(line)
                or parse_zone(line) is not None
                or (bare_paras and _INSTRUCTION_RE.match(line))
            ):
                bare = bare_paras = False
            else:
                stack[-1].payload.append(line)
                continue
        if (
            stack
            and not stack[-1].payload
            and _PARA_START_RE.match(line)
            and _NEW_PARAS_RE.search(stack[-1].text)
        ):
            # "4. Създават се ал. 8 – 11:" + "(8) …" with no opening quote (ДВ бр. 79/2024,
            # § 65, ЗНФО чл. 65): new алинеи until the next instruction
            stack[-1].payload.append("„" + line)
            bare = bare_paras = True
            continue
        if (
            stack
            and not stack[-1].payload
            and _PARA_START_RE.match(line)
            and re.search(r"[Аа]линея\s+\d+[а-я]?\s+се\s+изменя\s+така:$", stack[-1].text)
            and _quote_balance(line) < 0
        ):
            # "4. Алинея 5 се изменя така:" + "(5) Лицата … т. 1 – 5, 7 и 8.“" (ДВ бр.
            # 101/2015, § 11, ЗНЗ чл. 20): the new text without its opening quote
            stack[-1].payload.append("„" + line)
            continue
        if (
            stack
            and not stack[-1].payload
            and _ART_RE.match(line)
            and re.search(r"(?:изменя\s+така|създава\s+(?:нов\s+)?чл\.\s*\S+):$", stack[-1].text)
        ):
            stack[-1].payload.append(line)
            bare = True
            continue
        if depth > 0:
            if (
                _CLOSING_RE.match(line)
                or (_INSTRUCTION_RE.match(line) and not _point_of_new_text(line, lines[i - 1]))
                or _SEC_PLURAL_RE.match(line)
                # "„55. „Застраховки „Живот“ са тези … лица.“ / Допълнителна разпоредба"
                # (ДВ бр. 106/2008, § 15): the amending act's own heading, unquoted
                or (parse_zone(line) is not None and not line.startswith("„"))
                or _next_item(line, stack)
                or _next_sec(line, lines[i - 1] if i else "", stack)
            ):
                depth = 0  # the source dropped a closing quote
            else:
                if stack:
                    stack[-1].payload.append(line)
                depth += _quote_balance(line)
                depth = _stray_close(lines, i, stack, depth)
                continue
        if _CLOSING_RE.match(line):
            stack = []
            zone = None
            continue
        if (
            depth <= 0
            and stack
            and not stack[-1].payload
            and stack[-1].text.rstrip().endswith(":")
            and re.match(r"^[“”]\s*[А-Я]", line)
        ):
            # "2. В чл. 12б, ал. 1 се създава изречение второ:" / "“ Наредбата не се прилага за
            # превоз на:" / "1. пътници …" (ДВ бр. 102/2005, § 2 on ЗАП): the new text's opening
            # quote typed the wrong way round
            line = "„" + line[1:].lstrip()  # noqa: PLW2901
        if line.startswith("„") and stack:
            stack[-1].payload.append(line)
            depth = _stray_close(lines, i, stack, _quote_balance(line))
            continue
        z = parse_zone(line)
        if z is not None:
            zone, stack = z, []
            continue
        if _ART_RE.match(line) or parse_heading(line) is not None:
            stack = []
            continue
        node: Instruction | None = None
        if m := _SEC_RE.match(line):
            seg = Segment(t="sec", n=int(m.group(1)), s=_suffix(m.group(2)),
                          sup=int((m.group(3) or '0').translate(_FROM_SUP)), zone=zone)  # fmt: skip
            node = Instruction(path=(seg,), text=m.group(4), line=i, zone=zone)
            tops.append(node)
            stack = [node]
        elif m := _SOLE_SEC_RE.match(line):
            node = Instruction(path=(Segment(t="sec", n=1, zone=zone),), text=m.group(1), line=i,
                               zone=zone)  # fmt: skip
            tops.append(node)
            stack = [node]
        elif stack and (m := _SUBLETTER_RE.match(line)):
            parent = next(
                (x for x in reversed(stack) if x.path[-1].t == "letter" and not x.sub), None
            )
            if parent is not None:
                seg = Segment(t="letter", n=letter_index(m.group(1)))
                node = Instruction((*parent.path, seg), m.group(2), i, zone, sub=True)
                parent.children.append(node)
                stack = [*stack[: stack.index(parent) + 1], node]
        elif stack and (m := _LETTER_RE.match(line)):
            parent = next((x for x in reversed(stack) if x.path[-1].t in ("item", "sec")), None)
            if (
                parent is not None
                and _under_letter(parent)
                and letter_index(m.group(1)) == parent.path[-2].n + 1
            ):
                # "б) алинея 2 се изменя така:" after the points of "а) в ал. 1:": the next
                # буква of the точка the list's буква is in
                parent = next(x for x in stack if x.path == parent.path[:-2])
            if parent is not None:
                seg = Segment(t="letter", n=letter_index(m.group(1)))
                node = Instruction((*parent.path, seg), m.group(2), i, zone)
                parent.children.append(node)
                stack = [*stack[: stack.index(parent) + 1], node]
        elif stack and (m := _ITEM_RE.match(line)):
            n, s = int(m.group(1)), _suffix(m.group(2))
            parent = stack[0]
            if (under := _sublist_parent(stack, n, s)) is not None:
                parent = under
            seg = Segment(t="item", n=n, s=s)
            node = Instruction((*parent.path, seg), m.group(3), i, zone)
            parent.children.append(node)
            stack = [*stack[: stack.index(parent) + 1], node] if under else [parent, node]
        if node is None:
            if stack:
                stack[-1].text += " " + line  # wrapped instruction text
                node = stack[-1]
            else:
                continue
        # A quote opened mid-line and left open ("… се изменя така: „Сметката включва:")
        # starts the payload on this very line.
        bal = _quote_balance(node.text)
        if bal > 0 and node.text.rstrip().endswith(":"):
            node.payload.append(node.text[_open_quote(node.text) :])
            depth = bal
        elif (
            bal > 0
            and not node.payload
            and (q := _open_quote(node.text)) > 0
            and node.text[:q].rstrip().endswith(":")
            and _VERB_RE.search(node.text[:q])
            and i + 1 < len(lines)
            and re.match(r"^(?:\(\d+[а-я]?\)|\d+[а-я]?\.)\s", lines[i + 1])
        ):
            # "§ 13. В чл. 44 се създават ал. 7, 8 и 9: „(7) Към Дирекцията …" / "(8) …" /
            # "(9) ….“" (ДВ бр. 37/2003, ЗЧРБ; AI review round 5): the new text opens on the
            # instruction's own line and goes on below
            node.payload.append(node.text[q:])
            node.text = node.text[:q].rstrip()
            depth = bal
    return tops


def _open_quote(text: str) -> int:
    """Where the outermost quote left open in ``text`` starts: "… се създава изречение
    второ: „Независимо от изречение първо „нетни приходи от продажби“ са:" (ДВ бр. 72/2024,
    § 28, ЗСч) opens its new text before the nested quote, not at it."""
    opened: list[int] = []
    for i, ch in enumerate(text):
        if ch == "„":
            opened.append(i)
        elif ch == "“" and opened:
            opened.pop()
    return opened[0] if opened else text.rfind("„")


@dataclass
class Located:
    """An op together with the instruction it came from."""

    op: AmendOp
    instruction: Instruction
    top: Instruction
    #: (date, rule) set by an in-force clause on part of the op ("параграф 194 относно чл.
    #: 360о – 360т"), over the date of its instruction
    in_force: tuple[str, str] | None = None


#: "Правилника за прилагане на Закона за обществените поръчки, приет с Постановление № 73
#: на Министерския съвет от 2016 г." (ДВ бр. 91/2017): a secondary act named with the
#: decree that adopted it.
_ADOPTED_BY_RE = re.compile(
    r",\s*(?:приет|приета|прието|приети|издаден|издадена|утвърден|утвърдена|одобрен|одобрена)"
    r"\s+с\s+(?:Постановление|ПМС)\b.*$"
)


def _norm_name(s: str) -> str:
    """Case, quotes and a hyphen inside a word aside: "Наказателнопроцесуалния кодекс" (ДВ
    бр. 109/2007, § 28) names the Наказателно-процесуалния кодекс."""
    s = _ADOPTED_BY_RE.sub("", " ".join(s.split()))
    s = re.sub(r"(?<=\w)-(?=\w)", "", s)
    return " ".join(s.replace("„", "").replace("“", "").split()).rstrip(" ,").lower()


def act_genitive(title: str) -> str:
    """ "Закон за X" → "Закона за X"; "Кодекс за X" → "Кодекса за X"."""
    for nom, gen in (("Закон ", "Закона "), ("Кодекс ", "Кодекса ")):
        if title.startswith(nom):
            return gen + title[len(nom) :]
    return title


_IN_THE_ACT_RE = re.compile(
    # "В останалите текстове от закона …" (ДВ бр. 94/2010, § 29, ЗДДС)
    r"^(?:Навсякъде|В\s+останалите\s+(?:текстове|разпоредби))\s+(?:в|на|от)\s+(?:закона|кодекса)\b"
)


_NEW_SEC_EVERYWHERE_RE = re.compile(
    r"^„?§\s*\d+[а-я]?\.\s*((?:Навсякъде|В\s+останалите\s+(?:текстове|разпоредби))\s+"
    r"(?:в|на|от)\s+(?:закона|кодекса)\b.*?)“?$"
)


def _own_everywhere(o: AmendOp) -> list[AmendOp]:
    """ "В преходните и заключителните разпоредби се създава § 9а: „§ 9а. Навсякъде в закона
    думите „чл. 54, ал. 2 и 3 от Закона за публичното предлагане на ценни книжа“ се заменят с
    „чл. 5, ал. 2 и 3 от Закона за пазарите на финансови инструменти.“" (ДВ бр. 52/2007, § 14
    of the ЗПФИ, in ЗКИ): the new § is itself a rule on the act's words, in force with it. The
    § is created and its words are replaced in the act's text, as the act now reads."""
    if o.kind != "insert" or len(o.payload) != 1 or len(o.targets) != 1:
        return []
    t = o.targets[0]
    if len(t) != 1 or t[0].t != "sec":
        return []
    m = _NEW_SEC_EVERYWHERE_RE.match(o.payload[0].strip())
    if m is None:
        return []
    ops, _ = classify_text(m.group(1), _Ctx(), unit=o.unit)
    out: list[AmendOp] = []
    for e in ops:
        if e.kind != "replace-words" or not e.everywhere or e.old is None or e.new is None:
            return []
        new = e.new[:-1] if e.new.endswith(".") and not e.old.endswith(".") else e.new
        out.append(replace(e, act=o.act, new=new))
    return out


_DR_EDITS = ("replace-words", "insert-words", "delete-words", "append-words", "prepend-words")
_DR_EDIT_RE = re.compile(r"^(?:В\s+чл\.\s*\d|Навсякъде\s+в\s+(?:глава|раздел|дял|чл\.))")


def ops_for_act(
    tops: list[Instruction],
    *,
    own: bool,
    target_title: str,
    target_genitive: str | None = None,
    aliases: Sequence[str] = (),
) -> tuple[list[Located], list[Located]]:
    """Ops that amend the target act, and the material's own in-force clauses.

    ``own`` = the material *is* an amending act of the target (a ЗИД), so ops in its
    main body without an act context apply to the target. Otherwise only ops under
    a "В <target> (…)" context count; ``aliases`` are other forms of the target's name
    that ДВ uses ("Наказателно-процесуалня кодекс", ДВ бр. 20/2021, § 345).
    """
    want = {_norm_name(x) for x in (target_genitive or act_genitive(target_title), *aliases)}
    mine: list[Located] = []
    in_force: list[Located] = []

    def visit(
        ins: Instruction, ctx: _Ctx, top: Instruction, before: list[AmendOp] | None
    ) -> list[AmendOp]:
        text = ins.text[:1].upper() + ins.text[1:]
        if (
            ins.children
            and not ins.payload
            and (m := _CHANGED_THUS_RE.match(text)) is not None
            and any(_VERB_RE.search(c.text) or "става" in c.text for c in ins.children)
        ):
            # "1. Параграф 3 се изменя така: а) досегашният текст става ал. 1; б) създава се
            # ал. 2: „(2) …“" (ДВ бр. 49/1999, § 13, ЗВСГЗГФ): no new text of its own, the
            # changes are its letters, as after "се правят следните изменения"
            text = f"В {m.group(1)[:1].lower()}{m.group(1)[1:]} се правят следните изменения:"
        ops, sub = classify_text(
            text,
            ctx,
            unit=ins.label,
            payload=ins.payload,
            in_supplementary=ins.zone is not None,
        )
        follow_new_unit(ops, before)
        if (
            ins.children
            and ins.payload
            and len(ops) == 1
            and ops[0].kind == "replace"
            and len(ops[0].targets) == 1
            and ops[0].targets[0]
            and ops[0].targets[0][-1].t == "para"
            and not ops[0].heading
            and " ".join(ins.payload).rstrip(' “”".').endswith(":")
        ):
            # "1. Алинея 1 се изменя така: „(1) … е, както следва:“ / а) в т. 1 думите …"
            # (ДВ бр. 80/2025, § 49 on ППЗНИ чл. 64): a new lead-in, then its points changed
            # below; the points are that алинея's
            sub = replace(sub, path=ops[0].targets[0], many=())
        for o in ops:
            if o.kind == "set-in-force":
                if o.act is None:
                    in_force.append(Located(o, ins, top))
                continue
            targets_us = (
                (o.act is None and own and ins.zone is None)
                or (o.act is not None and _norm_name(o.act) in want)
                # "Навсякъде в закона думите …" in the ЗИД's own ДР (ДВ бр. 51/2007, § 63)
                or (
                    o.act is None
                    and own
                    and o.everywhere
                    and _IN_THE_ACT_RE.match(text) is not None
                )
                # "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ § 133. В чл. 100, ал. 3 и 4 … след думата
                # „регистъра“ се добавя …" (ДВ бр. 39/2005, ЗИД на ЗППЦК): a ЗИД's own ДР
                # that edits the act's words by its articles
                or (
                    o.act is None
                    and own
                    and ins.zone == "dr"
                    and o.kind in _DR_EDITS
                    and _DR_EDIT_RE.match(text) is not None
                )
            )
            if targets_us:
                mine.append(Located(o, ins, top))
                mine.extend(Located(e, ins, top) for e in _own_everywhere(o))
        prev: list[AmendOp] | None = None
        for c in ins.children:
            prev = visit(c, sub, top, prev)
        return ops

    prev_top: list[AmendOp] | None = None
    for t in tops:
        prev_top = visit(t, _Ctx(), t, prev_top)
    return mine, in_force


__all__ = ["Instruction", "Located", "act_genitive", "ops_for_act", "split_instructions"]
