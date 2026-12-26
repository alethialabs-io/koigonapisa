# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Laws in force promulgated before ДВ was published as HTML (2003), cut from the issue PDFs.

The curated ЗАНН (#138) and ЗБН (#141) were cut by hand with ``murtvi parse dv-pdf``. This
does the same without a person, for every law of the census whose base issue is older
than the HTML materials (issue #137, phase 3):

1. **The issue.** ДВ's own issue list (:mod:`murtvi.bulk.issues`) gives the issue's contents
   page (``materiali.faces?idObj=``); for an issue before 2003 the page links the PDF of the
   whole issue (``fileUploadShowing.jsp?idFileAtt=``). The PDF must name the issue („БРОЙ
   92“) on its first page, or it is not taken.
2. **The text layer.** ``pdftotext`` as :func:`murtvi.parse.dvpdf.issue_text` reads it. An
   issue whose text has too few Cyrillic letters is a scan; OCR (:mod:`murtvi.bulk.ocr`) reads
   it only when :data:`OCR` is on, and its text is used only if the checks below pass.
3. **The cut.** Each act of the Народно събрание in an issue opens with its УКАЗ („Да се
   обнародва в „Държавен вестник“ Законът за …, приет …“) and ends with the line of the
   chair („Председател на Народното събрание: …“). The act is the block whose promulgated
   name is one of the law's names; an amending act is a block of one of the issues in the
   law's ДВ history note whose title amends it („Законът за изменение и допълнение на
   Закона за …“) or whose text amends it („В Закона за … (обн., …) се правят …“,
   :func:`murtvi.bulk.scan.mentions`).
4. **The checks.** A cut is used only when its articles run 1, 2, 3, … without a gap, a
   repeat or a step back (a letter after a number is allowed), and its §§ do the same within
   each zone; otherwise the law is held back with the reason. An amending issue whose act
   cannot be found stays an unresolved issue of the history note (as for HTML ones); more
   than a third of them unresolved holds the law back.

Nothing here is read off a commercial consolidation; every byte comes from dv.parliament.bg,
at the polite rate of :class:`murtvi.sources.http.PoliteClient`.
"""

from __future__ import annotations

import itertools
import json
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from murtvi.bulk import issues as issues_mod
from murtvi.bulk.census import Act, InForce
from murtvi.bulk.issues import Issue
from murtvi.bulk.scan import mentions, name_key, zid_target
from murtvi.legal.alphabet import transliterate
from murtvi.parse.dvpdf import _FURNITURE_RE, lines_between, raw_lines, vocabulary
from murtvi.parse.normalize import normalize_inline
from murtvi.sources import dv
from murtvi.sources.discover import acronym
from murtvi.sources.fetcher import Fetcher
from murtvi.store import sha256_hex

#: the first issue dv.parliament.bg lists (broeveList.faces, 2026-12-15: бр. 1/1989)
FIRST_YEAR = 1989
#: the denomination of the lev (Закон за деноминация на лева, ДВ бр. 20/1999, чл. 1–2)
DENOMINATION = "1999-07-05"
#: a law is held back when more than this share of its pre-2003 amending issues is unresolved
MAX_UNRESOLVED = 1 / 3

_PDF_LINK_RE = re.compile(r"fileUploadShowing\.jsp\?&?idFileAtt=(\d+)")
_VIEWSTATE_RE = re.compile(
    r'name="javax\.faces\.ViewState" id="javax\.faces\.ViewState" value="([^"]*)"'
)
#: the „Изтегли броя“ link of a row of the issue list
_DOWNLOAD_RE = re.compile(
    r"oamSubmitForm\('broi_form','(broi_form:dataTable1:\d+:_idJsp\d+)',null,\[\['id_'"
)
#: „УКАЗ № 275“; OCR of the scans of 1990–1993 reads „№“ as „Ж“, „N“ or „No“
#: OCR of the scans reads „№“ as one to three letters („Ж“, „Ме“, „Фе“, „мо“) and may set the
#: number on a line of its own („УКАЗ“ / „Ж 130“, ДВ бр. 10/1990), „З“ as „3“
_UKAZ_RE = re.compile(r"^У\s?К\s?А\s?[З3](?:\s*[^\s\d]{1,3})?\s*\d+")
_UKAZ_ALONE_RE = re.compile(r"^У\s?К\s?А\s?[З3]\s*$")
_UKAZ_NUMBER_RE = re.compile(r"^[^\s\d]{0,3}\s*\d+\s*$")
#: also set in capitals or letter-spaced („П р е д с е д а т е л …“, the 1990s issues), or
#: signed for the chair („За председател на Народното събрание:“, ДВ бр. 23/1999)
_CHAIR_RE = re.compile(
    r"(?:^|(?<=[.:]\s))(?:За\s+)?П\s*р\s*е\s*д\s*с\s*е\s*д\s*а\s*т\s*е\s*л\s+[нк]а\s+(?:Великото\s+)?"
    r"[Нн]ародно(?:то)?\s+събрание",
    re.IGNORECASE,
)
#: „Да се обнародвав „Държавен вестник“ …“: OCR glues the „в“ (ДВ бр. 108/2001)
_PROMULGATE_HEAD = r"Да\s+се\s+обнародва\s*в\s+[„“\"”]?\s*Държавен\s+вестник\s*[“”\"]?\s+(?P<t>.+?)"
#: „…, приет от …“
_PROMULGATE_RE = re.compile(_PROMULGATE_HEAD + r"\s*,?\s+(?:приет|приета|приети)\b")
#: in 1990 the decree names the law and ends („Законът за събранията, митингите и
#: манифестациите.“, ДВ бр. 10/1990); only where no „приет“ follows, since a column read
#: may set another act's „Член единствен.“ inside the title (ДВ бр. 58/1998)
_PROMULGATE_BARE_RE = re.compile(_PROMULGATE_HEAD + r"\.(?:\s|$)")


def _promulgates(text: str) -> re.Match[str] | None:
    return _PROMULGATE_RE.search(text) or _PROMULGATE_BARE_RE.search(text)


#: also „Чл. 6.-(1) …“ as OCR sets it (ДВ бр. 27/1993)
_ARTICLE_RE = re.compile(r"^Чл\.\s*(\d+)([а-я]*)\.[-–]?(?:\s|\(|$)")
_PAR_RE = re.compile(r"^§\s*(\d+)([а-я]*)\.(?:\s|$)")
_ZONE_RE = re.compile(
    r"^(?:(?:ПРЕХОДН|ЗАКЛЮЧИТЕЛН|ДОПЪЛНИТЕЛН|ОТМЕНИТЕЛН)[А-Я]*|"
    r"(?:Преходн|Заключителн|Допълнителн|Отменителн)[а-я]*)\b"
)
_ISSUE_HEAD_RE = r"Б\s*Р\s*О\s*Й\s+{n}\b"


@dataclass
class Block:
    """One act of the Народно събрание in an issue: УКАЗ to the chair's line."""

    index: int
    i0: int
    i1: int
    title: str
    #: the chair's line was found before the next УКАЗ
    closed: bool
    #: „ks“ (a decision of the Конституционен съд), „correction“ (a „Поправка“) or „“ (an
    #: act with its УКАЗ); only a hand-checked transcription gives the first two
    kind: str = ""
    #: from a hand-checked transcription (data/dvpdf/hand): its lines are the material's
    hand: bool = False
    #: the annexes printed after the chair's line (:func:`_annexes`), first and last line
    annexes: tuple[int, int] | None = None


@dataclass
class Cut:
    """An act cut out of an issue, ready for the recipe."""

    issue: tuple[int, int]
    block: int
    title: str
    lines: list[str]
    problems: list[str] = field(default_factory=list)
    #: read in column order (:func:`murtvi.parse.dvpdf.tsv_text_columns`)
    columns: bool = False
    #: as :attr:`Block.kind`
    kind: str = ""
    #: as :attr:`Block.hand`
    hand: bool = False
    #: the law's annexes after its chair's line are in :attr:`lines` (:func:`_annexes`)
    annexed: bool = False


@dataclass
class IssuePdf:
    number: int
    year: int
    date: str
    id_obj: int
    id_file_att: int | None = None
    sha256: str | None = None
    letters: int = 0
    cyrillic: float = 0.0
    text_layer: bool = False
    ocr: bool = False
    #: read from a hand-checked transcription (data/dvpdf/hand)
    hand: bool = False
    error: str | None = None
    blocks: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- the issue


def pdf_links(html: str) -> list[int]:
    """The idFileAtt of every file an issue's contents page links, in order, once each."""
    return list(dict.fromkeys(int(m) for m in _PDF_LINK_RE.findall(html)))


def text_stats(text: str) -> tuple[int, float]:
    """Cyrillic letters in a text and their share of all its letters."""
    letters = [c for c in text if c.isalpha()]
    cyr = sum(1 for c in letters if "CYRILLIC" in unicodedata.name(c, ""))
    return cyr, (cyr / len(letters) if letters else 0.0)


def has_text_layer(text: str) -> bool:
    """Whether ``pdftotext`` read the issue's words: a scan gives (almost) no letters, a
    font without the cp1251 cmap (:func:`murtvi.parse.dvpdf.fix_cp1251`) gives Latin ones."""
    cyr, share = text_stats(text)
    return cyr >= 2000 and share >= 0.85


_MONTHS = ("януари", "февруари", "март", "април", "май", "юни", "юли", "август", "септември",
           "октомври", "ноември", "декември")  # fmt: skip


def names_date(text: str, date: str) -> bool:
    """Whether an issue's head gives the day it came out („Петък, 1 март 1991 г.“): an OCR
    that lost the issue's number on its masthead (ДВ бр. 17/1991: „Брой“ alone) still
    reads its date."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return False
    y, m, d = (int(x) for x in date.split("-"))
    head = " ".join(raw_lines(text)[:120])
    return re.search(rf"\b{d}\s+{_MONTHS[m - 1]}\s+{y}\s*г\.", head) is not None


def names_issue(text: str, number: int) -> bool:
    """Whether the issue's own text names its number („БРОЙ 92“, letter-spaced or not)."""
    head = "\n".join(raw_lines(text)[:400])
    return re.search(_ISSUE_HEAD_RE.format(n=number), head) is not None


# --------------------------------------------------------------------------- the cut


def _joined(raw: list[str], i0: int, n: int) -> str:
    out = ""
    for x in raw[i0 : i0 + n]:
        if not x or _FURNITURE_RE.match(x):
            continue  # „СТР. 2“ / „ДЪР Ж АВЕН ВЕСТНИК“ inside a decree's title (ДВ бр. 69/1999)
        if out.endswith("-") and re.match(r"[а-я]", x):
            out = out[:-1] + x
        else:
            out = f"{out} {x}" if out else x
    return normalize_inline(out)


_LIST_DECREE_RE = re.compile(
    r"Да\s+се\s+обнародват\s+в\s+[„“\"”]?\s*Държавен\s+вестник\s*[“”\"]?\s*:"
)


def _chair_at(raw: list[str], lo: int, hi: int) -> int | None:
    """The line that ends the chair's signature, the first in ``raw[lo:hi]``; the title
    may break over two lines („За председател на Великото“ / „народно събрание: Гиньо
    Ганев“, ДВ бр. 67/1991)."""
    for k in range(lo, hi):
        if _CHAIR_RE.search(raw[k]):
            return k
        if k + 1 < hi and raw[k].strip() and _CHAIR_RE.search(f"{raw[k]} {raw[k + 1]}"):
            return k + 1
    return None


#: „Приложение № 1“ / „към чл. 25“ (ДВ бр. 45/2002, ЗЗКИ): an annex's title, on its own line
_ANNEX_HEAD_RE = re.compile(r"^Приложение(?:\s*№\s*\d+[а-я]?)?(?:\s+(?:към|по)\s.*)?$")
#: a heading of the issue's next section or the title of another kind of act, in capitals:
#: the annexes of a law end there (ДВ бр. 45/2002: „ПРЕЗИДЕНТ“ / „НА РЕПУБЛИКАТА“)
_SECTION_HEAD_RE = re.compile(
    r"^(?:НАРОДНО\s+СЪБРАНИЕ|ПРЕЗИДЕНТ|МИНИСТЕРСКИ\s+СЪВЕТ|КОНСТИТУЦИОНЕН\s+СЪД|МИНИСТЕРСТВО|"
    r"ОБЯВЛЕНИЯ|РЕШЕНИЕ|ПОСТАНОВЛЕНИЕ|ДЕКЛАРАЦИЯ|ОБРЪЩЕНИЕ|ПОПРАВКА|БЪЛГАРСКА\s+НАРОДНА\s+БАНКА|"
    r"ВЪРХОВЕН|ВИСШ|СМЕТНА|ДЪРЖАВНА\s+АГЕНЦИЯ|АГЕНЦИЯ|КОМИСИЯ)\b[^a-zа-я]*$"
)


def _annexes(raw: list[str], chair: int, nxt: int) -> tuple[int, int] | None:
    """The annexes a law prints after the chair's line (ДВ бр. 45/2002, ЗЗКИ: „Председател на
    Народното събрание:“ / „Огнян Герджиков“ / „Приложение № 1“ / „към чл. 25“ …), up to
    the issue's next section heading or the next УКАЗ: (first line, last line), or None
    when no annex title follows the chair's name."""
    seen = 0
    start = None
    for k in range(chair + 1, nxt):
        x = raw[k].strip()
        if not x or _FURNITURE_RE.match(x):
            continue
        if _ANNEX_HEAD_RE.match(x):
            start = k
            break
        seen += 1
        if seen > 2:  # the chair's name, over a line or two
            return None
    if start is None:
        return None
    end = nxt - 1
    for k in range(start + 1, nxt):
        if _SECTION_HEAD_RE.match(raw[k].strip()):
            end = k - 1
            break
    while end > start and not raw[end].strip():
        end -= 1
    return start, end


def _ukaz_alone(raw: list[str], k: int) -> bool:
    """„УКАЗ“ on a line of its own, its number on the next line that is not empty."""
    if not _UKAZ_ALONE_RE.match(raw[k]):
        return False
    nxt = next((x for x in raw[k + 1 : k + 4] if x.strip()), "")
    return _UKAZ_NUMBER_RE.match(nxt) is not None


_ACT_HEAD_RE = re.compile(r"^(?:З\s?А\s?К\s?О\s?Н|К\s?О\s?Д\s?Е\s?К\s?С)$")
_BODY_START_RE = re.compile(
    r"^(?:§\s*\d|Чл\.|Член\s|Параграф\s|Глава\s|Г\s?л\s?а\s?в\s?а|Раздел\s)"
)
#: the note after an amending law's title („(ДВ, бр. 87 от 1995 г.)“, „(обн., …)“)
_TITLE_NOTE_RE = re.compile(r"\s*\((?:обн\.|ДВ)[^)]*\)?\s*$")


def _heading_title(raw: list[str], i0: int, nxt: int) -> str | None:
    """The act of an УКАЗ whose decree the text layer sets elsewhere, by the act's own
    heading right after the УКАЗ („УКАЗ № 135“ / „ЗАКОН“ / „за изменение и допълнение на
    Закона за Българския Червен кръст (ДВ, бр. 87 от 1995 г.)“ / „§ 1. …“, ДВ бр. 44/1999,
    the decree 50 lines below, past the chair's line): „Законът за …“, or None."""
    near = [k for k in range(i0 + 1, min(nxt, i0 + 12))
            if raw[k].strip() and not _FURNITURE_RE.match(raw[k])][:3]  # fmt: skip
    head = next((k for k in near if _ACT_HEAD_RE.match(raw[k].strip())), None)
    if head is None:
        return None
    k = head + 1
    while k < nxt and not raw[k].strip():
        k += 1
    n = 0
    while k + n < nxt and n < 5 and raw[k + n].strip() and not _BODY_START_RE.match(raw[k + n]):
        n += 1
    title = _TITLE_NOTE_RE.sub("", _joined(raw, k, n)).strip()
    if not title.startswith("за "):
        return None
    kind = "Кодексът" if raw[head].replace(" ", "") == "КОДЕКС" else "Законът"
    return f"{kind} {title}"


def blocks(raw: list[str]) -> list[Block]:
    """Every act of the Народно събрание promulgated in an issue (:func:`raw_lines`)."""
    starts = [k for k, x in enumerate(raw) if _UKAZ_RE.match(x) or _ukaz_alone(raw, k)]
    out: list[Block] = []
    late: list[Block] = []
    for j, i0 in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else len(raw)
        # a page's running head may stand between the УКАЗ and its decree (ДВ бр. 153/1998,
        # УКАЗ № 428: „СТР. 43“ and the next column's lines): up to 24 lines, not past the
        # next УКАЗ
        m = _promulgates(_joined(raw, i0, min(24, nxt - i0)))
        title = m["t"] if m is not None else _heading_title(raw, i0, nxt)
        if title is None:
            continue  # a decree that promulgates no act of the Народно събрание
        i1 = _chair_at(raw, i0 + 1, nxt)
        ann = _annexes(raw, i1, nxt) if i1 is not None else None
        b = Block(len(out), i0, i1 if i1 is not None else nxt - 1, title, i1 is not None,
                  annexes=ann)  # fmt: skip
        (out if m is not None else late).append(b)
    # an act named by its heading comes after the others, so that their texts keep their
    # names (dvpdf/auto/…-<block>.txt)
    for b in late:
        b.index = len(out)
        out.append(b)
    if late:
        out.sort(key=lambda b: b.i0)
    if not any(_LIST_DECREE_RE.search(_joined(raw, k, 16)) for k in starts):
        return out
    # „Да се обнародват в Държавен вестник: 1. … 6. Законът за изменение … 7. …“ (ДВ бр.
    # 21/1990): one decree for several acts, each set out after it under its „ЗАКОН“ heading
    taken = [(b.i0, b.i1) for b in out]
    heads = [k for k, x in enumerate(raw) if x.strip() == "ЗАКОН"
             and not any(a <= k <= b for a, b in taken)]  # fmt: skip
    for j, i0 in enumerate(heads):
        nxt = min([h for h in heads[j + 1 :]] + [s for s in starts if s > i0] + [len(raw)])
        n = 0
        while (
            i0 + 1 + n < len(raw)
            and n < 4
            and raw[i0 + 1 + n].strip()
            and not re.match(r"^(?:Чл\.|Глава|Г\s?л\s?а\s?в\s?а|Раздел|ОБЩИ)", raw[i0 + 1 + n])
        ):
            n += 1
        title = _joined(raw, i0 + 1, n).strip()
        if not title.startswith("за "):
            continue
        i1 = _chair_at(raw, i0 + 1, nxt)
        out.append(Block(len(out), i0, i1 if i1 is not None else nxt - 1, f"Законът {title}",
                         i1 is not None))  # fmt: skip
    return sorted(out, key=lambda b: b.i0)


def nominative(title: str) -> str:
    """„Законът за X“ → „Закон за X“ (the promulgating decree names the act so); OCR may
    glue the article to „за“ („Законътза авторското право …“, ДВ бр. 56/1993)."""
    # and read „н“ as „к“ („Закокът за Конституционен съд“, ДВ бр. 67/1991)
    t = re.sub(r"^Зако[кн]ът", "Законът", normalize_inline(title))
    t = re.sub(r"^(Закон|Кодекс)ът(?=за\s)", r"\1ът ", t)
    return re.sub(r"^(Закон|Кодекс)ът\b", r"\1", t)


#: „Ч л . 2 0 . (1)“ (ДВ бр. 64/2000, ЗПУ), „§ 7 .“ (ДВ бр. 64/2000), „§ 17.(1)“ (бр. 111/2001)
_SPACED_ARTICLE_RE = re.compile(r"^Ч\s?л\s?\.\s?(\d(?:\s?\d){0,3})\s?\.(?=\s|\(|$)")
_SPACED_PAR_RE = re.compile(r"^§\s?(\d+[а-я]*)\s\.(?=\s|\(|$)")
_PAR_BRACKET_RE = re.compile(r"^((?:§|Чл\.)\s*\d+[а-я]*\.)(?=\()")


def designators(line: str) -> str:
    """An article's or a §'s designator as a text layer may space it, set as the ДВ sets it:
    „Ч л . 2 0 . (1)“ → „Чл. 20. (1)“, „§ 7 . …“ → „§ 7. …“, „§ 17.(1)“ → „§ 17. (1)“; on a
    physical line's start, before the lines are joined into provisions."""
    line = _SPACED_ARTICLE_RE.sub(lambda m: "Чл. " + m[1].replace(" ", "") + ".", line)
    line = _SPACED_PAR_RE.sub(r"§ \1.", line)
    return _PAR_BRACKET_RE.sub(r"\1 ", line)


_OCR_DIGITS = str.maketrans({"б": "6", "З": "3", "з": "3", "О": "0", "о": "0", "l": "1", "I": "1"})
_OCR_NUMBER_RE = re.compile(r"(?m)^(Чл\.\s*|§\s*)([0-9бЗзОоlI]{1,4})(?=[а-я]?\.(?:\s|$))")


_OCR_ART_RE = re.compile(r"(?m)^Ч\s?[лпn]\s?\.\s*(?=[0-9бЗзОо])")


def ocr_numbers(text: str) -> str:
    """An article's or a §'s number as OCR misreads it („Чл. б.“, „Чл. 4З.“, „Чп. 6.“): the
    letters that look like digits read as those digits, at the start of a line only."""
    # „- Чл. 9.“ (a speck before it), „„л. 14. (1)“ (its „Ч“ read as a quote; ДВ бр. 27/1993)
    text = re.sub(r"(?m)^[-–—|]\s*(?=Ч\s?л\.\s*\d)", "", text)
    text = re.sub(r"(?m)^[„“\"]\s?л\.\s*(?=\d)", "Чл. ", text)
    text = _OCR_ART_RE.sub("Чл. ", text)
    text = re.sub(r"(?m)^(Чл\.\s*\d+[а-я]?\.)[-–](?=\()", r"\1 ", text)  # „Чл. 6.-(1)“
    text = re.sub(r"(?m)^(Чл\.\s*\d+[а-я]?)\s+(?=\(1\)\s)", r"\1. ", text)  # „Чл. 12 (1)“
    text = _OCR_NUMBER_RE.sub(lambda m: m[1] + m[2].translate(_OCR_DIGITS), text)
    # „Чл. 71.Лицето“: the space after the number's dot lost
    text = re.sub(r"(?m)^((?:Чл\.|§)\s*\d+[а-я]?\.)(?=[А-Я„(])", r"\1 ", text)
    return "\n".join(_garbled_articles(text.split("\n")))


#: digits OCR takes one for another in the 1990–1993 scans („Чл. 8. (1)“ for „Чл. 6.“, ДВ бр.
#: 10/1990)
_OCR_LOOKALIKE = {frozenset(p) for p in ("68", "38", "56", "08", "17", "06", "98", "35")}
_DESIGNATOR_RE = re.compile(r"^(Чл\.\s*|§\s*)(\d+)(?=[а-я]?\.(?:\s|\(|$))")


def _lookalike(read: int, want: int) -> bool:
    a, b = str(read), str(want)
    diff = [(x, y) for x, y in zip(a, b, strict=False) if x != y]
    return len(a) == len(b) and len(diff) == 1 and frozenset(diff[0]) in _OCR_LOOKALIKE


#: a line that may open an article the OCR garbled: „„Чл. 28.“ (a speck read as a quote),
#: „Чая. 22.“, „Чл. о8.С“ (ДВ бр. 17/1991, 56/1993)
_GARBLED_RE = re.compile(
    r"^(?:[„“\"]\s?)?Ч[^\s\d]{0,3}\s*(?P<n>[0-9А-Яа-яA-Za-z]{1,3})\.\s*(?P<rest>\S.*)$"
)


def _could_be(token: str, n: int) -> bool:
    """Whether OCR may have read the number ``n`` as ``token``: as long, a digit of it right,
    and each other character a letter or a digit OCR confuses with the right one."""
    want = str(n)
    if len(token) != len(want) or not any(a == b for a, b in zip(token, want, strict=True)):
        return False
    return all(a == b or not a.isdigit() or frozenset((a, b)) in _OCR_LOOKALIKE
               for a, b in zip(token, want, strict=True))  # fmt: skip


def _garbled_articles(lines: list[str]) -> list[str]:
    """An article the OCR garbled, read as the number the run of articles wants when the
    articles before and after it run on to and from it: „Чл. 27.“, „„Чл. 28.“, „Чл. 29.“ (a
    speck read as a quote), „Чл. 21.“, „Чая. 22.“, „Чл. 23.“, „Чл. 67.“, „Чл. о8.С …“, „Чл.
    69.“ (ДВ бр. 17/1991, 56/1993). A quoted article of another act („„Чл. 158.“) breaks
    the run and stays."""
    out = list(lines)
    arts = [(k, int(m[1])) for k, x in enumerate(out) if (m := _ARTICLE_RE.match(x))]
    for k, x in enumerate(out):
        g = _GARBLED_RE.match(x)
        if g is None or (_ARTICLE_RE.match(x) and not x.startswith(("„", "“", '"'))):
            continue
        before = [n for kk, n in arts if kk < k]
        after = [n for kk, n in arts if kk > k]
        n = (before[-1] if before else 0) + 1
        if after[:1] == [n + 1] and _could_be(g["n"], n):
            out[k] = f"Чл. {n}. {g['rest']}"
    return out


def ocr_sequence(lines: list[str]) -> list[str]:
    """An OCR'd act's article or § whose number breaks a run that goes on after it, read as
    the number the run wants when one digit differs and OCR confuses the two („Чл. 5.“,
    „Чл. 8. (1)“, „Чл. 7.“ → „Чл. 6.“, ДВ бр. 10/1990). Nothing else is changed."""
    out = list(lines)
    for kind in ("Чл.", "§"):
        idx = [(k, m) for k, x in enumerate(out)
               if (m := _DESIGNATOR_RE.match(x)) and m[1].startswith(kind)]  # fmt: skip
        nums = [int(m[2]) for _, m in idx]
        for j, (k, m) in enumerate(idx):
            prev = nums[j - 1] if j else 0
            nxt = nums[j + 1] if j + 1 < len(nums) else None
            if nums[j] != prev + 1 and nxt == prev + 2 and _lookalike(nums[j], prev + 1):
                nums[j] = prev + 1
                out[k] = f"{m[1]}{prev + 1}{out[k][m.end() :]}"
    return out


#: „51. В чл. 1, ал. 3 …“, „8 18. Член 59 …“, „5 19. Създава се …“ (ДВ бр. 25/2001 by OCR):
#: the „§“ of an amending act read as a 5, 6 or 8
_OCR_SEC_RE = re.compile(r"^[568Ss§]\s?(\d{1,3})\.\s+(?=\S)")


def ocr_sections(lines: list[str]) -> list[str]:
    """An OCR'd amending act's §§ whose sign the OCR read as a digit, from its first: a line
    that reads so is the § the act's numbering wants next (§ 1 first), as
    :func:`murtvi.parse.dvpdf.sections_read_as_digits` reads the final zones of a law."""
    out: list[str] = []
    want = 1
    for x in lines:
        if m := _PAR_RE.match(x):
            want = int(m[1]) + 1
        elif (m := _OCR_SEC_RE.match(x)) and int(m[1]) == want:
            out.append(f"§ {want}. {x[m.end() :]}")
            want += 1
            continue
        out.append(x)
    return out


def same_act(title: str, keys: set[str]) -> bool:
    k = name_key(title)
    if k in keys:
        return True
    return any(SequenceMatcher(None, k, x).ratio() > 0.92 for x in keys if abs(len(k) - len(x)) < 8)


_NOT_A_BASE_RE = re.compile(
    r"^(?:Закон|Кодекс)ът\s+за\s+(?:изменение|допълнение|отмяна|ратифициране|денонсиране|"
    r"държавния\s+бюджет|бюджета|приемане\s+на|присъединяване)",
)


def renamed(bs: list[Block], keys: set[str]) -> Block | None:
    """The act of the base issue when the law has been renamed since („Законът за
    нотариусите“, ДВ бр. 104/1996, is the Закон за нотариусите и нотариалната дейност; the
    census knows a law by the names of its notes since 2003): when no act carries one of
    its names, the one act of the issue that is not an amending, ratifying or budget law
    (its name like the law's, ratio ≥ 0.55), or of several the one most like its title
    (ratio ≥ 0.6, ahead of the next by 0.1). A wrong pick shows in the failed steps: in run
    49827738351 ЗЗДПДПОРДМУ, ЗЗВВХВС and ЗПСК took another law of their issue."""
    if any(same_act(nominative(b.title), keys) for b in bs):
        return None
    cands = [b for b in bs if not _NOT_A_BASE_RE.match(normalize_inline(b.title))]
    if len(cands) == 1:
        # one new law in the issue, but still a law of a like name: the Закон за
        # защитените територии is no other law of бр. 133/1998 renamed
        k0 = name_key(cands[0].title)
        like = max(SequenceMatcher(None, k0, k).ratio() for k in keys)
        # „Законът за патентите“ (ДВ бр. 27/1993) is the start of the Закон за патентите и
        # регистрацията на полезните модели
        prefix = any(k.startswith(k0 + " ") for k in keys)
        return cands[0] if like >= 0.55 or prefix else None
    scored = sorted(
        ((max(SequenceMatcher(None, name_key(b.title), k).ratio() for k in keys), b)
         for b in cands),
        key=lambda x: -x[0],
    )  # fmt: skip
    if scored and scored[0][0] >= 0.6 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.1):
        return scored[0][1]
    return None


def own_lines(lines: list[str]) -> list[str]:
    """The lines of an act that are its own, not quoted new text of another act: „„Глава
    дванадесета / … / Чл. 158. …“ in the ЗННД's ПЗР (ДВ бр. 104/1996) are articles of the
    act it amends."""
    out: list[str] = []
    depth = 0
    block = False  # the open quote is new text set on lines of its own
    last = 0  # the act's own last article
    closed = False  # the open quote, set on lines of its own, closes before the act ends
    of_secs = False  # and sets out §§ or a zone (it opens on „§ …“ or a zone's heading)
    last_sec = 0  # the act's own last §
    for k, x in enumerate(lines):
        sm = _PAR_RE.match(x)
        if depth and sm and (not closed or (not of_secs and int(sm[1]) == last_sec + 1)):
            # the act's next §: a quote left open by a misprint ends here. Not in new text set
            # out on lines of its own whose quote closes further on: the §§ of a zone it
            # creates („§ 27. Създават се преходни и заключителни разпоредби:“ / „„ПРЕХОДНИ И
            # ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ“ / „§ 3. …“ / „§ 4. … .““, ДВ бр. 35/1999 on ЗАЗ), the
            # new §§ of the act it amends („Създават се параграфи 2, 3 и 4:“ / „„§ 2. …“ … „§
            # 4. … .““, бр. 51/1996 on ЗВСВОНИ). New articles whose quote OCR spoiled end at
            # the act's next § („§ 3. Създават се нови членове 9 и 9а: „Чл. 9. …“ … „§ 4. …“,
            # бр. 45/1995 on ЗСПЗЗ)
            depth = 0
        art = _ARTICLE_RE.match(x)
        if depth and (not block or (art and int(art[1]) == last + 1)):
            # a quote opened inside a provision and left open at its end, or before the act's
            # next article: „Чл. 5. Събрания, „митинги и манифестации …“, a „ the OCR saw in a
            # stain, hid the rest of the law (ДВ бр. 10/1990, бр. 27/1993)
            depth = 0
        if depth == 0 and not x.startswith("„"):
            out.append(x)
            if art:
                last = int(art[1])
            if sm:
                last_sec = int(sm[1])
        opened = depth == 0
        depth = max(0, depth + x.count("„") - x.count("“"))
        if opened and depth:
            block = x.startswith("„")
            closed = block and _quote_closes(lines[k + 1 :], depth)
            head = x[1:].lstrip()
            of_secs = block and (head.startswith("§") or _ZONE_RE.match(head) is not None)
    return out


def _quote_closes(rest: list[str], depth: int) -> bool:
    """Whether a quote open to ``depth`` closes in ``rest`` before the act's closing line."""
    for y in rest:
        if _CHAIR_RE.search(y) or re.match(r"^Законът\s+е\s+приет", y):
            return False
        depth += y.count("„") - y.count("“")
        if depth <= 0:
            return True
    return False


def check(lines: list[str], *, amending: bool) -> list[str]:
    """What is wrong with a cut: articles (and §§ within each zone) must run 1, 2, 3, …;
    a letter after a number is allowed („чл. 5а“ after „чл. 5“)."""
    problems: list[str] = []
    whole, lines = lines, own_lines(lines)
    prev = 0
    arts = 0
    sec = False
    for x in lines:
        sec = sec or _PAR_RE.match(x) is not None
        m = _ARTICLE_RE.match(x)
        if not m:
            continue
        if amending and sec:
            # an amending act's own articles come before its §§; an article after one is new
            # text the act quotes, its „ on a line the text layer dropped („§ 2. Създава се
            # чл. 18а:“ / „Чл. 18а. …“, ДВ бр. 110/1996, on the Закон за тютюна): not checked
            continue
        n, letter = int(m[1]), m[2]
        arts += 1
        if letter and n == prev:
            continue
        if n != prev + 1:
            problems.append(f"чл. {n}{letter} after чл. {prev}")
        prev = n
    pars = 0
    prev = 0
    secs = [
        (int(m[1]), m[2])
        for x in lines
        if not (_ZONE_RE.match(x) and not x.startswith("§")) and (m := _PAR_RE.match(x))
    ]
    for k, (n, letter) in enumerate(secs):
        pars += 1
        if letter and n == prev:
            continue
        if n != prev + 1 and n != 1:
            later = list(itertools.takewhile(lambda t: t[0] != 1, secs[k + 1 :]))
            if any(n2 == prev + 1 and not l2 for n2, l2 in later):
                # the act's own §§ go on further below: these are §§ of another act it
                # quotes, their „ lost („§ 5. В Закона за българските документи за
                # самоличност …“ + „§ 13. (1) До 31 март 2001 г. …“ … „§ 22.“, then the law's
                # „§ 6.“, ДВ бр. 67/1999; „§ 4б“ between § 21 and § 22, бр. 27/2000), before
                # a § 1 starts the numbering anew
                continue
            problems.append(f"§ {n}{letter} after § {prev}")
        prev = n
    single = any(re.match(r"^(?:Член|Параграф)\s+единствен\b", x) for x in lines)
    if not amending and arts == 0 and not single:
        problems.append("no article")
    if amending and arts == 0 and pars == 0 and not single:
        problems.append("no § and no article")
    if not _CHAIR_RE.search(" ".join(whole[-3:])):
        problems.append("the chair's line not found")
    return problems[:12]


#: „ал. 1и2“, „чл. 19и 19а“ as a text layer sets them (ДВ бр. 1/2002, ЗЗЛД чл. 8, ал. 3;
#: ЗИСС чл. 9, ал. 1, т. 6): the conjunction between two numbers, its spaces lost. A
#: designator never ends in „и“ before another number („чл. 19и, ал. 2“ stays)
_GLUED_AND_RE = re.compile(r"(\b(?:чл|ал|т)\.\s*\d+)и\s*(\d)")


def cut(
    raw: list[str],
    b: Block,
    issue: tuple[int, int],
    vocab: set[str],
    *,
    amending: bool,
    ocr: bool = False,
) -> Cut:
    tail: list[str] = []
    if b.hand:
        lines = [x for x in raw[b.i0 : b.i1 + 1] if x]
        chair = next((k for k in range(len(lines) - 1, -1, -1) if _CHAIR_RE.search(lines[k])), None)
        if (
            not amending
            and chair is not None
            and chair + 1 < len(lines)
            and re.match(r"^Приложение\b", lines[chair + 1])
        ):
            # a law's annexes after its chair's line, in the hand-checked text too (ЗДПНЗРБ,
            # ДВ бр. 47/1998: приложения № 1 и 2, set in reading order)
            tail = lines[chair + 1 :]
            lines = lines[: chair + 1]
    elif b.kind == "correction":
        lines = [_joined(raw, b.i0, b.i1 - b.i0 + 1)]  # one paragraph
    else:
        lines = [_GLUED_AND_RE.sub(r"\1 и \2", x) for x in lines_between(raw, b.i0, b.i1, vocab)]
        if b.kind == "ks":  # its title, then its operative part (:func:`rulings_and_corrections`)
            lines = ["РЕШЕНИЕ" + b.title.removeprefix("Решение"), *lines]
        if ocr:
            lines = ocr_sequence(ocr_sections(lines) if amending else lines)
    c = Cut(issue=issue, block=b.index, title=nominative(b.title), lines=lines, kind=b.kind,
            hand=b.hand)  # fmt: skip
    if b.kind == "ks":
        c.problems = (
            [] if any(re.match(r"^Р\s*Е\s*Ш\s*И\s*:", x) for x in lines) else ["no „РЕШИ:“"]
        )
        return c
    if b.kind == "correction":
        c.problems = [] if re.search(r"да\s+се\s+чет", " ".join(lines)) else ["no „да се чете“"]
        return c
    c.problems = check(lines, amending=amending)
    if tail:
        c.lines = [*lines, *tail]
        c.annexed = True
    if b.annexes is not None and not amending and not b.hand:
        # the law's annexes, after its chair's line; an amending act's are not read (its
        # new annexes are not units of the law it amends)
        c.lines = [*lines, *lines_between(raw, b.annexes[0], b.annexes[1], vocab)]
        c.annexed = True
    if not b.closed:
        c.problems.insert(0, "the act runs into the next УКАЗ")
    return c


_RULING_RE = re.compile(r"^Р\s?Е\s?Ш\s?Е\s?Н\s?И\s?Е\s+№\s*(\d+)\s*$")
_CASE_RE = re.compile(r"\bпо\s+конституционно\s+дело\s+№\s*\d+\s+от\s+\d{4}\s*г\.")
_RESHI_RE = re.compile(r"^Р\s?Е\s?Ш\s?И\s*:")
_SIGNED_RE = re.compile(r"^Председател\s*:")
_CORRECTION_RE = re.compile(r"^Поправка\.\s+В\s")


def rulings_and_corrections(raw: list[str], start: int) -> list[Block]:
    """The rulings of the Конституционен съд („РЕШЕНИЕ № 8“ / „от 6 юни 1996 г.“ / „по
    конституционно дело № 7 от 1996 г.“, ДВ бр. 51/1996) and the corrections („Поправка. В
    Закона за чистотата на атмосферния въздух (ДВ, бр. 45 от 1996 г.) … да се четат …“, ДВ
    бр. 49/1996) an issue prints, as blocks numbered from ``start``. A ruling's block runs
    from its „РЕШИ:“ to its chair's signature, the operative part the engine reads
    (:mod:`murtvi.parse.ks`); a correction's is its paragraph."""
    out: list[Block] = []
    for k, x in enumerate(raw):
        if (m := _RULING_RE.match(x)) is not None:
            near = [j for j in range(k + 1, min(len(raw), k + 8)) if raw[j].strip()][:3]
            case = next((j for j in near if _CASE_RE.search(raw[j])), None)
            if case is None:
                continue
            reshi = next(
                (j for j in range(case, min(len(raw), case + 2000))
                 if _RESHI_RE.match(raw[j]) or _RULING_RE.match(raw[j])),
                None,
            )  # fmt: skip
            if reshi is None or not _RESHI_RE.match(raw[reshi]):
                continue
            signed = next((j for j in range(reshi + 1, min(len(raw), reshi + 120))
                           if _SIGNED_RE.match(raw[j])), None)  # fmt: skip
            if signed is None:
                continue
            title = f"Решение № {m[1]} " + _joined(raw, k + 1, case - k).strip()
            out.append(Block(start + len(out), reshi, signed, title, True, kind="ks"))
        elif _CORRECTION_RE.match(x):
            end = k
            # to the paragraph's end: an empty line, the next correction („Поправка.
            # Министерският съвет …“, ДВ бр. 10/2000), the material's number („10890“) or an
            # ornament („$ '$“, бр. 92/1995)
            while (end + 1 < min(len(raw), k + 12) and raw[end + 1].strip()
                   and not raw[end + 1].startswith("Поправка")
                   and re.search(r"[^\W\d]", raw[end + 1])):  # fmt: skip
                end += 1
            text = _joined(raw, k, end - k + 1)
            # „… културата, приет на 19 май 1999 г. (обн., ДВ, бр. 50 от 1999 г.; …)“ (бр. 34/2001)
            t = re.match(r"Поправка\.\s+В\s+(.+?\((?:обн\.,?\s*)?ДВ[^)]*\))", text)
            title = f"Поправка в {t[1]}" if t else "Поправка"
            out.append(Block(start + len(out), k, end, title, True, kind="correction"))
    return out


def amends(b: Block, lines: list[str], keys: set[str]) -> bool:
    """Whether an act of an issue amends the law: its title says so, or one of its
    provisions does („В Закона за X (обн., …) …“). A decision of the Конституционен съд or
    a „Поправка“ (hand-checked, :class:`Block`) concerns the law when it names it."""
    if b.kind:
        text = normalize_inline(" ".join(lines))
        return any(_name_rx(k).search(text) for k in keys if len(k.split()) >= 3)
    t = zid_target(nominative(b.title))
    if t is not None and same_act(t, keys):
        return True
    # a name misprinted by a letter is still the law's („Закона за морските пространства,
    # вътрешните водни пътища и пристанища на Република България“, ДВ бр. 111/2001, § 55)
    return any(
        m.role in ("heading", "amend") and (m.key in keys or same_act(m.key, keys))
        for m in mentions(lines)
    )


_AMEND_VERB_RE = re.compile(
    r"\b(?:се\s+(?:изменя|изменят|отменя|отменят|правят|създава|създават|заменя|заменят|"
    r"заличава|заличават|допълва|допълват|добавя|добавят)|отменят\s+се|изменя\s+се|"
    # „§ 9. Този закон отменя глава девета „Област“ от Закона за местното самоуправление …“
    # (ДВ бр. 130/1998, the Закон за администрацията)
    r"(?:закон|кодекс)\s+отменя)\b",
    re.IGNORECASE,
)


def _name_rx(key: str, *, inflected: bool = False) -> re.Pattern[str]:
    """A law's name key („закон за тютюна и тютюневите изделия“) as it stands in a
    sentence, in any case form of its head word and with any spacing; ``inflected``: a long
    word also with another ending („Закона за Конституционния съд“ for the Закон за
    Конституционен съд, ДВ бр. 25/2001, § 112)."""
    words = key.split()
    head = {"закон": r"закон(?:а|ът)?", "кодекс": r"кодекс(?:а|ът)?"}.get(
        words[0], re.escape(words[0])
    )

    def word(w: str) -> str:
        x = re.escape(w[:-3]) + r"\w*" if inflected and len(w) >= 7 else re.escape(w)
        # „жилищно-спестовни“ also as one word, „жилищноспестовни“ (ДВ бр. 33/1998, § 4, т.
        # 2 of the Закон за общинските бюджети, on ЗУПГМЖСВ)
        return x.replace(r"\-", "-?")

    # „Закона за „Държавен вестник“ (ДВ бр. 92/1995): the key has no quotes
    sep = r"[\s„“\"”]+"
    return re.compile(head + "".join(sep + word(w) for w in words[1:]) + r"(?!\w)", re.IGNORECASE)


def touches(lines: list[str], keys: set[str]) -> bool:
    """Whether an act of an issue changes the law in words, with or without a history
    note: „2. Алинея 2 на чл. 25 от Закона за тютюна и тютюневите изделия (ДВ, бр. 101 от
    1993 г.)“ in the list of what the Закон за акцизите repeals (ДВ бр. 19/1994, § 3).
    Used only when no act of an issue of the law's history note amends it by
    :func:`amends`: the note says the issue changed the law."""
    rxs = [_name_rx(k, inflected=True) for k in keys if len(k.split()) >= 3]
    text = normalize_inline(" ".join(lines))
    for m in (m for rx in rxs for m in rx.finditer(text)):
        lo, hi = max(0, m.start() - 300), m.end() + 300
        if _AMEND_VERB_RE.search(text[lo:hi]):
            return True
    # an item of a list of what a § repeals, however long the items before it: „Отменят
    # се: 1. … (ДВ, бр. 11 от 1960 г.; … бр. 69 и 90 от 1993 г.). 2. Алинея 2 на чл. 25 от
    # Закона за тютюна …“ (ДВ бр. 19/1994, § 3), „3. Параграф 5 от допълнителните
    # разпоредби на Закона за административно-териториалното устройство …“ (бр. 33/1998)
    for unit in _units(lines):
        lead = _REPEAL_LIST_RE.search(unit)
        if lead and any(rx.search(unit, lead.end()) for rx in rxs):
            return True
    return False


_UNIT_START_RE = re.compile(r"^(?:§\s*\d|Чл\.\s*\d|Член\s|Параграф\s)")
_REPEAL_LIST_RE = re.compile(
    r"(?:[Оо]тменят\s+се|се\s+отменят|(?:[Зз]акон|[Кк]одекс)(?:ът)?\s+отменя)\s*:"
)


def _units(lines: list[str]) -> list[str]:
    """An act's lines as its §§ and articles, each one text."""
    out: list[str] = []
    for x in lines:
        if out and not _UNIT_START_RE.match(x):
            out[-1] += " " + x
        else:
            out.append(x)
    return [normalize_inline(x) for x in out]


# --------------------------------------------------------------------------- one law


def keys_of(a: InForce) -> set[str]:
    return {name_key(n) for n in [a.title, *a.names] if n}


def text_path(issue: tuple[int, int], block: int, annexed: bool = False) -> str:
    """The committed text of a cut; a law's own cut with its annexes has a file of its own,
    since the same block read as another law's amending act is cut without them (ДВ бр.
    45/2002: the ЗЗКИ, and the ЗЗКИ's ПЗР amending the ЗДОИ, ЗАП, ЗСП, …)."""
    n, y = issue
    return f"dvpdf/auto/{y}-{n:03d}-{block}{'a' if annexed else ''}.txt"


def pdf_spec(ip: IssuePdf, c: Cut, text: str) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "idFileAtt": ip.id_file_att,
        "sha256": ip.sha256,
        "year": ip.year,
        "number": ip.number,
        "date": ip.date,
        "idObj": ip.id_obj,
        "text": text_path(c.issue, c.block, c.annexed),
        "textSha256": sha256_hex(text.encode("utf-8")),
    }
    if ip.date < DENOMINATION:
        spec["denominate"] = True
    if ip.ocr:
        spec["ocr"] = True
    if ip.hand and c.hand:
        spec["checked"] = HAND_LAYER_NOTE if ip.text_layer else HAND_NOTE
    if c.columns:
        spec["order"] = "columns"
    return spec


@dataclass
class Result:
    id: str
    title: str
    #: "ok", "held", or "partial" (before 1989: no base, its amendments of 1989 – 2002)
    status: str
    reason: str | None = None
    base: dict[str, Any] | None = None
    amendments: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[tuple[int, int]] = field(default_factory=list)
    problems: dict[str, list[str]] = field(default_factory=dict)


class Reader:
    """Issue PDFs, read once each, their blocks and texts kept for every law that needs them."""

    def __init__(
        self,
        fx: Fetcher,
        issues: list[Issue],
        *,
        text_of: Callable[[Path], str],
        text_columns: Callable[[Path], str] | None = None,
        ocr: Callable[[Path], str | tuple[str, str]] | None = None,
        log: Callable[[str], None] = print,
        known: dict[int, int] | None = None,
        hand: dict[str, list[HandText]] | None = None,
    ) -> None:
        self.fx = fx
        #: the PDF's sha256 → its hand-checked materials (:func:`hand_texts`)
        self.hand = dict(hand or {})
        self.by_issue: dict[tuple[int, int], list[Issue]] = {}
        for i in issues:
            self.by_issue.setdefault((i.number, i.year), []).append(i)
        self.text_of = text_of
        self.ocr = ocr
        self.log = log
        #: idObj → idFileAtt, as an earlier run found them (the issue list's postback)
        self.known = dict(known or {})
        self.pdfs: dict[tuple[int, int], IssuePdf] = {}
        self.text_columns = text_columns
        self._path: dict[tuple[int, int], Path] = {}
        #: an OCR'd issue's text in column order (:func:`murtvi.bulk.ocr.ocr_texts`)
        self._ocr_columns: dict[tuple[int, int], str] = {}
        self._variants: dict[tuple[int, int], list[tuple[list[str], set[str], list[Block]]]] = {}
        self._list: tuple[httpx.Cookies, str, str] | None = None
        self.texts: dict[str, str] = {}

    def issue(self, number: int, year: int) -> IssuePdf:
        key = (number, year)
        if key in self.pdfs:
            return self.pdfs[key]
        cands = self.by_issue.get(key) or []
        if not cands:
            ip = IssuePdf(number, year, "", 0, error="not on ДВ's issue list")
            self.pdfs[key] = ip
            return ip
        ip = IssuePdf(number, year, cands[0].date, cands[0].id_obj)
        self.pdfs[key] = ip
        try:
            self._read(ip, cands)
        except Exception as exc:  # one issue that cannot be read holds back only its laws
            ip.error = f"{type(exc).__name__}: {exc}"[:300]
        self.log(
            f"бр. {number}/{year}: idObj={ip.id_obj} idFileAtt={ip.id_file_att} "
            f"letters={ip.letters} cyr={ip.cyrillic:.2f} text={ip.text_layer} ocr={ip.ocr} "
            f"blocks={len(ip.blocks)} {ip.error or ''}"
        )
        return ip

    def file_of(self, id_obj: int) -> int | None:
        """The idFileAtt of an issue's PDF: the issue list's „Изтегли броя“ is a JSF postback
        (``oamSubmitForm('broi_form', …, [['id_', idObj]])``) that answers with a redirect to
        ``fileUploadShowing.jsp?idFileAtt=…``; the redirect is read, not followed (observed
        2026-12-16: бр. 92/2002, idObj 3864 → idFileAtt 138024, as ЗБН's recipe pins)."""
        if id_obj in self.known:
            return self.known[id_obj]
        for _ in range(2):
            if self._list is None:
                session = httpx.Cookies()
                first = self.fx.fetch("GET", issues_mod.LIST_URL, session=session)
                page1 = dv.decode_html(first.content, first.content_type)
                states = _VIEWSTATE_RE.findall(page1)
                link = _DOWNLOAD_RE.search(page1)
                if not states or link is None:
                    raise ValueError("broeveList: no ViewState or no „Изтегли броя“ link")
                self._list = (session, states[-1], link.group(1))
            session, vs, link_id = self._list
            body = urlencode({"broi_form_SUBMIT": "1", "broi_form:_idcl": link_id,
                              "id_": str(id_obj), "javax.faces.ViewState": vs,
                              "active_tab": "2"}).encode()  # fmt: skip
            resp = self.fx.client.request(
                "POST", issues_mod.LIST_URL, content=body, session=session,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                follow_redirects=False,
            )  # fmt: skip
            m = re.search(r"idFileAtt=(\d+)", resp.headers.get("location", ""))
            if m:
                self.known[id_obj] = int(m.group(1))
                return self.known[id_obj]
            self._list = None  # the session expired: once more in a new one
        return None

    def _read(self, ip: IssuePdf, cands: list[Issue]) -> None:
        for cand in cands:
            att = self.file_of(cand.id_obj)
            if att is None:
                continue
            f = self.fx.get(dv.issue_pdf_url(att))
            if not f.content.startswith(b"%PDF"):
                continue
            path = self.fx.store.path_for(f.sha256)
            text = self.text_of(path)
            cyr, share = text_stats(text)
            layer = has_text_layer(text)
            if layer and not names_issue(text, ip.number):
                ip.error = f"idFileAtt={att} does not name бр. {ip.number}"
                continue  # another issue's file, or not an issue at all
            ip.error = None
            ip.id_obj, ip.date = cand.id_obj, cand.date
            ip.id_file_att, ip.sha256 = att, f.sha256
            ip.letters, ip.cyrillic, ip.text_layer = cyr, round(share, 3), layer
            key = (ip.number, ip.year)
            self._path[key] = path
            # annexes read by hand go with the text layer's cut (decrees.Cutter.annexes)
            hand = [h for h in self.hand.get(f.sha256, []) if h.kind != "annexes"] or None
            if hand is not None:
                # the materials of an issue transcribed from OCR and checked by hand against
                # the page images (data/dvpdf/hand), pinned to this PDF by its sha256
                ip.ocr, ip.hand = not layer, True
                base = self._variant(text) if layer else self._ocr_base(path, ip)
                self._variants[key] = [hand_variant(hand, base)]
                ip.blocks = [b.title for b in self._variants[key][0][2]]
                return
            if not layer and self.ocr is not None:
                got = self.ocr(path)
                text, cols = (got, None) if isinstance(got, str) else got
                text = ocr_numbers(text)
                ip.ocr = has_text_layer(text) and (
                    names_issue(text, ip.number) or names_date(text, ip.date)
                )
                if not ip.ocr:
                    text = ""
                elif cols is not None:
                    self._ocr_columns[key] = ocr_numbers(cols)
            elif not layer:
                text = ""
            self._variants[key] = [self._variant(text)]
            ip.blocks = [b.title for b in self._variants[key][0][2]]
            if not layer and not ip.ocr and not ip.hand:
                ip.error = "a scan without a text layer"
            return
        if ip.id_file_att is None and ip.error is None:
            ip.error = "the issue list gives no PDF for it"

    def _ocr_base(self, path: Path, ip: IssuePdf) -> tuple[list[str], set[str], list[Block]] | None:
        """A scan's other acts, read by OCR, beside its hand-checked materials: ДВ бр.
        42/2001 has the ЗИД of the ЗЧРБ checked by hand and the Закон за занаятите, which
        was never looked for."""
        if self.ocr is None:
            return None
        got = self.ocr(path)
        text = ocr_numbers(got if isinstance(got, str) else got[0])
        ok = has_text_layer(text) and (names_issue(text, ip.number) or names_date(text, ip.date))
        return self._variant(text) if ok else None

    @staticmethod
    def _variant(text: str) -> tuple[list[str], set[str], list[Block]]:
        raw = [designators(x) for x in raw_lines(text)]
        return raw, vocabulary(raw), blocks(raw)

    def variants(self, ip: IssuePdf) -> int:
        """How many readings of the issue there are: pdftotext's order, and for an issue
        with a text layer the column order too (:func:`murtvi.parse.dvpdf.tsv_text_columns`),
        read only when the first gives a cut that fails its checks."""
        if ip.hand:
            return 1
        if ip.ocr:  # tesseract's reading order, then its word boxes' column order
            return 2 if (ip.number, ip.year) in self._ocr_columns else 1
        return 2 if ip.text_layer and self.text_columns is not None else 1

    def _get(self, ip: IssuePdf, v: int) -> tuple[list[str], set[str], list[Block]]:
        key = (ip.number, ip.year)
        vs = self._variants.get(key) or [([], set(), [])]
        if v >= len(vs) and key in self._ocr_columns:
            vs.append(self._variant(self._ocr_columns[key]))
            self._variants[key] = vs
        elif v >= len(vs) and self.text_columns is not None and key in self._path:
            vs.append(self._variant(self.text_columns(self._path[key])))
            self._variants[key] = vs
        return vs[min(v, len(vs) - 1)]

    def readable(self, ip: IssuePdf) -> bool:
        return ip.error is None and (ip.text_layer or ip.ocr or ip.hand)

    def find(self, ip: IssuePdf, keys: set[str], *, amending: bool, v: int = 0) -> list[Cut]:
        key = (ip.number, ip.year)
        raw, vocab, bs = self._get(ip, v)
        out: list[Cut] = []
        loose: list[tuple[Block, Cut]] = []
        v_renamed = None if amending else renamed(bs, keys)
        for b in bs:
            title = nominative(b.title)
            if not amending:
                if same_act(title, keys) or (v_renamed is not None and b is v_renamed):
                    c = cut(raw, b, key, vocab, amending=False, ocr=ip.ocr and not b.hand)
                    c.columns = v == 1
                    out.append(c)
                    break
                continue
            if same_act(title, keys):
                continue  # the law itself
            c = cut(raw, b, key, vocab, amending=True, ocr=ip.ocr and not b.hand)
            c.columns = v == 1
            if amends(b, c.lines, keys):
                out.append(c)
            else:
                loose.append((b, c))
        if amending and not out:
            # the history note names this issue: an act that names the law next to an
            # amending verb is the one (a repeal in a list, a § with no note)
            out = [c for _, c in loose if touches(c.lines, keys)]
        if amending and not out:
            # nor that: a ruling of the Конституционен съд or a „Поправка“ that names it
            for b in rulings_and_corrections(raw, len(bs)):
                c = cut(raw, b, key, vocab, amending=True, ocr=ip.ocr and not b.hand)
                c.columns = v == 1
                if not c.problems and amends(b, c.lines, keys):
                    out.append(c)
        return out

    def best(self, ip: IssuePdf, keys: set[str], *, amending: bool) -> list[Cut]:
        """The cuts of the first reading whose cuts pass their checks; else the first's."""
        first: list[Cut] = []
        for v in range(self.variants(ip)):
            got = self.find(ip, keys, amending=amending, v=v)
            if v == 0:
                first = got
            if got and not any(c.problems for c in got):
                return got
        return first

    def keep(self, ip: IssuePdf, c: Cut) -> dict[str, Any]:
        """The cut's text under its path; one block cut two ways (in column order for one
        law, in pdftotext's for another; as a law's base and, its §§ read anew by OCR, as
        another's amending act) gets a path of its own for each text, or one law's pinned
        sha256 would not match the file the other wrote (ДВ бр. 34/2001, 41/2001)."""
        text = "\n".join(c.lines) + "\n"
        spec = pdf_spec(ip, c, text)
        path, k = spec["text"], 1
        while self.texts.get(path, text) != text:
            k += 1
            path = spec["text"].removesuffix(".txt") + f"-{k}.txt"
        spec["text"] = path
        self.texts[path] = text
        return spec


def build_one(a: InForce, act: Act, rd: Reader) -> Result:
    """The base and the pre-2003 amendments of one law, or the reason it is held back."""
    res = Result(a.id, a.title, "held")
    n, y = a.base.get("number"), a.base.get("year")
    if not n or not y:
        res.reason = "promulgation not found in ДВ"
        return res
    if y > 2002:
        res.reason = f"promulgated in ДВ бр. {n}/{y}, not found among the HTML materials"
        return res
    if y < FIRST_YEAR:
        res.reason = (
            f"promulgated in ДВ бр. {n}/{y}, before the oldest issue dv.parliament.bg offers "
            f"({FIRST_YEAR})"
        )
        # no base: a partial act from its amendments (bulk.dryrun.is_partial), those of
        # 1989 – 2002 cut from their issues here
        _amendments(res, act.note_issues, keys_of(a), rd, after=(FIRST_YEAR, 0))
        res.status = "partial"
        return res
    keys = keys_of(a)
    ip = rd.issue(n, y)
    if not rd.readable(ip):
        res.reason = f"base issue бр. {n}/{y}: " + (ip.error or "a scan without a text layer")
        return res
    found = rd.best(ip, keys, amending=False)
    if not found:
        res.reason = f"base issue бр. {n}/{y}: the law's УКАЗ not found among {len(ip.blocks)} acts"
        res.problems[f"{y}-{n}"] = [f"acts: {'; '.join(ip.blocks)[:600]}"]
        return res
    base = found[0]
    if base.problems:
        res.problems[f"{y}-{n}"] = base.problems
        res.reason = f"base issue бр. {n}/{y}: cut not reliable ({'; '.join(base.problems[:3])})"
        return res
    res.base = {"pdf": rd.keep(ip, base)}
    # the laws that amended it before 2003 name it as it was promulgated (a law renamed since:
    # „Закона за нотариусите“ until 2005)
    keys = keys | {name_key(base.title)}
    after = _amendments(res, act.note_issues, keys, rd, after=(y, n))
    if after and len(res.unresolved) > MAX_UNRESOLVED * len(after):
        res.reason = (
            f"{len(res.unresolved)} of {len(after)} amending issues before 2003 not read: "
            + ", ".join(f"бр. {a}/{b}" for a, b in res.unresolved[:8])
        )
        return res
    res.status = "ok"
    return res


def _amendments(
    res: Result, issues: set[tuple[int, int]], keys: set[str], rd: Reader, *, after: tuple[int, int]
) -> list[tuple[int, int]]:
    """Cut the law's amending acts of its history note's issues before 2003 and after
    ``after`` (year, number) into ``res``; the issues looked at."""
    y, n = after
    todo = sorted(i for i in issues if i[1] <= 2002 and (i[1], i[0]) > (y, n))
    todo = sorted(todo, key=lambda i: (i[1], i[0]))
    for an, ay in todo:
        aip = rd.issue(an, ay)
        if not rd.readable(aip):
            res.unresolved.append((an, ay))
            continue
        cuts = rd.best(aip, keys, amending=True)
        good = [c for c in cuts if not c.problems]
        for c in cuts:
            if c.problems:
                res.problems[f"{ay}-{an}/{c.block}"] = c.problems
        if not cuts:
            res.problems[f"{ay}-{an}"] = [f"no act amends it; acts: {'; '.join(aip.blocks)[:400]}"]
        if not good:
            res.unresolved.append((an, ay))
            continue
        for c in good:
            res.amendments.append(_entry(c, rd.keep(aip, c)))
    return todo


def _entry(c: Cut, pdf: dict[str, Any]) -> dict[str, Any]:
    """An amending material of the recipe: an act, a decision of the Конституционен съд
    (``ks``) or a „Поправка“ of an act before it."""
    if c.kind == "ks":
        m = re.match(r"Решение\s+№\s*(\d+)", c.title)
        short = f"Решение № {m[1]} на КС" if m else "Решение на КС"
        return {"short": short, "act": c.title, "ks": True, "pdf": pdf}
    if c.kind == "correction":
        m = re.search(r"\bв\s+(Закона\s+за\s+.+?)\s*\(ДВ", c.title)
        zid = acronym(re.sub(r"^Закона", "Закон", m[1])) if m else ""
        return {"short": f"Поправка {zid}".strip(), "act": c.title, "pdf": pdf}
    return {"short": acronym(c.title), "act": c.title, "pdf": pdf}


def slug_hint(a: InForce) -> str:
    return re.sub(r"[^a-z0-9]+", "", transliterate(a.short).lower())


def _texts_of(rows: Iterable[dict[str, Any]]) -> set[str]:
    return {
        s["text"]
        for r in rows
        if r.get("status") in ("ok", "partial")
        for s in [(r.get("base") or {}).get("pdf"), *(x["pdf"] for x in r.get("amendments") or [])]
        if s
    }


def write(
    results: list[Result], rd: Reader, root: Path, manifest: Path, *, keep_others: bool = False
) -> None:
    """The cut texts under ``root`` (the repository's data/), and the manifest. With
    ``keep_others`` (a run on some laws, ``--only``) the manifest's other laws stay as they
    are, with their texts and issues."""
    rows = {r.id: _row(r) for r in results}
    issues = {f"{p.year}-{p.number}": asdict(p) for p in rd.pdfs.values()}
    kept: set[str] = set()
    if keep_others and manifest.exists():
        before = json.loads(manifest.read_text(encoding="utf-8"))
        others = {k: v for k, v in before.get("acts", {}).items() if k not in rows}
        kept = _texts_of(others.values())
        new = rows
        rows = {k: new.get(k, v) for k, v in before.get("acts", {}).items()}
        rows |= {k: v for k, v in new.items() if k not in rows}
        issues = {**before.get("issues", {}), **issues}
    used = _texts_of(rows[r.id] for r in results)
    auto = root / "dvpdf" / "auto"
    auto.mkdir(parents=True, exist_ok=True)
    for old in auto.glob("*.txt"):
        if f"dvpdf/auto/{old.name}" not in used | kept:
            old.unlink()
    for p in sorted(used):
        if p in kept and (root / p).exists() and (root / p).read_text("utf-8") != rd.texts[p]:
            # a text another law's entry pins by sha256: a new cut of it goes in a file of
            # its own name only when the bytes agree; otherwise the run must cover both laws
            raise ValueError(
                f"{p}: cut anew differs from the text another law pins; run on both laws"
            )
        (root / p).write_text(rd.texts[p], encoding="utf-8")
    doc = {
        "about": (
            "Laws in force promulgated before 2003, cut from the ДВ issue PDFs by murtvi.bulk "
            "pre2003 (docs/SCALE.md). Not checked by a person."
        ),
        "acts": rows,
        "issues": issues,
    }
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _row(r: Result) -> dict[str, Any]:
    d = asdict(r)
    d["unresolved"] = [list(x) for x in r.unresolved]
    if r.status != "ok":
        d.pop("base")
    if r.status not in ("ok", "partial"):
        d.pop("amendments")
    return d


HAND_NOTE = "OCR (tesseract, bul, 300 dpi), checked by hand against the page images"
HAND_LAYER_NOTE = "the PDF's text layer, set in reading order by hand (data/dvpdf/hand)"


@dataclass
class HandText:
    """One material of an issue PDF, transcribed from OCR and checked by hand against the
    page images: one paragraph a line, from its УКАЗ (or heading) to its last line."""

    name: str
    title: str
    text: str
    kind: str = ""


def hand_texts(root: Path) -> dict[str, list[HandText]]:
    """The hand-checked transcriptions under ``root`` (data/dvpdf/hand) by the sha256 of the
    issue PDF they come from. ``sources.json`` gives, per text file, the issue, its PDF's
    sha256, the pages read, the material's title as its decree names it and its kind
    (:attr:`Block.kind`); a text is used only for the PDF with that sha256."""
    src = root / "sources.json"
    if not src.exists():
        return {}
    out: dict[str, list[HandText]] = {}
    for name, s in json.loads(src.read_text(encoding="utf-8")).items():
        text = (root / name).read_text(encoding="utf-8")
        out.setdefault(s["sha256"], []).append(HandText(name, s["title"], text, s.get("kind", "")))
    return out


def _same_title(ocr: str, hand: str) -> bool:
    """A title OCR read with a letter or two wrong is the material's: „Законът за изменение
    ка Закона за собствеността и ползуването …“ (ДВ бр. 105/1992, „ка“ for „на“)."""
    if ocr == hand:
        return True
    if abs(len(ocr) - len(hand)) > 3 or len(hand) < 40:
        return False
    return SequenceMatcher(None, ocr, hand, autojunk=False).ratio() >= 0.97


def hand_variant(
    hand: list[HandText], base: tuple[list[str], set[str], list[Block]] | None = None
) -> tuple[list[str], set[str], list[Block]]:
    """An issue read from its hand-checked materials: their lines one after another, each
    material a block of its own. With ``base`` (the issue's text layer, read as usual) the
    other acts of the issue stay as the layer gives them, and a material replaces the act
    of the same title (ЗЧРБ in ДВ бр. 153/1998, whose first page the layer reads out of
    order)."""
    raw: list[str] = []
    bs: list[Block] = []
    if base is not None:
        mine = [nominative(h.title) for h in hand]
        raw = [*base[0], ""]
        bs = [b for b in base[2] if not any(_same_title(nominative(b.title), t) for t in mine)]
    n = max((b.index for b in bs), default=-1) + 1
    for h in hand:
        lines = [x.strip() for x in h.text.splitlines() if x.strip()]
        bs.append(Block(n, len(raw), len(raw) + len(lines) - 1, h.title, True,
                        kind=h.kind, hand=True))  # fmt: skip
        n += 1
        raw += [*lines, ""]
    return raw, base[1] if base is not None else vocabulary(raw), bs


def known_files(manifest: Path) -> dict[int, int]:
    """idObj → idFileAtt of every issue an earlier run found (none when there is no run)."""
    if not manifest.exists():
        return {}
    issues = json.loads(manifest.read_text(encoding="utf-8")).get("issues") or {}
    return {int(i["id_obj"]): int(i["id_file_att"]) for i in issues.values()
            if i.get("id_obj") and i.get("id_file_att")}  # fmt: skip


def load(manifest: Path) -> dict[str, dict[str, Any]]:
    """The manifest's acts by census id ({} when there is none)."""
    if not manifest.exists():
        return {}
    return dict(json.loads(manifest.read_text(encoding="utf-8")).get("acts") or {})


__all__ = [
    "Block",
    "Cut",
    "HandText",
    "IssuePdf",
    "Reader",
    "Result",
    "blocks",
    "build_one",
    "check",
    "hand_texts",
    "hand_variant",
    "has_text_layer",
    "known_files",
    "load",
    "pdf_links",
    "same_act",
    "write",
]
