# SPDX-FileCopyrightText: 2026 Alethia Labs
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

import json
import re
import unicodedata
from collections.abc import Callable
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
_PROMULGATE_HEAD = r"Да\s+се\s+обнародва\s+в\s+[„“\"”]?\s*Държавен\s+вестник\s*[“”\"]?\s+(?P<t>.+?)"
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


def names_issue(text: str, number: int) -> bool:
    """Whether the issue's own text names its number („БРОЙ 92“, letter-spaced or not)."""
    head = "\n".join(raw_lines(text)[:400])
    return re.search(_ISSUE_HEAD_RE.format(n=number), head) is not None


# --------------------------------------------------------------------------- the cut


def _joined(raw: list[str], i0: int, n: int) -> str:
    out = ""
    for x in raw[i0 : i0 + n]:
        if not x:
            continue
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


def blocks(raw: list[str]) -> list[Block]:
    """Every act of the Народно събрание promulgated in an issue (:func:`raw_lines`)."""
    starts = [k for k, x in enumerate(raw) if _UKAZ_RE.match(x) or _ukaz_alone(raw, k)]
    out: list[Block] = []
    for j, i0 in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else len(raw)
        # a page's running head may stand between the УКАЗ and its decree (ДВ бр. 153/1998,
        # УКАЗ № 428: „СТР. 43“ and the next column's lines): up to 24 lines, not past the
        # next УКАЗ
        m = _promulgates(_joined(raw, i0, min(24, nxt - i0)))
        if m is None:
            continue  # a decree that promulgates no act of the Народно събрание
        i1 = _chair_at(raw, i0 + 1, nxt)
        out.append(Block(len(out), i0, i1 if i1 is not None else nxt - 1, m["t"], i1 is not None,
                         annexes=_annexes(raw, i1, nxt) if i1 is not None else None))  # fmt: skip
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


_OCR_DIGITS = str.maketrans({"б": "6", "З": "3", "з": "3", "О": "0", "о": "0", "l": "1", "I": "1"})
_OCR_NUMBER_RE = re.compile(r"(?m)^(Чл\.\s*|§\s*)([0-9бЗзОоlI]{1,4})(?=[а-я]?\.(?:\s|$))")


_OCR_ART_RE = re.compile(r"(?m)^Ч\s?[лпn]\s?\.\s*(?=[0-9бЗзОо])")


def ocr_numbers(text: str) -> str:
    """An article's or a §'s number as OCR misreads it („Чл. б.“, „Чл. 4З.“, „Чп. 6.“): the
    letters that look like digits read as those digits, at the start of a line only."""
    text = _OCR_ART_RE.sub("Чл. ", text)
    text = re.sub(r"(?m)^(Чл\.\s*\d+[а-я]?\.)[-–](?=\()", r"\1 ", text)  # „Чл. 6.-(1)“
    return _OCR_NUMBER_RE.sub(lambda m: m[1] + m[2].translate(_OCR_DIGITS), text)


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
    for x in lines:
        if depth and re.match(r"^§\s*\d", x):
            depth = 0  # the act's next §: a quote left open by a misprint ends here
        if depth == 0 and not x.startswith("„"):
            out.append(x)
        depth = max(0, depth + x.count("„") - x.count("“"))
    return out


def check(lines: list[str], *, amending: bool) -> list[str]:
    """What is wrong with a cut: articles (and §§ within each zone) must run 1, 2, 3, …;
    a letter after a number is allowed („чл. 5а“ after „чл. 5“)."""
    problems: list[str] = []
    whole, lines = lines, own_lines(lines)
    prev = 0
    arts = 0
    for x in lines:
        m = _ARTICLE_RE.match(x)
        if not m:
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
    for x in lines:
        if _ZONE_RE.match(x) and not x.startswith("§"):
            continue
        m = _PAR_RE.match(x)
        if not m:
            continue
        n, letter = int(m[1]), m[2]
        pars += 1
        if letter and n == prev:
            continue
        if n != prev + 1 and n != 1:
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
    raw: list[str], b: Block, issue: tuple[int, int], vocab: set[str], *, amending: bool
) -> Cut:
    if b.hand:
        lines = [x for x in raw[b.i0 : b.i1 + 1] if x]
    else:
        lines = [_GLUED_AND_RE.sub(r"\1 и \2", x) for x in lines_between(raw, b.i0, b.i1, vocab)]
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
    if b.annexes is not None and not amending and not b.hand:
        # the law's annexes, after its chair's line; an amending act's are not read (its
        # new annexes are not units of the law it amends)
        c.lines = [*lines, *lines_between(raw, b.annexes[0], b.annexes[1], vocab)]
        c.annexed = True
    if not b.closed:
        c.problems.insert(0, "the act runs into the next УКАЗ")
    return c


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
    return any(m.key in keys and m.role in ("heading", "amend") for m in mentions(lines))


_AMEND_VERB_RE = re.compile(
    r"\b(?:се\s+(?:изменя|изменят|отменя|отменят|правят|създава|създават|заменя|заменят|"
    r"заличава|заличават|допълва|допълват|добавя|добавят)|отменят\s+се|изменя\s+се)\b",
    re.IGNORECASE,
)


def _name_rx(key: str) -> re.Pattern[str]:
    """A law's name key („закон за тютюна и тютюневите изделия“) as it stands in a
    sentence, in any case form of its head word and with any spacing."""
    words = key.split()
    head = {"закон": r"закон(?:а|ът)?", "кодекс": r"кодекс(?:а|ът)?"}.get(
        words[0], re.escape(words[0])
    )
    return re.compile(head + "".join(r"\s+" + re.escape(w) for w in words[1:]), re.IGNORECASE)


def touches(lines: list[str], keys: set[str]) -> bool:
    """Whether an act of an issue changes the law in words, with or without a history
    note: „2. Алинея 2 на чл. 25 от Закона за тютюна и тютюневите изделия (ДВ, бр. 101 от
    1993 г.)“ in the list of what the Закон за акцизите repeals (ДВ бр. 19/1994, § 3).
    Used only when no act of an issue of the law's history note amends it by
    :func:`amends`: the note says the issue changed the law."""
    rxs = [_name_rx(k) for k in keys if len(k.split()) >= 3]
    text = normalize_inline(" ".join(lines))
    for m in (m for rx in rxs for m in rx.finditer(text)):
        lo, hi = max(0, m.start() - 300), m.end() + 300
        if _AMEND_VERB_RE.search(text[lo:hi]):
            return True
    return False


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
        ocr: Callable[[Path], str] | None = None,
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
            if (hand := self.hand.get(f.sha256)) is not None:
                # the materials of an issue transcribed from OCR and checked by hand against
                # the page images (data/dvpdf/hand), pinned to this PDF by its sha256
                ip.ocr, ip.hand = not layer, True
                base = self._variant(text) if layer else None
                self._variants[key] = [hand_variant(hand, base)]
                ip.blocks = [b.title for b in self._variants[key][0][2]]
                return
            if not layer and self.ocr is not None:
                text = ocr_numbers(self.ocr(path))
                ip.ocr = has_text_layer(text) and names_issue(text, ip.number)
                if not ip.ocr:
                    text = ""
            elif not layer:
                text = ""
            self._variants[key] = [self._variant(text)]
            ip.blocks = [b.title for b in self._variants[key][0][2]]
            if not layer and not ip.ocr and not ip.hand:
                ip.error = "a scan without a text layer"
            return
        if ip.id_file_att is None and ip.error is None:
            ip.error = "the issue list gives no PDF for it"

    @staticmethod
    def _variant(text: str) -> tuple[list[str], set[str], list[Block]]:
        raw = raw_lines(text)
        return raw, vocabulary(raw), blocks(raw)

    def variants(self, ip: IssuePdf) -> int:
        """How many readings of the issue there are: pdftotext's order, and for an issue
        with a text layer the column order too (:func:`murtvi.parse.dvpdf.tsv_text_columns`),
        read only when the first gives a cut that fails its checks."""
        if ip.hand:
            return 1
        return 2 if ip.text_layer and self.text_columns is not None else 1

    def _get(self, ip: IssuePdf, v: int) -> tuple[list[str], set[str], list[Block]]:
        key = (ip.number, ip.year)
        vs = self._variants.get(key) or [([], set(), [])]
        if v >= len(vs) and self.text_columns is not None and key in self._path:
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
                    c = cut(raw, b, key, vocab, amending=False)
                    c.columns = v == 1
                    out.append(c)
                    break
                continue
            if same_act(title, keys):
                continue  # the law itself
            c = cut(raw, b, key, vocab, amending=True)
            c.columns = v == 1
            if amends(b, c.lines, keys):
                out.append(c)
            else:
                loose.append((b, c))
        if amending and not out:
            # the history note names this issue: an act that names the law next to an
            # amending verb is the one (a repeal in a list, a § with no note)
            out = [c for _, c in loose if touches(c.lines, keys)]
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
        text = "\n".join(c.lines) + "\n"
        spec = pdf_spec(ip, c, text)
        self.texts[spec["text"]] = text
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


def write(results: list[Result], rd: Reader, root: Path, manifest: Path) -> None:
    """The cut texts under ``root`` (the repository's data/), and the manifest."""
    used = {
        s["text"]
        for r in results
        if r.status in ("ok", "partial")
        for s in [r.base["pdf"] if r.base else None, *(x["pdf"] for x in r.amendments)]
        if s
    }
    auto = root / "dvpdf" / "auto"
    auto.mkdir(parents=True, exist_ok=True)
    for old in auto.glob("*.txt"):
        if f"dvpdf/auto/{old.name}" not in used:
            old.unlink()
    for p in sorted(used):
        (root / p).write_text(rd.texts[p], encoding="utf-8")
    doc = {
        "about": (
            "Laws in force promulgated before 2003, cut from the ДВ issue PDFs by murtvi.bulk "
            "pre2003 (docs/SCALE.md). Not checked by a person."
        ),
        "acts": {r.id: _row(r) for r in results},
        "issues": {f"{p.year}-{p.number}": asdict(p) for p in rd.pdfs.values()},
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
        mine = {nominative(h.title) for h in hand}
        raw = [*base[0], ""]
        bs = [b for b in base[2] if nominative(b.title) not in mine]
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
