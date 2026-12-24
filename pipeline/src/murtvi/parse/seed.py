# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Seed texts: an official *consolidated* text as the starting state of an act.

The ДВ HTML archive (dv.parliament.bg) starts around 2003, and replaying a code
amended 140 times costs hundreds of requests. A seed is the earliest usable
consolidated text published by a state body (a ministry or agency site, or a
Wayback capture of such a page). Everything after the seed is rebuilt from ДВ.

A seed is *not* a ДВ text. Every unit built from it carries ``Change("seed")``,
the act's findings say so, and the tier is capped at Вероятно (METHODOLOGY §4).

Consolidated texts annotate every change in parentheses right after the unit's
designator::

    (2) (Изм. - ДВ, бр. 105 от 2020 г., в сила от 01.01.2021 г.) Когато …
    Чл. 177. (Отм. - ДВ, бр. 12 от 2009 г., в сила от 01.01.2010 г.)
    Компетентен орган (Загл. изм. - ДВ, бр. 94 от 2015 г.)

The annotations are removed from the text (they are not law) and kept per line,
so that a unit whose only content is an "Отм." note becomes a repealed unit
dated by that note. The transitional provisions of the *amending* acts, which
consolidations append as "Преходни и заключителни разпоредби КЪМ …", are not
units of this act and are cut off.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html as _html
import json
import re
from dataclasses import dataclass, field
from typing import Any

from lxml import html as lhtml

from murtvi.legal.paths import parse_zone
from murtvi.model import DvIssue
from murtvi.parse.normalize import normalize_text

_MONTHS = {
    "януари": 1, "февруари": 2, "март": 3, "април": 4, "май": 5, "юни": 6, "юли": 7,
    "август": 8, "септември": 9, "октомври": 10, "ноември": 11, "декември": 12,
}  # fmt: skip

#: "Обн. ДВ. бр.105 от 29 Декември 2005г., изм. ДВ. бр.30 от 11 Април 2006г., …"
_HIST_ITEM_RE = re.compile(
    r"ДВ\.?\s*бр\.\s*(\d+)\s+от\s+(\d{1,2})\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})", re.I
)
#: APIS form: "Обн., ДВ, бр. 92 от 28.11.1969 г., изм., бр. 54 от 11.07.1978 г., …"
_HIST_APIS_ITEM_RE = re.compile(r"бр\.\s*(\d+)\s+от\s+(\d{1,2})\.(\d{1,2})\.(\d{4})\s*г")
#: ЗЗД's history line opens with its correction: "Попр. ДВ. бр.2 от 5 Декември 1950г., обн. …"
#: … and ГВА's ЗГВ (caa.bg) with a dash: "Обн. - ДВ, бр. 94 от 01.12.1972 г.; изм. …"
_HIST_LINE_RE = re.compile(r"^(?:Обн\.|обн\.|Попр\.)\s*[,–-]?\s*ДВ")
#: Start of the transitional provisions of an amending act appended by the consolidator.
_FOREIGN_ZONE_RE = re.compile(r"разпоредби\s+(?:КЪМ|към)\s+\S", re.I)
_JUNK_RE = re.compile(r"^(?:PAGE|NUMPAGES)\s+\\\*|^\s*$")

#: First word(s) of a consolidator's annotation. "обн." is deliberately absent: "(обн.,
#: ДВ, бр. …)" inside a § that amends another act is part of the law's text.
_NOTE_HEAD = (
    r"(?:нов|нова|ново|нови|изм\.?|доп\.?|отм\.?|загл\.?|предиш\w*|"
    # КСО (МТСП): "(Частично обявена за противоконституционна от КС на РБ … - ДВ, …)",
    # "(Решение № 5 на КС на РБ от 29.06.2000 г. установява несъответствие …)"
    r"частично\s+обявен\w*|решение\s+№|"
    r"в\s+сила|обявен\w*|попр\.?|изключ\w*|възстановен\w*|отменен\w*|"
    r"текстът\s+на|ал\.\s*\d+\s+обявена|"
    # НК (mjs.bg): "(Зал. – ДВ, бр. 28 от 1982 г.)", "(Ал. 2 отм., предишна ал. 3, изм. –
    # ДВ, бр. 89 от 1986 г.)", "(Глава седма „…“ с чл. 251 – 268 отм. – ДВ, бр. 10 от 1993 г.)"
    r"зал\.?|ал\.\s*\d+[а-я]?\s+(?:отм|зал)\.|глава\s+\S+\s+„|"
    # КТ (mjs.bg): "(Ал. 1 отменена, предишна ал. 2 – изм., ДВ, …)", "(Ал. 2 – отм. – ДВ, …)",
    # "(т. 4 зал., предишна т. 5 – изм., …)", "(Раздел ІІ „Основни права …“ отм. – ДВ, …)"
    r"ал\.\s*\d+[а-я]?\s+(?:отменена|[–-]\s*отм\.)|т\.\s*\d+[а-я]?\s+(?:отм|зал)\.|"
    r"раздел\s+\S+\s+„)"
)
_NOTE_RE = re.compile(
    r"\s*\(\s*" + _NOTE_HEAD + r"(?:[^()]|\([^()]*\))*?(?:ДВ|РКС|Решение)(?:[^()]|\([^()]*\))*\)",
    re.I,
)
#: "ДВ, бр. 59 от 1998 г."; APIS drops "ДВ" after the first issue of a note ("(Изм. - ДВ,
#: бр. 59 от 1998 г., бр. 39 от 2011 г.)", "…, отм., бр. 109 от 2020 г.").
_ISSUE_RE = re.compile(r"(?:ДВ,?\s*)?бр\.\s*(\d+)\s+от\s+(\d{4})")
_IN_FORCE_RE = re.compile(r"в\s+сила\s+от\s+(\d{1,2})\.(\d{1,2})\.(\d{4})")
#: "заличен" ("Зал.") is how the 1982 amendments of НК strike a unit: repealed
_REPEAL_RE = re.compile(r"\b(?:отм|зал)\.", re.I)
_RESTORE_RE = re.compile(r"възстановен", re.I)
#: "обявен(а/о) за противоконституцион(ен/на/но)", with "в частта „…“" before or after
_VOID_RE = re.compile(
    r"(?P<part>в\s+частта\b[^()]*?)?обявен\w*\s+за\s+противоконституцион\w*"
    # "обявена за противоконституционна от КС на РБ, бр. 91 от 2010 г. в частта „…“" (ЗДСл
    # чл. 61, ал. 2, the МО's APIS text): the ruling named before "в частта"
    r"(?P<part2>(?:\s+(?:от|с)\s+[^()„“\"]{0,60}?)?\s+в\s+частта)?",
    re.I,
)
#: the words a ruling voids, quoted right after "в частта" ("в частта относно думите „…“")
_VOID_WORDS_RE = re.compile(r"в\s+частта\s+(?:относно\s+думите\s+)?[\"„“]([^\"„“”]+)[\"“”]")
_REENACT_RE = re.compile(r"\b(?:нов|нова|ново|изм\.|доп\.)", re.I)
#: A designator left alone once its note is cut ("3." of "3. (отм. - ДВ, …)").
_BARE_RE = re.compile(
    r"^(?:(?:Чл\.\s*\d+[а-я]?\.)?\s*\(\d+[а-я]?\)|\d+[а-я]?\.|[а-я]\)|§\s*\d+[а-я]?\.|"
    r"Чл\.\s*\d+[а-я]?\.)$"
)
#: Placeholder text of a repealed unit, so the structural parser still sees it; removed
#: again by the consolidation (a repealed unit has no text).
REPEALED_MARK = "⟨отм.⟩"
_LEAD_IN_FORCE_RE = re.compile(
    r"^((?:§\s*\d+[а-я]?\.|Чл\.\s*\d+[а-я]?\.)\s+)\(В сила от \d{1,2}\.\d{1,2}\.\d{4}\s*г\.\)\s+"
    r"(?=\(1\)\s)"
)
_HEAD_DOT_RE = re.compile(r"^((?:Част|Дял|Глава|Раздел)\s[^.]{1,60}?)\.(?=\s|$)")


@dataclass(frozen=True)
class SeedNote:
    """One consolidator's annotation, e.g. "(Отм. - ДВ, бр. 12 от 2009 г., в сила от …)"."""

    raw: str
    #: The unit's text is gone because of this note (last action is a repeal).
    repealed: bool = False
    #: (year, number) of the ДВ issue of the last action.
    issue: tuple[int, int] | None = None
    #: In-force date of the last action, if stated.
    in_force: str | None = None
    #: The last action is a Constitutional Court ruling that voids the whole unit
    #: ("обявена за противоконституционна с РКС № 7 от 2025 г. – ДВ, бр. 50 от 2025 г."),
    #: not words of it ("… в частта „…“ …"); its (year, number) is :attr:`issue`.
    voided: bool = False
    #: The last action is a ruling that voids words of the unit, quoted in the note ("обявена
    #: за противоконституционна в частта „часове“ с РКС № 17 от 2026 г."): those words (#105).
    voided_words: str | None = None


def read_note(raw: str) -> SeedNote:
    body = raw.strip()
    last_repeal = None
    for m in _REPEAL_RE.finditer(body):
        last_repeal = m
    tail = body
    repealed = False
    if last_repeal is not None:
        tail = body[last_repeal.start() :]
        repealed = not _RESTORE_RE.search(tail)
    issues = _ISSUE_RE.findall(tail)
    dates = _IN_FORCE_RE.findall(tail)
    issue = (int(issues[0][1]), int(issues[0][0])) if repealed and issues else None
    if not repealed and (all_issues := _ISSUE_RE.findall(body)):
        issue = (int(all_issues[-1][1]), int(all_issues[-1][0]))
    in_force = None
    if repealed and dates:
        d, mo, y = dates[0]
        in_force = f"{y}-{int(mo):02d}-{int(d):02d}"
    voided = False
    words = None
    if not repealed and (v := list(_VOID_RE.finditer(body))):
        after = body[v[-1].end() :]
        # nothing re-enacts it after the ruling ("…, нова – ДВ, бр. 32 от 2026 г.")
        # "доп. от ДВ, бр. 50 от 1995 г. е обявено за противоконституционно" (НК чл. 201):
        # what "е обявено" names is a change, not the unit
        whole = not (v[-1].group("part") or v[-1].group("part2"))
        whole = whole and not re.search(r"\bе\s+$", body[: v[-1].start()])
        # "Частично обявена за противоконституционна …" (КСО, МТСП): words of the unit
        whole = whole and not re.search(r"частично\s+$", body[: v[-1].start()], re.I)
        voided = whole and not _REENACT_RE.search(after)
        if voided and (ks := _ISSUE_RE.findall(after)):
            issue = (int(ks[0][1]), int(ks[0][0]))
        if not whole and not _REENACT_RE.search(after):
            q = _VOID_WORDS_RE.search(body[v[-1].start() :])
            words = q.group(1).strip() if q else None
    return SeedNote(raw=body, repealed=repealed, issue=issue, in_force=in_force, voided=voided,
                    voided_words=words)  # fmt: skip


def strip_notes(line: str) -> tuple[str, list[SeedNote]]:
    """Remove consolidator annotations from one line; return them parsed."""
    notes: list[SeedNote] = []

    def take(m: re.Match[str]) -> str:
        notes.append(read_note(m.group(0).strip()[1:-1]))
        return " "

    if line.count("(") > line.count(")"):
        # "8. (нова – ДВ, …; обявена за противоконституционна от КС на РБ, бр. 23 от 2019 г.,
        # в редакция след промените, осъществени с § 14 … от Закона за държавния бюджет …
        # (обн., ДВ, бр. 103 от 13.12.2018 г., в сила от 1.01.2019 г.) е упражнило …" (ЗДСл,
        # the МО's APIS text): the note never closes; it ends with the act it names
        line = re.sub(
            r"(\(\s*" + _NOTE_HEAD + r"[^()]*\([^()]*\))(?=\s)", r"\1)", line, count=1, flags=re.I
        )
    out = _NOTE_RE.sub(take, line)
    out = re.sub(r"\s{2,}", " ", out).strip()
    # "Глава седемнадесета „а“ . ОБЩИ" after a note was cut out of the heading
    out = re.sub(r"\s+([.,;:])", r"\1", out)
    if notes:
        # APIS closes a repealed unit's note with a full stop: "Чл. 65. (Отм. - ДВ, …)."
        out = re.sub(r"(?<=\.)\.$", "", out)
    return out, notes


@dataclass
class SeedDoc:
    """A seed text cut and cleaned for :func:`murtvi.parse.structure.parse_structure`."""

    #: Lines in ДВ shape, starting with a synthetic act-type line ("КОДЕКС").
    lines: list[str]
    #: Every ДВ issue in the seed's own history note, with its date, in order.
    history: list[DvIssue]
    #: Annotations per line index of :attr:`lines`.
    notes: dict[int, list[SeedNote]] = field(default_factory=dict)
    #: Lines dropped after the first "… разпоредби КЪМ …" heading.
    dropped: int = 0
    #: Annotations that looked like notes but mention no ДВ issue (for review).
    leftovers: list[str] = field(default_factory=list)

    def date_of(self, year: int, number: int) -> str | None:
        for d in self.history:
            if d.year == year and d.number == number:
                return d.date
        return None

    @property
    def last(self) -> DvIssue:
        return max(self.history, key=lambda d: d.date)


def indented_pdf_layout_text(text: str) -> str:
    """One provision per line from ``pdftotext -layout`` output of a consolidated text that
    Word printed to PDF with each paragraph's first line indented and no blank line between
    paragraphs (the ЗГВ of the Главна дирекция „Гражданска въздухоплавателна
    администрация“, caa.bg, 2026): a blank line before every indented line, and before the
    history line, makes the blocks :func:`word_pdf_layout_text` reads."""
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.replace("\f", "")
        if not line.strip():
            continue  # a blank line is a page's margin, not a paragraph's end
        if line.strip().startswith("[Бел.ред."):
            line = "     " + line.strip()  # the consolidator's remark: a block of its own
        # "… изм. - ДВ, бр. 88 от" / "2006 г.; …": a note's year set on an indented line
        cont = re.match(r"^\s*\d{4}\s*г\.", line)
        if not cont and (re.match(r"^\s{2,}\S", line) or _HIST_LINE_RE.match(line.strip())):
            out.append("")
        out.append(line)
    lines: list[str] = []
    for ln in word_pdf_layout_text("\n".join(out)).splitlines():
        if ln.startswith("[Бел.ред."):
            continue  # the consolidator's remark, not the law's text
        prev = lines[-1] if lines else ""
        bare = strip_notes(ln)[0].strip()
        heading = bool(re.match(r"^(?:Глава|Раздел)\s", prev)) or (
            bool(prev) and _upper(strip_notes(prev)[0]) and not re.match(r"^(?:Чл\.|§)", prev)
        )
        if prev and (
            prev.count("(") > prev.count(")")  # a heading's note set on two centred lines
            or (heading and re.match(r"^\((?:Нов|Предишно|Загл)", ln))
            or (heading and bare and _upper(bare) and not re.match(r"^(?:Глава|Раздел)\s", ln))
        ):
            lines[-1] = f"{prev} {ln}"
            continue
        lines.append(ln)
    return "\n".join(lines) + "\n"


def parse_history(line: str) -> list[DvIssue]:
    """Issues of a history line, in either form: lex.bg-style "ДВ. бр.105 от 29 Декември
    2005г." or APIS-style "бр. 54 от 11.07.1978 г." ("в сила от 1.07.1982 г." is not an
    issue). Each issue once, in the order of the line."""
    found: list[tuple[int, DvIssue]] = []
    for m in _HIST_ITEM_RE.finditer(line):
        n, d, mon, y = int(m.group(1)), int(m.group(2)), _MONTHS[m.group(3).lower()], m.group(4)
        found.append(
            (m.start(), DvIssue(year=int(y), number=n, date=dt.date(int(y), mon, d).isoformat()))
        )
    for m in _HIST_APIS_ITEM_RE.finditer(line):
        n, d, mon, y = (int(g) for g in m.groups())
        found.append((m.start(), DvIssue(year=y, number=n, date=dt.date(y, mon, d).isoformat())))
    out: list[DvIssue] = []
    for _, issue in sorted(found, key=lambda t: t[0]):
        if all((x.year, x.number) != (issue.year, issue.number) for x in out):
            out.append(issue)
    return out


# --------------------------------------------------------------------------- 1950 layout

#: ЗЗД (1950) heads its divisions "I. ОСНОВНИ ПРАВИЛА" / "1. ДОГОВОРИ" / "А) СКЛЮЧВАНЕ …"
_OLD_ROMAN_HEAD_RE = re.compile(r"^([IVXL]+)\.\s*(\S.*)$")
_OLD_ARABIC_HEAD_RE = re.compile(r"^(\d+)\.\s+(\S.*)$")
_OLD_LETTER_HEAD_RE = re.compile(r"^[А-Я]\)\s+\S")
_OLD_PART_RE = re.compile(r"^(?:ОБЩА|ОСОБЕНА)\s+ЧАСТ$|^ЧАСТ\s+\S+")
_OLD_ART_RE = re.compile(r"^Чл\.\s*\d+[а-я]?\.\s*")
#: Consolidator notes at the start of a paragraph, kept in place ("(Изм. - ДВ, …)")
_OLD_LEAD_NOTES_RE = re.compile(r"^(?:\((?!Ал\.)[^()]*?ДВ[^()]*\)\s*)*")
#: "(Ал. 2 изм. - ДВ, бр. 12 от 1993 г.)", "(Ал. 3 и 4 отм. - …)", "(Ал. 2, 3, 4, 5, зал. - …)"
_OLD_AL_NOTE_RE = re.compile(
    r"^\(Ал\.\s*((?:\d+[а-я]?(?:\s*,\s*|\s+и\s+)?)+?),?\s+"
    r"(изм|доп|отм|зал|нова|нов)\.?\s*((?:-|–)\s*ДВ[^()]*)\)\s*"
)
_OLD_ITEM_RE = re.compile(r"^(?:\d+[а-я]?\.|[а-я]\))\s")


def _upper(s: str) -> bool:
    letters = re.sub(r"[^А-Яа-яA-Za-z]", "", s)
    return bool(letters) and letters == letters.upper()


def old_layout(text: str) -> str:
    """A 1950 act's consolidated text in the shape of a modern ДВ text (ЗЗД, #12).

    ЗЗД does not number its алинеи: each paragraph of an article is one, and laws cite
    them by count ("чл. 19, ал. 3"); a point ("1. …", "а) …") belongs to the paragraph
    before it. Where an article has several paragraphs they get "(1)", "(2)", …, counted
    as the consolidator's notes count them ("(Ал. 2 отм. - ДВ, …)", which becomes "(2)
    (Отм. - ДВ, …)"); a note that disagrees with the count is an error. An article that
    already numbers its алинеи (one added by a modern law) is left alone.

    Headings: "ОБЩА ЧАСТ" / "ОСОБЕНА ЧАСТ" / "ЧАСТ ТРЕТА" are parts, "I. …" chapters,
    "1. …" sections of the chapter, in capitals; "А) …" stays a line before the article
    it heads. In the closing provisions, the 1950 amendments of other acts ("ИЗМЕНЕНИЯ НА
    ДРУГИ ЗАКОНИ", §§ 1 – 3: new articles of the Закон за гражданското съдопроизводство
    and the Закон за привилегиите и ипотеките, printed without quotes) are not provisions
    of this act and are left out; "ПРЕХОДНИ ПРАВИЛА" is the transitional zone (§§ 4 – 7).
    """
    out: list[str] = []
    art: list[str] = []
    skipping = False

    def flush() -> None:
        if art:
            out.extend(_number_alineas(art))
            art.clear()

    for line in text.splitlines():
        s = line.strip()
        bare = _NOTE_RE.sub(" ", s).strip()
        if s == "ИЗМЕНЕНИЯ НА ДРУГИ ЗАКОНИ":
            flush()
            skipping = True
            continue
        if s == "ПРЕХОДНИ ПРАВИЛА":
            flush()
            skipping = False
            out.append("Преходни разпоредби")
            continue
        if skipping:
            continue
        if _OLD_ART_RE.match(s):
            flush()
            art.append(s)
            continue
        if _upper(bare) and (
            _OLD_PART_RE.match(bare)
            or _OLD_ROMAN_HEAD_RE.match(bare)
            or _OLD_ARABIC_HEAD_RE.match(bare)
            or _OLD_LETTER_HEAD_RE.match(bare)
        ):
            flush()
            if m := _OLD_ROMAN_HEAD_RE.match(s):
                s = f"Глава {m.group(1)} {m.group(2)}"
            elif m := _OLD_ARABIC_HEAD_RE.match(s):
                s = f"Раздел {m.group(1)} {m.group(2)}"
            out.append(s)
            continue
        if art and not parse_zone(bare) and not _FOREIGN_ZONE_RE.search(s):
            art.append(s)
            continue
        flush()
        out.append(s)
    flush()
    return "\n".join(out) + "\n"


def _number_alineas(art: list[str]) -> list[str]:
    head = _OLD_ART_RE.match(art[0])
    assert head is not None
    first = art[0][head.end() :]
    lead = _OLD_LEAD_NOTES_RE.match(first)
    rest = first[lead.end() :] if lead else first
    numbered = re.compile(r"^\(\d+[а-я]?\)\s")
    if numbered.match(rest) or any(numbered.match(x) for x in art[1:]):
        return art  # numbered by a modern law
    paras: list[list[str]] = [[art[0]]]
    for x in art[1:]:
        if _OLD_ITEM_RE.match(x) or (_NOTE_RE.fullmatch(x) and not _OLD_AL_NOTE_RE.match(x)):
            paras[-1].append(x)
        elif (m := _OLD_AL_NOTE_RE.match(x)) and len(re.findall(r"\d+", m.group(1))) > 1:
            for _ in re.findall(r"\d+", m.group(1)):
                paras.append([x])  # one repealed алинея per number, same note
        else:
            paras.append([x])
    if len(paras) == 1 and not _OLD_AL_NOTE_RE.match(rest):
        return art
    out: list[str] = []
    for k, para in enumerate(paras, start=1):
        line = para[0]
        if k == 1:
            pre = art[0][: head.end() + (lead.end() if lead else 0)]
            body = line[len(pre) :]
        else:
            pre, body = "", line
        if m := _OLD_AL_NOTE_RE.match(body):
            nums = [int(n) for n in re.findall(r"\d+", m.group(1))]
            if k not in nums:
                names = ", ".join(map(str, nums))
                raise ValueError(f"seed: note names ал. {names}, but it is ал. {k}: {line[:80]!r}")
            verb = {"нов": "Нова", "нова": "Нова"}.get(m.group(2), m.group(2).capitalize() + ".")
            body = f"({verb} {m.group(3)}) " + body[m.end() :]
        out.append(f"{pre}({k}) {body}".rstrip())
        out.extend(para[1:])
    return out


#: "(Изм. - Изв., бр. 89 от 1953 г.)": the Известия на Президиума на Народното събрание,
#: as the Държавен вестник was named from 1950 to 1962; a note of its issue is a ДВ note
_IZV_NOTE_RE = re.compile(r"(\([^()]*?)\bИзв\.,(?=\s*бр\.)")
#: "(Ал 2. отм. - …)": the consolidator's slip for "(Ал. 2 отм. - …)"
_AL_SLIP_RE = re.compile(r"^\(Ал\s+(\d+[а-я]?)\.\s")
_TERMINAL_RE = re.compile(r"[.;:,!?\"“”)]$")


def layout_1949(text: str) -> str:
    """ЗЛС (1949) in the shape of a modern ДВ text: as the 1950 layout (:func:`old_layout`)
    reads ЗЗД, with what ЗЛС's text has and ЗЗД's has not.

    Its articles come numbered "Чл. N." from the converter (``apis_html_text(…,
    bare_articles=True)``); its алинеи have no numbers and get them as ЗЗД's. A note on an
    issue of the "Изв." (Известия, the ДВ's name 1950 – 1962) is a ДВ note; a note cut over
    two lines ("… отм. - ДВ, бр. 67 от" / "1999 г.)") is one. Headings: "I. ФИЗИЧЕСКИ ЛИЦА"
    is a chapter; a line with no closing punctuation before an article or another such
    line ("А. Брак", "Условия за встъпване в брак", "Сдружения") is a heading, left as a
    line before the article (two in a row, one line). "V. ИЗМЕНЕНИЕ НА ДРУГИ ЗАКОНИ" (§§ 1 –
    9: new articles of other 1949 acts, set out in quotes) is not this act's text and is
    left out, as ЗЗД's
    "ИЗМЕНЕНИЯ НА ДРУГИ ЗАКОНИ"; "Преходни разпоредби" after it (§ 1, of 1994) is the
    transitional zone. The 1949 chapter "IV. ПРЕХОДНИ РАЗПОРЕДБИ" holds articles and stays
    a chapter."""
    raw = [x.strip() for x in text.splitlines()]
    lines: list[str] = []
    for x in raw:
        if not x:
            continue
        if lines and lines[-1].count("(") > lines[-1].count(")"):
            lines[-1] += " " + x  # a note cut over two lines
            continue
        lines.append(x)
    lines = [_AL_SLIP_RE.sub(r"(Ал. \1 ", _IZV_NOTE_RE.sub(r"\1ДВ,", x)) for x in lines]
    out: list[str] = []
    art: list[str] = []
    skipping = False

    def flush() -> None:
        if art:
            out.extend(_number_alineas(art))
            art.clear()

    def is_heading(k: int) -> bool:
        x = _NOTE_RE.sub(" ", lines[k]).strip()
        if not x or _TERMINAL_RE.search(x) or len(x) > 80 or _OLD_ITEM_RE.match(x):
            return False
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        return bool(_OLD_ART_RE.match(nxt)) or (k + 1 < len(lines) and is_heading(k + 1))

    for k, s in enumerate(lines):
        bare = _NOTE_RE.sub(" ", s).strip()
        if (m := _OLD_ROMAN_HEAD_RE.match(bare)) and _upper(bare):
            flush()
            if re.match(r"ИЗМЕНЕНИ[ЕЯ]\s+НА\s+ДРУГИ\s+ЗАКОНИ$", m.group(2)):
                skipping = True
                continue
            skipping = False
            out.append(f"Глава {m.group(1)} {m.group(2)}")
            continue
        if parse_zone(bare) is not None and not _OLD_ART_RE.match(s):
            flush()
            skipping = False
            out.append(s)
            continue
        if skipping:
            continue
        if _OLD_ART_RE.match(s):
            flush()
            art.append(s)
            continue
        if is_heading(k):
            if not art and k and is_heading(k - 1) and out and out[-1] == lines[k - 1]:
                out[-1] += " " + s  # "ЮРИДИЧЕСКИ ЛИЦА С НЕСТОПАНСКА ЦЕЛ" / "Сдружения": one heading
                continue
            flush()
            out.append(s)
            continue
        if art:
            art.append(s)
            continue
        out.append(s)
    flush()
    return "\n".join(out) + "\n"


def read_seed(text: str, *, type_word: str, layout: str | None = None) -> SeedDoc:
    """Clean a seed's plain text (one paragraph per line)."""
    lines: list[str] = [type_word]
    history: list[DvIssue] = []
    notes: dict[int, list[SeedNote]] = {}
    leftovers: list[str] = []
    started = False
    if layout == "1950":
        text = old_layout(text)
    elif layout == "1949":
        text = layout_1949(text)
    elif layout is not None:
        raise ValueError(f"seed: unknown layout {layout!r}")
    raw_lines = text.splitlines()
    dropped = 0
    for k, raw in enumerate(raw_lines):
        # The consolidator typed a spaced hyphen where ДВ prints an en dash ("държавите –
        # членки", "т. 1 – 3"); amending acts quote the ДВ form.
        line = re.sub(r"(?<=\S) - (?=\S)", " – ", normalize_text(raw))
        if _JUNK_RE.match(line):
            continue
        if not started:
            if _HIST_LINE_RE.match(line):
                # in date order: ЗЗД's line opens with its correction ("Попр. ДВ. бр.2 от 5
                # Декември 1950г., обн. ДВ. бр.275 от 22 Ноември 1950г."); the first is the
                # promulgation
                history = sorted(parse_history(line), key=lambda d: d.date)
                started = True
            continue
        foreign = _FOREIGN_ZONE_RE.search(line) and len(line) < 400
        if not foreign and re.match(r"^КЪМ\s", line) and parse_zone(lines[-1]) is not None:
            lines.pop()  # "Преходни и заключителни разпоредби" + line break + "КЪМ …"
            foreign = True
        if foreign:
            dropped = sum(1 for x in raw_lines[k:] if x.strip())
            break
        # "§ 17. (В сила от 02.01.2001 г.) (1) …" (ЗУТ, ПР): an in-force note without an issue
        # before ал. 1 would hide the алинея from the structural parser
        line = _LEAD_IN_FORCE_RE.sub(r"\1", line)
        clean, ns = strip_notes(line)
        if not clean and not ns:
            continue
        if re.search(r"\((?:[^()]*?)ДВ,?\s*бр\.[^()]*\)", clean) and not re.search(
            r"\(\s*(?:обн|ДВ)", clean
        ):
            leftovers.append(clean[:160])
        if not clean:
            # a note on a line of its own belongs to the previous unit
            if len(lines) > 1:
                notes.setdefault(len(lines) - 1, []).extend(ns)
            continue
        # "Раздел I." / "Глава шестнадесета „а“. ОБМЕН …" → ДВ shape, no dot after the number
        clean = _HEAD_DOT_RE.sub(r"\1 ", clean).strip()
        if ns:
            notes[len(lines)] = ns
            # "(2) (Отм. - ДВ, бр. 12 от 2007 г.)." / "3. (отм. - …);": the stop after the note
            # is no text of a repealed unit (Конституция чл. 132, ТЗ чл. 70, ал. 1, т. 3)
            bare = re.sub(r"(?<=[).])\s*[.;,]$", "", clean)
            if any(n.repealed for n in ns) and _BARE_RE.match(bare):
                clean = f"{bare} {REPEALED_MARK}"
        lines.append(clean)
    if not history:
        raise ValueError("seed: no 'Обн. ДВ. бр. …' history line found")
    return SeedDoc(lines=lines, history=history, notes=notes, dropped=dropped, leftovers=leftovers)


#: A line that starts a provision, heading or history entry in a consolidated text.
_PROVISION_START_RE = re.compile(
    r"^(?:Чл\.\s*\d|\(\d+[а-я]?\)\s|\d+[а-я]?\.\s|[а-я]{1,2}\)\s|§\s*\d|Глава\s|Раздел\s|"
    r"Приложение\s|Преходни\s|Заключителни\s|Допълнителн|В сила от|Обн\.)"
)


def unwrap_pdf_text(text: str) -> str:
    """One provision per line from ``pdftotext`` output of a consolidated text (the
    АОП's ППЗОП PDF): a line that does not start a provision continues the one before."""
    out: list[str] = []
    for raw in text.replace("\f", "\n").splitlines():
        line = raw.strip()
        if not line:
            continue
        if not out or _PROVISION_START_RE.match(line):
            out.append(line)
        else:
            out[-1] += " " + line
    return "\n".join(out) + "\n"


#: Page furniture of an APIS printout ("стр. 3 от 38").
_APIS_PAGE_RE = re.compile(r"^стр\.\s*\d+\s+от\s+\d+$")
#: An editor's note of the publisher, not law: "(*) Бел. ред. - …", "(*) (Бел. ред. - …".
_APIS_EDITOR_RE = re.compile(r"^\(\*\)\s*\(?\s*Бел\.\s*ред\.")
#: The footnote marker "(*)" that points to such a note.
_APIS_STAR_RE = re.compile(r"\s*\(\*\)")
#: "Глава пета", "Раздел VII", optionally followed by notes only.
_APIS_HEADING_RE = re.compile(r"^(?:Част|Дял|Глава|Раздел)\s+\S+(?:\s+„[^“]*“|\s+\"[^\"]*\")?$")
#: A heading or zone title printed in capitals ("ОСОБЕНИ РАЗПОРЕДБИ").
_APIS_CAPS_RE = re.compile(r"^[А-ЯЁЪЮЯ][А-ЯЁЪЮЯ\s,.\-–\"„“]*[А-ЯЁЪЮЯ\"“]$")
#: A zone title in capitals followed by lower case ("ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ към
#: Закона за …"), or the closing formula of the 1969 act.
_APIS_START_RE = re.compile(
    r"^(?:(?:ПРЕХОДНИ|ЗАКЛЮЧИТЕЛНИ|ДОПЪЛНИТЕЛН[А-Я]*)\s|Изпълнението\s+на\s+настоящия\s+закон)"
)
#: A line that is a consolidator's note and nothing else ("(Нова - ДВ, бр. 79 от 2005 г.)").
_APIS_NOTE_LINE_RE = re.compile(r"^\([^()]*ДВ[^()]*\)$")


def unwrap_apis_pdf_text(text: str) -> str:
    """One provision per line from ``pdftotext`` output of an APIS consolidated text
    printed to PDF (the ЗАНН copy on rta.government.bg).

    Unlike the АОП's layout (:func:`unwrap_pdf_text`), APIS prints a heading's
    designator, its notes and its title on separate lines ("Глава пета" / "(Нова - ДВ,
    бр. 79 от 2005 г.)" / "ОСОБЕНИ РАЗПОРЕДБИ"), zone titles in capitals, page numbers
    "стр. N от M", and its own editor's notes "(*) Бел. ред. - …" with "(*)" markers in
    the text. Page numbers and editor's notes are dropped (they are not law); the title
    of a heading gets a line of its own so that :func:`read_seed` and the structural
    parser see the ДВ shape."""
    out: list[str] = []
    in_editor_note = False
    prev_heading = False  # the last line is a bare designator ("Глава пета" + notes)
    prev_caps = False  # the last line is a title in capitals
    for raw in text.replace("\f", "\n").splitlines():
        line = raw.strip()
        if not line or _APIS_PAGE_RE.match(line):
            continue
        if _APIS_EDITOR_RE.match(line):
            in_editor_note = True
            continue
        starts = (
            bool(_PROVISION_START_RE.match(line) or _APIS_START_RE.match(line))
            or parse_zone(line) is not None
        )
        if in_editor_note:
            if not starts:
                continue
            in_editor_note = False
        line = _APIS_STAR_RE.sub("", line).strip()
        caps = bool(_APIS_CAPS_RE.match(line)) and len(line) > 3
        if not out or _APIS_HEADING_RE.match(line):
            out.append(line)
        elif prev_heading and _APIS_NOTE_LINE_RE.match(line):
            out[-1] += " " + line  # the heading's own note
        elif caps and not prev_caps:
            out.append(line)  # the title of a heading, or a zone
        elif prev_heading:
            out.append(line)  # a title in lower case ("Общи положения")
        elif starts and not (caps and prev_caps):
            out.append(line)
        else:
            out[-1] += " " + line
        prev_heading = bool(_APIS_HEADING_RE.match(line)) or (
            prev_heading and bool(_APIS_NOTE_LINE_RE.match(line))
        )
        prev_caps = caps or (prev_caps and not starts and not prev_heading)
    return "\n".join(out) + "\n"


#: One ``<line>`` of ``pdftotext -bbox-layout`` output, with its box and its words.
_BBOX_LINE_RE = re.compile(
    r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', re.S
)
_BBOX_WORD_RE = re.compile(r"<word [^>]*>([^<]*)</word>")
_BBOX_BOX_RE = re.compile(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"')
#: Page furniture of an APIS print ("Информационна система АПИС", its URL, "стр. 3 от 247").
_APIS_FURNITURE_RE = re.compile(
    r"^(?:Информационна система АПИС|https?://web\.apis\.bg/?|стр\.\s*\d+\s+от\s+\d+|"
    # a Ciela print (МРРБ's ЗУТ): 'Източник: Правно-информационни системи "Сиела"', the date
    r"Източник:\s*Правно-информационни системи\s*[\"„]?Сиела[\"“]?|\d{2}\.\d{2}\.\d{4}\s*г\.|"
    # the rule Ciela draws before the closing formula ("Законът е приет …")
    r"-{5,})$"
)
#: An editor's note of the publisher: "(**) (Бел. ред. - …", "(*) Бел. ред. - …".
_APIS_EDITOR_ANY_RE = re.compile(r"^\(\*+\)\s*\(?\s*Бел\.\s*ред\.")
#: The designator of a heading set in the large type: "Глава петнадесета "а"", "ДЯЛ ВТОРИ".
_BBOX_HEAD_RE = re.compile(r"^(?:Част|ЧАСТ|Дял|ДЯЛ|Глава|Раздел|Подраздел)\s+\S")
#: The start of a provision on an unindented line: "(2) ", "3. ", "б) ", "§ 4.".
_BBOX_START_RE = re.compile(r"^(?:\(\d+[а-я]?\)\s|\d+[а-я]?\.\s|[а-я]{1,2}\)\s|§\s*\d|Чл\.\s*\d)")
#: A line that ends with one of these words does not end its provision: "… по чл." / "2. …".
_BBOX_OPEN_END_RE = re.compile(r"(?:\b(?:ал|чл|т|б|бр|п|изр)\.|№|§|,|\))$")


def apis_pdf_bbox_text(xhtml: str) -> str:
    """One provision per line from ``pdftotext -bbox-layout`` output of an APIS text that
    Word printed to PDF (the Търговски закон of the Министерство на икономиката и
    индустрията).

    Plain ``pdftotext`` loses paragraph breaks: an article heading or a new алинея reads as
    the continuation of the line before it (the МТСП print of КТ, #17). The boxes keep the
    layout, which this reads:

    * headings of parts, chapters and sections are set in a larger type (with their notes
      and titles); each heading becomes one line, "Глава втора ТЪРГОВСКИ РЕГИСТЪР";
    * an article, a § and an article heading start with a first-line indent;
    * an алинея, a point or a letter starts flush left after a line that ends short of the
      right margin (the last line of a justified paragraph), or after a full line that ends
      a sentence; a line ending in "… по чл." or a comma continues;
    * a flush-left line after a short one that starts no provision is an article heading,
      or a note of the heading before it ("(Загл. изм. - ДВ, …)").

    Page furniture and the publisher's editor's notes are dropped."""
    rows: list[tuple[float, float, float, str]] = []  # x0, x1, height, text
    page_at = -1  # where the next page starts in the input
    page_y: list[tuple[float, int]] = []
    struck = False
    for m in _BBOX_LINE_RE.finditer(xhtml):
        x0, y0, x1, y1 = (float(m.group(k)) for k in range(1, 5))
        text, last_x1 = "", None
        for w in _BBOX_WORD_RE.finditer(m.group(5)):
            wx0, wy0, wx1, wy1 = (float(v) for v in _BBOX_BOX_RE.findall(w.group(0))[-1])
            word = _html.unescape(w.group(1))
            if not word:
                continue
            if wy1 - wy0 < (y1 - y0) * 0.7 and word.isdigit():
                # "Чл. 260и" + a raised "1" → "Чл. 260и¹" (as the parser reads ДВ's <sup>)
                word = word.translate(_SUPERSCRIPT)
            # a word that touches the one before it is the same word in another font
            touching = last_x1 is not None and wx0 - last_x1 < 0.5
            text += word if touching or not text else " " + word
            last_x1 = wx1
        if not text or _APIS_FURNITURE_RE.match(text):
            continue
        if re.fullmatch(r"—{3,}", text):
            # a strike-through rule: the words between two rules are what a ruling voided
            # ("3. (обявена за противоконституционна …)" / "докторантите …;", КСО чл. 4,
            # ал. 3, МТСП); they belong to the line before the first rule
            struck = not struck
            continue
        if struck and rows:
            r0 = rows[-1]
            rows[-1] = (r0[0], r0[1], r0[2], r0[3] + " " + text)
            continue
        if m.start() > page_at:
            page_at = xhtml.find("<page ", m.start())
            page_at = len(xhtml) if page_at < 0 else page_at
            page_y = []  # (y0, index into rows) of this page's rows
        same = [k for y, k in page_y[-6:] if abs(y0 - y) < 1.0 and x0 > rows[k][1]]
        if same:
            # one printed line that pdftotext split at wide justification gaps, its pieces
            # sometimes read after the next line ("6. други обективни причини," /
            # "пенсионноосигурителното дружество." / "писмено обосновани …", КСО чл. 251а)
            k = same[-1]
            r0 = rows[k]
            rows[k] = (r0[0], x1, r0[2], r0[3] + " " + text)
            continue
        page_y.append((y0, len(rows)))
        rows.append((x0, x1, y1 - y0, text))
    if not rows:
        raise ValueError("seed: no lines in the -bbox-layout output")
    body_h = max({round(h) for *_, h, _ in rows}, key=lambda h: sum(round(r[2]) == h for r in rows))
    right = max(x1 for _, x1, h, _ in rows if round(h) == body_h)
    body = [r for r in rows if round(r[2]) == body_h]
    left = min(x0 for x0, *_ in body)
    indent = left + 20  # a line that starts further right is indented (or centred)
    # Ciela's print indents every provision; APIS's indents articles only
    starts = [r for r in body if _BBOX_START_RE.match(cyrillic_start(r[3]))]
    indent_all = sum(r[0] < indent for r in starts) < 0.02 * max(1, len(starts))
    # APIS's Word print sets points flush left; МТСП's print indents them
    points = [r for r in starts if re.match(r"\d+[а-я]?\.\s", r[3])]
    points_flush = sum(r[0] < indent for r in points) > 0.5 * max(1, len(points))
    out: list[str] = []
    kinds: list[str] = []  # per out line: "big", "head" (designator only so far), "body"
    prev: tuple[float, float, float, str] | None = None
    in_editor = False
    for row in rows:
        x0, x1, h, text = row
        big = h > body_h * 1.04
        if _APIS_EDITOR_ANY_RE.match(text):
            in_editor = True
            continue
        text = _APIS_STAR_RE.sub("", text).strip()
        if not text:
            continue
        if in_editor:
            if not (big or x0 > indent or _BBOX_START_RE.match(cyrillic_start(text))):
                continue
            in_editor = False
            prev = None
        open_paren = bool(out) and out[-1].count("(") > out[-1].count(")")
        if big:
            if out and kinds[-1] == "big" and prev is not None and not _BBOX_HEAD_RE.match(text):
                out[-1] += " " + text  # its notes and title, a title on two lines
            else:
                out.append(text)
                kinds.append("big")
        elif prev is None or x0 > indent:
            if points_flush and re.match(r"^\d+[а-я]?\.\s", text) and _in_zone(out):
                # "10. (Предишен § 5 - …)": a point is never indented; the § sign is missing
                text = "§ " + text
            heading_wrap = (
                kinds[-1:] == ["body"]
                and not _BBOX_START_RE.match(cyrillic_start(out[-1]))
                and not _BBOX_START_RE.match(cyrillic_start(text))
                and not out[-1].endswith((".", ";", ":", ")"))
                and not text.startswith("(")
                and len(out[-1]) < 200
                and not _in_zone(out[-1:])
                and parse_zone(text) is None
                and not _BBOX_HEAD_RE.match(out[-1])
                and not points_flush
                and not indent_all
            )
            if out and (open_paren or heading_wrap):
                # "Обезщетение при трудоустрояване … напреднал" / "етап на лечение ин-витро"
                # (КСО, МТСП): an article heading on two indented lines
                out[-1] += " " + text
            else:
                out.append(text)
                kinds.append("body")
        else:
            px1, ptext = prev[1], out[-1]
            full = px1 >= right - 10
            start = bool(_BBOX_START_RE.match(cyrillic_start(text)))
            if kinds[-1] == "big" or open_paren:
                joins = open_paren or text.startswith("(")
            elif indent_all or (not points_flush and not start and not big):
                # МТСП's print sets article headings and provisions indented, so a flush line
                # that starts no provision continues the one before, even on its pages set
                # ragged right ("… по реда на" / "глава осма.", КСО ПЗР § 4, ал. 9)
                joins = True
            elif re.match(r"^към\s", text) and parse_zone(ptext) is not None:
                joins = True  # "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ" / "към Закона за …"
            elif start:
                joins = full and (
                    bool(_BBOX_OPEN_END_RE.search(ptext)) or not ptext.endswith((".", ":", ";"))
                )
            elif full:
                joins = True
            else:
                # a heading after a short line, or the heading's own note
                joins = bool(re.match(r"\(\s*" + _NOTE_HEAD, text, re.I))
            if joins:
                # "по-" / "късно": a hyphen at the end of a line is a word's own ("по-късно")
                out[-1] += ("" if re.search(r"\w-$", out[-1]) else " ") + text
            else:
                out.append(text)
                kinds.append("body")
        prev = row
    return "\n".join(out) + "\n"


def _in_zone(out: list[str]) -> bool:
    """A § zone (ДР, ПЗР) has started among the lines so far."""
    return any(parse_zone(_NOTE_RE.sub("", x).strip()) is not None for x in reversed(out[-400:]))


def cyrillic_start(text: str) -> str:
    """The line with a Latin letter designator read as Cyrillic ("e) " → "е) ")."""
    if len(text) > 1 and text[1] == ")" and text[0] in "aceopxy":
        return text[0].translate(str.maketrans("aceopxy", "асеорху")) + text[1:]
    return text


#: Blocks of an APIS HTML export that carry text, by class; the rest is page furniture
#: (the "Редакции" / "Препратки" buttons).
_APIS_HTML_HEADS = frozenset({
    "TitleDocument", "PreHistory", "HistoryOfDocument", "Heading", "Section",
    "TransitionalFinalEdicts", "FinalEdicts", "AdditionalEdicts",
})  # fmt: skip
_APIS_HTML_UNITS = frozenset({"Article", "FinalEdictsArticle"})
_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

#: A heading designator on a block of its own, with its notes: "Раздел VIIa", "Глава
#: втора (Изм. - ДВ, бр. 95 от 2003 г.)".
_LAYOUT_HEAD_RE = re.compile(r"^(?:Част|ЧАСТ|Дял|ДЯЛ|Глава|Раздел)\s+\S+(?:\s+\([^()]*\))*$")
#: The publisher's own lines, not law: "Двуезична версия на документа: BG-EN", "Анотирана
#: съдебна практика (8)".
_LAYOUT_JUNK_RE = re.compile(
    r"^(?:Двуезична версия на документа\b|Анотирана съдебна практика(?: \(\d+\))?$)"
)
#: A block that is a consolidator's note and nothing else ("(Загл. изм. - ДВ, бр. 24 …)").
_LAYOUT_NOTE_RE = re.compile(r"^\([^()]*ДВ[^()]*\)$")


def word_pdf_layout_text(text: str) -> str:
    """One provision per line from ``pdftotext -layout`` output of a consolidated text that
    Word printed to PDF with a blank line between paragraphs (the ЗДСл of the Министерство
    на отбраната, mod.bg, 2021).

    Each paragraph is one block between blank lines (a page break continues it). Word does
    not hyphenate: a line that ends in a letter and "-" ends with a compound's own hyphen
    ("най-" + "ниската"), which plain ``pdftotext`` would drop; ``-layout`` keeps it. A
    heading's designator and its title, set as two blocks, become one line ("Глава първа
    ОБЩИ ПОЛОЖЕНИЯ"), and so do a zone title and the act it belongs to ("ПРЕХОДНИ И
    ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ" + "към Закона за …"), as in the other seeds."""
    blocks: list[str] = []
    cur: list[str] = []

    def flush() -> None:
        if cur:
            joined = cur[0]
            for nxt in cur[1:]:
                joined += nxt if re.search(r"[А-Яа-я]-$", joined) else " " + nxt
            blocks.append(joined)
            cur.clear()

    for raw in [*text.splitlines(), ""]:
        page = raw.startswith("\f")
        line = re.sub(r"\s+", " ", raw.replace("\f", "")).strip()
        if page and cur and line:
            # a page break with no blank line before it: the paragraph runs on unless the
            # new page starts a provision or a heading, or the page ended on a short line
            # that closes a sentence ("Предмет" / "Чл. 1. …"; "… служител." / "Чл. 5. …")
            starts = bool(_BBOX_START_RE.match(line) or _LAYOUT_HEAD_RE.match(line))
            closed = bool(re.search(r"[.;:]$", cur[-1])) and len(cur[-1]) < 90
            if starts or closed:
                flush()
        if line:
            cur.append(line)
            continue
        flush()
    out: list[str] = []
    # after a heading's designator: 1 = its notes or title may follow, 2 = only its notes
    heading = 0
    for b in blocks:
        if _LAYOUT_JUNK_RE.match(b):
            continue
        if out and not heading and re.match(r"^[а-я]", b) and not re.match(r"^[а-я]{1,2}\)\s", b):
            # no provision starts in lower case but a letter ("а) "): the block runs on from
            # the one before, across a page break that left a blank line ("… на основната" /
            # "заплата, …") or after its unit's notes
            out[-1] += " " + b
            continue
        if out and not heading and not (_BBOX_START_RE.match(b) or _LAYOUT_HEAD_RE.match(b)):
            clean, ns = strip_notes(out[-1])
            # not a repealed unit's notes ("Чл. 26. (Отм. - …)." / "Задължение за …", the
            # next article's heading)
            if (ns and _BARE_RE.match(clean.strip()) and not ns[-1].repealed
                    and not out[-1].endswith(").")):  # fmt: skip
                # "(2) (Нова - …; обявена за противоконституционна …)" / "При прекратяване …":
                # a long note set apart from its unit's text
                out[-1] += " " + b
                continue
        if heading and (_LAYOUT_NOTE_RE.match(b) or heading == 1):
            # "Глава десета" / "(Изм. и доп. - …)" / "КОНТРОЛ" / "(Загл. изм. - …)"
            if not _LAYOUT_NOTE_RE.match(b):
                heading = 2
            out[-1] += " " + b
            continue
        if out and re.match(r"^към\s", b) and parse_zone(out[-1]) is not None:
            out[-1] += " " + b
            heading = 0
            continue
        heading = 1 if _LAYOUT_HEAD_RE.match(b) else 0
        # "Раздел VIIa" with a Latin "a": ДВ writes the Cyrillic letter
        out.append(re.sub(r"\b([IVXL]+)a\b", "\\1а", b) if heading else b)
    return "\n".join(out) + "\n"


def apis_html_text(raw: bytes, *, bare_articles: bool = False) -> str:
    """One provision per line from an APIS HTML export (the consolidated texts the
    Ministry of Justice serves at mjs.bg/home/normdoc/…).

    A heading block prints its designator and title as lines of one paragraph ("Глава
    първа." / "ЗАДАЧА И ПРЕДЕЛИ …"); they are joined with a space, as in the APIS .doc
    exports ("Глава първа. ПРЕДМЕТ И ОСНОВНИ ПРИНЦИПИ", НАП's ДОПК). Each paragraph of an
    article is a <div> of its own and becomes a line.

    ``bare_articles``: the export numbers articles without "Чл." ("1. Всяко лице …", ЗЛС
    of 1949, whose own text so numbers them and is cited "чл. 18"): the first paragraph of
    an article block that opens on a number gets "Чл. " before it; nothing else does."""
    # the server sends UTF-8 (Content-Type); the page itself may not say so
    body = lhtml.document_fromstring(raw.decode("utf-8")).find("body")
    if body is None:
        raise ValueError("seed: no <body> in the HTML export")
    for br in body.iter("br"):
        br.tail = " " + (br.tail or "")
    for sup in body.iter("sup", "SUP"):
        # "Чл. 278б<SUP>1</SUP>." → "Чл. 278б¹." (as the parser reads ДВ's superscripts)
        sup.text = (sup.text or "").translate(_SUPERSCRIPT)
    out: list[str] = []

    def text(el: object) -> str:
        return " ".join("".join(el.itertext()).split())  # type: ignore[attr-defined]

    for el in body:
        cls = el.get("class") or ""
        if cls in _APIS_HTML_HEADS:
            if line := text(el):
                out.append(line)
        elif cls in _APIS_HTML_UNITS:
            divs = [d for d in el if d.tag == "div"]
            first = True
            for d in divs or [el]:
                if line := text(d):
                    if first and bare_articles and cls == "Article" and _BARE_ART_RE.match(line):
                        line = "Чл. " + line
                    first = False
                    out.append(line)
    return "\n".join(out) + "\n"


_BARE_ART_RE = re.compile(r"^\d+[а-я]?\.\s")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parliament_nav_text(raw: bytes) -> str:
    """One provision per line from the National Assembly's own consolidated text
    (parliament.bg, ``GET /api/v1/nav/bg/const``: JSON whose ``C_ArL_body`` is HTML).

    The history note opens the body in parentheses; it is printed without them, as the
    other seeds' "Обн. ДВ …" line. A centred bold heading prints its designator and title
    as two lines of one paragraph ("Глава първа" / "ОСНОВНИ НАЧАЛА"): they are joined
    with ". ", as in the APIS exports. An article's number is bold and its first
    paragraph follows on the same line. The transitional provisions of the amending laws
    that the consolidator appends after the act ("ЗАКОН ЗА ИЗМЕНЕНИЕ И ДОПЪЛНЕНИЕ НА
    КОНСТИТУЦИЯТА …", "(ДВ, бр. 100 от 2015 г.)", "……") are not the act's text: the
    lines stop there."""
    doc = json.loads(raw.decode("utf-8"))
    body = doc["C_ArL_body"]
    title = normalize_text(doc.get("C_ArL_title") or "")  # "Конституция на Република България"
    out: list[str] = []
    for p in lhtml.fragment_fromstring(body, create_parent="div").iter("p"):
        parts = [normalize_text(x) for x in _br_lines(p)]
        parts = [x for x in parts if x and not re.fullmatch(r"[-–.…_\s]+", x)]  # rules
        if not parts:
            continue
        bold = "".join(b.text_content() for b in p.iter("strong", "b")).strip()
        if re.match(r"^ЗАКОН\s+ЗА\s+ИЗМЕНЕНИЕ", parts[0]):
            break
        if (
            bold
            and re.sub(r"\s", "", bold) == re.sub(r"\s", "", "".join(parts))
            and re.match(r"^(?:Глава|Раздел)\s", parts[0])
        ):
            out.append(". ".join(parts))
            continue
        if not out and parts[0].startswith("(") and parts[0].endswith(")"):
            # "(Обн., ДВ, бр. 56 …)", then the rest of the title after its type word
            out += [parts[0][1:-1], *title.split(" ", 1)[1:]]
            continue
        if parts == [title.split(" ")[0].upper()]:
            continue  # the type word on a line of its own ("КОНСТИТУЦИЯ"), given above
        out += parts
    return "\n".join(out) + "\n"


def _br_lines(p: Any) -> list[str]:
    """The text of a paragraph, split at its ``<br>``s."""
    src = lhtml.tostring(p, encoding="unicode")
    src = re.sub(r"<br\s*/?>", "\n", src)
    return _html.unescape(re.sub(r"<[^>]+>", "", src)).split("\n")


__all__ = [
    "REPEALED_MARK",
    "SeedDoc",
    "SeedNote",
    "apis_html_text",
    "apis_pdf_bbox_text",
    "cyrillic_start",
    "indented_pdf_layout_text",
    "old_layout",
    "parliament_nav_text",
    "parse_history",
    "read_note",
    "read_seed",
    "strip_notes",
    "unwrap_apis_pdf_text",
    "unwrap_pdf_text",
    "word_pdf_layout_text",
]
