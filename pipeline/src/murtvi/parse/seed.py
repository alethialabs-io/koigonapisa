# SPDX-FileCopyrightText: 2026 Alethia Labs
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
import re
from dataclasses import dataclass, field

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
_HIST_LINE_RE = re.compile(r"^(?:Обн\.|обн\.)\s*ДВ")
#: Start of the transitional provisions of an amending act appended by the consolidator.
_FOREIGN_ZONE_RE = re.compile(r"разпоредби\s+(?:КЪМ|към)\s+\S", re.I)
_JUNK_RE = re.compile(r"^(?:PAGE|NUMPAGES)\s+\\\*|^\s*$")

#: First word(s) of a consolidator's annotation. "обн." is deliberately absent: "(обн.,
#: ДВ, бр. …)" inside a § that amends another act is part of the law's text.
_NOTE_HEAD = (
    r"(?:нов|нова|ново|нови|изм\.?|доп\.?|отм\.?|загл\.|предиш\w*|"
    r"в\s+сила|обявен\w*|попр\.?|изключ\w*|възстановен\w*|отменен\w*|"
    r"текстът\s+на|ал\.\s*\d+\s+обявена)"
)
_NOTE_RE = re.compile(
    r"\s*\(\s*" + _NOTE_HEAD + r"(?:[^()]|\([^()]*\))*?(?:ДВ|РКС|Решение)(?:[^()]|\([^()]*\))*\)",
    re.I,
)
_ISSUE_RE = re.compile(r"ДВ,?\s*бр\.\s*(\d+)\s+от\s+(\d{4})")
_IN_FORCE_RE = re.compile(r"в\s+сила\s+от\s+(\d{1,2})\.(\d{1,2})\.(\d{4})")
_REPEAL_RE = re.compile(r"\bотм\.", re.I)
_RESTORE_RE = re.compile(r"възстановен", re.I)
#: A designator left alone once its note is cut ("3." of "3. (отм. - ДВ, …)").
_BARE_RE = re.compile(
    r"^(?:(?:Чл\.\s*\d+[а-я]?\.)?\s*\(\d+[а-я]?\)|\d+[а-я]?\.|[а-я]\)|§\s*\d+[а-я]?\.|"
    r"Чл\.\s*\d+[а-я]?\.)$"
)
#: Placeholder text of a repealed unit, so the structural parser still sees it; removed
#: again by the consolidation (a repealed unit has no text).
REPEALED_MARK = "⟨отм.⟩"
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
    return SeedNote(raw=body, repealed=repealed, issue=issue, in_force=in_force)


def strip_notes(line: str) -> tuple[str, list[SeedNote]]:
    """Remove consolidator annotations from one line; return them parsed."""
    notes: list[SeedNote] = []

    def take(m: re.Match[str]) -> str:
        notes.append(read_note(m.group(0).strip()[1:-1]))
        return " "

    out = _NOTE_RE.sub(take, line)
    out = re.sub(r"\s{2,}", " ", out).strip()
    # "Глава седемнадесета „а“ . ОБЩИ" after a note was cut out of the heading
    out = re.sub(r"\s+([.,;:])", r"\1", out)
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


def parse_history(line: str) -> list[DvIssue]:
    out = []
    for m in _HIST_ITEM_RE.finditer(line):
        n, d, mon, y = int(m.group(1)), int(m.group(2)), _MONTHS[m.group(3).lower()], m.group(4)
        out.append(DvIssue(year=int(y), number=n, date=dt.date(int(y), mon, d).isoformat()))
    return out


def read_seed(text: str, *, type_word: str) -> SeedDoc:
    """Clean a seed's plain text (one paragraph per line)."""
    lines: list[str] = [type_word]
    history: list[DvIssue] = []
    notes: dict[int, list[SeedNote]] = {}
    leftovers: list[str] = []
    started = False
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
                history = parse_history(line)
                started = True
            continue
        foreign = _FOREIGN_ZONE_RE.search(line) and len(line) < 400
        if not foreign and re.match(r"^КЪМ\s", line) and parse_zone(lines[-1]) is not None:
            lines.pop()  # "Преходни и заключителни разпоредби" + line break + "КЪМ …"
            foreign = True
        if foreign:
            dropped = sum(1 for x in raw_lines[k:] if x.strip())
            break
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
            if any(n.repealed for n in ns) and _BARE_RE.match(clean):
                clean = f"{clean} {REPEALED_MARK}"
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


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


__all__ = [
    "REPEALED_MARK",
    "SeedDoc",
    "SeedNote",
    "parse_history",
    "read_note",
    "read_seed",
    "strip_notes",
    "unwrap_pdf_text",
]
