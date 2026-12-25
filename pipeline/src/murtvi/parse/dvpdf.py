# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""ДВ issues before 2003: the official PDF of the issue, turned into material lines.

dv.parliament.bg has Word-HTML materials from 2003 on. Older issues (from 1990) are
offered only as the PDF of the whole issue ("Изтегли броя", ``fileUploadShowing.jsp?
idFileAtt=…``). Those PDFs were typeset in PageMaker with a Cyrillic font whose
cmap maps windows-1251 bytes to Latin-1 code points, so ``pdftotext`` prints
"ÇÀÊÎÍ" for "ЗАКОН"; :func:`fix_cp1251` undoes that.

:func:`pdf_material_lines` cuts one act out of the issue's text and rebuilds the
paragraph structure of a Word-HTML material (one provision per line): page
furniture ("СТР. 2", "ДЪРЖАВЕН", "ВЕСТНИК", "Б Р О Й 20") is dropped, letter-spaced
headings ("Г л а в а / п ъ р в а") are closed up, words hyphenated across lines are
joined, and wrapped lines are merged back into their provision.

The text is the ДВ's own: nothing is added. The issue PDF and the extracted text
are both pinned by sha256 in ``data/registry/consolidation.yaml``.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from murtvi.legal.paths import unspaced_ordinal
from murtvi.parse.normalize import normalize_text

#: ``pdftotext`` is run with ``-tsv``: its plain-text mode joins the lines of a block
#: and drops a hyphen at the end of a line, so "по-" + "малко" came out "помалко".
#: The TSV keeps every physical line with its hyphen; :func:`tsv_text` rebuilds them.
PDFTOTEXT_ARGS = ("-tsv",)


def tsv_text(tsv: str) -> str:
    """Physical lines from ``pdftotext -tsv`` output, in its reading order: words of a
    line joined by one space, an empty line between text flows."""
    out: list[str] = []
    words: list[str] = []
    for row in tsv.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12:
            continue
        level, text = cols[0], "\t".join(cols[11:])
        if level == "5":
            words.append(text)
            continue
        if words:
            out.append(" ".join(words))
            words = []
        if level in ("1", "3"):  # a new page or a new flow
            out.append("")
    if words:
        out.append(" ".join(words))
    return "\n".join(out) + "\n"


#: the narrowest white strip between two columns, in points
_GUTTER = 5


def column_starts(lines: Sequence[tuple[float, float, float, str]], width: float) -> list[float]:
    """Where a page's columns start: the left edge of its text, and the right edge of each
    gutter, a strip no line crosses. Lines are ``(left, top, right, text)``; a line wider
    than half the page (a title over the page) and the running head („ДЪРЖАВЕН“, „СТР.
    4“) are left out, since they may cross a gutter. A column's centred heading does not
    hide its gutter, as a gap between left edges alone would (ДВ бр. 83/1999, p. 4: the
    headings at 121–152 and the running head at 222 bridged the gap from 64 to 311)."""
    body = [(a, b) for a, _, b, t in lines if b - a <= width / 2 and not _FURNITURE_RE.match(t)]
    if not body:
        return [min((a for a, *_ in lines), default=0.0)]
    lo, hi = min(a for a, _ in body), max(b for _, b in body)
    cover = [0] * (int(hi - lo) + 2)
    for a, b in body:
        for x in range(int(a - lo), int(b - lo) + 1):
            cover[x] += 1
    # a section's title centred over the page („ОФИЦИАЛЕН РАЗДЕЛ“, ДВ бр. 112/2002, p. 2)
    # and the masthead („София“, бр. 136/1998, p. 1) may cross a gutter: a strip two lines,
    # or one in thirty, cross still is one
    few = max(2, len(body) // 30)
    starts = [lo]
    run = 0
    for x, n in enumerate(cover):
        if n <= few:
            run += 1
            continue
        if run >= _GUTTER and x > run:
            starts.append(lo + x)
        run = 0
    # a column has lines of its own: short lines of a page set in one column leave no
    # gutter between them
    ends = [*starts[1:], hi + 1]
    kept = [starts[0]]
    for i in range(1, len(starts)):
        if sum(1 for a, _ in body if starts[i] - 1 <= a < ends[i] - 1) >= 3:
            kept.append(starts[i])
    return kept


def tsv_text_columns(tsv: str) -> str:
    """Physical lines from ``pdftotext -tsv`` output in column order: on each page the
    lines of the leftmost column top to bottom, then the next column. For issues whose
    text flows pdftotext reads out of order (ДВ бр. 83/1999: „чл. 8“ before „чл. 7“).
    Columns are found by their gutters (:func:`column_starts`); a line wider than a column
    (a heading over the page) is read with the column it starts in."""
    pages: dict[int, list[list[Any]]] = {}
    widths: dict[int, float] = {}
    cur: dict[tuple[str, ...], list[Any]] = {}
    for row in tsv.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12:
            continue
        level, page = cols[0], int(cols[1])
        left, top, width = float(cols[6]), float(cols[7]), float(cols[8])
        if level == "1":
            widths[page] = width
            continue
        if level != "5":
            continue
        key = (cols[1], cols[2], cols[3], cols[4])
        if key not in cur:
            cur[key] = [left, top, left + width, []]
            pages.setdefault(page, []).append(cur[key])
        e = cur[key]
        e[0], e[2] = min(e[0], left), max(e[2], left + width)
        e[3].append("\t".join(cols[11:]))
    out: list[str] = []
    for page in sorted(pages):
        lines = [(a, t, b, " ".join(ws)) for a, t, b, ws in pages[page]]
        w = widths.get(page) or max((b for _, _, b, _ in lines), default=1.0) or 1.0
        starts = column_starts([(a, t, b, fix_cp1251(x)) for a, t, b, x in lines], w)

        def column(x: float, starts: list[float] = starts) -> int:
            return max((i for i, s in enumerate(starts) if x >= s - 1), default=0)

        out.append("")
        last = None
        for x, _y, _r, text in sorted(lines, key=lambda t: (column(t[0]), t[1], t[0])):
            c = column(x)
            if last is not None and c != last:
                out.append("")
            last = c
            out.append(text)
    return "\n".join(out) + "\n"


def issue_text(pdf: Path, pdftotext: str = "pdftotext", *, columns: bool = False) -> str:
    """Text of a whole pre-2003 issue PDF, one physical line per line, in Cyrillic; with
    ``columns`` in column order (:func:`tsv_text_columns`) instead of pdftotext's."""
    proc = subprocess.run(
        [pdftotext, *PDFTOTEXT_ARGS, str(pdf), "-"], capture_output=True, check=True
    )
    tsv = proc.stdout.decode("utf-8")
    return fix_cp1251(tsv_text_columns(tsv) if columns else tsv_text(tsv))


def fix_cp1251(text: str) -> str:
    """Undo the Latin-1 rendering of windows-1251 bytes (see module doc)."""
    out = bytearray()
    for ch in text:
        o = ord(ch)
        if o < 256:
            out.append(o)
            continue
        try:
            out += ch.encode("cp1252")  # “ ” – — were mapped through WinAnsi
        except UnicodeEncodeError:
            out += ch.encode("cp1251", errors="replace")
    return out.decode("cp1251", errors="replace")


#: The running head, also as the 1996–1999 issues set it, letter-spaced ("ДЪР Ж А В ЕН",
#: "В ЕСТНИК", ДВ бр. 12/1996 and 67/1999), and the page number, its digits spaced too
#: ("СТР. 1 2", ДВ бр. 114/1999)
_DV = r"Д\s*Ъ\s*Р\s*Ж\s*А\s*В\s*Е\s*Н"
_VESTNIK = r"В\s*Е\s*С\s*Т\s*Н\s*И\s*К"
_FURNITURE_RE = re.compile(
    rf"^(?:С\s*Т\s*Р\s*\.\s*\d(?:\s?\d)*|{_DV}|{_VESTNIK}|{_DV}\s*{_VESTNIK}|Б\s*Р\s*О\s*Й\s+\d+|"
    r"[^\w\s]{1,6})$"
)
_SPACED_RE = re.compile(r"^(?:[А-Яа-я]\s){2,}[А-Яа-я]$")
_HEADING_KIND_RE = re.compile(r"^(част|дял|глава|раздел)(.+)$", re.IGNORECASE)


def _closed_up(line: str) -> str:
    """A letter-spaced line closed up. Its word breaks are lost; a heading's kind and its
    ordinal are told apart by the ordinal's vocabulary ("Д Я Л П Ъ Р В И" → "ДЯЛ ПЪРВИ",
    "Г л а в а п е т н а д е с е т а" → "Глава петнадесета", ДВ бр. 114/1999)."""
    run = line.replace(" ", "")
    m = _HEADING_KIND_RE.match(run)
    if m and unspaced_ordinal(m.group(2).lower()):
        return f"{m.group(1)} {m.group(2)}"
    return run


#: A zone heading set in lower case ("Заключителна разпоредба").
_ZONE = (
    r"(?:Преходн|Заключителн|Допълнителн|Отменителн)[а-я]*(?:\s+и\s+[а-я]+)?\s+разпоредб[аи]\s*$"
)
#: A line that starts a new paragraph in the issue.
_START_RE = re.compile(
    r"^(?:Чл\.\s*\d|\(\d+[а-я]?\)\s|\d+[а-я]?\.\s|[а-я]\)\s|§\s*\d|"
    # "Глава трета, раздел I от Закона за администра-" (ДВ бр. 8/2003, ЗКФН чл. 15, ал. 3,
    # at a page break) continues a sentence: a heading names no more than itself
    r"(?:Глава|Раздел)\s(?!\S+,)|"
    r"Приложение\s|Законът\s+е\s+приет|Председател\s+на\s+Народното|"
    # "I. Информация, свързана с отбраната на" (ДВ бр. 45/2002, ЗЗКИ, приложение № 1): a
    # раздел of an annex, by its Roman number
    r"[IVXІХ]{1,6}\.\s|"
    # "Параграф единствен. В преходните …" (ДВ бр. 89/1998) after the title's last line
    r"(?:Параграф|Член)\s+единствен\b|" + _ZONE + ")"
)
#: An abbreviation that a wrapped number continues ("по чл. 5, ал." + "2. …").
_ABBREV_END_RE = re.compile(r"(?:\b(?:чл|ал|т|бр|б|изр|г|ст|№)\.?|№)\s*$")
#: A short line in sentence case with no closing mark: an article's heading.
_ARTICLE_HEADING_RE = re.compile(r"^[А-Я][^.;:]{2,120}[^.;:,\s-]$")
#: a paragraph's last sentence and, run on after it, the next article's heading
_HEAD_AT_END_RE = re.compile(r"^(?P<body>.*[.;:]“?)\s+(?P<head>[А-Я][^.;:„“]{2,160}(?:„[^“]*“)?)$")
_UPPER_RE = re.compile(r"^[А-ЯЁIVXХ0-9„“”\"\s,.;:–—-]+$")


def _is_heading_caps(line: str) -> bool:
    letters = re.sub(r"[^А-Яа-я]", "", line)
    return (
        len(letters) >= 4
        and re.match(r"^[А-Я]", line) is not None
        and _UPPER_RE.match(line) is not None
        and letters.isupper()
    )


_WORD_RE = re.compile(r"[А-Яа-я]+(?:-[А-Яа-я]+)*")


def vocabulary(lines: list[str]) -> set[str]:
    """Lower-cased words of the whole issue that are not cut by a line-end hyphen."""
    vocab: set[str] = set()
    for k, x in enumerate(lines):
        words = _WORD_RE.findall(x)
        if x.endswith("-") and words:
            words = words[:-1]
        if k > 0 and lines[k - 1].endswith("-") and words:
            words = words[1:]
        vocab.update(w.lower() for w in words)
    return vocab


def _keeps_hyphen(head: str, tail: str, vocab: set[str]) -> bool:
    """Whether a hyphen at the end of a line is part of the word ("по-голям",
    "строително-ремонтни") rather than a break inside it ("сред-ство"). The issue's
    own words decide: the hyphenated form, then the closed-up form; failing both, only
    the comparative prefixes "по"/"най" keep it. After a digit the hyphen is always
    kept: no word is broken after a digit, so "6-" + "месечен" is "6-месечен"."""
    if re.search(r"\d$", head) and re.match(r"[А-Яа-я]", tail):
        return True
    a = re.search(r"([А-Яа-я]+(?:-[А-Яа-я]+)*)$", head)
    b = _WORD_RE.match(tail)
    if a is None or b is None:
        return False
    hyph, closed = f"{a.group(1)}-{b.group(0)}".lower(), (a.group(1) + b.group(0)).lower()
    if hyph in vocab:
        return True
    if closed in vocab:
        return False
    return a.group(1).lower() in ("по", "най") and not closed.startswith("полу")


def raw_lines(text: str) -> list[str]:
    """The issue's physical lines, normalized, as :func:`lines_between` indexes them."""
    return [normalize_text(x).strip() for x in text.replace("\f", "\n").splitlines()]


def pdf_material_lines(text: str, *, start: str, end: str) -> list[str]:
    """Lines of the act that begins at the first line matching ``start`` and ends
    at the first later line matching ``end`` (both regexes; the ``end`` line is kept)."""
    raw = raw_lines(text)
    i0 = next(k for k, x in enumerate(raw) if re.search(start, x))
    i1 = next(k for k in range(i0 + 1, len(raw)) if re.search(end, raw[k]))
    return lines_between(raw, i0, i1)


def lines_between(raw: list[str], i0: int, i1: int, vocab: set[str] | None = None) -> list[str]:
    """Material lines of the physical lines ``raw[i0:i1 + 1]`` (:func:`raw_lines`); the
    whole issue's words decide a hyphen at a line end (``vocab``, from ``raw`` if not
    given)."""
    src = [x for x in raw[i0 : i1 + 1] if x and not _FURNITURE_RE.match(x)]
    if vocab is None:
        vocab = vocabulary(raw)
    # letter-spaced headings: "Г л а в а" + "п ъ р в а" → "Глава първа"
    merged: list[str] = []
    for k, x in enumerate(src):
        if (
            x == "и"
            and merged
            and merged[-1].startswith("\x00")
            and k + 1 < len(src)
            and _SPACED_RE.match(src[k + 1])
        ):
            # "Г л а в а" / "д в а д е с е т" / "и" / "п ъ р в а" (ДВ бр. 114/1999): the
            # conjunction of a compound ordinal on a line of its own
            merged[-1] += " и"
            continue
        if _SPACED_RE.match(x):
            word = _closed_up(x)
            if merged and merged[-1].startswith("\x00"):
                merged[-1] += " " + word
            else:
                merged.append("\x00" + word)
            continue
        merged.append(x)
    out: list[str] = []
    new_para = True
    for i, x in enumerate(merged):
        if x.startswith("\x00"):
            out.append(x[1:])
            new_para = True  # the heading's title follows on its own line
            continue
        caps = _is_heading_caps(x)
        starts = _START_RE.match(x) is not None
        nxt = merged[i + 1] if i + 1 < len(merged) else ""
        nxt2 = merged[i + 2] if i + 2 < len(merged) else ""
        if (
            not starts
            and out
            and re.search(r"[.;:]$", out[-1])
            and _ARTICLE_HEADING_RE.match(x)
            and (
                re.match(r"^Чл\.\s*\d", nxt)
                # a heading wrapped over two lines
                or (
                    re.match(r"^Чл\.\s*\d", nxt2)
                    and re.match(r"^[^.;:]{2,80}[^.;:,\s-]$", nxt)
                    and not _START_RE.match(nxt)
                )
            )
        ):
            # an article's heading on the line before it ("… до навършването на 18 години."
            # / "Принципи на закрила" / "Чл. 3. …", ДВ бр. 48/2000, ЗЗДет): its own line
            starts = True
        if starts and out and _ABBREV_END_RE.search(out[-1]) and re.match(r"^\d", x):
            starts = False
        if out and out[-1].endswith("-") and not new_para and not starts:
            head = out[-1][:-1]
            out[-1] = (out[-1] if _keeps_hyphen(head, x, vocab) else head) + x
            continue
        if caps and not starts and out and _is_heading_caps(out[-1]):
            # a heading wrapped over two lines, maybe inside a word ("АДМИНИСТРАТИВНОНАКАЗА-"
            # / "ТЕЛНА ОТГОВОРНОСТ", ДВ бр. 114/1999)
            if out[-1].endswith("-"):
                head = out[-1][:-1]
                out[-1] = (out[-1] if _keeps_hyphen(head, x, vocab) else head) + x
            else:
                out[-1] += " " + x
            continue
        if new_para or starts or caps or not out:
            out.append(x)
            new_para = bool(re.match(r"^(?:Раздел|Глава)\s", x) or re.match(_ZONE, x)) or (
                caps and not starts
            )
            continue
        out[-1] += " " + x
        new_para = False
    # the 1999 typesetting sets a dash closed up ("категория М—мотопеди"); later ДВ
    # materials, which amend this text, print it spaced ("категория М – мотопеди")
    out = [re.sub(r"\s{2,}", " ", re.sub(r"\s*—\s*", " – ", x)).strip() for x in out]
    # "… се обнародват в „Държавен вестник“. Правомощия на заместник-председателя, …" /
    # "Чл. 17. …" (ДВ бр. 8/2003, ЗКФН, at a column break): the heading of the next article
    # runs on after the last sentence; a paragraph ends with its mark, so what follows it
    # is the heading
    split: list[str] = []
    for k, x in enumerate(out):
        m = _HEAD_AT_END_RE.match(x)
        if m and k + 1 < len(out) and re.match(r"^Чл\.\s*\d", out[k + 1]):
            split += [m["body"], m["head"]]
            continue
        split.append(x)
    out = sections_read_as_digits(split)
    # Word-HTML materials set an amendment's quoted new text on lines of its own
    # ("Създава се ал. 2:" / "„(2) …“"); the issue runs it on after the colon
    return [y for x in out for y in _split_new_text(x)]


#: "61. По смисъла на този закон:", "… от лодка. 5 2. Лицата, които …" (ДВ бр. 41/2001, ЗРА;
#: бр. 1/2002, ЗЗЛД): the OCR read „§“ as a 5 or a 6
_SEC_AS_DIGIT_RE = re.compile(r"^[568Ss§]\s?(\d{1,3}[а-я]?)\.\s+(?=\S)")
_SEC_RUN_IN_RE = re.compile(r"(?<=[.;:“])\s+[56Ss§]\s?(\d{1,3}[а-я]?)\.\s+(?=[„А-Я(])")


_OCR_ONE_RE = re.compile(r"(\b(?:ал|т|чл)\.\s*)([|ГЗ])(?=[\s,;.]|и|$)")


def ocr_glue(line: str) -> str:
    """What the OCR of a pre-2003 issue glues or misreads in a citation: „Вчл. 60“, „вт. 1“
    (the preposition run into the designator), „чл. 18, ал. |ичл. 21“, „ал. Ге длъжен“, „ал.
    Зичл. 22“ (a 1 read as „|“ or „Г“, a 3 as „З“, the „и“ after it glued) (ДВ бр. 41/2001,
    ЗРА ПЗР § 5, § 11; бр. 1/2002, ЗЗЛД ПЗР § 3)."""
    line = re.sub(r"(?<![А-Яа-я])([Вв])(?=(?:чл|ал|т)\.\s*\d)", r"\1 ", line)
    # „по чл. 66, т. 4, 5 ибичл. 67“ (ДВ бр. 34/2001, ЗСН чл. 77): „и 6 и чл.“, its 6 read as
    # „б“ and the spaces lost
    line = re.sub(
        r"(?<![А-Яа-я])и([б\d])и(?=(?:чл|ал|т)\.)",
        lambda m: f"и {m[1].replace('б', '6')} и ",
        line,
    )
    line = _OCR_ONE_RE.sub(lambda m: m[1] + {"|": "1", "Г": "1", "З": "3"}[m[2]], line)
    line = re.sub(r"(\b(?:ал|т|чл)\.\s*\d+[а-я]?)и(?=чл\.|ал\.|т\.)", r"\1 и ", line)
    line = re.sub(r"(\b(?:ал|т|чл)\.\s*\d+)и\s*(?=\d)", r"\1 и ", line)  # „ал. 1и 2“
    # „изискванията на чл. б,ал. 2“, „чл. 6, ал. 1 и 0б“ (ДВ бр. 34/2001, ЗСН чл. 61, чл. 8,
    # ал. 3): a 6 read as „б“ or „0б“ where a number must stand — right after a designator,
    # or after „и“/a comma in a list of its numbers; no unit is numbered „б“ or „0б“
    line = re.sub(r"(\b(?:чл|ал|т)\.\s*)0?б(?=\s*[,;.]|\s+(?:и|или)\s|\s*$)", r"\g<1>6", line)
    line = re.sub(
        r"(\b(?:чл|ал|т)\.\s*\d+[а-я]?(?:\s*(?:,|и)\s*\d+[а-я]?)*\s*(?:,\s*|\s+и\s+))0б(?![а-я\d])",
        r"\g<1>6",
        line,
    )
    line = re.sub(r"(\b(?:чл|ал|т)\.\s*\d+[а-я]?),(?=(?:ал|т)\.)", r"\1, ", line)
    line = re.sub(r"(\b(?:ал|т)\.\s*)Г(е)(?=\s)", r"\g<1>1 \2", line)
    return _ocr_lists(line)


#: a list of a designator's numbers (ЗСН чл. 13, ал. 2 „т. 1,2и4“)
_NUMS = r"(\b(?:(?:ал|т|чл)\.|точки|алинеи|членове)\s*\d+(?:(?:,\s*|\s+и\s+)\d+)*)"


def _ocr_lists(line: str) -> str:
    """Lists of numbers the OCR ran together or misread (precision round 10): „ал, 2и Зи чл.
    14“ (ЗУКТС чл. 16, т. 2, ДВ бр. 21/1990: „ал. 2 и 3 и чл. 14“), „т. 1,2и4“ (ЗСН чл. 13,
    ал. 2, ДВ бр. 34/2001), „точки Ти 2 иал. 2“ (ЗКС чл. 12, ал. 1, т. 7, ДВ бр. 67/1991:
    „точки 1 и 2 и ал. 2“), and a § read as 5, 6 or 8 in a citation, „по реда на 8 3, ал. 3“,
    „чл. 3, ал. 2 и 8 4, подават“, „по 6 4, ал. 2“ (ЗСН ПЗР § 4, ЗЗ ПЗР § 3, ДВ бр. 42/2001)."""
    # „ал, 2“ only: a letter „т“ ends lists of forest compartments („736 п – т, 9“, ЗЗТ
    # приложение № 1, ДВ бр. 28/2000) and is no точка
    line = re.sub(r"(\b(?:чл|ал)),(?=\s*\d)", r"\1.", line)
    line = re.sub(r"(\b(?:точки|т\.))\s*[ТГ|]и\s*(?=\d)", r"\1 1 и ", line)
    line = re.sub(r"(?<![А-Яа-я])и(?=(?:чл|ал|т)\.\s*\d)", "и ", line)
    # „по т. 1, 2 иЗ от чл. 50“ (ЗАПСМП чл. 57, ДВ бр. 56/1993), „ал. 2 иЗи право“, „ал.
    # 2иЗипо чл. 47“: a 3 read as „З“ with the „и“ before it, and after it, glued
    line = re.sub(_NUMS + r"\s*иЗи(?=\s|по\b|(?:чл|ал|т)\.)\s*", r"\1 и 3 и ", line)
    line = re.sub(_NUMS + r"\s*иЗ(?=[\s,;.]|$)", r"\1 и 3", line)
    for _ in range(8):
        was = line
        line = re.sub(_NUMS + r",(?=\d)", r"\1, ", line)
        line = re.sub(_NUMS + r"и\s*(?=\d|З(?:и|[\s,;.]|$))", r"\1 и ", line)
        line = re.sub(_NUMS + r"(\s+и\s+)З(?=и|[\s,;.]|$)", r"\1\g<2>3", line)
        line = re.sub(_NUMS + r"и\s*(?=(?:чл|ал|т)\.)", r"\1 и ", line)
        if line == was:
            break
    return re.sub(
        r"(\s(?:на|по|от|в|и))\s[568]\s(\d{1,2})(?=,\s*ал\.|[,.;]\s|\s+(?:и|от)\s)",
        r"\1 § \2",
        line,
    )


def sections_read_as_digits(lines: list[str]) -> list[str]:
    """The §§ of the final zones, their sign read as a digit: one § after another, numbered
    on from the last (a point of a list goes on from the point before it instead)."""
    out: list[str] = []
    want: int | None = None  # the § expected next, inside a zone
    for line in lines:
        rest: str | None = line
        while rest is not None:
            x, rest = rest, None
            # "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ"; "Допълнителна разпоредба" on a line of its own (ДВ бр.
            # 15/1992, ЗВСВОНИ: its §§ read „81.“, „82.“)
            if (re.search(_ZONE, x, re.IGNORECASE) and x.isupper()) or re.match(_ZONE, x):
                want = want or 1
                out.append(x)
                continue
            if want is not None:
                sec = re.match(r"^§\s*(\d+)", x)
                m = _SEC_AS_DIGIT_RE.match(x)
                prev = re.match(r"^(\d+)\.", out[-1]) if out else None
                whole = re.match(r"^(\d+)\.", x)  # "52." read whole: a point 52?
                if sec:
                    want = int(sec.group(1)) + 1
                elif (
                    m
                    and m.group(1).isdigit()
                    and int(m.group(1)) == want
                    and not (prev and whole and int(prev.group(1)) + 1 == int(whole.group(1)))
                ):
                    x = f"§ {want}. {x[m.end() :]}"
                    want += 1
                # a § run on after the last sentence of the one before
                for r in _SEC_RUN_IN_RE.finditer(x):
                    if (
                        r.group(1).isdigit()
                        and int(r.group(1)) == want
                        and not re.search(r"(?:\b[Чч]л|\bал|\bт|§)\.$", x[: r.start()])
                    ):
                        x, rest = x[: r.start()], x[r.start() :].strip()
                        break
            out.append(x)
    return out


_NEW_TEXT_RE = re.compile(
    r"^(?P<head>.*\b(?:създава|създават|изменя|изменят|добавя|добавят|допълва|допълват|"
    r"вмъква|вмъкват|чете)\b[^:]*:)\s*(?P<new>„.*)$",
    re.IGNORECASE,
)


def _split_new_text(line: str) -> list[str]:
    m = _NEW_TEXT_RE.match(line)
    if m is None:
        return [line]
    return [m.group("head"), *_split_new_text(m.group("new"))]


_NUM = r"\d{1,3}(?:\s\d{3})+|\d{4,}"
_LEVA_RE = re.compile(rf"(?:(?P<a>{_NUM})(?P<mid>\s+до\s+))?(?P<b>{_NUM})(?P<tail>\s+лв\.|\s+лева)")


#: "300 млн. лв.": a whole number of thousands, millions or billions of leva
_SCALED_LEVA_RE = re.compile(r"(?<![\d,])(?P<n>\d+)(?P<sp>\s+)(?P<unit>хил|млн|млрд)\.\s+лв\.")
_SCALE_DOWN = {"хил": "", "млн": "хил. ", "млрд": "млн. "}


#: An amount under 1000 old leva, whole or with стотинки ("от 50 до 150 лв.", "12,50 лв.")
_SMALL = r"(?<![\d,.])\d{1,3}(?:,\d{1,2})?(?![\d])"
_LEVA_SMALL_RE = re.compile(
    rf"(?:(?P<a>{_NUM}|{_SMALL})(?P<mid>\s+до\s+))?(?P<b>{_NUM}|{_SMALL})(?P<tail>\s+лв\.|\s+лева)"
)


def _thousandth(num: str) -> str:
    raw = re.sub(r"\s", "", num)
    whole_s, _, frac = raw.partition(",")
    # in thousandths of a стотинка, so „12,50“ old leva is exact
    n = int(whole_s) * 100 + int((frac + "00")[:2])
    whole, rest = divmod(n, 100_000)
    return str(whole) if rest == 0 else f"{whole},{rest:05d}".rstrip("0")


def denominate_leva(line: str, *, small: bool = False) -> str:
    """Amounts in old leva as the denominated amounts: "глоба от 50 000 до 150 000 лв."
    → "глоба от 50 до 150 лв." (Закон за деноминация на лева, ДВ бр. 20/1999, чл. 1–2:
    from 5 July 1999, 1000 old leva are 1 new lev, by force of law, for every amount
    fixed in leva). Used for acts promulgated before and in force after that day."""

    def one(m: re.Match[str]) -> str:
        a = f"{_thousandth(m['a'])}{m['mid']}" if m["a"] else ""
        return f"{a}{_thousandth(m['b'])}{m['tail']}"

    # "не повече от 300 млн. лв." → "300 хил. лв." (ЗЛЗ чл. 111, ал. 4, ДВ бр. 62/1999, as
    # the ЗИД of бр. 108/2000 quotes it), after the plain amounts: "5 хил. лв." → "5 лв."
    # ``small``: amounts under 1000 old leva too ("от 50 до 150 лв. на 1 куб. м" → "от 0,05 до
    # 0,15 лв. …", ЗМДТ чл. 101 of ДВ бр. 117/1997, as бр. 119/2002 quotes the amounts бр.
    # 153/1998 put there: „от 0,1 до 0,2 лв.“). For texts promulgated before 1999 only: laws of
    # the first half of 1999 may already state amounts in new leva
    line = (_LEVA_SMALL_RE if small else _LEVA_RE).sub(one, line)
    return _SCALED_LEVA_RE.sub(lambda m: f"{m['n']}{m['sp']}{_SCALE_DOWN[m['unit']]}лв.", line)


__all__ = [
    "PDFTOTEXT_ARGS",
    "denominate_leva",
    "fix_cp1251",
    "issue_text",
    "lines_between",
    "pdf_material_lines",
    "raw_lines",
    "tsv_text",
    "vocabulary",
]
